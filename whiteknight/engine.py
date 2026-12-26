"""Runs the native Stockfish executable and spreads positions over several copies."""
from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# A packaged app says where its files are.
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ENGINE_DIR = ROOT / "engine"


class EngineError(RuntimeError):
    pass


class Cancelled(Exception):
    pass


def find_engine() -> Path:
    """Locate Stockfish: $STOCKFISH_PATH, engine/, a Stockfish zip in the project folder, PATH."""
    configured = os.environ.get("STOCKFISH_PATH")
    if configured:
        if Path(configured).is_file():
            return Path(configured).resolve()
        raise EngineError(f"STOCKFISH_PATH points to a file that does not exist: {configured}")

    suffix = ".exe" if os.name == "nt" else ""
    target = ENGINE_DIR / f"stockfish{suffix}"
    if target.is_file():
        return target
    if ENGINE_DIR.is_dir():
        for candidate in sorted(ENGINE_DIR.glob(f"stockfish*{suffix}")):
            if candidate.is_file():
                return candidate
    if os.name == "nt":
        for archive in sorted(ROOT.glob("stockfish*.zip")):
            if _extract(archive, target):
                return target
    on_path = shutil.which("stockfish")
    if on_path:
        return Path(on_path).resolve()
    raise EngineError(
        "Stockfish was not found. Download it from stockfishchess.org/download and put the zip "
        "(Windows) or the executable, in a folder named 'engine', next to the app."
    )


def _extract(archive: Path, target: Path) -> bool:
    with zipfile.ZipFile(archive) as bundle:
        names = [n for n in bundle.namelist() if n.lower().endswith(".exe") and "stockfish" in n.lower()]
        if not names:
            return False
        target.parent.mkdir(exist_ok=True)
        partial = target.with_suffix(".part")
        with bundle.open(names[0]) as source, open(partial, "wb") as destination:
            shutil.copyfileobj(source, destination)
        partial.replace(target)
    return True


def parse_info(line: str) -> tuple[int, int, dict] | None:
    """Read one UCI info line into (multipv index, depth, line), or None if it holds no exact score."""
    words = line.split()
    if "score" not in words or "pv" not in words or "lowerbound" in words or "upperbound" in words:
        return None
    at = words.index("score")
    kind, value = words[at + 1], int(words[at + 2])
    index = int(words[words.index("multipv") + 1]) if "multipv" in words else 1
    depth = int(words[words.index("depth") + 1])
    return index, depth, {kind: value, "pv": words[words.index("pv") + 1:][:12]}


def search_limit(depth: int) -> str:
    """Depth, with a ceiling for the few positions full of checks and repetitions that need ten times
    the usual work to get there. It leaves about 98 in 100 positions alone."""
    nodes = 300_000 if depth <= 12 else 1_500_000 if depth <= 16 else 6_000_000
    return f"depth {depth} nodes {nodes}"


class Engine:
    """One Stockfish process. Scores are from the side to move, as UCI gives them."""

    def __init__(self, path: Path, threads: int = 1, hash_mb: int = 32):
        flags = 0
        if os.name == "nt":
            flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
        self.process = subprocess.Popen(
            [str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1, creationflags=flags,
        )
        self._send("uci")
        self._wait("uciok")
        self._send(f"setoption name Threads value {threads}")
        self._send(f"setoption name Hash value {hash_mb}")
        self._send("isready")
        self._wait("readyok")

    def _send(self, command: str) -> None:
        try:
            self.process.stdin.write(command + "\n")
            self.process.stdin.flush()
        except OSError as error:
            raise EngineError("Stockfish stopped unexpectedly.") from error

    def _wait(self, prefix: str, on_line=None) -> str:
        for line in self.process.stdout:
            if line.startswith(prefix):
                return line
            if on_line:
                on_line(line)
        raise EngineError(f"Stockfish stopped unexpectedly (code {self.process.wait()}).")

    def analyse(self, fen: str, limit: str, multipv: int = 2) -> dict:
        found: dict[int, dict] = {}
        depth = 0

        def collect(line: str) -> None:
            nonlocal depth
            parsed = parse_info(line)
            if parsed:
                index, depth, entry = parsed
                found[index] = entry

        # Forget the previous position, so the answer never depends on what this engine did before.
        self._send("ucinewgame")
        self._send(f"setoption name MultiPV value {multipv}")
        self._send(f"position fen {fen}")
        self._send(f"go {limit}")
        self._wait("bestmove", collect)
        return {"depth": depth, "lines": [found[i] for i in sorted(found)]}

    def close(self) -> None:
        try:
            self._send("quit")
            self.process.wait(timeout=2)
        except (EngineError, subprocess.TimeoutExpired):
            self.process.kill()


class EnginePool:
    """Several single-threaded engines: many short searches finish sooner that way."""

    def __init__(self, path: Path | None = None, size: int | None = None):
        self.path = path or find_engine()
        self.size = size or max(1, min(8, (os.cpu_count() or 2) // 2))
        self._idle: queue.LifoQueue[Engine] = queue.LifoQueue()
        self._all: list[Engine] = []
        self._spare: Engine | None = None  # for moves tried out while a game is still being checked
        self._spare_lock = threading.Lock()
        self._lock = threading.Lock()

    def _take(self) -> Engine:
        try:
            return self._idle.get_nowait()
        except queue.Empty:
            pass
        with self._lock:
            if len(self._all) < self.size:
                engine = Engine(self.path)
                self._all.append(engine)
                return engine
        return self._idle.get()

    def analyse(self, fen: str, limit: str, multipv: int = 2) -> dict:
        engine = self._take()
        try:
            result = engine.analyse(fen, limit, multipv)
        except EngineError:
            with self._lock:
                self._all.remove(engine)
            engine.process.kill()
            raise
        self._idle.put(engine)
        return result

    def analyse_one(self, fen: str, limit: str, multipv: int = 2) -> dict:
        with self._spare_lock:
            self._spare = self._spare or Engine(self.path)
            try:
                return self._spare.analyse(fen, limit, multipv)
            except EngineError:
                self._spare.process.kill()
                self._spare = None
                raise

    def analyse_many(self, jobs: list[tuple[str, int]], limit: str, on_done=None, cancelled=None) -> list[dict]:
        """Each job is a position and how many of its best moves to find."""
        def work(fen: str, multipv: int) -> dict:
            if cancelled and cancelled():
                raise Cancelled
            return (self.analyse_one if len(jobs) == 1 else self.analyse)(fen, limit, multipv)

        results: list[dict | None] = [None] * len(jobs)
        with ThreadPoolExecutor(self.size) as workers:
            waiting = {workers.submit(work, fen, multipv): i for i, (fen, multipv) in enumerate(jobs)}
            try:
                for job in as_completed(waiting):
                    results[waiting[job]] = job.result()
                    if on_done:
                        on_done(waiting[job], results[waiting[job]])
            except BaseException:
                for job in waiting:
                    job.cancel()
                raise
        return results

    def close(self) -> None:
        with self._lock:
            engines, self._all = self._all, []
        if self._spare:
            engines.append(self._spare)
        for engine in engines:
            engine.close()
