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

const KEEP = 60;
export const loadEvals = (id, depth) => read(`game:${id}:${depth}`);
export function saveEvals(id, depth, evals) {
  const key = `game:${id}:${depth}`;
  const saved = (read("games") ?? []).filter((item) => item !== key);
  while (saved.length >= KEEP) localStorage.removeItem(saved.shift());
  if (write(key, evals)) write("games", [...saved, key]);
}
