"""Draw the wooden board, the logo, the icons and the pieces in web/assets.

    python tools/build_assets.py

The wood colours are sampled from the project's board picture; the knight is
web/assets/knight-original.png. Pieces are Colin M.L. Burnett's set, as shipped
with python-chess, recoloured to ivory and ebony.
"""
import re
from pathlib import Path

import chess.svg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS = Path(__file__).resolve().parent.parent / "web" / "assets"
WOOD = {"light": ((178, 148, 108), (203, 176, 138)), "dark": ((94, 65, 44), (136, 98, 69))}
rng = np.random.default_rng(64)


def smooth(size: tuple[int, int], cells: tuple[int, int]) -> np.ndarray:
    small = Image.fromarray((rng.random((cells[1], cells[0])) * 255).astype("uint8"))
    return np.asarray(small.resize(size, Image.Resampling.BICUBIC), float) / 255


def plank(size: int, tone: str) -> Image.Image:
    """One square: long vertical grain, bent a little, with fine pores."""
    x = np.linspace(0, 1, size)[None, :] + (smooth((size, size), (2, 4)) - 0.5) * 0.10
    offset, bands = rng.random() * 9, 5 + rng.random() * 4
    rings = 0.5 + 0.5 * np.sin((x + offset) * bands * np.pi + smooth((size, size), (3, 3)) * 3)
    grain = smooth((size, size), (size // 3, 5))
    pores = smooth((size, size), (size, 14))
    mix = np.clip(0.42 * rings + 0.36 * grain + 0.22 * pores + (rng.random() - 0.5) * 0.16, 0, 1)[..., None]
    low, high = (np.array(c, float) for c in WOOD[tone])
    return Image.fromarray((low + (high - low) * mix).astype("uint8"))


def board(squares: int, size: int) -> Image.Image:
    image = Image.new("RGB", (squares * size, squares * size))
    for row in range(squares):
        for column in range(squares):
            image.paste(plank(size, "dark" if (row + column) % 2 else "light"), (column * size, row * size))
    return image


def logo(knight: Image.Image, size: int = 1024) -> Image.Image:
    """The knight standing in the middle of four squares."""
    tile = board(2, size // 2).convert("RGBA")
    height = int(size * 0.86)
    figure = knight.resize((round(knight.width * height / knight.height), height), Image.Resampling.LANCZOS)
    x, y = (size - figure.width) // 2, int(size * 0.065)
    shadow = Image.new("RGBA", tile.size)
    shadow.paste((30, 17, 8, 170), (x + size // 40, y + size // 60), figure.getchannel("A"))
    tile = Image.alpha_composite(tile, shadow.filter(ImageFilter.GaussianBlur(size // 45)))
    tile.alpha_composite(figure, (x, y))
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), size // 7, fill=255)
    tile.putalpha(mask)
    return tile


def pieces() -> None:
    folder = ASSETS / "pieces"
    folder.mkdir(exist_ok=True)
    for symbol, drawing in chess.svg.PIECES.items():
        white = symbol.isupper()
        body, line = ("#f7f0e2", "#33241a") if white else ("#2a201b", "#e9dcc6")
        # Colours appear both as attributes and inside style="...", written short or long.
        swap = {"#ffffff": body if white else line, "#fff": body if white else line, "#ececec": line,
                "#000000": line if white else body, "#000": line if white else body}
        drawing = re.sub(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", lambda m: swap[m[0].lower()], drawing)
        name = ("w" if white else "b") + symbol.upper()
        (folder / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45">{drawing}</svg>\n', encoding="utf-8")


def main() -> None:
    knight = Image.open(ASSETS / "knight-original.png").convert("RGBA")
    knight = knight.crop(knight.getchannel("A").getbbox())
    board(8, 160).save(ASSETS / "board.webp", quality=82)
    board(2, 480).save(ASSETS / "squares.webp", quality=80)
    knight.resize((round(knight.width * 900 / knight.height), 900), Image.Resampling.LANCZOS).save(
        ASSETS / "knight.webp", quality=88)
    mark = logo(knight)
    mark.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "logo.webp", quality=88)
    mark.resize((180, 180), Image.Resampling.LANCZOS).save(ASSETS / "icon.png")
    mark.save(ASSETS / "icon.ico", sizes=[(s, s) for s in (16, 32, 48, 64, 128, 256)])
    pieces()


if __name__ == "__main__":
    main()
