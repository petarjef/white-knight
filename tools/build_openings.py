"""Build whiteknight/core/data/openings.tsv from the lichess-org/chess-openings files.

    python tools/build_openings.py <folder with a.tsv ... e.tsv>

Every position on the way to a named opening counts as theory. Named positions
carry their ECO code and name, the others only the position.
"""
import csv
import io
import sys
from pathlib import Path

import chess
import chess.pgn

OUT = Path(__file__).resolve().parent.parent / "whiteknight" / "core" / "data" / "openings.tsv"


def main(folder: str) -> None:
    positions: dict[str, tuple[str, str]] = {}
    for letter in "abcde":
        with open(Path(folder) / f"{letter}.tsv", encoding="utf-8") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                board = chess.Board()
                for move in chess.pgn.read_game(io.StringIO(row["pgn"])).mainline_moves():
                    board.push(move)
                    positions.setdefault(board.epd(), ("", ""))
                positions[board.epd()] = (row["eco"], row["name"])
    lines = ("\t".join((epd, *info)).rstrip() for epd, info in sorted(positions.items()))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(positions)} positions -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1])
