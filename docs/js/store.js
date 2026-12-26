// Remembers the last player and finished analyses. Works without storage too, just forgets.
const read = (key) => {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
};
const write = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
};

export const loadPlayer = () => read("player") ?? {};
export const savePlayer = (player) => write("player", player);

export const loadSound = () => read("sound") ?? true;
export const saveSound = (on) => write("sound", on);

// How many times in a row the page went down with the full Stockfish.
export const loadCrashes = () => read("crashes") ?? 0;
export const saveCrashes = (count) => write("crashes", count);

const KEEP = 60;
const VERSION = 4; // raise it when the analysis changes, so saved ones are made again
if (read("analysis") !== VERSION) {
  for (const key of read("games") ?? []) localStorage.removeItem(key);
  write("games", []);
  write("analysis", VERSION);
}
export const loadEvals = (id, depth) => read(`game:${id}:${depth}`);
export function saveEvals(id, depth, evals) {
  const key = `game:${id}:${depth}`;
  const saved = (read("games") ?? []).filter((item) => item !== key);
  while (saved.length >= KEEP) localStorage.removeItem(saved.shift());
  if (write(key, evals)) write("games", [...saved, key]);
}
