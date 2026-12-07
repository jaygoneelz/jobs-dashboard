const SHELL = 'jd-shell-v13';
const DATA = 'jd-data-v1';
const SHELL_FILES = [
  './', 'index.html', 'style.css', 'app.js', 'match.js', 'manifest.webmanifest', 'skills.json', 'taxonomy/taxonomy.json',
  'lib/cv.js', 'lib/normalise.js', 'lib/score.js', 'lib/sponsors.js', 'lib/store.js', 'lib/split.js', 'lib/matchbox.js', 'lib/salary.js', 'lib/seen.js', 'lib/extras.js', 'lib/places.js', 'lib/tour.js',
  'views/jobboard.js', 'views/scaleup.js', 'views/eu.js', 'views/transferable.js', 'views/ukjobs.js',
  'icons/icon-192.png', 'icons/icon-512.png',
  'fonts/figtree-latin-wght-normal.woff2',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => ![SHELL, DATA].includes(k)).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// Network first so the daily data and app updates show up; cached copies keep it working offline.
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const bucket = url.pathname.includes('/data/') ? DATA : SHELL;
  const key = url.origin + url.pathname;
  e.respondWith(fetch(e.request, { cache: 'no-cache' }).then((res) => {
    if (res.ok) { const copy = res.clone(); caches.open(bucket).then((c) => c.put(key, copy)); }
    return res;
  }).catch(() => caches.match(key).then((hit) => hit || (e.request.mode === 'navigate' ? caches.match(url.origin + url.pathname.replace(/[^/]*$/, '')) : undefined))));
});
