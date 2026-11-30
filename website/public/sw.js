const CACHE_NAME = 'panther-reader-v4';
const ASSETS = [
  './panther-reader.html',
  './manifest.json',
  'https://cdn.jsdelivr.net/npm/jszip@3.10.1/dist/jszip.min.js',
  'https://cdn.jsdelivr.net/npm/epubjs@0.3.93/dist/epub.min.js',
  'https://cdn.jsdelivr.net/npm/fflate@0.8.2/umd/index.js',
  'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js',
  'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js',
  'https://cdn.jsdelivr.net/gh/johnfactotum/foliate-js/mobi.js'
];

async function cleanResponse(res) {
  if (!res || !res.redirected) return res;
  const body = await res.blob();
  return new Response(body, {
    status: res.status,
    statusText: res.statusText,
    headers: res.headers
  });
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(
        ASSETS.map(async (url) => {
          const res = await fetch(url);
          if (res && res.ok) {
            await cache.put(url, await cleanResponse(res));
          }
        })
      )
    )
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  const isSameOrigin = url.origin === self.location.origin;

  if (isSameOrigin) {
    event.respondWith(
      fetch(event.request)
        .then(async (res) => {
          if (!res) return res;
          const clean = await cleanResponse(res);
          if (clean.status === 200) {
            const clone = clean.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return clean;
        })
        .catch(async () => {
          const cached = await caches.match(event.request);
          if (cached) return cached.redirected ? cleanResponse(cached) : cached;
          const fallback = await caches.match('./panther-reader.html');
          return fallback && fallback.redirected ? cleanResponse(fallback) : fallback;
        })
    );
    return;
  }

  event.respondWith(
    caches.match(event.request).then(async (cached) => {
      if (cached) {
        return cached.redirected ? cleanResponse(cached) : cached;
      }
      try {
        const res = await fetch(event.request);
        if (!res) return res;
        const clean = await cleanResponse(res);
        if (clean.status === 200) {
          const clone = clean.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return clean;
      } catch {
        const fallback = await caches.match('./panther-reader.html');
        return fallback && fallback.redirected ? cleanResponse(fallback) : fallback;
      }
    })
  );
});
