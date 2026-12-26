import http.client
import json
import threading

import pytest

from whiteknight.engine import EngineError, parse_info
from whiteknight.server import App


class FakePool:
    def analyse_many(self, jobs, limit, on_done=None, cancelled=None):
        assert limit == "depth 12 nodes 300000"
        for index, (_, lines) in enumerate(jobs):
            assert lines == 2
            on_done(index, {"depth": 12, "lines": []})

    def close(self):
        pass


class NoPool(FakePool):
    def analyse_many(self, *_args, **_kwargs):
        raise EngineError("Stockfish stopped unexpectedly.")


@pytest.fixture
def ask(request):
    app = App(port=0, pool=getattr(request, "param", FakePool)())
    threading.Thread(target=app.serve_forever, daemon=True).start()
    port = app.server_address[1]

    def send(method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        base = {"Content-Type": "application/json"} if body is not None else {}
        connection.request(method, path, json.dumps(body) if body is not None else None, base | (headers or {}))
        response = connection.getresponse()
        return response.status, response.read()

    yield send
    app.shutdown()
    app.server_close()


def test_serves_the_page_and_marks_it_as_the_desktop_app(ask):
    assert b"White Knight" in ask("GET", "/")[1]
    assert b"desktop" in ask("GET", "/js/runtime.js")[1]


def test_never_serves_files_outside_the_web_folder(ask):
    for path in ("/../pyproject.toml", "/..%2fpyproject.toml", "/assets/../../LICENSE", "/C:/Windows/win.ini"):
        assert ask("GET", path)[0] == 404


def test_refuses_other_sites(ask):
    assert ask("GET", "/", headers={"Host": "evil.example"})[0] == 403
    assert ask("POST", "/api/core/position", {"fen": "x"}, {"Origin": "https://evil.example"})[0] == 403
    assert ask("POST", "/api/core/position", {"fen": "x"}, {"Content-Type": "text/plain"})[0] == 403


def test_core_and_analysis_endpoints(ask):
    fen = "8/P6k/8/8/8/8/8/4K3 w - - 0 1"
    status, body = ask("POST", "/api/core/position", {"fen": fen})
    assert status == 200 and json.loads(body)["ok"]["promotions"] == ["a7a8"]
    assert ask("POST", "/api/core/nothing", {})[0] == 404
    lines = ask("POST", "/api/analyse", {"jobs": [[fen, 2], [fen, 2]], "depth": 12})[1].splitlines()
    assert [json.loads(line)["index"] for line in lines] == [0, 1]
    assert ask("POST", "/api/analyse", {"jobs": [[fen, 2]], "depth": 99})[0] == 400


@pytest.mark.parametrize("ask", [NoPool], indirect=True)
def test_engine_problems_reach_the_page(ask):
    body = ask("POST", "/api/analyse", {"jobs": [["x", 2]], "depth": 12})[1]
    assert json.loads(body) == {"error": "Stockfish stopped unexpectedly."}


def test_engine_output():
    line = "info depth 12 seldepth 18 multipv 2 score mate -3 nodes 1 nps 1 time 1 pv e2e4 e7e5"
    assert parse_info(line) == (2, 12, {"mate": -3, "pv": ["e2e4", "e7e5"]})
    assert parse_info("info depth 12 multipv 1 score cp 20 lowerbound nodes 1 pv e2e4") is None
    assert parse_info("info string hello") is None


def test_a_second_copy_picks_another_port():
    first = App(port=0, pool=FakePool())
    second = App(port=first.server_address[1], pool=FakePool())
    assert first.url != second.url
    first.server_close()
    second.server_close()
