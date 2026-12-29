// @ts-nocheck
// Nations Decoded phone alerts: a Supabase Edge Function named "alerts" (JWT check off, it does its own).
// While a player with alerts on is away, the database calls this every 10 minutes. It plays the war on with the
// same rules as the game (read from the published page), keeps the result in the "away" table, and sends a push
// message about anything important. The game picks that same result up when the player comes back.
const GAME = 'https://gtavdot-coder.github.io/Nations-Decoded/index.html';
const URL0 = Deno.env.get('SUPABASE_URL'), KEY = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'authorization, content-type, apikey', 'access-control-allow-methods': 'GET, POST, OPTIONS' };
const BUDGET = 400, COLD = 200; // COLD: right after the rules were loaded, which takes a lot of the time one call may use.
// BUDGET: ms of play in one call; a longer absence is caught up over several calls

const te = new TextEncoder();
const b64 = (b) => { let s = ''; b = new Uint8Array(b); for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s) };
const unb64 = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const b64u = (b) => b64(b).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length } return o };
const pipe = async (b, t) => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(t)).arrayBuffer());
export const pack = async (o) => b64(await pipe(te.encode(JSON.stringify(o)), new CompressionStream('gzip')));
export const unpack = async (s) => JSON.parse(new TextDecoder().decode(await pipe(unb64(s), new DecompressionStream('gzip'))));

// ---------- database ----------
async function db(path, opt = {}) {
  const r = await fetch(URL0 + '/rest/v1/' + path, { ...opt, headers: { apikey: KEY, authorization: 'Bearer ' + KEY, 'content-type': 'application/json', ...(opt.headers || {}) } });
  if (!r.ok) throw new Error('db ' + r.status + ' ' + path.split('?')[0]);
  const t = await r.text(); return t ? JSON.parse(t) : null;
}

// ---------- the game's rules ----------
let game = null, gameAt = 0, getting = null, cold = false;
export function loadGame(html) {
  const map = html.match(/<script type="application\/json" id="mapd">([\s\S]*?)<\/script>/)[1];
  let js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
  js = js.slice(js.indexOf('{') + 1, js.indexOf('// ---------- rendering ----------')).replace(/^\s*const \$=.*$/m, 'const $=()=>null;');
  const G = new Function('initShapes', 'localStorage', js + `
;var NCOL;return{initMap,start(s,owner,id,f){me={id,nickname:'',owner};S=s;S.over=0;quiet=true;onAlert=f;rebuildWar();setCaps();updVis()},minute,due:()=>Math.floor(minsDue())-minsDone(),over:()=>S.over,state:()=>S}`)(() => {}, { getItem: () => null, setItem() {}, removeItem() {} });
  G.initMap(JSON.parse(map)); return G;
}
// two calls at the same moment load the rules once, not twice
function getGame() {
  if (game && Date.now() - gameAt < 9e5) return game;
  return getting = getting || loadNow().finally(() => { getting = null });
}
async function loadNow() {
  const r = await fetch(GAME); if (!r.ok) throw new Error('game ' + r.status);
  game = loadGame(await r.text()); gameAt = Date.now(); cold = true; return game;
}
export function playOn(G, S, owner, id) {
  const L = [], t = performance.now(), ms = cold ? COLD : BUDGET; cold = false; G.start(S, owner, id, (k, x) => L.push([k, x]));
  let n = 0; while (G.due() > 0 && !G.over() && performance.now() - t < ms) { G.minute(); n++ }
  const over = G.over(), s = G.state(); s.over = 0; return { S: s, alerts: L, over, n, more: !over && G.due() > 0 };
}
const HEAD = { missile: 'Missile incoming', lost: 'City lost', siege: 'City under siege', attacked: 'Under attack', war: 'War declared', victory: 'Victory', defeat: 'War over' };
export function wording(L) {
  const order = Object.keys(HEAD), s = L.slice().sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0])), txt = [...new Set(s.map((x) => x[1]))];
  return { title: HEAD[s[0][0]] || 'Nations Decoded', body: txt.slice(0, 3).join('\n') + (txt.length > 3 ? '\nand ' + (txt.length - 3) + ' more' : '') };
}

// ---------- push messages (RFC 8291 and 8292) ----------
const EC = { name: 'ECDH', namedCurve: 'P-256' }, ES = { name: 'ECDSA', namedCurve: 'P-256' };
async function hkdf(salt, ikm, info, n) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info }, k, n * 8));
}
export async function encrypt(sub, text) {
  const ua = unb64(sub.p256dh), eph = await crypto.subtle.generateKey(EC, true, ['deriveBits']), pub = new Uint8Array(await crypto.subtle.exportKey('raw', eph.publicKey));
  const sec = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: await crypto.subtle.importKey('raw', ua, EC, false, []) }, eph.privateKey, 256));
  const ikm = await hkdf(unb64(sub.auth), sec, cat(te.encode('WebPush: info\0'), ua, pub), 32), salt = crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey('raw', await hkdf(salt, ikm, te.encode('Content-Encoding: aes128gcm\0'), 16), 'AES-GCM', false, ['encrypt']);
  const iv = await hkdf(salt, ikm, te.encode('Content-Encoding: nonce\0'), 12);
  const body = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, cat(te.encode(text), new Uint8Array([2]))));
  return cat(salt, new Uint8Array([0, 0, 16, 0, 65]), pub, body);
}
export async function vapid(endpoint, v) {
  const key = await crypto.subtle.importKey('jwk', v.jwk, ES, false, ['sign']), enc = (o) => b64u(te.encode(JSON.stringify(o)));
  const head = enc({ typ: 'JWT', alg: 'ES256' }) + '.' + enc({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 43200, sub: 'https://gtavdot-coder.github.io/Nations-Decoded/' });
  return `vapid t=${head}.${b64u(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, te.encode(head)))}, k=${v.pub}`;
}
export async function newKeys() {
  const k = await crypto.subtle.generateKey(ES, true, ['sign', 'verify']);
  return { pub: b64u(await crypto.subtle.exportKey('raw', k.publicKey)), jwk: await crypto.subtle.exportKey('jwk', k.privateKey) };
}
async function priv() {
  let p = (await db('alert_private?select=secret,vapid'))[0];
  if (!p.vapid) { // first use: make the sending keys once and keep them in the private table
    await db('alert_private?vapid=is.null', { method: 'PATCH', body: JSON.stringify({ vapid: await newKeys() }) });
    p = (await db('alert_private?select=secret,vapid'))[0];
  }
  return p;
}
async function push(player, msg, v) {
  const subs = await db(`alert_subs?player=eq.${player}&order=created_at.desc&limit=5`); let sent = 0;
  await Promise.all(subs.map(async (s) => {
    try {
      const r = await fetch(s.endpoint, { method: 'POST', headers: { authorization: await vapid(s.endpoint, v), 'content-encoding': 'aes128gcm', 'content-type': 'application/octet-stream', ttl: '14400', urgency: 'high' }, body: await encrypt(s, JSON.stringify(msg)) });
      await r.body?.cancel(); if (r.ok) sent++; else { console.log('push', r.status); if (r.status === 404 || r.status === 410) await db('alert_subs?endpoint=eq.' + encodeURIComponent(s.endpoint), { method: 'DELETE' }) }
    } catch (e) { console.log('push', e.message) }
  }));
  return sent;
}

// ---------- one player's war ----------
async function tick(player, v) {
  const sv = (await db(`saves?player=eq.${player}&select=gid,over,updated_at`))[0]; if (!sv || sv.over) return { skip: 1 };
  const aw = (await db(`away?player=eq.${player}&select=gid,base,done,data`))[0], same = aw && aw.gid === sv.gid && Date.parse(aw.base) === Date.parse(sv.updated_at);
  if (same && aw.done) return { skip: 2 };
  const S0 = same ? await unpack(aw.data) : (await db(`saves?player=eq.${player}&select=data`))[0].data;
  if (!S0 || !S0.prov || !S0.started || !S0.t0) return { skip: 3 };
  const own = (await db(`game_owner?player=eq.${player}&select=player`)).length > 0, r = playOn(await getGame(), S0, own, player);
  // the player may have come back while this was running: then their own game carries on, and nothing is sent
  const now = (await db(`saves?player=eq.${player}&select=updated_at`))[0]; if (!now || now.updated_at !== sv.updated_at) return { skip: 4 };
  await db('away', { method: 'POST', headers: { prefer: 'resolution=merge-duplicates' }, body: JSON.stringify({ player, gid: sv.gid, base: sv.updated_at, hours: r.S.h, data: await pack(r.S), done: !!r.over, at: new Date().toISOString() }) });
  const sent = r.alerts.length ? await push(player, wording(r.alerts), v) : 0;
  return { minutes: r.n, alerts: r.alerts.length, sent, more: r.more };
}

const later = (p) => { p = p.then((r) => r.body?.cancel()).catch((e) => console.log('next', e.message)); globalThis.EdgeRuntime?.waitUntil?.(p) };
const J = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, 'content-type': 'application/json' } });
export async function handle(q) {
  if (q.method === 'OPTIONS') return new Response('ok', { headers: CORS });
  try {
    const p = await priv();
    if (q.method === 'GET') return J({ key: p.vapid.pub });
    const b = await q.json();
    if (q.headers.get('x-cron') === p.secret && /^[0-9a-f-]{36}$/.test(b.player || '')) { 
      const r = await tick(b.player, p.vapid), hop = b.hop | 0; console.log(JSON.stringify(r));
      // still behind: another call goes on from here, so that the war is up to date when the player comes back
      if (r.more && r.minutes > 0 && hop < 40) later(fetch(URL0 + '/functions/v1/alerts', { method: 'POST', headers: { 'content-type': 'application/json', 'x-cron': p.secret }, body: JSON.stringify({ player: b.player, hop: hop + 1 }) }));
      return J(r) }
    if (b.test) { // a signed-in player asking for a test message on their own devices
      const u = await fetch(URL0 + '/auth/v1/user', { headers: { apikey: KEY, authorization: q.headers.get('authorization') || '' } }), d = u.ok && await u.json();
      if (!d || !d.id) return J({ error: 'sign in' }, 401);
      return J({ sent: await push(d.id, { title: 'Phone alerts are on', body: 'You will hear from us when you are attacked, a missile is coming or you lose a city.' }, p.vapid) });
    }
    return J({ error: 'not allowed' }, 403);
  } catch (e) { console.log('error', e.message); return J({ error: 'failed' }, 500) }
}
Deno.serve(handle);
