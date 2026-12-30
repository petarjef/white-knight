// One interface, two ways to do the work.
//   desktop: the Python app on this computer, with native Stockfish
//   web:     the same Python through Pyodide, with Stockfish as WebAssembly
//
// fetchGames(source, username, speed), core(name, args), analyse(jobs, depth, onResult, signal)
// A job is [fen, how many of the best moves to find]. A single job goes ahead of the others, so a
// move someone tries out never waits for the rest of the game.
//
// Both use the same Stockfish with the same limits, one thread and nothing remembered between
// positions, so they find the same moves and the same numbers. On the web it is large, so preview()
// gives a first impression with a small one while the browser gets it.

import { loadCrashes, saveCrashes } from "./store.js?v=d38e6e3341";

export const isDesktop = window.WHITE_KNIGHT === "desktop";
export const isWebsite = window.WHITE_KNIGHT === "web";

const MONTHS = 120; // how far back to look on Chess.com, in months with games
// Chess.com counts everything under three minutes as bullet, so ultraBullet belongs there too.
const LICHESS_SPEEDS = {
  all: "ultraBullet,bullet,blitz,rapid,classical,correspondence",
  rapid: "rapid", blitz: "blitz", bullet: "bullet,ultraBullet",
};

const unwrap = (answer) => {
  if (answer.error) throw new Error(answer.error);
  return answer.ok;
};

class Desktop {
  async post(path, body, signal) {
    try {
      return await fetch(path, {
        method: "POST", signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new Error("White Knight's engine is not answering. Close the app and start it again.");
    }
  }

  warmUp() {}

  async fetchGames(source, username, speed) {
    return unwrap(await (await this.post("/api/games", { source, username, speed })).json());
  }

  async core(name, args) {
    return unwrap(await (await this.post(`/api/core/${name}`, args)).json());
  }

  async analyse(jobs, depth, onResult, signal) {
    const response = await this.post("/api/analyse", { jobs, depth }, signal);
    if (response.headers.get("Content-Type") === "application/json") return unwrap(await response.json());
    const results = new Array(jobs.length);
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let rest = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (rest + value).split("\n");
      rest = lines.pop();
      for (const line of lines) {
        const item = JSON.parse(line);
        if (item.error) throw new Error(item.error);
        results[item.index] = item.eval;
        onResult?.(item.index, item.eval);
      }
    }
    if (Object.keys(results).length < jobs.length) throw new Error("The analysis stopped early. Try again.");
    return results;
  }
}

// A few positions full of checks and repetitions need ten times the usual work to reach the depth.
// This stops those early and leaves about 98 in 100 positions alone. Same numbers as in engine.py.
const mostNodes = (depth) => (depth <= 12 ? 300_000 : depth <= 16 ? 1_500_000 : 6_000_000);

const SILENT = 90; // seconds without a word before Stockfish counts as stuck

export const NO_ROOM = "This device does not have enough memory for the full Stockfish.";
const SMALL = "vendor/stockfish/stockfish-19-lite-single.js";
const PARTS = ["vendor/stockfish/stockfish-19-single-1.bin", "vendor/stockfish/stockfish-19-single-2.bin"];
const PARTS_SIZE = 79_747_330; // bytes, all parts together
const FULL_SIZE = 99_169_054; // bytes, unpacked
const KEPT = "stockfish-19"; // where the browser keeps the parts; sw.js knows this name too

// One full engine needs about 550 MB of memory, so a phone gets one or two and a computer up to four.
const cores = Math.max(1, Math.floor((navigator.hardwareConcurrency || 2) / 2));
const touch = globalThis.matchMedia?.("(pointer: coarse)").matches ?? false;
const memory = navigator.deviceMemory ?? (touch ? 2 : 8); // GB, 8 at most; Safari and Firefox do not say
const FULL_ENGINES = Math.max(1, Math.min(touch ? 2 : 4, cores, Math.floor(memory / (touch ? 4 : 2.5))));
const SMALL_ENGINES = Math.min(6, cores);

/** Get the full Stockfish, keep it for next time, and return an address the engines can start from. */
async function fetchFull(tell) {
  // The Android app carries the parts inside it, so there is nothing to keep.
  const store = isWebsite ? await globalThis.caches?.open(KEPT).catch(() => null) : null;
  const got = PARTS.map(() => 0);
  const parts = await Promise.all(PARTS.map(async (address, n) => {
    const saved = await store?.match(address);
    if (saved) return saved.blob();
    const response = await fetch(address);
    if (!response.ok) throw new Error(`The full Stockfish could not be downloaded (error ${response.status}).`);
    const chunks = [];
    for (const reader = response.body.getReader(); ;) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(value);
      got[n] += value.length;
      tell(got.reduce((a, b) => a + b), PARTS_SIZE);
    }
    const part = new Blob(chunks);
    await store?.put(address, new Response(part)).catch(() => {}); // no room: it is fetched again next time
    return part;
  }));
  const unpacked = new Blob(parts).stream().pipeThrough(new DecompressionStream("gzip"));
  const engine = await new Response(unpacked, { headers: { "Content-Type": "application/wasm" } }).blob();
  if (engine.size !== FULL_SIZE) {
    await globalThis.caches?.delete(KEPT);
    throw new Error("The full Stockfish arrived damaged.");
  }
  return URL.createObjectURL(engine);
}

class WebEngine {
  constructor(script) {
    this.script = script;
  }

  start() {
    this.worker = new Worker(this.script);
    this.worker.onmessage = ({ data }) => {
      this.silent = 0;
      this.onLine?.(String(data));
    };
    this.worker.onerror = () => this.stop(new Error("Stockfish could not start in this browser."));
    // Counting ticks instead of reading the clock leaves out the time a phone spent asleep.
    this.silent = 0;
    this.watch = setInterval(() => {
      if (this.fail && ++this.silent > SILENT) this.stop(new Error("Stockfish stopped answering. Try again."));
    }, 1000);
    this.ready = this.until("uciok", ["uci"])
      .then(() => this.until("readyok", ["setoption name Hash value 32", "isready"]));
  }

  stop(reason) {
    clearInterval(this.watch);
    this.worker?.terminate();
    this.worker = null;
    this.fail?.(reason);
    this.fail = null;
  }

  until(prefix, commands, onLine) {
    return new Promise((resolve, reject) => {
      this.fail = reject;
      this.silent = 0;
      this.onLine = (line) => {
        if (!line.startsWith(prefix)) return onLine?.(line);
        this.fail = null;
        resolve(line);
      };
      for (const command of commands) this.worker.postMessage(command);
    });
  }

  async analyse(fen, depth, wanted, signal) {
    const quit = () => this.stop(signal.reason); // leaving a review should not keep the processor busy
    signal?.addEventListener("abort", quit, { once: true });
    try {
      for (let attempt = 1; ; attempt++) {
        signal?.throwIfAborted();
        try {
          return await this.search(fen, depth, wanted);
        } catch (error) {
          this.stop(error);
          if (attempt === 2) throw error;
        }
      }
    } finally {
      signal?.removeEventListener("abort", quit);
    }
  }

  async search(fen, depth, wanted) {
    if (!this.worker) this.start();
    await this.ready;
    const lines = [];
    let reached = 0;
    // ucinewgame: forget the previous position, so the answer never depends on what came before.
    await this.until("bestmove",
      ["ucinewgame", `setoption name MultiPV value ${wanted}`, `position fen ${fen}`, `go depth ${depth} nodes ${mostNodes(depth)}`], (line) => {
        const match = line.match(/^info .*?\bdepth (\d+).*?\bmultipv (\d+) score (cp|mate) (-?\d+) (?!lowerbound|upperbound).*?\bpv (.+)$/);
        if (!match) return;
        reached = Number(match[1]);
        lines[match[2] - 1] = { [match[3]]: Number(match[4]), pv: match[5].trim().split(/\s+/).slice(0, 12) };
      });
    return { depth: reached, lines: lines.filter(Boolean) };
  }
}

// Counts one crash until told otherwise. Leaving the page or putting the phone away is not a crash.
function watchForCrash() {
  const before = loadCrashes();
  const mark = () => saveCrashes(document.hidden ? before : before + 1);
  const leave = () => saveCrashes(before);
  mark();
  document.addEventListener("visibilitychange", mark);
  addEventListener("pagehide", leave);
  return () => {
    document.removeEventListener("visibilitychange", mark);
    removeEventListener("pagehide", leave);
    saveCrashes(0);
  };
}

// Engines of one kind working through one list.
class Crew {
  list = [];

  constructor(script, size) {
    this.engines = Array.from({ length: size }, () => new WebEngine(script));
    this.free = [...this.engines];
  }

  run(jobs, depth, onResult, signal) {
    const batch = { over: false };
    const results = jobs.map(([fen, wanted], index) => new Promise((resolve, reject) => {
      this.list[jobs.length === 1 ? "unshift" : "push"]({ fen, wanted, depth, signal, batch, resolve, reject });
    }).then((result) => {
      onResult?.(index, result);
      return result;
    }));
    this.next();
    return Promise.all(results).finally(() => { batch.over = true; }); // one failure ends the rest
  }

  next() {
    clearTimeout(this.rest);
    while (this.free.length && this.list.length) {
      const job = this.list.shift();
      if (job.batch.over) continue;
      const engine = this.free.pop();
      engine.analyse(job.fen, job.depth, job.wanted, job.signal).then(job.resolve, job.reject).finally(() => {
        this.free.push(engine);
        this.next();
      });
    }
    // Give the memory back when nothing happens. An engine starts again by itself.
    if (this.free.length === this.engines.length) this.rest = setTimeout(() => this.close(), 60_000);
  }

  close() {
    clearTimeout(this.rest);
    for (const engine of this.free) engine.stop(new Error("Stockfish was closed."));
  }
}

class Web {
  waiting = new Map();
  nextId = 0;

  warmUp() {
    this.python ??= this.startPython();
  }

  startPython() {
    const worker = new Worker(new URL("./py-worker.js?v=d38e6e3341", import.meta.url), { type: "module" });
    const failAll = (message) => {
      for (const { reject } of this.waiting.values()) reject(new Error(message));
      this.waiting.clear();
      this.python = null;
    };
    worker.onmessage = ({ data }) => {
      const call = this.waiting.get(data.id);
      if (!call) return;
      this.waiting.delete(data.id);
      if (data.failure) {
        console.error(data.failure);
        call.reject(new Error("The review could not be calculated. Reload the page and try again."));
      } else call.resolve(data.answer);
    };
    worker.onerror = () => failAll("Python could not be loaded. Check your connection and reload the page.");
    return worker;
  }

  async core(name, args) {
    this.warmUp();
    const answer = await new Promise((resolve, reject) => {
      const id = this.nextId++;
      this.waiting.set(id, { resolve, reject });
      this.python.postMessage({ id, name, args });
    });
    return unwrap(JSON.parse(answer));
  }

  /** A quick first impression from the small Stockfish. */
  preview(jobs, depth, onResult, signal) {
    if (this.problem) this.crew = this.problem = null; // a new review, so the full one gets another chance
    if (!this.limited) this.download ??= this.fetchFull();
    this.small ??= new Crew(SMALL, SMALL_ENGINES);
    return this.small.run(jobs, depth, onResult, signal);
  }

  /** True where the full Stockfish took the page down twice: such a browser runs out of memory without a word. */
  get limited() {
    return loadCrashes() >= 2;
  }

  fetchFull() {
    const download = fetchFull((bytes, all) => this.onDownload?.(bytes, all)).catch((error) => {
      this.download = null;
      throw new Error("The full Stockfish could not be downloaded.", { cause: error });
    });
    download.catch(() => {}); // whoever needs it hears about it
    return download;
  }

  /** The engines for the real review: the full Stockfish, or the small one where that cannot run. */
  engines() {
    return (this.crew ??= this.startFull().catch((error) => {
      console.warn("Using the small Stockfish:", error);
      this.problem = error.message;
      return (this.small ??= new Crew(SMALL, SMALL_ENGINES));
    }));
  }

  async startFull() {
    if (this.limited) throw new Error(NO_ROOM);
    const address = await (this.download ??= this.fetchFull());
    this.small?.close();
    this.survived = watchForCrash();
    const script = new URL("./engine-worker.js?v=d38e6e3341", import.meta.url);
    script.searchParams.set("engine", address);
    const crew = new Crew(script, FULL_ENGINES);
    await crew.run([["8/8/8/4k3/8/8/4P3/4K3 w - - 0 1", 1]], 1); // does it start at all?
    return crew;
  }

  async analyse(jobs, depth, onResult, signal) {
    const crew = await this.engines();
    signal?.throwIfAborted();
    try {
      return await crew.run(jobs, depth, onResult, signal);
    } finally {
      if (jobs.length > 1) this.survived?.();
    }
  }

  async get(url, site, headers) {
    let response;
    try {
      response = await fetch(url, { headers });
    } catch {
      throw new Error(`Could not reach ${site}. Check your internet connection.`);
    }
    if (response.ok) return response;
    if (response.status === 404 || response.status === 410) {
      throw new Error(`${site} has no player with that username. Check the spelling.`);
    }
    if (response.status === 429) throw new Error(`${site} is limiting requests right now. Wait a minute and try again.`);
    throw new Error(`${site} answered with error ${response.status}. Try again in a moment.`);
  }

  async fetchGames(source, username, speed) {
    const user = encodeURIComponent(username.trim().toLowerCase());
    let payload = [];
    if (source === "lichess") {
      const query = new URLSearchParams({
        max: 20, pgnInJson: true, clocks: true, opening: true,
        perfType: LICHESS_SPEEDS[speed],
      });
      const response = await this.get(`https://lichess.org/api/games/user/${user}?${query}`, "Lichess",
        { Accept: "application/x-ndjson" });
      payload = (await response.text()).split("\n").filter((line) => line.trim()).map((line) => JSON.parse(line));
    } else {
      const site = "Chess.com";
      const { archives } = await (await this.get(`https://api.chess.com/pub/player/${user}/games/archives`, site)).json();
      for (const month of archives.slice(-MONTHS).reverse()) {
        const { games } = await (await this.get(month, site)).json();
        payload.push(...games.filter((game) => game.rules === "chess" && game.pgn
          && (speed === "all" || game.time_class === speed)));
        if (payload.length >= 20) break;
      }
      payload.sort((a, b) => b.end_time - a.end_time);
      payload = payload.slice(0, 20);
    }
    return this.core("games", { source, username, payload });
  }
}

export const backend = isDesktop ? new Desktop() : new Web();
