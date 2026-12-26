"""Which label a move earns.

The loss bands are the ones Chess.com publishes for its expected-points model.
Brilliant, Great and Miss follow its descriptions of those labels; the exact
rules are not public, so the conditions below are our reading of them.
"""
from __future__ import annotations

import chess

from .book import in_book
from .scoring import flip, win_chance
from .tactics import capture_gain, captured_value, is_sacrifice

LABELS = ("brilliant", "great", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder")
BANDS = ((0.02, "excellent"), (0.05, "good"), (0.10, "inaccuracy"), (0.20, "mistake"))

GREAT_GAP = 0.15         # how much worse the second-best move must be
STILL_FINE = 0.50        # a brilliant move may not leave you worse
WON_ANYWAY = 0.97        # no brilliancies when another move wins just as easily
PUNISHABLE = 0.10        # opponent's slip that is worth punishing


def position_eval(board: chess.Board, analysis: dict | None) -> dict:
    """Score, best move and second line for a position, from the side to move."""
    if board.is_checkmate():
        return {"score": {"mate": 0}, "lines": []}
    if board.is_stalemate() or board.is_insufficient_material():
        return {"score": {"cp": 0}, "lines": []}
    lines = (analysis or {}).get("lines") or []
    if not lines:
        raise ValueError(f"No engine line for {board.fen()}")
    return {"score": _score(lines[0]), "lines": lines}


def _score(line: dict) -> dict:
    return {"mate": line["mate"]} if "mate" in line else {"cp": line["cp"]}


def judge(board: chess.Board, move: chess.Move, before: dict, after: dict,
          previous_loss: float = 0.0, previous_move: chess.Move | None = None, previous_captured: bool = False,
          allow_book: bool = True) -> dict:
    """Label one move.

    `before` and `after` come from position_eval. `previous_loss` is what the opponent's last
    move cost them; `previous_move` and `previous_captured` recognise plain recaptures.
    """
    best = win_chance(before["score"])
    now = win_chance(flip(after["score"]))
    lines = before["lines"]
    is_top = bool(lines) and lines[0]["pv"][0] == move.uci()
    mates = "mate" in after["score"] and after["score"]["mate"] == 0
    loss = 0.0 if is_top or mates else max(0.0, best - now)

    def result(label: str) -> dict:
        return {"label": label, "loss": loss, "win_before": best, "win_after": now}

    follow = board.copy(stack=False)
    follow.push(move)
    if allow_book and in_book(follow) and loss < BANDS[2][0]:
        return result("book")

    only_move = board.legal_moves.count() == 1
    second = win_chance(_score(lines[1])) if len(lines) > 1 else None

    if loss <= 0.02 and not only_move:
        if now >= STILL_FINE and (second is None or second < WON_ANYWAY) and is_sacrifice(board, move):
            return result("brilliant")
        recapture = previous_captured and previous_move is not None and previous_move.to_square == move.to_square
        free_piece = captured_value(board, move) > 0 and capture_gain(board, move.to_square) >= 2
        if is_top and second is not None and best - second >= GREAT_GAP and not recapture and not free_piece:
            return result("great")

    if is_top or mates:
        return result("best")
    label = next((name for limit, name in BANDS if loss <= limit), "blunder")
    if label in ("mistake", "blunder") and previous_loss >= PUNISHABLE:
        # The chance came from the opponent's slip and all that is lost is that chance.
        if now >= best - previous_loss - 0.05:
            return result("miss")
    return result(label)
