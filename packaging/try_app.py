"""Start a packaged app the way a user would and check that it answers and can analyse.

    python packaging/try_app.py "dist/White Knight/White Knight.exe"
"""
import json
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:51973"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def ask(path, data=None):
    request = urllib.request.Request(URL + path, None if data is None else json.dumps(data).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode()


def check(command):
    app = subprocess.Popen(command)
    try:
        for _ in range(60):
            assert app.poll() is None, f"The app closed by itself with code {app.returncode}"
            try:
                page = ask("/")
                break
            except OSError:
                time.sleep(1)
        else:
            raise AssertionError("The app never answered")
        assert "White Knight" in page
        result = json.loads(ask("/api/analyse", {"fens": [START], "depth": 12}).splitlines()[0])
        assert result["eval"]["lines"], result
        assert "ok" in json.loads(ask("/api/core/position", {"fen": START}))
        time.sleep(4)
        assert app.poll() is None, "The window did not stay open"
    finally:
        app.terminate()
        app.wait(20)


check([sys.argv[1], "--serve"])
time.sleep(1)
check([sys.argv[1]])
print("The packaged app works, with and without its window.")
