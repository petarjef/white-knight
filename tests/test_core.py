import json

import chess
import pytest

from whiteknight.core import games, review
from whiteknight.core.classify import judge, position_eval
from whiteknight.core.scoring import accuracy, flip, win_chance, estimated_rating
from whiteknight.core.tactics import capture_gain, given_up, won_back


def line(uci, cp=None, mate=None):
    return ({"cp": cp} if mate is None else {"mate": mate}) | {"pv": [uci]}


GREEK = "r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 1"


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
    # The same lead is worth less in weaker hands, and a mate is a mate for everyone.
    chances = [win_chance({"cp": 300}, rating) for rating in (0, 800, 1500, 2300, 2800)]
    assert chances == sorted(chances) and chances[0] < chances[1] < chances[3] == chances[4] == win_chance({"cp": 300})
    assert win_chance({"mate": 3}, 800) == 1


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
    assert given_up(greek, chess.Move.from_uci("d3h7")) == [chess.H7]
    assert not given_up(greek, chess.Move.from_uci("e1g1"))
    trade = chess.Board("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1")
    assert not given_up(trade, chess.Move.from_uci("d1d5"))


def test_loss_bands():
    fen = "r1bqkb1r/pppp1ppp/2n2n2/4p3/4P3/P1N2N2/1PPP1PPP/R1BQKB1R b KQkq - 0 9"
    before = [line("f8c5", 40), line("d7d5", 35)]
    expected = {40: "excellent", 20: "excellent", 5: "good", 0: "good", -10: "good", -60: "inaccuracy", -120: "mistake", -300: "blunder"}
    for cp, name in expected.items():
        assert label(fen, "h7h5", before, [line("d2d4", -cp)]) == name, cp
    assert label(fen, "f8c5", before, [line("d2d4", -30)]) == "best"
    # The same loss costs a beginner fewer expected points.
    assert label(fen, "h7h5", before, [line("d2d4", 250)], rating=800) == "mistake"
    assert label(fen, "h7h5", before, [line("d2d4", 250)], rating=2300) == "blunder"


def test_book_brilliant_great_and_miss():
    assert label(chess.STARTING_FEN, "e2e4", [line("d2d4", 30), line("e2e4", 28)], [line("e7e5", -28)]) == "book"
    greek = "r1bq1rk1/pppn1ppp/4p3/3pP3/1b1P4/2NB1N2/PPP2PPP/R1BQK2R w KQ - 0 1"
    assert label(greek, "d3h7", [line("d3h7", 300), line("e1g1", 60)], [line("g8h7", -300)]) == "brilliant"
    assert label(greek, "e1g1", [line("e1g1", 60), line("a2a3", -200)], [line("c7c5", -60)]) == "great"
    assert label(greek, "h2h4", [line("d3h7", 400), line("e1g1", 60)], [line("c7c5", 0)], previous_loss=0.3) == "miss"
    # Without a slip to punish: the only good move was a tactic, or it was a quiet one.
    assert label(greek, "h2h4", [line("d3h7", 400), line("e1g1", 60)], [line("c7c5", 0)]) == "miss"
    assert label(greek, "h2h4", [line("e1g1", 400), line("a2a3", 60)], [line("c7c5", 0)]) == "blunder"
    # From a worse position there was no chance to miss.
    assert label(greek, "h2h4", [line("d3h7", -150), line("e1g1", -400)], [line("c7c5", 700)]) == "blunder"


def test_great_needs_a_critical_moment():
    # The second-best move wins as well, or even the best one leaves you lost.
    assert label(GREEK, "e1g1", [line("e1g1", 900), line("a2a3", 500)], [line("c7c5", -900)]) == "best"
    assert label(GREEK, "e1g1", [line("e1g1", -500), line("a2a3", -900)], [line("c7c5", 500)]) == "best"
    # You were winning before the opponent's move too, unless that move is what gave it to you.
    winning = [line("e1g1", 400), line("a2a3", -900)], [line("c7c5", -400)]
    assert label(GREEK, "e1g1", *winning) == "best" and label(GREEK, "e1g1", *winning, previous_loss=0.3) == "great"


def test_labels_chess_com_gave_in_a_game_of_two_800s():
    # 33.Rxb7 Kxb7 34.Qb3+: the rook was given up for a perpetual check that White then missed.
    fen = "2kr4/1p4p1/2pp1b2/4p1p1/3qP3/1R6/P1Q3PP/1KR5 w - - 0 33"
    assert label(fen, "b3b7", [line("b3b2", 19)], [line("c8b7", 0)], rating=764) == "brilliant"
    fen = "3r4/1k4p1/2pp1b2/4p1p1/3qP3/8/P1Q3PP/1KR5 w - - 0 34"
    before, after = [line("c2c6", 0), line("a2a4", -719)], [line("d4b6", 773)]
    captured = chess.Move.from_uci("c8b7")
    assert label(fen, "c2b3", before, after, rating=764, previous_move=captured, previous_captured=5) == "miss"
    # 16.fxe5: a piece was just lost on g5, so taking one on e5 is not an ordinary free capture.
    fen = "2kr1b1r/pppq1pp1/3p4/4n1p1/4PPn1/1B6/PB2Q1PP/2KR3R w - - 0 16"
    before = [line("f4e5", -212), line("f4g5", -507)]
    captured = chess.Move.from_uci("h6g5")
    assert label(fen, "f4e5", before, [line("d7c6", 220)], rating=764, previous_move=captured, previous_captured=3) == "great"


def test_labels_chess_com_gave_in_six_other_games():
    # 9.gxf3 after 8...Nxf3+??: taking back is great when the slip has just turned the game,
    fen = "r1b1kbnr/pppp1ppp/8/6q1/4P3/1B3n2/PB2NPPP/RN1QK1R1 w Qkq - 7 9"
    before, slip = [line("g2f3", 705), line("e1f1", -324)], chess.Move.from_uci("e5f3")
    assert label(fen, "g2f3", before, [line("g5h5", -695)], previous_loss=0.51, rating=799, previous_move=slip) == "great"
    # but 9.Qxh8+, a free rook, is not.
    fen = "r1bqk2r/2p2pQp/p1p2n2/2b1p3/8/1P2P3/P1PP1PPP/RN2K1NR w KQkq - 0 9"
    before, taken = [line("g7h8", 405), line("g7g5", -562)], chess.Move.from_uci("d6e5")
    assert label(fen, "g7h8", before, [line("c5f8", -359)], rating=1013, previous_move=taken, previous_captured=3) == "best"


def test_a_lost_position_can_still_be_made_worse():
    # 12.Bb3 leaves the queen on e6 to a bishop. 43...Kf5 walks into mate in three.
    fen = "1k1r1b1r/ppq1n1pp/3pQ3/4n3/2B5/4P3/PPb2PPP/R1B1K1NR w KQ - 3 12"
    best = {"cp": -688, "pv": ["c4e2", "c2e4", "g1f3", "e4d5", "e6h3", "d5c4"]}
    reply = {"cp": 943, "pv": ["c2f5", "g1f3", "f5e6", "b3e6", "d6d5", "f3e5"]}
    assert label(fen, "c4b3", [best], [reply], rating=799) == "mistake"
    assert label(fen, "c4b3", [best], [reply | {"cp": 750}], rating=799) == "excellent"
    fen = "8/ppN4R/5k2/8/8/5P1p/P7/1K4R1 b - - 1 43"
    assert label(fen, "f6f5", [line("f6e5", -1122)], [line("h7f7", mate=3)], rating=805) == "mistake"
    assert label(fen, "f6f5", [line("f6e5", -1122)], [line("h7f7", mate=10)], rating=805) == "excellent"
    assert label(fen, "f6f5", [line("f6e5", mate=-4)], [line("h7f7", mate=3)], rating=805) == "excellent"


def test_a_queen_lost_a_few_moves_later_is_still_a_mistake():
    # 15...Qf7 loses the queen to a discovered attack, but only on the eighth half-move of the engine's line.
    fen = "2kr1b1Q/pppbq2p/3p2pn/3N4/2B1P3/6N1/P4PPP/1R3RK1 b - - 5 15"
    best = {"cp": -746, "pv": "e7g7 h8g7 f8g7 c4a6 d7c6 d5e7 c8d7 e7c6 b7c6 a6c4 g7e5".split()}
    reply = {"cp": 1125, "pv": "b1b7 d7c6 b7c7 f7c7 c4a6 c6b7 d5c7 h6f7 h8c3 b7a6 f1c1 f7e5".split()}
    assert label(fen, "e7f7", [best], [reply], rating=771) == "mistake"
    assert label(fen, "e7f7", [best], [reply | {"pv": reply["pv"][:6]}], rating=771) == "inaccuracy"


def test_finding_a_mate_the_engine_had_not_seen_is_best():
    fen = "4r3/2k1b2p/1p1p2p1/p1p5/P3P3/6NQ/5PPP/1RR3K1 w - - 3 26"
    before = {"depth": 20, "lines": [{"cp": 1617, "pv": ["h3h7", "b6b5", "h7g6"]}]}
    after = {"depth": 20, "lines": [{"mate": -7, "pv": ["e7d8", "c1b1", "d6d5"]}]}
    move = review.judge_move(fen, "b1b6", before, after, ratings={"white": 776, "black": 771})
    assert move["label"] == "best"
    assert move["best"] == {"uci": "b1b6", "san": "Rxb6", "line": ["Rxb6", "Bd8", "Rcb1", "d5"]}
    other = review.judge_move(fen, "b1b6", before, {"depth": 20, "lines": [{"cp": -1600, "pv": ["e7d8"]}]})
    assert other["label"] == "excellent" and other["best"]["san"] == "Qxh7"


def test_letting_a_short_mate_go_is_a_miss():
    fen = "6k1/5ppp/8/8/8/8/8/RR4K1 w - - 0 1"
    assert label(fen, "a1a2", [line("b1b8", mate=1)], [line("h7h6", -600)]) == "miss"
    assert label(fen, "a1a2", [line("b1b8", mate=3)], [line("h7h6", mate=-6)]) == "miss"
    assert label(fen, "a1a2", [line("b1b8", mate=3)], [line("h7h6", mate=-5)]) == "excellent"
    assert label(fen, "a1a2", [line("b1b8", mate=9)], [line("h7h6", -600)]) == "inaccuracy"
    assert label(fen, "a1a2", [line("b1b8", mate=1)], [line("h7h6", 300)]) == "blunder"


def test_a_recapture_is_not_great():
    fen = "4k3/8/8/3r4/8/8/3P4/3RK3 b - - 0 1"
    board = chess.Board(fen)
    captured = chess.Move.from_uci("d5d2")
    board.push(captured)
    args = ([line("d1d2", 500), line("e1f1", -500)], [line("e8e7", -500)])
    assert label(board.fen(), "d1d2", *args, previous_move=captured, previous_captured=1) == "best"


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


def test_brilliant_is_an_offer_among_the_best_moves_of_an_open_game():
    after = [line("g8h7", -300)]
    assert label(GREEK, "d3h7", [line("d3h7", 300), line("e1g1", 290)], after) == "brilliant"
    assert label(GREEK, "d3h7", [line("e1g1", 302), line("d3h7", 300)], after) == "brilliant"
    assert label(GREEK, "d3h7", [line("e1g1", 370)], after) == "good"
    assert label(GREEK, "d3h7", [line("d3h7", 1000), line("e1g1", 800)], [line("g8h7", -1000)]) == "best"
    assert label(GREEK, "d3h7", [line("d3h7", -50), line("e1g1", -90)], [line("g8h7", 50)]) == "best"


def test_a_trap_may_cost_a_weaker_player_a_little_more():
    # 16...Bf3 was brilliant on Chess.com. Simpler moves won too, but 17.gxf3 Nxf3+ costs White the queen.
    fen = "r2q1rk1/ppp3p1/3p3p/4p1P1/2PnP1b1/4N3/PPPQ2P1/R3K2R b KQ - 2 16"
    assert given_up(chess.Board(fen), chess.Move.from_uci("g4f3")) == [chess.F3]
    before = [line("d8g5", 861)]
    assert label(fen, "g4f3", before, [line("e3f5", -654)], rating=768) == "brilliant"
    assert label(fen, "g4f3", before, [line("e3f5", -654)], rating=2000) != "brilliant"
    # Had taking the bishop been the best answer, it would only have been given away.
    assert label(fen, "g4f3", before, [line("g2f3", -654)], rating=768) == "inaccuracy"
    assert label(fen, "g4f3", [line("d8g5", 950)], [line("e3f5", -760)], rating=768) != "brilliant"


def test_sacrifices_chess_com_did_not_call_brilliant():
    # 35...Rxe6 fxe6 and 30.Qexc4 Nxc4 31.Rxe7: simply taken, in games that were won already.
    fen = "5k2/p3r1pp/1p2Bn2/4pP2/5q2/2PQ4/4K1PP/8 b - - 7 35"
    assert label(fen, "e7e6", [line("f4h2", 850)], [line("f5e6", -808)], rating=784) == "excellent"
    fen = "2Q5/r3q1kp/p4ppb/4np2/2p5/7P/P3QPP1/1N2RK1R w - - 0 30"
    assert label(fen, "e2c4", [line("h3h4", 889)], [line("e5c4", -896)], rating=768) == "excellent"
    # 6...Nf6: in check, with the knight attacked, Black loses a piece whatever they play.
    fen = "r1bq1b1r/pppp1kpp/2n5/4P3/4n3/5Q2/PPP2PPP/RNB1K1NR b KQ - 1 6"
    before = [line("e4f6", 19), line("f7e8", -119)]
    assert label(fen, "e4f6", before, [line("e5f6", -45)], previous_loss=0.05, rating=786) == "great"
    # 25.Kd2 steps out of check and leaves the rook, which was lost with any move but a worse one.
    fen = "1k3b1r/p7/1p1N3p/1P3pp1/8/3Q2P1/P3PP1P/2r1K2R w K - 1 25"
    assert label(fen, "e1d2", [line("e1d2", 687), line("d3d1", 200)], [line("c1h1", -687)], rating=783) == "best"
    # 23...Rxg2+ gives a rook where a bishop's worth was lost anyway, and it mates.
    fen = "4r2k/pp5p/2p2q2/2Pp1p2/PP2n1r1/4PP2/4N1P1/2RQ1RK1 b - - 0 23"
    assert label(fen, "g4g2", [line("g4g2", mate=4), line("g4h4", 0)], [line("g1h1", mate=-3)], rating=2363) == "brilliant"
    # One move earlier the bishop had better squares, so 5.Bxf7+ gave it up.
    fen = "r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/8/PPP2PPP/RNBQK1NR w KQkq - 2 5"
    assert label(fen, "c4f7", [line("c4f7", 117)], [line("e8f7", -117)], rating=783) == "brilliant"


def test_a_costly_stalemate_is_judged_without_an_engine_line():
    fen = "7k/8/8/8/8/6q1/8/7K b - - 0 1"
    assert label(fen, "g3f2", [line("g3f3", 40)], [], rating=768) == "good"


def test_leaving_a_piece_hanging_is_brilliant_only_when_nothing_else_works():
    # Chess.com does not call this castling brilliant: 10...d6 was about as good, and the knight stays pinned.
    fen = "r1bqk2r/pppp1p1p/6p1/3P4/3bn3/5P2/PPP1Q1PP/R1B1KB1R b KQkq - 0 10"
    after = [line("f3e4", -167)]
    assert label(fen, "e8g8", [line("e8g8", 167), line("d7d6", 130)], after, rating=200) == "best"
    # A stronger player needs a bigger difference.
    assert label(fen, "e8g8", [line("e8g8", 167), line("d7d6", 83)], after, rating=800) == "brilliant"
    assert label(fen, "e8g8", [line("e8g8", 167), line("d7d6", 83)], after, rating=2400) == "best"
    # A queen given up and won back at once is routine for a strong player.
    fen, moves = "3qk3/8/8/3r4/8/2N5/8/3QK3 w - - 0 1", ["d1d5", "d8d5", "c3d5"]
    assert not won_back(chess.Board(fen), moves, 0) and won_back(chess.Board(fen), moves, 1)


def test_tricky_is_a_slightly_worse_threat_with_one_good_answer():
    fen = "r3k3/8/8/1N6/8/8/8/4K2R w - - 0 1"
    before = [line("h1h8", 100), line("b5c7", 60)]
    assert label(fen, "b5c7", before, [line("e8d7", -60), line("e8f7", -300)]) == "tricky"
    assert label(fen, "b5c7", before, [line("e8d7", -60), line("e8f7", -70)]) == "good"
    assert label(fen, "b5c3", before, [line("e8d7", -60), line("e8f7", -300)]) == "good"
    # A sacrifice is a trap when taking is wrong, not when taking is the answer.
    before = [line("e1g1", 330)]
    assert label(GREEK, "d3h7", before, [line("g8h8", -260), line("g8h7", -700)]) == "tricky"
    assert label(GREEK, "d3h7", before, [line("g8h7", -260), line("g8h8", -700)]) == "good"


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
