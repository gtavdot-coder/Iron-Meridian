// @ts-nocheck
// Nations Decoded online wars: a Supabase Edge Function named "war" (JWT check off, it does its own).
// It is the only thing that reads or writes a shared war. It plays the war on with the rules of the published page (warHost in index.html),
// takes players' orders after checking them, and sends each player only what their nation can see.
import { pack, push, unpack } from './push.ts';
const GAME = 'https://gtavdot-coder.github.io/Nations-Decoded/index.html';
const URL0 = Deno.env.get('SUPABASE_URL'), KEY = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization, content-type, apikey', 'access-control-allow-methods': 'POST, OPTIONS', 'access-control-max-age': '86400' };
const BUDGET = 400, COLD = 200; // COLD: right after the rules were loaded, which takes a lot of the time one call may use.
// BUDGET: ms of play in one call; a longer gap is caught up over several calls
const UUID = /^[0-9a-f-]{36}$/;

async function db(path, opt = {}) {
  const r = await fetch(URL0 + '/rest/v1/' + path, { ...opt, headers: { apikey: KEY, authorization: 'Bearer ' + KEY, 'content-type': 'application/json', ...(opt.headers || {}) } });
  if (!r.ok) throw new Error('db ' + r.status + ' ' + path.split('?')[0] + ' ' + (await r.text()).slice(0, 200));
  const t = await r.text(); return t ? JSON.parse(t) : null;
}
const rpc = (name, args) => db('rpc/' + name, { method: 'POST', body: JSON.stringify(args) });

// ---------- the game's rules ----------
let game = null, gameAt = 0, gameTag = '', getting = null, cold = false;
export function loadGame(html) {
  const map = html.match(/<script type="application\/json" id="mapd">([\s\S]*?)<\/script>/)[1];
  let js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
  js = js.slice(js.indexOf('{') + 1, js.indexOf('// ---------- rendering ----------')).replace(/^\s*const \$=.*$/m, 'const $=()=>null;');
  const G = new Function('initShapes', 'localStorage', js + '\n;var NCOL;return{initMap,warHost}')(() => {}, { getItem: () => null, setItem() {}, removeItem() {} });
  G.initMap(JSON.parse(map)); return G.warHost;
}
// asks once a minute whether a new version of the page is out
// two calls at the same moment load the rules once, not twice
function getGame() {
  if (game && Date.now() - gameAt < 6e4) return game;
  return getting = getting || loadNow().finally(() => { getting = null });
}
async function loadNow() {
  const r = await fetch(GAME, game && gameTag ? { headers: { 'if-none-match': gameTag } } : {}).catch((e) => { if (!game) throw e });
  if (!r || !r.ok) { await r?.body?.cancel(); if (game) { gameAt = Date.now(); return game } throw new Error('game ' + r?.status) }
  game = loadGame(await r.text()); gameTag = r.headers.get('etag') || ''; gameAt = Date.now(); cold = true; return game;
}

// ---------- one call on one war ----------
const HEAD = { victory: 'Victory', defeat: 'War over', missile: 'Missile incoming', lost: 'City lost', siege: 'City under siege', attacked: 'Under attack', war: 'War declared', peace: 'Peace offer', ally: 'Alliance', rival: 'Close to winning' };
async function ring(L) {
  const by = {}; for (const [id, k, t] of L) (by[id] = by[id] || []).push([k, t]);
  const v = (await db('alert_private?select=vapid'))[0]?.vapid; if (!v) return;
  const O = Object.keys(HEAD);
  await Promise.all(Object.entries(by).map(([id, l]) => {
    l.sort((a, b) => O.indexOf(a[0]) - O.indexOf(b[0])); const t = [...new Set(l.map((x) => x[1]))];
    return push(db, id, { title: 'Online war: ' + (HEAD[l[0][0]] || 'news'), body: t.slice(0, 3).join('\n') + (t.length > 3 ? '\nand ' + (t.length - 3) + ' more' : '') }, v);
  }));
}
const cache = new Map(); // the last saved wars, so that most calls don't have to fetch one again
const keep = (war, ver, data) => { cache.delete(war); cache.set(war, { ver, data }); if (cache.size > 6) cache.delete(cache.keys().next().value) };

const nap = (ms) => new Promise((f) => setTimeout(f, ms));
const lines = new Map(); // calls on the same war wait for each other here first, and then for other copies of this function
export function work(war, who, order) {
  const p = (lines.get(war) || Promise.resolve()).catch(() => {}).then(() => once(war, who, order)); lines.set(war, p);
  p.catch(() => {}).finally(() => { if (lines.get(war) === p) lines.delete(war) }); return p;
}
// who: the player, or null for the timer. order: [name, arguments] or null
async function once(war, who, order) {
  const H = await getGame(); let take = !!(order || !who);
  for (let i = 0, end = Date.now() + 9000; Date.now() < end; i++) {
    const c = cache.get(war), L = await rpc('war_load', { p: who, g: war, have: c ? c.ver : 0, take });
    if (L && L.wait_turn) { await nap(40 + Math.random() * 120); continue }
    const P = (L && L.players) || [], my = who && P.find((p) => p.id === who), stop = async (r) => { if (take && L && L.ver) await rpc('war_free', { g: war }); return r };
    if (!L || (who && (!my || my.gone))) return stop({ error: 'You are not in this war', code: 403 });
    if (my && my.ban) return stop({ error: 'You are banned or suspended from online play', code: 403 });
    const was = L.ver || 0; let s0 = null;
    if (L.status === 'lobby') { if (L.wait == null || L.wait > 1 || !P.some((p) => !p.gone && !p.ban)) return { lobby: true } }
    else { const data = L.data ?? c.data; if (L.data) keep(war, was, data); s0 = await unpack(data) }
    // from here to the last stringify nothing may wait: every war shares one copy of the rules
    if (s0) H.open(s0, P); else H.start(P.filter((p) => !p.gone && !p.ban), L.diff, !!L.team);
    if (L.status === 'over' && !H.over()) { s0.over = 1; s0.win = -1 }
    const live = L.status !== 'over' && !H.over();
    if (s0 && live && !take && H.behind() > 0) { take = true; continue } // the war has to be played on, so it needs its turn
    const n = live ? H.play(cold ? COLD : BUDGET) : 0, r = order ? H.order(who, order[0], order[1]) : null;
    cold = false;
    const view = who ? H.view(who) : null, more = !H.over() && H.behind() > 0, save = live && (n > 0 || order || !s0);
    const done = H.over(), rings = H.rings(), res = done ? H.results() : [], text = save ? JSON.stringify(H.state()) : '';
    const out = JSON.stringify({ r, view, more });
    if (save) {
      const data = await pack(text);
      if (!await rpc('war_save', { g: war, was, state: data, done })) { cache.delete(war); continue } // somebody else was first: again, on top of theirs
      keep(war, was + 1, data);
      if (done && res.length) await db('results?on_conflict=player,gid', { method: 'POST', headers: { prefer: 'resolution=ignore-duplicates' }, body: JSON.stringify(res) }).catch((e) => console.log(e.message));
      if (rings.length) await ring(rings).catch((e) => console.log(e.message));
    } else await stop();
    return { out, n, more };
  }
  return { error: 'The war is busy. Try again', code: 503 };
}

// ---------- who is calling ----------
const known = new Map(), calls = new Map();
async function whoIs(q) {
  const h = q.headers.get('authorization') || '', k = known.get(h); if (k && k.t > Date.now()) return k.id;
  const u = await fetch(URL0 + '/auth/v1/user', { headers: { apikey: KEY, authorization: h } }), d = u.ok ? await u.json() : (await u.body?.cancel(), null);
  if (!d || !d.id) return null; if (known.size > 500) known.clear(); known.set(h, { id: d.id, t: Date.now() + 3e5 }); return d.id;
}
function tooMany(id) { const m = Math.floor(Date.now() / 60000), c = calls.get(id); if (!c || c.m !== m) { if (calls.size > 500) calls.clear(); calls.set(id, { m, n: 1 }); return false } return ++c.n > 90 }

const later = (p) => { p = p.then((r) => r.body?.cancel()).catch((e) => console.log('next', e.message)); globalThis.EdgeRuntime?.waitUntil?.(p) };
const J = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, 'content-type': 'application/json' } });
export async function handle(q) {
  if (q.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  try {
    const t = await q.text(); if (t.length > 20000) return J({ error: 'Too big' }, 413);
    const b = JSON.parse(t || '{}'); if (!b || !UUID.test(b.war || '')) return J({ error: 'Not a war' }, 400);
    if (q.headers.get('x-cron')) {
      if (q.headers.get('x-cron') !== (await db('alert_private?select=secret'))[0].secret) return J({ error: 'not allowed' }, 403);
      const r = await work(b.war, null, null), hop = b.hop | 0;
      // still behind: another call goes on from here, so a big war keeps up with the clock while nobody is looking
      if (r.more && r.n > 0 && hop < 40) later(fetch(URL0 + '/functions/v1/war', { method: 'POST', headers: { 'content-type': 'application/json', 'x-cron': q.headers.get('x-cron') }, body: JSON.stringify({ op: 'tick', war: b.war, hop: hop + 1 }) }));
      return J({ n: r.n ?? null, error: r.error, hop });
    }
    const id = await whoIs(q); if (!id) return J({ error: 'Sign in first' }, 401); if (tooMany(id)) return J({ error: 'Slow down a little' }, 429);
    if (b.op === 'ring') { // tell a friend's phone about an invite that was just made
      if (!UUID.test(b.to || '')) return J({ error: 'Nobody to tell' }, 400);
      const n = await rpc('war_ring', { p: id, g: b.war, friend: b.to }), v = n && (await db('alert_private?select=vapid'))[0]?.vapid;
      if (v) await push(db, b.to, { title: 'Game invite', body: n + ' invites you to an online war' }, v); return J({ ok: 1 });
    }
    const order = b.op === 'act' ? [String(b.do || ''), Array.isArray(b.a) ? b.a : null] : null;
    const r = await work(b.war, id, order); if (r.error) return J({ error: r.error }, r.code); if (r.lobby) return J({ lobby: true });
    if (b.plain) return new Response(r.out, { headers: { ...CORS, 'content-type': 'application/json' } });
    return new Response(new Blob([r.out]).stream().pipeThrough(new CompressionStream('gzip')), { headers: { ...CORS, 'content-type': 'application/octet-stream' } });
  } catch (e) { console.log('error', e.message); return J({ error: 'The server had a problem. Try again' }, 500) }
}
Deno.serve(handle);
