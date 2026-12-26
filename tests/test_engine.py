import pytest

from whiteknight.engine import Engine, EngineError, find_engine, search_limit

FENS = ["r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
        "r1bqkbnr/1ppp1ppp/p1n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 0 4"]


def test_a_position_gets_the_same_answer_whatever_came_before():
    try:
        engine = Engine(find_engine())
    except EngineError:
        pytest.skip("Stockfish is not here")
    try:
        forward = [engine.analyse(fen, search_limit(12)) for fen in FENS]
        backward = [engine.analyse(fen, search_limit(12)) for fen in reversed(FENS)]
    finally:
        engine.close()
    assert forward == backward[::-1]
