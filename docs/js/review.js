// The review screen. The game's own moves, accuracy and counts never change here; moves the
// player tries out live in `side`, a separate line that Resume throws away.
import { NO_ROOM, backend } from "./backend.js?v=37e4e72987";
import { Board } from "./board.js?v=37e4e72987";
import { LABELS, badge } from "./labels.js?v=37e4e72987";
import { play, soundOn, toggleSound } from "./sound.js?v=37e4e72987";
import { loadEvals, saveEvals } from "./store.js?v=37e4e72987";

const $ = (id) => document.getElementById(id);
const escape = (value) => String(value).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const percent = (value) => `${Math.round(value * 100)}%`;
const other = (color) => (color === "white" ? "black" : "white");
const icon = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

$("first").innerHTML = icon("M18 6l-6 6 6 6M8 6v12");
$("previous").innerHTML = icon("M15 5l-7 7 7 7");
$("next").innerHTML = icon("M9 5l7 7-7 7");
$("last").innerHTML = icon("M6 6l6 6-6 6M16 6v12");
$("flip").innerHTML = icon("M7 20V5M3.500 8.500L7 5l3.500 3.500M17 4v15M13.500 15.500L17 19l3.500-3.500");

function drawSoundButton() {
  const speaker = "M4 9.500v5h3.500L12 18.500v-13L7.500 9.500z";
  $("sound").innerHTML = icon(soundOn() ? `${speaker}M15.500 9.500a4 4 0 0 1 0 5M18 7a7.500 7.500 0 0 1 0 10` : `${speaker}M16 9.500l5 5M21 9.500l-5 5`);
  $("sound").setAttribute("aria-label", soundOn() ? "Turn sound off" : "Turn sound on");
  $("sound").title = `${soundOn() ? "Turn sound off" : "Turn sound on"} (M)`;
}
drawSoundButton();

const board = new Board($("board"), (uci) => tryMove(uci));
const FIRST_LOOK = 12;
const DEPTH = 20;
let state = null; // { game, report, ply, side, evals, depth }
let running = null;
let opened = 0;
let heard = null; // the position last shown, so that only real moves make a sound

// ---- opening a game -------------------------------------------------------

export async function openReview(game) {
  leaveReview();
  const ticket = ++opened;
  const signal = (running = new AbortController()).signal;
  state = null;
  $("loading").hidden = false;
  $("report").hidden = true;
  $("cancel").textContent = "Stop";
  $("progress").hidden = false;
  $("progress").removeAttribute("value");
  $("progress-text").textContent = backend.python === undefined && !window.WHITE_KNIGHT?.startsWith("desktop")
    ? "Loading the review tools. The first time takes a little longer." : "Reading the moves.";
  board.orientation = game.color;
  drawPlayers(game, null);
  drawEvalbar({ white_win: 0.5, text: "0.00" });
  board.show({ fen: "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1" });

  const awake = stayAwake();
  try {
    const { fens } = await backend.core("prepare", { pgn: game.pgn });
    if (ticket !== opened) return;
    const show = async (evals, known) => {
      const report = await backend.core("review", { pgn: game.pgn, evals });
      if (ticket === opened) showReport(game, report, known);
    };
    const checking = (text, part = null) => {
      if (ticket !== opened) return;
      $("checking").hidden = false;
      $("checking-bar").hidden = part === null;
      $("checking-bar").value = part ?? 0;
      $("checking-text").textContent = text;
    };
    // Set only where the full Stockfish can never run. A failed download gets another chance next time.
    const slot = backend.limited ? `${DEPTH}-small` : DEPTH;
    const smaller = (why) => checking(`${why} A smaller one did this review, so some moves can differ from the app.`);
    const saved = loadEvals(game.id, slot);
    if (saved?.length === fens.length) {
      await show(saved, fens.map((fen, i) => [fen, saved[i]]));
      if (backend.limited) smaller(NO_ROOM);
      return;
    }

    // A first look at every position gives a report within seconds. The full search then goes over it.
    let done = 0;
    const progress = () => {
      if (ticket !== opened) return;
      $("progress").value = done / fens.length;
      $("progress-text").textContent = `Stockfish has checked ${done} of ${fens.length} positions.`;
    };
    progress();
    const look = fens.map((fen) => [fen, 2]);
    const first = backend.preview ? "preview" : "analyse";
    let evals = await backend[first](look, FIRST_LOOK, () => { done++; progress(); }, signal);
    await show(evals, []);
    if (ticket !== opened) return;
    const owner = state;
    try {
      if (backend.preview) {
        // The full Stockfish starts over, so that the website ends with exactly the review the app gives.
        const mb = (bytes) => Math.round(bytes / 1e6);
        backend.onDownload = (bytes, all) => checking(
          `Getting the full Stockfish, only this once: ${mb(bytes)} of ${mb(all)} MB. Labels can still change.`, bytes / all);
        checking("Starting the full Stockfish. Labels can still change.", 0);
        evals = await backend.analyse(look, FIRST_LOOK, null, signal);
      }
      const jobs = await backend.core("deeper", { pgn: game.pgn, evals });
      if (ticket !== opened) return;
      done = 0;
      const deeper = () => checking(`Looking deeper: ${done} of ${jobs.length}. Labels can still change.`, done / jobs.length);
      deeper();
      await backend.analyse(jobs.map(([index, lines]) => [fens[index], lines]), DEPTH, (n, result) => {
        const [index] = jobs[n];
        evals[index] = result;
        if (!owner.evals.has(fens[index])) owner.evals.set(fens[index], result);
        done++;
        deeper();
      }, signal);
    } catch (error) {
      checking(`${error.message} This review is from a first look only.`);
      return;
    }
    if (ticket !== opened) return;
    if (!backend.problem || backend.limited) saveEvals(game.id, slot, evals);
    await show(evals, fens.map((fen, i) => [fen, evals[i]]));
    if (backend.problem) smaller(backend.problem);
  } catch (error) {
    if (ticket !== opened || error.name === "AbortError") return;
    $("progress").hidden = true;
    $("progress-text").textContent = error.message;
    $("cancel").textContent = "Back to games";
  } finally {
    awake();
  }
}

// The first report opens the review. A later one takes its place without moving anything.
function showReport(game, report, known) {
  const first = !state;
  state ??= { game, depth: DEPTH, ply: 0, side: null, evals: new Map() };
  state.report = report;
  for (const [fen, result] of known) state.evals.set(fen, result);
  $("checking").hidden = true;
  $("loading").hidden = true;
  $("report").hidden = false;
  drawReport();
  if (first) {
    selectTab("summary");
    heard = null;
  }
  render();
}

// Keeps a phone from falling asleep in the middle of the work, which would stop it.
function stayAwake() {
  let lock = null;
  let over = false;
  const ask = async () => {
    if (over || document.hidden) return;
    try {
      lock = await navigator.wakeLock.request("screen");
      if (over) lock.release();
    } catch { /* not every browser can */ }
  };
  document.addEventListener("visibilitychange", ask);
  window.Phone?.keepAwake(true); // the Android app
  ask();
  return () => {
    over = true;
    document.removeEventListener("visibilitychange", ask);
    window.Phone?.keepAwake(false);
    lock?.release();
  };
}

export function leaveReview() {
  opened++;
  running?.abort();
  running = null;
}

// ---- where we are ---------------------------------------------------------

const mainline = (ply) => (ply ? state.report.moves[ply - 1] : state.report.start);
const inSide = () => Boolean(state.side);
// The position on the board: a game move, a tried move, or the start.
const current = () => (state.side?.at ? state.side.line[state.side.at - 1] : mainline(state.side ? state.side.base : state.ply));
const before = () => {
  const { side, ply } = state;
  if (!side) return mainline(ply - 1);
  return side.at > 1 ? side.line[side.at - 2] : mainline(side.at ? side.base : side.base - 1);
};

function go(ply) {
  if (!state) return;
  state.side = null;
  state.ply = Math.max(0, Math.min(state.report.moves.length, ply));
  render();
}

function step(by) {
  if (!state) return;
  const { side } = state;
  if (!side) {
    if (state.ply === 0 && by > 0) selectTab("moves");
    return go(state.ply + by);
  }
  const at = side.at + by;
  if (at < 0) return go(side.base - 1);
  if (at > side.line.length) return;
  side.at = at;
  render();
}

function resume() {
  if (inSide()) go(state.side.from);
}

// ---- trying moves ---------------------------------------------------------

async function tryMove(uci) {
  if (!state) return;
  const { side } = state;
  if (!side && state.report.moves[state.ply]?.uci === uci) return step(1);
  if (side && side.line[side.at]?.uci === uci) return step(1);
  await addMove(side ?? { base: state.ply, from: state.ply, line: [], at: 0 }, uci, current());
}

async function playBest() {
  const move = current();
  const best = move.best;
  if (!best || best.uci === move.uci) return;
  const parent = before();
  const { side } = state;
  if (side?.at) {
    side.at--;
    await addMove(side, best.uci, parent);
  } else {
    const ply = side ? side.base : state.ply;
    await addMove({ base: ply - 1, from: side ? side.from : ply, line: [], at: 0 }, best.uci, parent);
  }
}

// Put a move into the side line after `parent`, show it at once and label it when Stockfish is done.
async function addMove(side, uci, parent) {
  const owner = state;
  selectTab("moves");
  let move;
  try {
    move = await backend.core("play", { fen: parent.fen, uci });
  } catch (error) {
    return say(error.message);
  }
  if (state !== owner) return;
  move.color = parent.fen.split(" ")[1] === "w" ? "white" : "black";
  move.number = Number(parent.fen.split(" ")[5]);
  side.line = [...side.line.slice(0, side.at), move];
  side.at = side.line.length;
  state.side = side;
  render();
  try {
    const [start, end] = [await evalOf(owner, parent.fen), await evalOf(owner, move.fen)];
    const previous = parent.uci ? { uci: parent.uci, loss: parent.loss ?? 0, capture: parent.capture } : null;
    Object.assign(move, await backend.core("judge",
      { fen: parent.fen, uci, before: start, after: end, previous, ratings: owner.report.ratings }));
  } catch (error) {
    move.problem = error.message;
  }
  if (state === owner && current() === move) render();
}

function evalOf(owner, fen) {
  if (!owner.evals.has(fen)) {
    const job = backend.analyse([[fen, 2]], owner.depth).then(([result]) => result);
    owner.evals.set(fen, job);
    job.catch(() => owner.evals.delete(fen));
  }
  return owner.evals.get(fen);
}

// ---- drawing --------------------------------------------------------------

function knock(now) {
  const place = state.side ? state.side.base + state.side.at : state.ply;
  if (heard && heard.fen !== now.fen) {
    const back = place < heard.place;
    play(back || !now.uci ? "move" : now.san.startsWith("O-O") ? "castle" : now.capture ? "capture" : "move");
  }
  heard = { fen: now.fen, place };
}

let drawn = 0;
async function render() {
  const now = current();
  const ticket = ++drawn;
  const view = { fen: now.fen };
  if (now.uci) {
    view.move = { from: now.uci.slice(0, 2), to: now.uci.slice(2, 4), label: now.label };
    if (now.best && now.best.uci !== now.uci && now.label !== "brilliant"
        && (now.loss > 0.02 || ["miss", "mistake"].includes(now.label))) view.arrow = now.best.uci;
  }
  board.show(view);
  knock(now);
  if (now.eval) drawEvalbar(now.eval);
  drawVerdict(now);
  drawPlayers(state.game, state);
  drawMoves();
  drawCursor();

  const atStart = !state.side && state.ply === 0;
  $("first").disabled = $("previous").disabled = atStart;
  const ended = state.side ? state.side.at === state.side.line.length : state.ply === state.report.moves.length;
  $("next").disabled = ended;
  $("last").disabled = !state.side && ended;
  $("best").disabled = !now.uci || !now.best || now.best.uci === now.uci;
  $("resume").disabled = !inSide();

  try {
    now.position ??= await backend.core("position", { fen: now.fen });
  } catch (error) {
    return say(error.message);
  }
  if (ticket !== drawn) return;
  board.view.check = now.position.check;
  board.allow(now.position);
}

function drawEvalbar({ white_win: win, text }) {
  const bar = $("evalbar");
  const shown = text.startsWith("1-") || text.startsWith("0-") ? win : Math.max(0.03, Math.min(0.97, win));
  bar.style.setProperty("--white", shown);
  bar.classList.toggle("flipped", board.orientation === "black");
  bar.classList.toggle("black-ahead", win < 0.5);
  bar.lastElementChild.textContent = /^[+-]\d/.test(text) ? Math.abs(Number(text)).toFixed(1) : text.replace("-M", "M");
  bar.setAttribute("aria-label", `Evaluation ${text}, White's winning chances ${percent(win)}`);
}

function drawPlayers(game, at) {
  const clock = (color) => {
    if (!at) return "";
    for (let ply = at.side ? at.side.base : at.ply; ply > 0; ply--) {
      const move = at.report.moves[ply - 1];
      if (move.color === color && move.clock != null) return time(move.clock);
    }
    return "";
  };
  const time = (seconds) => {
    const whole = Math.floor(seconds);
    const [h, m, s] = [Math.floor(whole / 3600), Math.floor(whole / 60) % 60, whole % 60];
    return `${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${String(s).padStart(2, "0")}`;
  };
  for (const [id, color] of [["player-top", other(board.orientation)], ["player-bottom", board.orientation]]) {
    const { name, rating } = game[color];
    $(id).innerHTML = `<i class="side ${color}"></i><strong>${escape(name)}</strong>
      <span>${rating ?? ""}</span><time>${clock(color)}</time>`;
  }
}

function drawReport() {
  const { game, report } = state;
  const head = (color) => `<div class="${color}"><span><i class="side ${color}"></i><b>${escape(game[color].name)}</b></span>
    <strong>${report.accuracy[color]?.toFixed(1) ?? "–"}</strong></div>`;
  $("accuracy").innerHTML = `${head("white")}<p>Accuracy</p>${head("black")}`;

  $("counts").innerHTML = `<caption>Moves by label</caption>
    <thead><tr><th scope="col">White</th><th scope="col">Label</th><th scope="col">Black</th></tr></thead><tbody>${
    Object.entries(LABELS).map(([key, { name, color }]) => {
      const cell = (side) => `<td class="${report.counts[side][key] ? "" : "none"}">${report.counts[side][key]}</td>`;
      return `<tr style="--label:${color}">${cell("white")}<th scope="row">${badge(key)}${name}</th>${cell("black")}</tr>`;
    }).join("")}</tbody>
    <tfoot><tr><td>${report.estimate.white ?? "–"}</td><th scope="row">Estimated Elo</th><td>${report.estimate.black ?? "–"}</td></tr></tfoot>`;
  $("meanings").innerHTML = Object.entries(LABELS).map(([key, { name, means }]) =>
    `<div><dt>${badge(key)}${name}</dt><dd>${means}</dd></div>`).join("");
  $("opening").textContent = report.opening ? `${report.opening.name} (${report.opening.eco})` : "";
  drawGraph();
}

function drawGraph() {
  const { report } = state;
  const points = [report.start, ...report.moves].map((move) => move.eval.white_win);
  const width = points.length - 1;
  const y = (win) => (1 - win) * 100;
  const path = points.map((win, x) => `${x},${y(win).toFixed(1)}`).join(" L");
  const notable = ["brilliant", "great", "tricky", "mistake", "miss", "blunder"];
  const dots = report.moves.map((move, i) => notable.includes(move.label)
    ? `<i style="left:${((i + 1) / width) * 100}%;top:${y(points[i + 1])}%;background:${LABELS[move.label].color}"></i>` : "").join("");
  $("graph").innerHTML = `<svg viewBox="0 0 ${width} 100" preserveAspectRatio="none" aria-hidden="true">
    <path d="M0,100 L${path} L${width},100 Z"/><line x1="0" x2="${width}" y1="50" y2="50"/></svg>${dots}<b></b>`;
  $("graph").setAttribute("aria-label", "Winning chances through the game");
}

function drawCursor() {
  const ply = state.side ? state.side.base : state.ply;
  $("graph").querySelector("b").style.left = `${(ply / state.report.moves.length) * 100}%`;
}

function drawVerdict(now) {
  const box = $("verdict");
  if (!now.uci) {
    box.innerHTML = "<p>Step through the game, or move a piece at any point to try your own idea.</p>";
    return;
  }
  if (now.problem) {
    box.innerHTML = `<p>${escape(now.problem)}</p>`;
    return;
  }
  if (!now.label) {
    box.innerHTML = `<h2><span class="badge waiting"></span>${escape(now.san)}</h2><p>Stockfish is checking your move.</p>`;
    return;
  }
  const who = now.color === "white" ? "White" : "Black";
  const [from, to] = [percent(now.win_before), percent(now.win_after)];
  const drop = now.loss > 0.02 && now.label !== "brilliant" && from !== to ? `${who}'s winning chances fall from ${from} to ${to}.` : "";
  const better = now.best && now.best.uci !== now.uci
    ? `<p class="better">Best was <strong>${escape(now.best.san)}</strong> <span>${now.best.line.slice(1, 6).map(escape).join(" ")}</span></p>` : "";
  box.innerHTML = `<h2>${badge(now.label)}<span><strong>${escape(now.san)}</strong> ${LABELS[now.label].says}</span>
    <output>${now.eval.text}</output></h2>${better}${drop ? `<p>${drop}</p>` : ""}`;
}

function drawMoves() {
  const { report, side } = state;
  const shownPly = side ? side.base : state.ply;
  const button = (move, attributes, active) =>
    `<button ${attributes} class="${active ? "active" : ""}" ${active ? 'aria-current="true"' : ""}
      ${move.label ? `title="${LABELS[move.label].name}"` : ""}>${move.label ? badge(move.label) : '<span class="badge waiting"></span>'}${escape(move.san)}</button>`;
  const branch = () => `<li class="branch"><span>Your line</span>${side.line.map((move, i) =>
    `${move.color === "white" || i === 0 ? `<em>${move.number}${move.color === "white" ? "." : "..."}</em>` : ""}${
      button(move, `data-side="${i + 1}"`, side.at === i + 1)}`).join("")}</li>`;

  const { moves } = report;
  let html = side?.base === 0 ? branch() : "";
  for (let i = 0; i < moves.length;) {
    const white = moves[i].color === "white" ? i : -1;
    const black = white < 0 ? i : moves[i + 1] ? i + 1 : -1;
    const cell = (index) => index < 0 ? "<span></span>" : button(moves[index], `data-ply="${index + 1}"`,
      shownPly === index + 1 && !side?.at);
    html += `<li><em>${moves[i].number}.</em>${cell(white)}${cell(black)}</li>`;
    if (side?.base && (side.base === white + 1 && white >= 0 || side.base === black + 1 && black >= 0)) html += branch();
    i = Math.max(white, black) + 1;
  }
  const list = $("moves");
  list.innerHTML = html;
  const active = list.querySelector(".active");
  if (active) {
    const row = active.closest("li");
    const top = row.offsetTop - list.offsetTop;
    if (top < list.scrollTop || top + row.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = top - list.clientHeight / 2;
    }
  } else list.scrollTop = 0;
}

function say(message) {
  $("verdict").innerHTML = `<p>${escape(message)}</p>`;
}

function selectTab(name) {
  for (const tab of ["moves", "summary"]) {
    const selected = tab === name;
    $(`tab-${tab}`).setAttribute("aria-selected", selected);
    $(`${tab}-pane`).hidden = !selected;
  }
  if (name === "moves" && state) drawMoves();
}

// ---- controls -------------------------------------------------------------

$("tab-moves").onclick = () => selectTab("moves");
$("tab-summary").onclick = () => selectTab("summary");
$("first").onclick = () => go(0);
$("last").onclick = () => go(state.report.moves.length);
$("previous").onclick = () => step(-1);
$("next").onclick = () => step(1);
$("best").onclick = playBest;
$("resume").onclick = resume;
$("flip").onclick = flip;
$("sound").onclick = switchSound;

function switchSound() {
  toggleSound();
  drawSoundButton();
}

function flip() {
  if (!state) return;
  board.flip(other(board.orientation));
  render();
}

$("moves").onclick = ({ target }) => {
  const { ply, side } = target.closest("button")?.dataset ?? {};
  if (ply) go(Number(ply));
  if (side) {
    state.side.at = Number(side);
    render();
  }
};

$("graph").onclick = (event) => {
  const box = $("graph").getBoundingClientRect();
  selectTab("moves");
  go(Math.round(((event.clientX - box.left) / box.width) * state.report.moves.length));
};

document.addEventListener("keydown", (event) => {
  if ($("review").hidden || !state || event.ctrlKey || event.altKey || event.metaKey) return;
  const action = { ArrowLeft: () => step(-1), ArrowRight: () => step(1), Home: () => go(0),
    End: () => go(state.report.moves.length), f: flip, F: flip, m: switchSound, M: switchSound }[event.key];
  if (!action) return;
  event.preventDefault();
  action();
});
