<p align="center"><img src="web/assets/logo.webp" alt="White Knight logo" width="140"></p>

<h1 align="center">White Knight</h1>

<p align="center">Free game review for your Chess.com and Lichess games.<br>No account, no paywall, powered by Stockfish 19.</p>

![A reviewed game in White Knight](.github/review.jpg)

## Download

| Device | Get it |
| --- | --- |
| Windows 10 or 11 | [White-Knight-Windows.exe](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Windows.exe) |
| Mac, M1 chip or newer | [White-Knight-Mac-Apple-Silicon.dmg](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Mac-Apple-Silicon.dmg) |
| Mac, Intel chip | [White-Knight-Mac-Intel.dmg](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Mac-Intel.dmg) |
| Android 8 or newer | [White-Knight-Android.apk](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Android.apk) |
| iPhone and iPad | Open [the website](https://petarjef.github.io/white-knight/) in Safari, tap **Share**, then **Add to Home Screen** |

Don't want to install anything? Use it at [petarjef.github.io/white-knight](https://petarjef.github.io/white-knight/).

### The first time you open it

The apps are free and not signed with a paid certificate, so your device asks once whether you trust them.

- **Windows:** choose **More info**, then **Run anyway**.
- **Mac:** drag the app to Applications and open it. When it is blocked, go to **System Settings**, **Privacy & Security**, and choose **Open Anyway**.
- **Android:** allow your browser to install apps when it asks.

## What it does

- Gets your last 20 games: all of them, or only rapid, blitz or bullet.
- Reviews any game you paste as PGN. Chess.com can take up to 12 hours to share a new game, so this is the quickest way to review one you just played.
- Labels every move: Brilliant, Great, Tricky, Best, Excellent, Good, Book, Inaccuracy, Mistake, Miss or Blunder.
- Shows accuracy and estimated Elo for both players, an evaluation bar and a graph of the game.
- **Best move** replaces the last move with the one Stockfish prefers.
- Lets you move any piece at any point to try your own idea. **Resume** takes you back to the game, and its accuracy and counts never change.

The Windows and Mac apps run the full Stockfish. The website, Android and iPhone use a smaller one inside the browser, which is weaker and takes longer.

## How close is it to Chess.com?

Close, but not the same. Chess.com does not publish its formulas.

- **Accuracy** is fitted to 126 public games that carry Chess.com's own number. On games left out of the fit it is 4.2 points away on average. The Lichess formula is 7.4 points away on the same games.
- **Excellent to Blunder** use the limits Chess.com has published.
- **Brilliant** is a sacrifice that is the engine's first choice, clearly better than the second, in a game that is not already won. Stronger players need a bigger difference, and a sacrifice won back right away does not count.
- **Tricky** is a Good or Inaccuracy move that sacrifices or threatens something and leaves the opponent one good answer.
- **Estimated Elo** starts from the player's rating and moves with their accuracy and the result. It is set on a single reviewed game, so treat it as a rough guess.

The same game always gets the same review in the same version. The apps and the website can differ on some moves.

<details>
<summary><strong>For developers</strong></summary>

### Run it from the code

You need Python 3.11 or newer and [Stockfish](https://stockfishchess.org/download/). On Windows, put the Stockfish zip in this folder and double-click `White Knight.bat`. On macOS or Linux, install Stockfish so that `stockfish` works in a terminal, then:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m whiteknight
```

`--browser` opens it in your browser instead of a window. `STOCKFISH_PATH` picks a particular Stockfish.

### Test and build

```
python -m pip install -r requirements.txt pytest
python -m pytest
python tools/build_site.py    # builds the website into docs/
```

GitHub Pages publishes `docs` from the `main` branch. A tag such as `v1.1.0` makes GitHub build the apps, try each one and publish them as a release.

| Folder | What it holds |
| --- | --- |
| `whiteknight/core` | Review logic, shared by every version |
| `whiteknight` | The computer app: window, local server, Stockfish, game download |
| `web` | The interface, shared by every version |
| `docs` | The built website. Do not edit it by hand, run `tools/build_site.py` |
| `android` | The Android app, which carries the website inside it |
| `packaging` | What turns the code into Windows and Mac apps, and the checks for all of them |
| `tools` | Scripts that make the website, images, sounds and opening list |

The website runs the same Python code through [Pyodide](https://pyodide.org).

</details>

## Licence and credits

White Knight is under the GPL-3.0, see [LICENSE](LICENSE). It includes or uses:

- [Stockfish](https://stockfishchess.org) and [Stockfish.js](https://github.com/nmrugg/stockfish.js), GPL-3.0
- [python-chess](https://github.com/niklasf/python-chess), GPL-3.0, and its chess pieces by Colin M.L. Burnett
- [Lichess chess openings](https://github.com/lichess-org/chess-openings), CC0
- [Montserrat](https://github.com/JulietaUla/Montserrat) by Julieta Ulanovsky and the Montserrat project, SIL Open Font License

White Knight is not connected to Chess.com or Lichess.
