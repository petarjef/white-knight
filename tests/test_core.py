import json

import chess
import pytest

from whiteknight.core import games, review
from whiteknight.core.classify import judge, position_eval
from whiteknight.core.scoring import accuracy, flip, win_chance, estimated_rating
from whiteknight.core.tactics import capture_gain, is_sacrifice, won_back


def line(uci, cp=None, mate=None):
    return ({"cp": cp} if mate is None else {"mate": mate}) | {"pv": [uci]}


def label(fen, uci, before, after, **extra):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    follow = board.copy()
    follow.push(move)
    return judge(board, move, position_eval(board, {"lines": before}),
                 position_eval(follow, {"lines": after}), **extra)["label"]


def test_win_chance_is_symmetric_and_mate_is_certain():
    assert win_chance({"cp": 0}) == 0.5
    assert win_chance({"cp": 150}) + win_chance({"cp": -150}) == pytest.approx(1)
    assert win_chance({"mate": 3}) == 1 and win_chance({"mate": -3}) == 0 and win_chance({"mate": 0}) == 0
    assert flip({"mate": 0}) == {"mate": 1}


def test_accuracy_range():
    assert accuracy([]) is None
    assert accuracy([({"cp": 20}, {"cp": 20}, True, False)] * 5) == 100
    good = accuracy([({"cp": 20}, {"cp": 10}, False, False)] * 20)
    bad = accuracy([({"cp": 20}, {"cp": -400}, False, False)] * 20)
    assert 0 <= bad < 50 < 90 < good <= 100
    # A forced move earns less than a chosen one, and a worse move never earns more.
    rest = [({"cp": 20}, {"cp": -60}, False, False)] * 20
    assert accuracy(rest + [({"cp": 0}, {"cp": 0}, True, True)]) < accuracy(rest + [({"cp": 0}, {"cp": 0}, True, False)])
    for before in ({"cp": 0}, {"cp": 300}, {"mate": 4}, {"mate": -4}):
        after = [before, {"cp": -50}, {"cp": -300}, {"mate": -3}]
        falls = [accuracy(rest + [(before, score, i == 0, False)]) for i, score in enumerate(after)]
        assert before == {"mate": -4} or falls == sorted(falls, reverse=True)


def test_capture_gain_counts_recaptures_and_pins():
    assert capture_gain(chess.Board("4k3/8/8/3r4/8/8/8/3RK3 w - - 0 1"), chess.D5) == 5
    assert capture_gain(chess.Board("3rk3/8/8/3r4/8/8/8/3QK3 w - - 0 1"), chess.D5) == 0
    # The pawn guarding c5 is pinned to its king, so the knight is free.
    assert capture_gain(chess.Board("8/8/k2p3R/2n5/8/8/8/2R1K3 w - - 0 1"), chess.C5) == 3


def test_sacrifice():
    greek = chess.Board("r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 1")
    assert is_sacrifice(greek, chess.Move.from_uci("d3h7"))
    assert not is_sacrifice(greek, chess.Move.from_uci("e1g1"))
    trade = chess.Board("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1")
    assert not is_sacrifice(trade, chess.Move.from_uci("d1d5"))


def test_loss_bands():
    fen = "r1bqkb1r/pppp1ppp/2n2n2/4p3/4P3/P1N2N2/1PPP1PPP/R1BQKB1R b KQkq - 0 9"
    before = [line("f8c5", 40), line("d7d5", 35)]
    expected = {40: "excellent", 20: "excellent", 0: "good", -60: "inaccuracy", -120: "mistake", -300: "blunder"}
    for cp, name in expected.items():
        assert label(fen, "h7h5", before, [line("d2d4", -cp)]) == name, cp
    assert label(fen, "f8c5", before, [line("d2d4", -30)]) == "best"


def test_book_brilliant_great_and_miss():
    assert label(chess.STARTING_FEN, "e2e4", [line("d2d4", 30), line("e2e4", 28)], [line("e7e5", -28)]) == "book"
    greek = "r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 1"
    assert label(greek, "d3h7", [line("d3h7", 300), line("e1g1", 60)], [line("g8h7", -300)]) == "brilliant"
    assert label(greek, "e1g1", [line("e1g1", 60), line("a2a3", -200)], [line("c7c5", -60)]) == "great"
    assert label(greek, "h2h4", [line("d3h7", 400), line("e1g1", 60)], [line("c7c5", 0)], previous_loss=0.3) == "miss"
    assert label(greek, "h2h4", [line("d3h7", 400), line("e1g1", 60)], [line("c7c5", 0)]) == "blunder"


def test_a_recapture_is_not_great():
    fen = "4k3/8/8/3r4/8/8/3P4/3RK3 b - - 0 1"
    board = chess.Board(fen)
    captured = chess.Move.from_uci("d5d2")
    board.push(captured)
    args = ([line("d1d2", 500), line("e1f1", -500)], [line("e8e7", -500)])
    assert label(board.fen(), "d1d2", *args, previous_move=captured, previous_captured=True) == "best"


def test_checkmate_is_best_even_when_the_engine_preferred_another_mate():
    fen = "6k1/5ppp/8/8/8/8/8/RR4K1 w - - 0 1"
    assert label(fen, "a1a8", [line("b1b8", mate=1), line("a1a8", mate=1)], []) == "best"


PGN = '[White "a"]\n[Black "b"]\n[Result "0-1"]\n\n1. f3 {[%clk 0:09:58]} e5 2. g4 Qh4# 0-1'
EVALS = [{"lines": [line("e2e4", 30), line("d2d4", 28)]}, {"lines": [line("e7e5", 40), line("d7d5", 35)]},
         {"lines": [line("e2e4", -60), line("d2d4", -70)]}, {"lines": [line("d8h4", mate=1), line("d7d5", 90)]},
         {"lines": []}]


def test_review_of_a_whole_game():
    assert len(review.prepare(PGN)["fens"]) == 5
    result = review.review(PGN, EVALS)
    assert [m["san"] for m in result["moves"]] == ["f3", "e5", "g4", "Qh4#"]
    assert result["moves"][0]["clock"] == 598
    assert result["moves"][2]["label"] == "blunder" and result["moves"][2]["best"]["san"] == "e4"
    assert result["moves"][3]["eval"] == {"white_win": 0.0, "text": "0-1", "lines": []}
    assert result["accuracy"]["black"] == 100 and result["accuracy"]["white"] < 80
    for color in ("white", "black"):
        assert sum(result["counts"][color].values()) == 2


def test_only_close_calls_skip_the_second_best_move():
    fens = review.prepare("1. f3 e5 2. g4 Qh4#")["fens"]
    looks = [[line("e2e4", 30), line("d2d4", 25)], [line("e7e5", 30), line("d7d5", -90)], [line("e2e4", 0)],
             [line("d8h4", mate=1), line("d7d5", 100)], []]
    evals = [{"depth": 12, "lines": lines} for lines in looks]
    assert len(fens) == len(evals)
    assert review.deeper("1. f3 e5 2. g4 Qh4#", evals) == [[0, 1], [1, 2], [2, 1], [3, 2]]


def test_trying_another_move():
    fen = review.prepare(PGN)["fens"][2]
    played = review.play(fen, "a2a4")
    assert played["san"] == "a4" and not played["capture"]
    verdict = review.judge_move(fen, "a2a4", EVALS[2], {"lines": [line("d7d5", 60)]})
    assert verdict["label"] == "excellent" and verdict["best"]["san"] == "e4"
    assert review.judge_move(fen, "e2e4", EVALS[2], {"lines": [line("d7d5", 60)]})["label"] == "book"
    with pytest.raises(review.ReviewError):
        review.play(fen, "e1e5")


def test_position_lists_moves_and_promotions():
    info = review.position("8/P6k/8/8/8/8/8/4K3 w - - 0 1")
    assert info["moves"]["a7"] == ["a8"] and info["promotions"] == ["a7a8"]
    assert review.position("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")["over"] == "stalemate"


def test_call_reports_readable_errors():
    assert json.loads(review.call("prepare", json.dumps({"pgn": ""}))) == {
        "error": "This game has no moves to review."}


def test_reading_both_sites():
    chesscom = {"rules": "chess", "url": "u", "uuid": "1", "pgn": "x", "time_control": "180+2", "end_time": 5,
                "time_class": "blitz", "white": {"username": "Me", "rating": 1200, "result": "resigned"},
                "black": {"username": "You", "rating": 1300, "result": "win"}}
    game, = games.parse("chesscom", "me ", [chesscom, chesscom | {"rules": "chess960"}])
    assert (game["color"], game["outcome"], game["reason"], game["clock"]) == ("white", "loss", "resignation", "3+2")
    lichess = {"id": "abc", "variant": "standard", "speed": "rapid", "lastMoveAt": 9000, "status": "mate",
               "winner": "black", "pgn": "x", "moves": "e4", "clock": {"initial": 600, "increment": 0},
               "players": {"white": {"aiLevel": 3}, "black": {"user": {"name": "Me"}, "rating": 1500}}}
    game, = games.parse("lichess", "me", [lichess])
    assert (game["white"]["name"], game["outcome"], game["clock"]) == ("Stockfish level 3", "win", "10 min")


GREEK = "r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 1"


def test_brilliant_needs_a_clearly_worse_alternative_and_an_open_game():
    after = [line("g8h7", -300)]
    assert label(GREEK, "d3h7", [line("d3h7", 300), line("e1g1", 290)], after) == "best"
    assert label(GREEK, "d3h7", [line("d3h7", 1000), line("e1g1", 700)], [line("g8h7", -1000)]) == "best"
    assert label(GREEK, "d3h7", [line("e1g1", 302), line("d3h7", 300)], after) == "excellent"


def test_a_stronger_player_needs_more_for_brilliant():
    close = [line("d3h7", 300), line("e1g1", 200)]
    assert label(GREEK, "d3h7", close, [line("g8h7", -300)], rating=800) == "brilliant"
    assert label(GREEK, "d3h7", close, [line("g8h7", -300)], rating=2400) == "best"
    # A queen given up and won back at once is routine for a strong player.
    fen, moves = "3qk3/8/8/3r4/8/2N5/8/3QK3 w - - 0 1", ["d1d5", "d8d5", "c3d5"]
    assert not won_back(chess.Board(fen), moves, 0) and won_back(chess.Board(fen), moves, 1)


def test_tricky_is_a_slightly_worse_threat_with_one_good_answer():
    fen = "r3k3/8/8/1N6/8/8/8/4K2R w - - 0 1"
    before = [line("h1h8", 100), line("b5c7", 60)]
    assert label(fen, "b5c7", before, [line("e8d7", -60), line("e8f7", -300)]) == "tricky"
    assert label(fen, "b5c7", before, [line("e8d7", -60), line("e8f7", -70)]) == "good"
    assert label(fen, "b5c3", before, [line("e8d7", -60), line("e8f7", -300)]) == "good"


def test_estimated_rating():
    # What Chess.com showed for one game: 1150 and 550.
    assert estimated_rating(724, 80.77, 68, 1) == 1150
    assert estimated_rating(200, 79.85, 67, -1) == 550
    assert estimated_rating(None, 80, 40, 1) is None
    assert abs(estimated_rating(1500, 100, 3, 1) - 1500) < 300  # three moves say little
    result = review.review('[WhiteElo "900"]\n[BlackElo "?"]\n' + PGN.lstrip(), EVALS)
    assert result["estimate"]["white"] < 900 and result["estimate"]["black"] is None


def test_reading_a_pasted_game():
    chesscom = """[Event "Live Chess"]
[White "Ann"]
[Black "Bob"]
[Result "1-0"]
[WhiteElo "1200"]

1. e4 {[%clk 0:10:00]} 1... e5 {[%clk 0:09:58]} 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0

[White "Someone"]

1. d4 d5 *
"""
    game = review.read_pgn(chesscom, "BOB ")
    assert (game["white"], game["black"]) == ({"name": "Ann", "rating": 1200}, {"name": "Bob", "rating": None})
    assert game["color"] == "black"
    assert len(review.prepare(game["pgn"])["fens"]) == 8
    # Only the moves, copied with blank lines between them.
    bare = review.read_pgn("1. e4 e5 2. Qh5 Nc6\n\n3. Bc4 Nf6\n\n4. Qxf7#")
    assert (bare["white"]["name"], bare["black"]["name"], bare["color"]) == ("White", "Black", "white")
    assert bare["id"] == game["id"]


@pytest.mark.parametrize("text, message", [
    ("https://www.chess.com/game/live/1", "not its link"),
    ("", "no game"),
    ("[White \"Ann\"]\n\n*", "no game"),
    ("1. e4 e5 2. Ke3 Nc6", "Move 2 "),
    ("1. e4 -- 2. d4 *", "Move "),
    ("[Variant \"Chess960\"]\n\n1. e4 e5 *", "standard chess"),
    ("[FEN \"nonsense\"]\n\n1. e4 e5 *", "Move 1 "),
])
def test_a_paste_that_is_not_a_game_is_explained(text, message):
    with pytest.raises(review.ReviewError, match=message):
        review.read_pgn(text)
