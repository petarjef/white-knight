// Starts the full Stockfish. It looks for its .wasm file beside itself, so it gets the one that
// backend.js put together. (Its own way to name another file, after a #, does not work in Safari.)
const engine = new URLSearchParams(location.search).get("engine");
const get = self.fetch;
self.fetch = (address, options) => (String(address).endsWith(".wasm") ? get(engine) : get(address, options));
// It keeps quiet when it cannot start. Say so, instead of leaving the page waiting.
self.addEventListener("unhandledrejection", ({ reason }) => setTimeout(() => { throw reason; }));
importScripts("../vendor/stockfish/stockfish-19-single.js");
