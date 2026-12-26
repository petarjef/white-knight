// The first two screens: finding a player and choosing a game.
import { backend, isDesktop } from "./backend.js";
import { leaveReview, openReview } from "./review.js";
import { loadPlayer, savePlayer } from "./store.js";

const $ = (id) => document.getElementById(id);
const SITES = { chesscom: "Chess.com", lichess: "Lichess" };
const player = { source: "chesscom", username: "", depth: 16, ...loadPlayer() };
let games = [];

function show(screen) {
  for (const id of ["home", "games", "review"]) $(id).hidden = id !== screen;
  if (screen !== "review") leaveReview();
  scrollTo(0, 0);
}

$("pitch").textContent = `Free review of your latest games, with no account. Stockfish 19 runs ${
  isDesktop ? "on this computer" : "right here in your browser"}.`;
$("username").value = player.username;
$("depth").value = player.depth;
document.querySelector(`input[name=source][value=${player.source === "lichess" ? "lichess" : "chesscom"}]`).checked = true;
$("depth").onchange = () => {
  player.depth = Number($("depth").value);
  savePlayer(player);
};

$("find").onsubmit = async (event) => {
  event.preventDefault();
  const status = $("home-status");
  const button = event.target.querySelector("button[type=submit]");
  player.source = new FormData(event.target).get("source");
  player.username = $("username").value.trim();
  if (!player.username) {
    status.textContent = `Enter your ${SITES[player.source]} username.`;
    $("username").focus();
    return;
  }
  button.disabled = true;
  status.textContent = `Getting games from ${SITES[player.source]}.`;
  backend.warmUp();
  try {
    games = await backend.fetchGames(player.source, player.username);
    savePlayer(player);
    if (!games.length) {
      status.textContent = `${player.username} has no finished standard games on ${SITES[player.source]} yet.`;
      return;
    }
    status.textContent = "";
    listGames();
    show("games");
    $("games-title").focus();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
};

function listGames() {
  const you = games[0][games[0].color].name;
  $("games-title").textContent = `${you} on ${SITES[player.source]}`;
  const list = $("game-list");
  list.replaceChildren(...games.map((game, index) => {
    const rival = game[game.color === "white" ? "black" : "white"];
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.className = `game ${game.outcome}`;
    button.dataset.index = index;
    const part = (className, text) => {
      const node = document.createElement("span");
      node.className = className;
      node.textContent = text;
      return node;
    };
    const side = document.createElement("i");
    side.className = `side ${game.color}`;
    side.title = `You played ${game.color}`;
    const result = { win: "Won", loss: "Lost", draw: "Drew" }[game.outcome];
    const date = new Date(game.ended * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
    button.append(side, part("rival", rival.name), part("rating", rival.rating ?? ""),
      part("result", game.reason ? `${result} by ${game.reason}` : result),
      part("speed", [game.speed, game.clock].filter(Boolean).join(", ")), part("date", date), part("go", "Review"));
    item.append(button);
    return item;
  }));
}

$("game-list").onclick = ({ target }) => {
  const button = target.closest("button");
  if (!button) return;
  show("review");
  openReview(games[button.dataset.index], player.depth);
};
for (const button of document.querySelectorAll("[data-home]")) button.onclick = () => show("home");
$("to-games").onclick = $("cancel").onclick = () => show("games");
