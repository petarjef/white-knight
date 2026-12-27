"""From engine scores to winning chances, and from winning chances to accuracy."""
from __future__ import annotations

import math

# Slope of the winning-chance curve, the published Lichess fit on real games.
WIN_SLOPE = 0.00368208
CP_LIMIT = 1000


# That fit is on players around 2300. The same lead wins less often in weaker hands: on the results of 590
# public games the slope came out near 0.0015 below 600, 0.0021 from 600 to 1200 and 0.0031 from 1600 up.
# The line below stays a little above that for beginners, where it matched Chess.com's labels better.
FULL_SLOPE_FROM = 2300
SLOPE_AT_ZERO = 0.525  # share of WIN_SLOPE left at rating 0


def win_chance(score: dict, rating: int | None = None) -> float:
    """Expected points (0 to 1) for the side the score belongs to, for a player of this rating if given."""
    if "mate" in score:
        return 1.0 if score["mate"] > 0 else 0.0
    cp = max(-CP_LIMIT, min(CP_LIMIT, score["cp"]))
    share = 1.0 if rating is None else SLOPE_AT_ZERO + (1 - SLOPE_AT_ZERO) * min(1.0, rating / FULL_SLOPE_FROM)
    return 1 / (1 + math.exp(-WIN_SLOPE * share * cp))


def flip(score: dict) -> dict:
    """The same score seen by the other side. Checkmate on the board is mate 0 for the loser."""
    if "mate" in score:
        return {"mate": -score["mate"] if score["mate"] else 1}
    return {"cp": -score["cp"]}


# Accuracy is fitted to the figures Chess.com publishes with its games: 546 public games, 1092 figures,
# Stockfish 19 at depth 16. On games left out of the fit it lands 3.0 points from Chess.com's number on
# average, and within 2 points on 45 in 100. Most of what is left moves both players of a game together
# and follows nothing in the game, the players or the date.
GENTLE = (0.0015, 0.10)  # slope of the chance curve, and how fast a move's worth falls with lost chances
STEEP = (WIN_SLOPE, 0.03)
WORTH_GENTLE, WORTH_STEEP, ACCURACY_OFFSET = 100.47, 99.66, -99.78
FORCED = -42.87  # a move with no alternative earns less
# Not playing the engine's choice costs extra where the game is already going one way.
LOOSE_WHEN_MATING, LOOSE_WHEN_WINNING, LOOSE_WHEN_MATED = -17.52, -9.76, -22.79


def _worth(before: dict, after: dict, shape: tuple[float, float]) -> float:
    slope, decay = shape

    def chance(score: dict) -> float:
        if "mate" in score:
            return 100.0 if score["mate"] > 0 else 0.0
        return 100 / (1 + math.exp(-slope * score["cp"]))

    return math.exp(-decay * max(0.0, chance(before) - chance(after)))


def accuracy(moves: list[tuple[dict, dict, bool, bool]]) -> float | None:
    """Accuracy (0 to 100) of one player.

    Each move is (score before, score after, played the engine's choice, had no other move), both
    scores from the mover's side.
    """
    if not moves:
        return None
    if all(top for _, _, top, _ in moves):
        return 100.0
    total = 0.0
    for before, after, top, forced in moves:
        total += FORCED * forced
        if top:
            total += WORTH_GENTLE + WORTH_STEEP
            continue
        total += WORTH_GENTLE * _worth(before, after, GENTLE) + WORTH_STEEP * _worth(before, after, STEEP)
        if "mate" in before:
            total += LOOSE_WHEN_MATING if before["mate"] > 0 else LOOSE_WHEN_MATED
        elif 150 < before["cp"] <= 500:
            total += LOOSE_WHEN_WINNING
    return round(max(0.0, min(100.0, total / len(moves) + ACCURACY_OFFSET)), 1)


# What Chess.com shows as the game rating moves up or down from the player's own rating. Its formula is
# not public. The usual accuracy at each rating comes from the games above; the other two numbers
# are set on one reviewed game, so treat the result as a rough guess.
USUAL_ACCURACY = (65.0, 0.00668)  # at rating 0, and per rating point
RATING_PER_POINT = 38
RATING_FOR_RESULT = 90


def estimated_rating(rating: int | None, played: float | None, moves: int, result: int) -> int | None:
    """The strength one game was played at. `result` is 1 for a win, 0 for a draw, -1 for a loss."""
    if not rating or played is None:
        return None
    above = played - (USUAL_ACCURACY[0] + USUAL_ACCURACY[1] * rating)
    trust = moves / (moves + 10)  # a handful of moves says little
    guess = rating + trust * (RATING_PER_POINT * above + RATING_FOR_RESULT * result)
    return int(max(100, min(3200, 50 * round(guess / 50))))
