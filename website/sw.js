// Keeps a copy of the app on the device so it works without internet.
const CACHE = "kaan-v3";
const FILES = ["./", "index.html", "style.css", "app.js", "vpps_logo.png", ...[...Array(10).keys()].map((d) => `sounds/${d}.mp3`)];
self.addEventListener("install", (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES))));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))));
self.addEventListener("fetch", (e) => e.respondWith(fetch(e.request).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; }).catch(() => caches.match(e.request))));
