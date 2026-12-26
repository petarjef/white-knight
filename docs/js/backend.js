// One interface, two ways to do the work.
//   desktop: the Python app on this computer, with native Stockfish
//   web:     the same Python through Pyodide, with Stockfish as WebAssembly
//
// fetchGames(source, username, speed), core(name, args), analyse(jobs, depth, onResult, signal)
// A job is [fen, how many of the best moves to find]. A single job has an engine of its own, so a
// move someone tries out never waits for the rest of the game.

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

class WebEngine {
  start() {
    this.worker = new Worker("vendor/stockfish/stockfish-19-lite-single.js");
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

class Web {
  engines = [];
  waiting = new Map();
  nextId = 0;

  warmUp() {
    this.python ??= this.startPython();
  }

  startPython() {
    const worker = new Worker(new URL("./py-worker.js?v=51aa139c26", import.meta.url), { type: "module" });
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

  async analyse(jobs, depth, onResult, signal) {
    const slot = () => ({ engine: new WebEngine(), last: Promise.resolve() });
    const size = Math.max(1, Math.min(6, Math.floor((navigator.hardwareConcurrency || 2) / 2)));
    while (this.engines.length < size) this.engines.push(slot());
    const slots = jobs.length === 1 ? [(this.spare ??= slot())] : this.engines;
    const results = new Array(jobs.length);
    let next = 0;
    // Each engine works through the shared list; a new request queues behind a running one.
    await Promise.all(slots.map((slot) => {
      const run = slot.last.then(async () => {
        while (next < jobs.length) {
          signal?.throwIfAborted();
          const index = next++;
          results[index] = await slot.engine.analyse(jobs[index][0], depth, jobs[index][1], signal);
          onResult?.(index, results[index]);
        }
      });
      slot.last = run.catch(() => {});
      return run;
    }));
    return results;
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
