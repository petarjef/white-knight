"""Turns Chess.com and Lichess API answers into one list of games."""
from __future__ import annotations

import re

LIMIT = 20
CHESSCOM_DRAWS = {"agreed": "agreement", "repetition": "repetition", "stalemate": "stalemate",
                  "insufficient": "insufficient material", "50move": "50-move rule",
                  "timevsinsufficient": "timeout vs insufficient material"}
CHESSCOM_LOSSES = {"checkmated": "checkmate", "resigned": "resignation", "timeout": "time",
                   "abandoned": "abandonment", "lose": "loss"}
LICHESS_ENDS = {"mate": "checkmate", "resign": "resignation", "outoftime": "time", "timeout": "abandonment",
                "stalemate": "stalemate", "draw": "agreement or repetition"}


def parse(source: str, username: str, payload: list[dict]) -> list[dict]:
    read = {"chesscom": _chesscom, "lichess": _lichess}[source]
    games = [game for game in (read(entry, username.strip().lower()) for entry in payload) if game]
    games.sort(key=lambda game: game["ended"], reverse=True)
    return games[:LIMIT]


def _outcome(result: str, color: str) -> str:
    if result == "1/2-1/2":
        return "draw"
    return "win" if (result == "1-0") == (color == "white") else "loss"


def _clock_text(base: int, increment: int) -> str:
    minutes = f"{base // 60}" if base % 60 == 0 else (f"{base}s" if base < 60 else f"{base / 60:g}")
    return f"{minutes}+{increment}" if increment else (minutes if minutes.endswith("s") else f"{minutes} min")


def _chesscom(entry: dict, username: str) -> dict | None:
    if entry.get("rules") != "chess" or not entry.get("pgn"):
        return None
    white, black = entry["white"], entry["black"]
    color = "white" if white["username"].lower() == username else "black"
    if white["result"] == "win":
        result, reason = "1-0", CHESSCOM_LOSSES.get(black["result"], "")
    elif black["result"] == "win":
        result, reason = "0-1", CHESSCOM_LOSSES.get(white["result"], "")
    else:
        result, reason = "1/2-1/2", CHESSCOM_DRAWS.get(white["result"], "")
    control = str(entry.get("time_control", ""))
    match = re.fullmatch(r"(\d+)(?:\+(\d+))?", control)
    if match:
        clock = _clock_text(int(match[1]), int(match[2] or 0))
    else:
        days = int(control.split("/")[1]) // 86400 if "/" in control else 0
        clock = f"{days} day{'s' if days != 1 else ''}" if days else ""
    return {
        "id": entry.get("uuid") or entry["url"], "url": entry["url"], "source": "chesscom",
        "white": {"name": white["username"], "rating": white.get("rating")},
        "black": {"name": black["username"], "rating": black.get("rating")},
        "color": color, "result": result, "outcome": _outcome(result, color), "reason": reason,
        "speed": entry.get("time_class", ""), "clock": clock, "ended": entry.get("end_time", 0),
        "pgn": entry["pgn"], "site_accuracy": entry.get("accuracies"),
    }


def _lichess(entry: dict, username: str) -> dict | None:
    if entry.get("variant") != "standard" or not entry.get("pgn") or not entry.get("moves"):
        return None

    def player(side: str) -> dict:
        data = entry["players"][side]
        if "user" in data:
            name = data["user"]["name"]
        elif "aiLevel" in data:
            name = f"Stockfish level {data['aiLevel']}"
        else:
            name = data.get("name", "Anonymous")
        return {"name": name, "rating": data.get("rating")}

    white, black = player("white"), player("black")
    color = "white" if white["name"].lower() == username else "black"
    result = {"white": "1-0", "black": "0-1"}.get(entry.get("winner"), "1/2-1/2")
    control = entry.get("clock")
    days = entry.get("daysPerTurn")
    clock = _clock_text(control["initial"], control["increment"]) if control else (
        f"{days} day{'s' if days != 1 else ''}" if days else "")
    return {
        "id": entry["id"], "url": f"https://lichess.org/{entry['id']}", "source": "lichess",
        "white": white, "black": black, "color": color, "result": result,
        "outcome": _outcome(result, color), "reason": LICHESS_ENDS.get(entry.get("status"), ""),
        "speed": entry.get("speed", ""), "clock": clock, "ended": entry.get("lastMoveAt", 0) // 1000,
        "pgn": entry["pgn"], "site_accuracy": None,
    }
