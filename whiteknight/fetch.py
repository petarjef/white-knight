"""Downloads the latest games for the desktop app. The browser version does this in web/js/backend.js."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

HEADERS = {"User-Agent": f"WhiteKnight-chess-review/{__version__}"}
WANTED = 20
SITES = {"chesscom": "Chess.com", "lichess": "Lichess"}
MONTHS = 120  # how far back to look on Chess.com, in months with games
# Each choice as Lichess names it. Chess.com counts everything under three minutes as bullet.
SPEEDS = {"all": "ultraBullet,bullet,blitz,rapid,classical,correspondence",
          "rapid": "rapid", "blitz": "blitz", "bullet": "bullet,ultraBullet"}


class FetchError(RuntimeError):
    pass


def _open(url: str, site: str, accept: str = "application/json") -> bytes:
    request = urllib.request.Request(url, headers=HEADERS | {"Accept": accept})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            raise FetchError(f"{site} has no player with that username. Check the spelling.") from error
        if error.code == 429:
            raise FetchError(f"{site} is limiting requests right now. Wait a minute and try again.") from error
        raise FetchError(f"{site} answered with error {error.code}. Try again in a moment.") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise FetchError(f"Could not reach {site}. Check your internet connection.") from error


def latest(source: str, username: str, speed: str = "all") -> list[dict]:
    """Raw API entries for the latest games at one speed, enough to fill the list."""
    if source not in SITES or speed not in SPEEDS:
        raise FetchError("Unknown site or speed.")
    user = urllib.parse.quote(username.strip().lower(), safe="")
    if not user:
        raise FetchError("Enter a username first.")
    if source == "lichess":
        query = urllib.parse.urlencode({
            "max": WANTED, "pgnInJson": "true", "clocks": "true", "opening": "true",
            "perfType": SPEEDS[speed]})
        body = _open(f"https://lichess.org/api/games/user/{user}?{query}", "Lichess", "application/x-ndjson")
        return [json.loads(line) for line in body.splitlines() if line.strip()]

    archives = json.loads(_open(f"https://api.chess.com/pub/player/{user}/games/archives", "Chess.com"))["archives"]
    games: list[dict] = []
    for month in reversed(archives[-MONTHS:]):
        entries = json.loads(_open(month, "Chess.com"))["games"]
        games += [g for g in entries if g.get("rules") == "chess" and g.get("pgn")
                  and speed in ("all", g.get("time_class"))]
        if len(games) >= WANTED:
            break
    games.sort(key=lambda g: g.get("end_time", 0), reverse=True)
    return games[:WANTED]
