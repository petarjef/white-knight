<img src="web/assets/logo.webp" alt="" width="120">

# White Knight

Free game review for your latest Chess.com and Lichess games, with no account and no paywall. It runs on Stockfish 19.

- Pick Chess.com or Lichess, type a username and get the last 20 games: all of them, or only rapid, blitz or bullet.
- Every move is labelled: Brilliant, Great, Tricky, Best, Excellent, Good, Book, Inaccuracy, Mistake, Miss or Blunder.
- Accuracy and estimated Elo for both players, an evaluation bar and a graph of the whole game.
- **Best move** replaces the last move with the one Stockfish prefers.
- Move any piece at any point to test your own idea. Accuracy and move counts stay as they were in the game.
- Pieces land with a wooden knock. The speaker button or the M key turns it off.
- **Resume** takes you back to where you left the game.

There are two versions with the same features: a Python app for your computer and a website on GitHub Pages.

## The app

You need Python 3.11 or newer and Stockfish 19.

1. Download this repository.
2. Download Stockfish from [stockfishchess.org/download](https://stockfishchess.org/download/) and put the zip in this folder. The app unpacks it by itself.
3. Double-click `White Knight.bat`. The first start sets everything up and takes a little longer.

On macOS or Linux, install Stockfish so that `stockfish` works in a terminal, then:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m whiteknight
```

Add `--browser` to open it in your browser instead of a window. Set `STOCKFISH_PATH` to use a particular Stockfish.

## The website

Open it at [petarjef.github.io/white-knight](https://petarjef.github.io/white-knight/). GitHub Pages publishes the `docs` folder of the `main` branch.

The site runs the same Python code in your browser through [Pyodide](https://pyodide.org), with a smaller build of Stockfish 19. That build is weaker and slower than the one on your computer. In a test on 30 games, its accuracy was just as close to Chess.com's, but about 3 in 10 move labels differed from the app's. Within one version, the same game always gets the same review.

## How close is it to Chess.com?

Chess.com does not publish its accuracy formula, but it does publish the accuracy of reviewed games. White Knight's formula is fitted to 126 such games, by players rated from about 100 to 3100. On games left out of the fit, it is 4.2 points away from Chess.com's number on average. The Lichess formula is 7.4 points away on the same games.

Labels from Excellent to Blunder use the expected-points limits Chess.com has published. Brilliant, Great, Tricky and Miss follow its descriptions, since the exact rules are not public:

- **Brilliant** is a sacrifice that is the engine's first choice, clearly better than the second, in a game that is not already won. The stronger the player, the bigger that difference must be, and a sacrifice won back right away does not count.
- **Tricky** is a Good or Inaccuracy move that sacrifices or threatens something and leaves the opponent one good answer.

The estimated Elo starts from the player's rating and moves with how far their accuracy is from what is usual at that rating, and with the result. Chess.com's formula is not public either, and ours is set on a single reviewed game, so treat it as a rough guess.

## Working on it

```
python -m pip install -r requirements.txt pytest
python -m pytest
python tools/build_site.py    # builds the website into docs/
```

| Folder | What it holds |
| --- | --- |
| `whiteknight/core` | Review logic, shared by the app and the website |
| `whiteknight` | The app: window, local server, Stockfish, game download |
| `web` | The interface, shared by both |
| `docs` | The built website. Do not edit it by hand, run `tools/build_site.py` |
| `tools` | Scripts that build the website, the images and the opening list |

## Licence and credits

White Knight is under the GPL-3.0, see [LICENSE](LICENSE). It includes or uses:

- [Stockfish](https://stockfishchess.org) and [Stockfish.js](https://github.com/nmrugg/stockfish.js), GPL-3.0
- [python-chess](https://github.com/niklasf/python-chess), GPL-3.0, and its chess pieces by Colin M.L. Burnett
- [Lichess chess openings](https://github.com/lichess-org/chess-openings), CC0
- [Montserrat](https://github.com/JulietaUla/Montserrat) by Julieta Ulanovsky and the Montserrat project, SIL Open Font License

White Knight is not connected to Chess.com or Lichess.
