// Gets the newest version when online, and plays from the saved copy when offline.
const C='warhead-nation';
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(['./','manifest.json','logo.svg','units.webp','map/world.webp?v=1','wn-icon-192.png','wn-icon-512.png'])))});
self.addEventListener('activate',e=>e.waitUntil(caches.delete('iron-meridian').then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
 // map pictures never change under the same address, so the saved copy is used first
 if(/\/map\//.test(r.url)){e.respondWith(caches.match(r).then(m=>m||fetch(r).then(a=>{if(a.ok){const k=a.clone();e.waitUntil(caches.open(C).then(c=>c.put(r,k)))}return a})));return}
 e.respondWith(fetch(r).then(a=>{if(a.ok){const k=a.clone();e.waitUntil(caches.open(C).then(c=>c.put(r,k)))}return a}).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||(r.mode==='navigate'?caches.match('./'):Response.error()))))});
