// Keeps a copy of the website, so it opens like an app. tools/build_site.py fills in VERSION and FILES.
const VERSION = "";
const FILES = [];
const SITE = `site-${VERSION}`;
const ENGINE = "stockfish-19"; // js/backend.js fills this one with the full Stockfish
const PYTHON = "python"; // Pyodide's addresses carry its version, so its files never change

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SITE).then((cache) =>
    cache.addAll(FILES.map((file) => new Request(file, { cache: "reload" })))));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((names) =>
    Promise.all(names.filter((name) => ![SITE, PYTHON, ENGINE].includes(name)).map((name) => caches.delete(name)))));
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET") return;
  if (request.mode === "navigate") {
    // The newest page when there is a connection, the saved one when there is not. GitHub lets the browser keep
    // a page for ten minutes, and an old page does not fit the new scripts, so always ask.
    event.respondWith(fetch(request.url, { cache: "no-cache" }).catch(() => caches.match("index.html", { cacheName: SITE })));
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
