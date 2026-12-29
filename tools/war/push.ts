// @ts-nocheck
// Phone messages, the same code as in tools/alerts/index.ts (that one is deployed as a single file).
const te = new TextEncoder();
const b64 = (b) => { let s = ''; b = new Uint8Array(b); for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s) };
const unb64 = (s) => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const b64u = (b) => b64(b).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length } return o };
const pipe = async (b, t) => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(t)).arrayBuffer());
export const pack = async (text) => b64(await pipe(te.encode(text), new CompressionStream('gzip')));
export const unpack = async (s) => JSON.parse(new TextDecoder().decode(await pipe(unb64(s), new DecompressionStream('gzip'))));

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
export async function push(db, player, msg, v) {
  const subs = await db(`alert_subs?player=eq.${player}&order=created_at.desc&limit=5`); let sent = 0;
  await Promise.all(subs.map(async (s) => {
    try {
      const r = await fetch(s.endpoint, { method: 'POST', headers: { authorization: await vapid(s.endpoint, v), 'content-encoding': 'aes128gcm', 'content-type': 'application/octet-stream', ttl: '14400', urgency: 'high' }, body: await encrypt(s, JSON.stringify(msg)) });
      await r.body?.cancel(); if (r.ok) sent++; else { console.log('push', r.status); if (r.status === 404 || r.status === 410) await db('alert_subs?endpoint=eq.' + encodeURIComponent(s.endpoint), { method: 'DELETE' }) }
    } catch (e) { console.log('push', e.message) }
  }));
  return sent;
}

