// Keeps a copy of the website, so it opens like an app. tools/build_site.py fills in VERSION and FILES.
const VERSION = "ad6054e751";
const FILES = ["app.webmanifest", "assets/board.webp", "assets/fonts/montserrat-latin-ext-wght-normal.woff2", "assets/fonts/montserrat-latin-wght-normal.woff2", "assets/icon-32.png", "assets/icon-512.png", "assets/icon.png", "assets/logo.webp", "assets/pieces/bB.svg", "assets/pieces/bK.svg", "assets/pieces/bN.svg", "assets/pieces/bP.svg", "assets/pieces/bQ.svg", "assets/pieces/bR.svg", "assets/pieces/wB.svg", "assets/pieces/wK.svg", "assets/pieces/wN.svg", "assets/pieces/wP.svg", "assets/pieces/wQ.svg", "assets/pieces/wR.svg", "assets/scene.png", "assets/sounds/capture.wav", "assets/sounds/castle.wav", "assets/sounds/move-1.wav", "assets/sounds/move-2.wav", "assets/sounds/move-3.wav", "core.zip?v=ad6054e751", "index.html", "js/app.js?v=ad6054e751", "js/backend.js?v=ad6054e751", "js/board.js?v=ad6054e751", "js/labels.js?v=ad6054e751", "js/py-worker.js?v=ad6054e751", "js/review.js?v=ad6054e751", "js/runtime.js?v=ad6054e751", "js/sound.js?v=ad6054e751", "js/store.js?v=ad6054e751", "style.css?v=ad6054e751", "vendor/stockfish/COPYING.txt", "vendor/stockfish/stockfish-19-lite-single.js", "vendor/stockfish/stockfish-19-lite-single.wasm"];
const SITE = `site-${VERSION}`;
const PYTHON = "python"; // Pyodide's addresses carry its version, so its files never change

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SITE).then((cache) =>
    cache.addAll(FILES.map((file) => new Request(file, { cache: "reload" })))));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((names) =>
    Promise.all(names.filter((name) => name !== SITE && name !== PYTHON).map((name) => caches.delete(name)))));
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET") return;
  if (request.mode === "navigate") {
    // The newest page when there is a connection, the saved one when there is not.
    event.respondWith(fetch(request).catch(() => caches.match("index.html", { cacheName: SITE })));
  } else if (url.origin === location.origin) {
    event.respondWith(caches.match(request, { cacheName: SITE }).then((saved) => saved ?? fetch(request)));
  } else if (url.hostname === "cdn.jsdelivr.net") {
    event.respondWith(caches.open(PYTHON).then(async (cache) => {
      const saved = await cache.match(request);
      if (saved) return saved;
      const fresh = await fetch(request);
      if (fresh.ok) await cache.put(request, fresh.clone());
      return fresh;
    }));
  }
});
