"""From engine scores to winning chances, and from winning chances to accuracy."""
from __future__ import annotations

import math

# Slope of the winning-chance curve, the published Lichess fit on real games.
WIN_SLOPE = 0.00368208
CP_LIMIT = 1000


def win_chance(score: dict) -> float:
    """Expected points (0 to 1) for the side the score belongs to."""
    if "mate" in score:
        return 1.0 if score["mate"] > 0 else 0.0
    cp = max(-CP_LIMIT, min(CP_LIMIT, score["cp"]))
    return 1 / (1 + math.exp(-WIN_SLOPE * cp))


def flip(score: dict) -> dict:
    """The same score seen by the other side. Checkmate on the board is mate 0 for the loser."""
    if "mate" in score:
        return {"mate": -score["mate"] if score["mate"] else 1}
    return {"cp": -score["cp"]}


# Accuracy is fitted to the figures Chess.com publishes with its games: 126 public games, players
# rated 100 to 3100, Stockfish 19 at depth 14. On games left out of the fit it lands 4.2 points
# from Chess.com's number on average; the Lichess formula lands 7.4 away on the same games.
ACCURACY_SLOPE = 0.0015
ACCURACY_DECAY = 0.10
ACCURACY_SCALE = 163.45
ACCURACY_OFFSET = -66.51


def _accuracy_chance(score: dict) -> float:
    cp = score["cp"] if "cp" in score else CP_LIMIT if score["mate"] > 0 else -CP_LIMIT
    cp = max(-CP_LIMIT, min(CP_LIMIT, cp))
    return 100 / (1 + math.exp(-ACCURACY_SLOPE * cp))


def accuracy(moves: list[tuple[dict, dict, bool]]) -> float | None:
    """Accuracy (0 to 100) of one player.

    Each move is (score before, score after, played the engine's choice), both scores from the
    mover's side.
    """
    if not moves:
        return None
    if all(top for *_, top in moves):
        return 100.0
    kept = 0.0
    for before, after, top in moves:
        loss = 0.0 if top else max(0.0, _accuracy_chance(before) - _accuracy_chance(after))
        kept += math.exp(-ACCURACY_DECAY * loss)
    return round(max(0.0, min(100.0, ACCURACY_SCALE * kept / len(moves) + ACCURACY_OFFSET)), 1)


# What Chess.com shows as the game rating moves up or down from the player's own rating. Its formula is
# not public. The usual accuracy at each rating comes from the 126 games above; the other two numbers
# are set on one reviewed game, so treat the result as a rough guess.
USUAL_ACCURACY = (66.7, 0.00531)  # at rating 0, and per rating point
RATING_PER_POINT = 40
RATING_FOR_RESULT = 70


def estimated_rating(rating: int | None, played: float | None, moves: int, result: int) -> int | None:
    """The strength one game was played at. `result` is 1 for a win, 0 for a draw, -1 for a loss."""
    if not rating or played is None:
        return None
    above = played - (USUAL_ACCURACY[0] + USUAL_ACCURACY[1] * rating)
    trust = moves / (moves + 10)  # a handful of moves says little
    guess = rating + trust * (RATING_PER_POINT * above + RATING_FOR_RESULT * result)
    return int(max(100, min(3200, 50 * round(guess / 50))))
