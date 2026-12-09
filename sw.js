// Service worker: keeps the app available offline. Pages are fetched fresh when online, otherwise served from the cache.
const CACHE = 'bahnfrei-2026-12-09-2019';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'config.js', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/icon-maskable-512.png'];
const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', (e) => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    await Promise.allSettled(SHELL.map((u) => c.add(new Request(u, { cache: 'reload' }))));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== CACHE && k.startsWith('bahnfrei-')) await caches.delete(k);
    await self.clients.claim();
  })());
});
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (FONT_HOSTS.includes(url.hostname)) {
    // fonts: cache first, so the app keeps its lettering offline
    e.respondWith((async () => {
      const c = await caches.open(CACHE);
      const hit = await c.match(req);
      if (hit) return hit;
      try { const r = await fetch(req); if (r.ok || r.type === 'opaque') c.put(req, r.clone()); return r; } catch { return new Response('', { status: 504 }); }
    })());
    return;
  }
  if (url.origin !== self.location.origin) return;
  const scope = new URL(self.registration.scope).pathname;
  if (!url.pathname.startsWith(scope)) return;
  const rel = url.pathname.slice(scope.length);
  const fresh = req.mode === 'navigate' || rel === '' || rel === 'index.html' || rel === 'config.js' || rel === 'manifest.webmanifest';
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    if (fresh) {
      const key = req.mode === 'navigate' || rel === '' ? 'index.html' : req;
      try {
        const r = await fetch(req, { cache: 'no-cache' });
        if (r.ok) c.put(key, r.clone());
        return r;
      } catch {
        return (await c.match(key, { ignoreSearch: true })) || (await c.match('index.html')) || new Response('offline', { status: 503 });
      }
    }
    const hit = await c.match(req, { ignoreSearch: true });
    if (hit) return hit;
    const r = await fetch(req);
    if (r.ok) c.put(req, r.clone());
    return r;
  })());
});
