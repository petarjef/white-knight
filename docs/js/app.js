// The first two screens: finding a player and choosing a game.
import { backend, isDesktop, isWebsite } from "./backend.js?v=d38e6e3341";
import { leaveReview, openReview } from "./review.js?v=d38e6e3341";
import { loadPlayer, savePlayer } from "./store.js?v=d38e6e3341";

const $ = (id) => document.getElementById(id);
const SITES = { chesscom: "Chess.com", lichess: "Lichess" };
const SPEEDS = ["all", "rapid", "blitz", "bullet"];
const player = { source: "chesscom", username: "", speed: "all", ...loadPlayer() };
let games = [];
let pasted = null;

// Each screen is a step in the browser's history, so its own Back button and the phone's work too.
const SCREENS = ["home", "games", "paste", "review"];

function show(screen) {
  for (const id of SCREENS) $(id).hidden = id !== screen;
  if (screen !== "review") leaveReview();
  scrollTo(0, 0);
}

function go(screen, game) {
  history.pushState({ screen, game, steps: (history.state?.steps ?? 0) + 1 }, "");
  show(screen);
}

const goBack = (steps = 1) => history.go(-steps);

addEventListener("popstate", ({ state }) => {
  // After a reload the games are gone, so there is nothing to show but the first screen.
  const game = state?.game === "pasted" ? pasted : games[state?.game];
  const ready = { games: games.length, paste: true, review: game }[state?.screen];
  show(ready ? state.screen : "home");
  if (ready && state.screen === "review") openReview(game);
});
history.replaceState({ screen: "home", steps: 0 }, "");

$("pitch").textContent = `Free review of your latest games, with no account. Stockfish 19 runs ${
  isDesktop ? "on this computer" : isWebsite ? "right here in your browser" : "on this phone"}.`;
$("username").value = player.username;
document.querySelector(`input[name=source][value=${player.source === "lichess" ? "lichess" : "chesscom"}]`).checked = true;
if (!SPEEDS.includes(player.speed)) player.speed = "all";
document.querySelector(`input[name=speed][value=${player.speed}]`).checked = true;
const kind = () => (player.speed === "all" ? "" : `${player.speed} `);
const nameButton = () => { $("get").textContent = `Get my last 20 ${kind()}games`; };
nameButton();
for (const option of document.querySelectorAll("input[name=speed]")) {
  option.onchange = () => {
    player.speed = option.value;
    nameButton();
  };
}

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
    games = await backend.fetchGames(player.source, player.username, player.speed);
    savePlayer(player);
    if (!games.length) {
      status.textContent = `${player.username} has no recent ${kind()}games on ${SITES[player.source]}.`;
      return;
    }
    status.textContent = "";
    listGames();
    go("games");
    $("games-title").focus();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
};

function listGames() {
  const you = games[0][games[0].color].name;
  $("games-title").textContent = `${you} on ${SITES[player.source]}${player.speed === "all" ? "" : `, ${player.speed}`}`;
  $("late").hidden = player.source !== "chesscom";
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
  go("review", Number(button.dataset.index));
  openReview(games[button.dataset.index]);
};
for (const button of document.querySelectorAll("[data-paste]")) {
  button.onclick = () => {
    backend.warmUp();
    go("paste");
    $("pgn").focus();
  };
}
$("pgn").oninput = () => { $("paste-status").textContent = ""; };
$("paste-form").onsubmit = async (event) => {
  event.preventDefault();
  const status = $("paste-status");
  const button = event.target.querySelector("button");
  if (!$("pgn").value.trim()) {
    status.textContent = "Paste the PGN of a game first.";
    $("pgn").focus();
    return;
  }
  button.disabled = true;
  status.textContent = "Reading the game.";
  try {
    const game = await backend.core("read_pgn", { pgn: $("pgn").value, username: $("username").value });
    status.textContent = "";
    if ($("paste").hidden) return; // left while it was being read
    pasted = game;
    go("review", "pasted");
    openReview(game);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
};
for (const button of document.querySelectorAll("[data-home]")) button.onclick = () => goBack(history.state.steps);
for (const button of document.querySelectorAll("[data-back]")) button.onclick = () => goBack();
$("cancel").onclick = () => goBack();

// ---- the website only: point to the apps, and work as one when added to a phone's home screen ----

function offerApp() {
  const box = $("get-app");
  const link = (text, file) => {
    const node = document.createElement("a");
    node.href = `https://github.com/petarjef/white-knight/releases/latest/download/${file}`;
    node.textContent = text;
    return node;
  };
  const agent = navigator.userAgent;
  if (/iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1)) {
    box.textContent = "To use it as an app, tap Share and then Add to Home Screen.";
  } else if (/Android/.test(agent)) box.append(link("Download the Android app", "White-Knight-Android.apk"));
  else if (/Windows/.test(agent)) box.append(link("Download the Windows app", "White-Knight-Windows.exe"), " It gives the same review, faster.");
  else return;
  box.hidden = false;
}

if (isWebsite) {
  // Right after an update, a page the browser kept can ask for the old scripts and get the new ones. Load it again, once.
  const [asked, got] = [import.meta.url, new URL("./app.js?v=d38e6e3341", import.meta.url).href];
  if (asked !== got && performance.getEntriesByType("navigation")[0]?.type !== "reload") location.reload();
  if (!matchMedia("(display-mode: standalone)").matches && !navigator.standalone) offerApp();
  navigator.serviceWorker?.register("sw.js?v=d38e6e3341").catch((error) => console.warn("Offline copy unavailable:", error));
}
