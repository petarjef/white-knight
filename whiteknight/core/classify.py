"""Which label a move earns.

The loss bands are the ones Chess.com publishes for its expected-points model, where a lead is
worth more the stronger the player is.
Brilliant, Great, Tricky and Miss follow its descriptions of those labels; the exact
rules are not public, so the conditions below are our reading of them.
"""
from __future__ import annotations

import chess

from .book import in_book
from .scoring import flip, win_chance
from .tactics import capture_gain, captured_value, given_up, is_threat, won_back

LABELS = ("brilliant", "great", "tricky", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder")
BANDS = ((0.02, "excellent"), (0.05, "good"), (0.10, "inaccuracy"), (0.20, "mistake"))

NEAR_BEST = 0.02         # the most a brilliant move may cost
STILL_FINE = 0.50        # a brilliant move may not leave you worse
WON_ANYWAY = 600         # no brilliancies when another move already wins, in centipawns
GREAT_GAP = 0.10         # after a great move, any other would have been a mistake at least
STILL_WINNING = 0.80     # nothing was critical if the second-best move wins as well
STILL_LOST = 0.20        # or if even the best one leaves you lost
PUNISHABLE = 0.10        # opponent's slip that is worth punishing
MISS_SLACK = 0.11        # how much more than that slip a missed chance may cost
MATE_IN_SIGHT = 5        # a mate this short is a chance to miss, whoever made it possible
TRICKY_GAP = 0.10        # how much worse the opponent's second-best answer must be
TRICKY_FROM = 0.30       # a tricky move still leaves you in the game
USUAL_RATING = 1500      # when the player's rating is unknown


def brilliant_gap(rating: int) -> float:
    """How much worse the other moves must be when the piece given up isn't the one that moved:
    0.05 up to 1000, 0.10 from 2000."""
    return 0.05 + 0.05 * max(0.0, min(1.0, (rating - 1000) / 1000))


def obvious_within(rating: int) -> int:
    """A sacrifice won back within this many moves is routine for a player this strong."""
    return 0 if rating < 1200 else 1 if rating < 2000 else 2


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


def _wins_easily(score: dict) -> bool:
    return score["mate"] > 0 if "mate" in score else score["cp"] >= WON_ANYWAY


def judge(board: chess.Board, move: chess.Move, before: dict, after: dict,
          previous_loss: float = 0.0, previous_move: chess.Move | None = None, previous_captured: bool = False,
          allow_book: bool = True, rating: int | None = None) -> dict:
    """Label one move.

    `before` and `after` come from position_eval. `previous_loss` is what the opponent's last
    move cost them; `previous_move` and `previous_captured` recognise plain recaptures.
    `rating` is the player's: it decides how much a lead is worth and what it takes to be brilliant.
    """
    level = rating or USUAL_RATING
    best = win_chance(before["score"], level)
    now = win_chance(flip(after["score"]), level)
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
    second = win_chance(_score(lines[1]), level) if len(lines) > 1 else None

    if loss <= NEAR_BEST and not only_move:
        # What else there was: the engine's choice, or its second choice after the move that was played.
        other = _score(lines[1]) if is_top and len(lines) > 1 else before["score"]
        if now >= STILL_FINE and not _wins_easily(other):
            squares = given_up(board, move)
            needed = is_top and second is not None and best - second >= brilliant_gap(level)
            # Leaving a piece hanging is brilliant only when nothing else works; offering one always is.
            line = [move.uci(), *(after["lines"][0]["pv"] if after["lines"] else [])]
            if squares and (needed or move.to_square in squares) and not won_back(board, line, obvious_within(level)):
                return result("brilliant")
        recapture = previous_captured and previous_move is not None and previous_move.to_square == move.to_square
        free_piece = captured_value(board, move) > 0 and capture_gain(board, move.to_square) >= 2
        critical = second is not None and best - second >= GREAT_GAP and second < STILL_WINNING and best > STILL_LOST
        if is_top and critical and not recapture and not free_piece:
            return result("great")

    if is_top or mates:
        return result("best")
    label = next((name for limit, name in BANDS if loss < limit), "blunder")
    if label in ("mistake", "blunder"):
        # The chance came from the opponent's slip and all that is lost is that chance, or it was a short mate.
        slipped = previous_loss >= PUNISHABLE and loss <= previous_loss + MISS_SLACK
        mate = 0 < before["score"].get("mate", 0) <= MATE_IN_SIGHT and now >= STILL_FINE
        if slipped or mate:
            return result("miss")
    if label in ("good", "inaccuracy") and now >= TRICKY_FROM and len(after["lines"]) > 1:
        answer, other = (win_chance(_score(line), level) for line in after["lines"][:2])
        # No trap if the one good answer is simply to take the piece that moved.
        taken = after["lines"][0]["pv"][0][2:4] == chess.square_name(move.to_square)
        if answer - other >= TRICKY_GAP and not taken and (given_up(board, move) or is_threat(board, move)):
            return result("tricky")
    return result(label)
