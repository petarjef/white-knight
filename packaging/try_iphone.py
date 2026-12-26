"""Use the built website the way an iPhone does, in Safari's engine with an iPhone's screen.

    pip install playwright && playwright install webkit
    python packaging/try_iphone.py
"""
import functools
import http.server
import sys
import threading
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parent.parent / "docs"
GAME = "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7#"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def check(page, address, said):
    page.on("console", lambda message: said.append(message.text))
    page.on("pageerror", lambda error: said.append(str(error)))
    page.goto(address)
    page.get_by_text("Add to Home Screen").wait_for(timeout=15_000)
    page.get_by_role("button", name="Or paste a game as PGN").click()
    page.locator("#pgn").fill(GAME)
    page.get_by_role("button", name="Review this game").click()
    page.locator("#accuracy strong").first.wait_for(timeout=180_000)
    page.locator("#checking").wait_for(state="hidden", timeout=180_000)
    assert not any("small Stockfish" in line for line in said), "The full Stockfish did not run"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "The review is wider than the screen"
    page.locator("#review [data-back]").click()
    page.locator("#paste-form").wait_for(timeout=5_000)
    manifest = page.evaluate("fetch(document.querySelector('link[rel=manifest]').href).then((r) => r.json())")
    assert manifest["display"] == "standalone"


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=SITE))
threading.Thread(target=server.serve_forever, daemon=True).start()
said = []
with sync_playwright() as tools:
    browser = tools.webkit.launch()
    try:
        page = browser.new_context(**tools.devices["iPhone 15"]).new_page()
        check(page, f"http://localhost:{server.server_port}/", said)
    except Exception:
        text = f"{traceback.format_exc()[-700:]} The page said: {said[-8:]}"
        print("::error::" + text.replace("\n", " | "))
        sys.exit(1)
    finally:
        browser.close()
print("The website works on an iPhone screen in Safari's engine.")
