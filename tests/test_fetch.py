import json

import pytest

from whiteknight import fetch


def test_chesscom_keeps_going_back_until_there_are_twenty_of_one_speed(monkeypatch):
    def month(number, count):
        return {"games": [{"rules": "chess", "pgn": "x", "end_time": number * 1000 + i,
                           "time_class": ("rapid", "blitz")[i % 2]} for i in range(count)]}
    pages = {"archives": {"archives": ["m1", "m2", "m3"]}, "m3": month(3, 30), "m2": month(2, 20)}
    asked = []

    def answer(url, *_):
        asked.append(url)
        return json.dumps(pages[url.rsplit("/", 1)[-1]]).encode()

    monkeypatch.setattr(fetch, "_open", answer)
    games = fetch.latest("chesscom", " Me ", "blitz")
    assert len(games) == 20 and {g["time_class"] for g in games} == {"blitz"}
    assert games[0]["end_time"] == 3029 and "m1" not in asked
    assert {g["time_class"] for g in fetch.latest("chesscom", "me")} == {"rapid", "blitz"}


def test_lichess_is_asked_for_one_speed(monkeypatch):
    asked = []
    monkeypatch.setattr(fetch, "_open", lambda url, *_: asked.append(url) or b"")
    fetch.latest("lichess", "me", "bullet")
    assert "perfType=bullet%2CultraBullet&" in asked[0] + "&" and "max=20" in asked[0]


def test_unknown_speed():
    with pytest.raises(fetch.FetchError):
        fetch.latest("lichess", "me", "chess960")
