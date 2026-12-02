/* Flyer-Radar Service Worker: App sofort aus dem Cache, Kartenkacheln offline verfügbar */
const V = 'fr-v4';
const SHELL = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png'];
const TILE_HOSTS = /tiles\.openfreemap\.org|tiles\.versatiles\.org|fonts\.(googleapis|gstatic)\.com/;
const MAX_TILES = 4000;

self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V && k !== 'fr-tiles').map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

async function networkFirst(req, ms) {
  const c = await caches.open(V);
  try {
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), ms);
    const r = await fetch(req, { signal: ctl.signal, cache: 'no-cache' }); clearTimeout(t);
    if (r.ok) c.put(req, r.clone());
    return r;
  } catch (e) {
    const hit = await c.match(req, { ignoreSearch: true });
    if (hit) return hit;
    throw e;
  }
}
let trimTick = 0;
async function cacheFirst(req) {
  const c = await caches.open('fr-tiles');
  const hit = await c.match(req);
  if (hit) return hit;
  const r = await fetch(req);
  if (r.ok || r.type === 'opaque') {
    c.put(req, r.clone());
    if (++trimTick % 200 === 0) c.keys().then(ks => { if (ks.length > MAX_TILES) ks.slice(0, ks.length - MAX_TILES).forEach(k => c.delete(k)); });
  }
  return r;
}

self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const u = new URL(req.url);
  if (u.origin === location.origin) {
    // App und Hausdaten: erst Netz (schnelle Updates), bei Funkloch aus dem Cache
    e.respondWith(networkFirst(req, /houses\.json/.test(u.pathname) ? 8000 : 3500));
  } else if (TILE_HOSTS.test(u.hostname)) {
    // Kacheln, Schriften, Symbole: erst Cache – schnell und offline nutzbar.
    // Stil-/TileJSON-Dateien: erst Netz, weil sie auf versionierte Kachelpfade zeigen.
    const immutable = /\.(pbf|mvt|png|webp|jpg|woff2?|ttf)$/.test(u.pathname) || /\/tiles\/[^/]+\/\d+\/\d+\/\d+/.test(u.pathname) || u.hostname === 'fonts.gstatic.com';
    e.respondWith(immutable ? cacheFirst(req) : networkFirst(req, 4000));
  }
});
