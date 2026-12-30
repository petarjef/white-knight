"""Which label a move earns.

The loss bands are the ones Chess.com publishes for its expected-points model, where a lead is
worth more the stronger the player is.
Brilliant, Great, Tricky and Miss follow its descriptions of those labels; the exact
rules are not public, so the conditions below are our reading of them.
"""
from __future__ import annotations

import chess

from .book import in_book
from .scoring import CP_LIMIT, flip, win_chance
from .tactics import (capture_gain, captured_value, given_up, is_threat, material_after, net_loss, unavoidable_loss,
                      won_back)

LABELS = ("brilliant", "great", "tricky", "best", "excellent", "good", "book", "inaccuracy", "mistake", "miss", "blunder")
BANDS = ((0.02, "excellent"), (0.05, "good"), (0.10, "inaccuracy"), (0.20, "mistake"))

NEAR_BEST = BANDS[0][0]   # the most a brilliant move may cost
STILL_FINE = 0.50        # a brilliant move may not leave you worse
WON_ANYWAY = 800         # no brilliancies when another move already wins, in centipawns
TRAP_COST = 0.06         # a trap, where taking the piece is not the best answer, may cost a weaker player this much
TRAP_WON_ANYWAY = 900    # and may come in a game that is a little more won
GREAT_GAP = 0.075        # how much worse any other move must be when only one is good
STILL_WINNING = 0.80     # nothing was critical if the second-best move wins as well
STILL_LOST = 0.20        # or if even the best one leaves you lost
ALREADY_WINNING = 0.70   # keeping a win you had before the opponent's move is not great either
PUNISHABLE = 0.08        # opponent's slip that is worth punishing
MISS_SLACK = 0.11        # how much more than that slip a missed chance may cost
HOLDS = 0.45             # a missed tactic would at least have held the game
TURNING_POINT = 0.15     # an opponent's slip this big makes even a plain capture the move that decides
MATE_IN_SIGHT = 3        # a mate this short is a chance to miss, and a mistake to walk into
MATE_DELAY = 3           # as long as it takes at least this many moves more
THROWN_AWAY = 150        # in a lost position: this much worse in centipawns,
THROWN_PIECE = 3         # with this much more material gone, is still a mistake
THROWN_QUEEN = 6         # or this much a move later: a queen for a minor piece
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


def _chance(score: dict, rating: int) -> float:
    """Winning chance for the loss of a move. A mate counts as a lead of ten pawns: finding a long one
    or allowing it in a decided game changes little, and short ones have their own rules."""
    if "mate" in score:
        score = {"cp": CP_LIMIT if score["mate"] > 0 else -CP_LIMIT}
    return win_chance(score, rating)


def _reaches(score: dict, limit: int) -> bool:
    return score["mate"] > 0 if "mate" in score else score["cp"] >= limit


def trap_cost(rating: int) -> float:
    """The most a trap may cost: TRAP_COST up to 1000, as little as any other brilliant move from 2000."""
    return TRAP_COST - (TRAP_COST - NEAR_BEST) * max(0.0, min(1.0, (rating - 1000) / 1000))


def judge(board: chess.Board, move: chess.Move, before: dict, after: dict,
          previous_loss: float = 0.0, previous_move: chess.Move | None = None, previous_captured: int = 0,
          allow_book: bool = True, rating: int | None = None) -> dict:
    """Label one move.

    `before` and `after` come from position_eval. `previous_loss` is what the opponent's last
    move cost them; `previous_move` and `previous_captured`, the value of what it took, recognise plain
    recaptures.
    `rating` is the player's: it decides how much a lead is worth and what it takes to be brilliant.
    """
    level = rating or USUAL_RATING
    best = win_chance(before["score"], level)
    now = win_chance(flip(after["score"]), level)
    lines = before["lines"]
    is_top = bool(lines) and lines[0]["pv"][0] == move.uci()
    mates = "mate" in after["score"] and after["score"]["mate"] == 0
    reached = flip(after["score"])
    loss = 0.0 if is_top or mates else max(0.0, _chance(before["score"], level) - _chance(reached, level))

    def result(label: str) -> dict:
        return {"label": label, "loss": loss, "win_before": best, "win_after": now}

    follow = board.copy(stack=False)
    follow.push(move)
    if allow_book and in_book(follow) and loss < BANDS[2][0]:
        return result("book")

    only_move = board.legal_moves.count() == 1
    second = _chance(_score(lines[1]), level) if len(lines) > 1 else None
    # One good move, and the game hangs on it.
    critical = second is not None and best - second >= GREAT_GAP and second < STILL_WINNING and best > STILL_LOST

    def takes_back(reply: chess.Move) -> bool:
        return bool(previous_captured) and previous_move is not None and previous_move.to_square == reply.to_square

    if loss <= trap_cost(level) and not only_move:
        # What else there was: the engine's choice, or its second choice after the move that was played.
        other = _score(lines[1]) if is_top and len(lines) > 1 else before["score"]
        if now >= STILL_FINE and not _reaches(other, TRAP_WON_ANYWAY):
            squares = given_up(board, move)
            answer = after["lines"][0]["pv"][0] if after["lines"] else None
            trap = answer is not None and chess.parse_square(answer[2:4]) not in squares
            if (loss > NEAR_BEST or _reaches(other, WON_ANYWAY)) and not trap:
                squares = []
            needed = is_top and second is not None and best - second >= brilliant_gap(level)
            # Leaving a piece hanging is brilliant only when nothing else works; offering one always is.
            line = [move.uci(), *(after["lines"][0]["pv"] if after["lines"] else [])]
            offered = move.to_square in squares
            if squares and (needed or offered) and not won_back(board, line, obvious_within(level)):
                # Losing what was lost anyway is no sacrifice. An offer has to give more than that.
                anyway = unavoidable_loss(board)
                if anyway < 2 or offered and net_loss(board, move) > anyway:
                    return result("brilliant")
        # Anyone takes back, or takes a free piece. It is another matter right after the slip that turned
        # the game, or after losing as much elsewhere.
        won = capture_gain(board, move.to_square) if captured_value(board, move) else 0
        plain = takes_back(move) or (won >= 2 and won > previous_captured)
        if (is_top and critical and best - previous_loss < ALREADY_WINNING
                and (not plain or previous_loss >= TURNING_POINT)):
            return result("great")

    # A mate the engine had not seen when it chose its move is better than that move.
    if is_top or mates or reached.get("mate", 0) > 0 and "mate" not in before["score"]:
        return result("best")
    label = next((name for limit, name in BANDS if loss <= limit), "blunder")
    mate, kept = before["score"].get("mate", 0), reached.get("mate", 0)
    if 0 < mate <= MATE_IN_SIGHT and now >= STILL_FINE and not 0 < kept < mate + MATE_DELAY:
        return result("miss")
    if label not in ("mistake", "blunder") and best <= STILL_LOST:
        # The game was lost already, but this ends it: a short mate, or one more piece gone.
        walks_into_mate = -MATE_IN_SIGHT <= kept < 0 and not kept - MATE_DELAY < mate < 0
        thrown = False
        if "cp" in before["score"] and "cp" in reached and before["score"]["cp"] - reached["cp"] >= THROWN_AWAY:
            line = [move.uci(), *(after["lines"][0]["pv"] if after["lines"] else [])]
            thrown = any(material_after(board, lines[0]["pv"], plies, settled)
                         >= piece + material_after(board, line, plies, settled)
                         for piece, plies, settled in ((THROWN_PIECE, 6, False), (THROWN_QUEEN, 8, True)))
        if walks_into_mate or thrown:
            return result("mistake")
    if label in ("mistake", "blunder"):
        # The chance came from the opponent's slip and all that is lost is that chance,
        slipped = previous_loss >= PUNISHABLE and loss <= previous_loss + MISS_SLACK
        # or a tactic was the only good move. Not taking back is no missed tactic.
        chance = chess.Move.from_uci(lines[0]["pv"][0])
        tactic = critical and best >= HOLDS and not takes_back(chance) and (
            board.is_capture(chance) or board.gives_check(chance) or is_threat(board, chance) or bool(given_up(board, chance)))
        if slipped or tactic:
            return result("miss")
    if label in ("good", "inaccuracy") and now >= TRICKY_FROM and len(after["lines"]) > 1:
        answer, other = (win_chance(_score(line), level) for line in after["lines"][:2])
        # No trap if the one good answer is simply to take the piece that moved.
        taken = after["lines"][0]["pv"][0][2:4] == chess.square_name(move.to_square)
        if answer - other >= TRICKY_GAP and not taken and (given_up(board, move) or is_threat(board, move)):
            return result("tricky")
    return result(label)
