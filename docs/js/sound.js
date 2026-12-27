// Knocks from a real wooden board. Loaded after the first click, because browsers keep pages silent until then.
import { loadSound, saveSound } from "./store.js?v=d3c9473584";

const FILES = { move: ["move-1", "move-2", "move-3"], capture: ["capture"], castle: ["castle"] };
const VERSION = new URL(import.meta.url).search; // new sounds come with a new version, not from the browser's old copy
const LANDS = 0.07; // the piece slides first, then touches the board
let context = null;
let clips = null;
let on = loadSound();

export const soundOn = () => on;

export function toggleSound() {
  on = !on;
  saveSound(on);
  if (on) play("move");
  return on;
}

function prepare() {
  context ??= new AudioContext();
  clips ??= Promise.all(Object.values(FILES).flat().map(async (name) => {
    const response = await fetch(`assets/sounds/${name}.wav${VERSION}`);
    if (!response.ok) throw new Error(`${name}.wav: ${response.status}`);
    return [name, await context.decodeAudioData(await response.arrayBuffer())];
  })).then((entries) => new Map(entries));
  return clips;
}

export async function play(kind) {
  if (!on) return;
  try {
    const ready = await prepare();
    if (context.state !== "running") await context.resume();
    const names = FILES[kind];
    const source = context.createBufferSource();
    source.buffer = ready.get(names[Math.floor(Math.random() * names.length)]);
    source.playbackRate.value = 0.97 + Math.random() * 0.06; // no two knocks are quite the same
    source.connect(context.destination);
    source.start(context.currentTime + LANDS);
  } catch (error) {
    clips = null; // a review without sound is still a review
    console.warn("Move sound unavailable:", error);
  }
}

document.addEventListener("pointerdown", () => { if (on) prepare().catch(() => { clips = null; }); }, { once: true });
// A phone pauses sound when the app goes to the background, and lets only a tap start it again.
document.addEventListener("click", () => { if (on && context && context.state !== "running") context.resume().catch(() => {}); }, true);
