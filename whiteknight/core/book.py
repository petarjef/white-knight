"""Opening theory lookup."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import chess


@lru_cache(maxsize=1)
def _positions() -> dict[str, tuple[str, str] | None]:
    positions = {}
    text = (Path(__file__).parent / "data" / "openings.tsv").read_text(encoding="utf-8")
    for line in text.splitlines():
        epd, *info = line.split("\t")
        positions[epd] = tuple(info) if info else None
    return positions


def in_book(board: chess.Board) -> bool:
    return board.epd() in _positions()


def opening_name(board: chess.Board) -> tuple[str, str] | None:
    """(ECO, name) when this exact position is a named opening."""
    return _positions().get(board.epd())
