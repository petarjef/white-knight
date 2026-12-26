"""Start a packaged app the way a user would and check that it answers and can analyse.

    python packaging/try_app.py "dist/White Knight/White Knight.exe"
"""
import json
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request

URL = "http://127.0.0.1:51973"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def ask(path, data=None):
    request = urllib.request.Request(URL + path, None if data is None else json.dumps(data).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode()


def check(command):
    log = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
    app = subprocess.Popen(command, stdout=log, stderr=log)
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
        result = json.loads(ask("/api/analyse", {"jobs": [[START, 2]], "depth": 12}).splitlines()[0])
        assert result.get("eval", {}).get("lines"), result
        assert "ok" in json.loads(ask("/api/core/position", {"fen": START}))
        time.sleep(4)
        assert app.poll() is None, "The window did not stay open"
    except Exception:
        log.seek(0)
        said = f"{command[1:]} {traceback.format_exc()[-500:]} The app said: {log.read()[-900:]}"
        print("::error::" + said.replace("\n", " | "))
        sys.exit(1)
    finally:
        app.kill()
        app.wait(20)


check([sys.argv[1], "--serve"])
time.sleep(1)
check([sys.argv[1]])
print("The packaged app works, with and without its window.")
