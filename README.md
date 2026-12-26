<p align="center"><img src="web/assets/logo.webp" alt="White Knight logo" width="140"></p>

<h1 align="center">White Knight</h1>

<p align="center">Free game review for your Chess.com and Lichess games, powered by Stockfish 19.<br>No account, no paywall.</p>

<p align="center"><a href="https://petarjef.github.io/white-knight/"><strong>Open it in your browser</strong></a></p>

<p align="center">
  <img src=".github/review.jpg" alt="A reviewed game: Bobby Fischer's queen sacrifice is marked as brilliant" width="74%">
  <img src=".github/phone.jpg" alt="The same review on a phone" width="21.9%">
</p>

<p align="center"><sub>Bobby Fischer, aged 13, offers his queen in the Game of the Century, New York, 1956</sub></p>

## Get it

| Device | How |
| --- | --- |
| Windows 10 or 11 | [Download the app](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Windows.exe) (89 MB) |
| Android 8 or newer | [Download the app](https://github.com/petarjef/white-knight/releases/latest/download/White-Knight-Android.apk) (83 MB) |
| iPhone and iPad | Open [the website](https://petarjef.github.io/white-knight/) in Safari, tap **Share**, then **Add to Home Screen** |
| Mac and Linux | Use [the website](https://petarjef.github.io/white-knight/) |

The apps are free and not signed with a paid certificate, so your device asks once whether you trust them. On Windows, choose **More info**, then **Run anyway**. On Android, allow your browser to install apps.

## What it does

- Gets your last 20 games from Chess.com or Lichess. You can ask for only rapid, blitz or bullet.
- Reviews any game you paste as PGN. Chess.com can take up to 12 hours to share a new game, so paste it if you just finished playing.
- Labels every move and shows accuracy and estimated Elo for both players.
- Shows the first report within seconds, then looks deeper while you read it.
- Replaces a move with the one Stockfish prefers when you press **Best move**.
- Lets you move any piece to try your own idea. **Resume** takes you back to the game, and your accuracy stays the same.

The app and the website run the same Stockfish, so a game gets the same labels and the same accuracy on both. The Windows app is the fastest. The website downloads Stockfish once (80 MB) and keeps it. A phone without enough memory uses a smaller Stockfish and tells you so.

## What the labels mean

| Label | When a move gets it |
| --- | --- |
| Brilliant | A sacrifice that is the best move, clearly better than the second best, in a game that isn't already won |
| Great | The best move, when every other move is clearly worse |
| Tricky | A Good move or an Inaccuracy that sacrifices or threatens something and leaves the opponent one good answer |
| Best | Stockfish's first choice |
| Excellent | Your winning chances fall by up to 2 percentage points |
| Good | They fall by up to 5 points |
| Inaccuracy | Up to 10 points |
| Mistake | Up to 20 points |
| Blunder | More than 20 points |
| Miss | A Mistake or Blunder that wastes the chance your opponent just gave you |
| Book | A known opening move |

Stronger players need a bigger difference for a Brilliant, and for them a sacrifice won back right away doesn't count.

## How close is it to Chess.com?

Close, but not the same, because Chess.com doesn't publish its formulas.

Accuracy is fitted to 546 public games that carry Chess.com's own numbers. On games left out of the fit it is 3 points away on average, and about 4 in beginners' games and sharp openings.

The limits from Excellent to Blunder are the ones Chess.com has published. Brilliant, Great, Tricky and Miss follow its descriptions, so some of them will differ.

Estimated Elo starts from the player's rating and moves with their accuracy and the result. Treat it as a rough guess.

<details>
<summary><strong>For developers</strong></summary>

### Run it from the code

You need Python 3.11 or newer and [Stockfish](https://stockfishchess.org/download/). On Windows, put the Stockfish zip in this folder and double-click `White Knight.bat`. On other systems, install Stockfish so that `stockfish` works in a terminal, then:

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
python tools/pack_engine.py   # only for a new Stockfish: packs the website's engine
```

GitHub Pages publishes `docs` from the `main` branch. A tag such as `v1.3.2` makes GitHub build the apps, try each one and publish them as a release.

| Folder | What it holds |
| --- | --- |
| `whiteknight/core` | Review logic, shared by every version |
| `whiteknight` | The computer app: window, local server, Stockfish, game download |
| `web` | The interface, shared by every version |
| `docs` | The built website. Do not edit it by hand, run `tools/build_site.py` |
| `android` | The Android app, which carries the website inside it |
| `packaging` | What turns the code into the Windows app, and the checks for every version |
| `tools` | Scripts that make the website, images, sounds and opening list |

The website runs the same Python code through [Pyodide](https://pyodide.org).

</details>

## Licence and credits

White Knight is under the GPL-3.0, see [LICENSE](LICENSE). It includes or uses:

- [Stockfish](https://stockfishchess.org) and [Stockfish.js](https://github.com/nmrugg/stockfish.js), GPL-3.0
- [python-chess](https://github.com/niklasf/python-chess), GPL-3.0, and its chess pieces by Colin M.L. Burnett
- [Lichess chess openings](https://github.com/lichess-org/chess-openings), CC0
- [Chess Pieces Move (Close)](https://freesound.org/s/733927/) by JJTaynos, CC0, the recording behind the move sounds
- [Montserrat](https://github.com/JulietaUla/Montserrat) by Julieta Ulanovsky and the Montserrat project, SIL Open Font License

White Knight is not connected to Chess.com or Lichess.
