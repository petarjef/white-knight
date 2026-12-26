"""Start White Knight in its own window: python -m whiteknight"""
from __future__ import annotations

import argparse
import os
import threading
import webbrowser
from pathlib import Path

from .server import WEB, App


def storage_folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path(base) / "WhiteKnight"


def main() -> None:
    parser = argparse.ArgumentParser(prog="whiteknight", description="Review your Chess.com and Lichess games.")
    parser.add_argument("--browser", action="store_true", help="open in your browser instead of a window")
    parser.add_argument("--serve", action="store_true", help="only run the local server")
    options = parser.parse_args()

    app = App()
    try:
        if options.serve or options.browser:
            print(f"White Knight is running at {app.url} (Ctrl+C to stop)", flush=True)
            if options.browser:
                webbrowser.open(app.url)
            app.serve_forever()
        else:
            import webview

            threading.Thread(target=app.serve_forever, daemon=True).start()
            webview.create_window("White Knight", app.url, width=1280, height=860, min_size=(420, 640),
                                  background_color="#22323f")
            webview.start(private_mode=False, storage_path=str(storage_folder()),
                          icon=str(WEB / "assets" / "icon.ico"))
            app.shutdown()
    except KeyboardInterrupt:
        pass
    finally:
        app.server_close()


if __name__ == "__main__":
    main()
