"""Reviews a whole game, and single moves tried out along the way.

Every function takes and returns plain JSON data; `call` is the one entry point
that both the desktop server and the browser version use.
"""
from __future__ import annotations

import hashlib
import io
import json
import re

import chess
import chess.pgn

from . import book, games
from .classify import LABELS, judge, position_eval
from .scoring import accuracy, estimated_rating, flip, win_chance
from .tactics import captured_value


class ReviewError(ValueError):
    """A problem worth showing to the user as it is."""


def _read(pgn: str) -> chess.pgn.Game:
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or not game.variations:
        raise ReviewError("This game has no moves to review.")
    if game.errors:
        raise ReviewError("The moves of this game could not be read.")
    return game


def _rating(game: chess.pgn.Game, header: str) -> int | None:
    value = game.headers.get(header, "")
    return int(value) if value.isdigit() else None


def prepare(pgn: str) -> dict:
    """The positions the engine has to look at, in game order."""
    game = _read(pgn)
    board = game.board()
    fens = [board.fen()]
    for move in game.mainline_moves():
        board.push(move)
        fens.append(board.fen())
    return {"fens": fens}


def _first_game(text: str) -> str:
    """The first game in a pasted text, without the blank lines and odd spaces that copying can add."""
    headers, moves = [], []
    for line in text.replace("\ufeff", "").replace("\xa0", " ").splitlines():
        line = line.strip()
        if re.match(r'\[\w+\s+"', line):
            if moves:
                break
            headers.append(line)
        elif line:
            moves.append(line)
    return "\n".join([*headers, "", *moves, ""])


def read_pgn(pgn: str, username: str = "") -> dict:
    """A pasted game, in the same shape as one from Chess.com or Lichess."""
    pgn = _first_game(pgn)
    game = chess.pgn.read_game(io.StringIO(pgn))
    if game is None or not (game.variations or game.errors):
        raise ReviewError("There is no game in this text. Copy the PGN of the game, not its link.")
    if game.headers.get("Variant", "Standard").lower() not in ("standard", "chess", "from position"):
        raise ReviewError("Only standard chess can be reviewed, not other variants.")
    moves = list(game.mainline_moves())
    if game.errors or not all(moves):
        raise ReviewError(f"Move {len(moves) // 2 + 1} could not be read. Copy the whole PGN and paste it again.")
    names = {color: game.headers.get(color.title(), "?") for color in ("white", "black")}
    played = " ".join([game.board().fen(), *(move.uci() for move in moves)])
    you = username.strip().lower()
    return {
        "id": "pgn-" + hashlib.sha256(played.encode()).hexdigest()[:20], "source": "pgn", "pgn": pgn,
        "color": "black" if you and names["black"].lower() == you else "white",
        **{color: {"name": color.title() if name in ("", "?") else name, "rating": _rating(game, f"{color.title()}Elo")}
           for color, name in names.items()},
    }


# Finding the second-best move as well nearly doubles the work, and only Brilliant, Great and Tricky look
# at it. They need a gap of at least 0.05, so a first look that sees less than this can do without.
SECOND_FROM = 0.03


def deeper(pgn: str, evals: list[dict]) -> list[list[int]]:
    """What to search in full after a first look: [position, how many of its best moves to find]."""
    jobs = []
    for index, (fen, first) in enumerate(zip(prepare(pgn)["fens"], evals, strict=True)):
        lines = position_eval(chess.Board(fen), first)["lines"]
        if not lines:
            continue  # the game is over here
        chances = [win_chance({"mate": line["mate"]} if "mate" in line else {"cp": line["cp"]}) for line in lines[:2]]
        jobs.append([index, 2 if len(chances) == 2 and chances[0] - chances[1] >= SECOND_FROM else 1])
    return jobs


def _score_text(white_score: dict, winner: str | None = None) -> str:
    if winner:
        return "1-0" if winner == "white" else "0-1"
    if "mate" in white_score:
        return f"{'-' if white_score['mate'] < 0 else ''}M{abs(white_score['mate'])}"
    return f"{white_score['cp'] / 100:+.2f}" if white_score["cp"] else "0.00"


def _san_line(board: chess.Board, moves: list[str], limit: int = 8) -> list[str]:
    board = board.copy(stack=False)
    line = []
    for uci in moves[:limit]:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            break
        line.append(board.san(move))
        board.push(move)
    return line


def _describe(board: chess.Board, evaluation: dict) -> dict:
    """A position as the interface shows it. Scores here are from White's side."""
    score = evaluation["score"]
    white = score if board.turn == chess.WHITE else flip(score)
    winner = None
    if board.is_checkmate():
        winner = "black" if board.turn == chess.WHITE else "white"
        white = {"mate": 1 if winner == "white" else -1}
    lines = []
    for line in evaluation["lines"]:
        own = {"mate": line["mate"]} if "mate" in line else {"cp": line["cp"]}
        lines.append({"uci": line["pv"][0], "san": _san_line(board, line["pv"]),
                      "text": _score_text(own if board.turn == chess.WHITE else flip(own))})
    return {"white_win": win_chance(white), "text": _score_text(white, winner), "lines": lines}


def position(fen: str) -> dict:
    """What the board needs to know to let someone move."""
    board = chess.Board(fen)
    moves: dict[str, list[str]] = {}
    for move in board.legal_moves:
        targets = moves.setdefault(chess.square_name(move.from_square), [])
        target = chess.square_name(move.to_square)
        if target not in targets:
            targets.append(target)
    promotions = sorted({move.uci()[:4] for move in board.legal_moves if move.promotion})
    over = "checkmate" if board.is_checkmate() else "stalemate" if board.is_stalemate() else None
    return {"fen": fen, "turn": "white" if board.turn else "black", "moves": moves, "promotions": promotions,
            "check": chess.square_name(board.king(board.turn)) if board.is_check() else None, "over": over}


def play(fen: str, uci: str) -> dict:
    board = chess.Board(fen)
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as error:
        raise ReviewError("That is not a legal move here.") from error
    if move not in board.legal_moves:
        raise ReviewError("That is not a legal move here.")
    san, capture = board.san(move), captured_value(board, move)
    ply = board.ply()
    board.push(move)
    return {"uci": uci, "san": san, "capture": capture, "ply": ply + 1, "fen": board.fen()}


def describe(fen: str, analysis: dict | None) -> dict:
    board = chess.Board(fen)
    return _describe(board, position_eval(board, analysis))


def judge_move(fen: str, uci: str, before: dict | None, after: dict | None, previous: dict | None = None,
               ratings: dict | None = None) -> dict:
    """Label a move tried out during the review. `previous` is the move that led to `fen`, if known."""
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    follow = board.copy(stack=False)
    follow.push(move)
    start, end = position_eval(board, before), position_eval(follow, after)
    previous = previous or {}
    verdict = judge(board, move, start, end, previous.get("loss", 0.0),
                    chess.Move.from_uci(previous["uci"]) if previous.get("uci") else None,
                    int(previous.get("capture") or 0), rating=(ratings or {}).get("white" if board.turn else "black"))
    return verdict | _best(board, start, move, end, verdict["label"]) | {"eval": _describe(follow, end)}


def _best(board: chess.Board, evaluation: dict, move: chess.Move, after: dict, label: str) -> dict:
    """The best move and the line that follows. It is the move that was played if that was as good as the engine's."""
    if not evaluation["lines"]:
        return {"best": None}
    pv = evaluation["lines"][0]["pv"]
    if label == "best" and pv[0] != move.uci():
        pv = [move.uci(), *(after["lines"][0]["pv"] if after["lines"] else [])]
    return {"best": {"uci": pv[0], "san": board.san(chess.Move.from_uci(pv[0])), "line": _san_line(board, pv)}}


def review(pgn: str, evals: list[dict]) -> dict:
    game = _read(pgn)
    board = game.board()
    start = {"fen": board.fen(), "eval": describe(board.fen(), evals[0])}
    before = position_eval(board, evals[0])
    ratings = {"white": _rating(game, "WhiteElo"), "black": _rating(game, "BlackElo")}
    moves, sides = [], {"white": [], "black": []}
    opening = None
    previous: dict = {}
    previous_move = None

    for index, node in enumerate(game.mainline(), start=1):
        move, color = node.move, "white" if board.turn else "black"
        entry = {"uci": move.uci(), "san": board.san(move), "capture": captured_value(board, move),
                 "color": color, "number": board.fullmove_number, "clock": node.clock()}
        after_board = node.board()
        after = position_eval(after_board, evals[index])
        verdict = judge(board, move, before, after, previous.get("loss", 0.0), previous_move,
                        int(previous.get("capture") or 0), rating=ratings[color])
        # A transposition back into theory later in the game is not a book move any more.
        if verdict["label"] == "book" and any(m["label"] != "book" for m in moves):
            verdict = judge(board, move, before, after, previous.get("loss", 0.0), previous_move,
                            int(previous.get("capture") or 0), allow_book=False, rating=ratings[color])
        entry |= verdict | _best(board, before, move, after, verdict["label"])
        entry["fen"] = after_board.fen()
        entry["eval"] = _describe(after_board, after)
        opening = book.opening_name(after_board) or opening
        moves.append(entry)
        engines_choice = bool(before["lines"]) and before["lines"][0]["pv"][0] == move.uci()
        sides[color].append((before["score"], flip(after["score"]), engines_choice, board.legal_moves.count() == 1))
        previous, previous_move, before, board = entry, move, after, after_board

    won = {"1-0": 1, "0-1": -1}.get(game.headers.get("Result"), 0)
    played = {color: accuracy(done) for color, done in sides.items()}
    return {
        "start": start, "moves": moves,
        "opening": {"eco": opening[0], "name": opening[1]} if opening else None,
        "accuracy": played, "ratings": ratings,
        "estimate": {color: estimated_rating(ratings[color], played[color], len(done), won if color == "white" else -won)
                     for color, done in sides.items()},
        "counts": {color: {label: sum(m["label"] == label and m["color"] == color for m in moves)
                           for label in LABELS} for color in sides},
    }


FUNCTIONS = {"games": games.parse, "read_pgn": read_pgn, "prepare": prepare, "deeper": deeper, "review": review, "position": position,
             "play": play, "describe": describe, "judge": judge_move}


def call(name: str, arguments: str) -> str:
    """Run one function with JSON arguments: {"ok": result} or {"error": message}."""
    try:
        return json.dumps({"ok": FUNCTIONS[name](**json.loads(arguments))})
    except ReviewError as error:
        return json.dumps({"error": str(error)})
