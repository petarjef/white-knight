"""Draw the pixel-art logo, the icons and the start screen: a white knight on a moonlit board.

    python tools/build_logo.py

Everything is drawn at its true pixel size and only ever enlarged by whole numbers. The outline of
the knight comes from web/assets/knight-original.png; its shading is placed here.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "web" / "assets"
INK = "#141c2b"
IVORY = ["#8c93a3", "#c9c2b8", "#f0e6d2", "#fffaf0"]
FELT = ["#121c2b", "#1b2c42", "#26405c", "#35587a", "#4f7ea3", "#7fb0cc"]
MOON, MOON_SHADE, CRATER = "#f3dfa6", "#e6c581", "#d3a963"
SOURCE = Image.open(ASSETS / "knight-original.png").convert("RGBA")
SOURCE = SOURCE.crop(SOURCE.getchannel("A").getbbox())
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.image = Image.new("RGBA", (w, h))
        self.pen = ImageDraw.Draw(self.image)

    def px(self, x, y, color):
        self.pen.point((x, y), fill=color or (0, 0, 0, 0))

    def rect(self, x0, y0, x1, y1, color):
        self.pen.rectangle((x0, y0, x1, y1), fill=color)


def cover(size, draw, over=8):
    """Pixels at least half covered by a shape drawn at 8x: clean, hard-edged forms."""
    mask = Image.new("L", (size * over, size * over))
    draw(ImageDraw.Draw(mask), over)
    small = mask.resize((size, size), Image.Resampling.BOX)
    return {(x, y) for y in range(size) for x in range(size) if small.getpixel((x, y)) >= 128}


def limb(size, points, shift=(0, 0), thin=0.0):
    """A tapering stroke through (x, y, radius) points."""
    def draw(pen, k):
        for (x0, y0, r0), (x1, y1, r1) in zip(points, points[1:]):
            steps = int(math.hypot(x1 - x0, y1 - y0) * 4) + 1
            for i in range(steps + 1):
                t = i / steps
                r = max(0.0, r0 + (r1 - r0) * t - thin)
                x, y = x0 + (x1 - x0) * t + shift[0], y0 + (y1 - y0) * t + shift[1]
                pen.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=255)
    return cover(size, draw)


def put(sprite, pixels, color, inside=None):
    for x, y in pixels:
        if 0 <= x < sprite.w and 0 <= y < sprite.h and (inside is None or (x, y) in inside):
            sprite.px(x, y, color)


def rim(pixels):
    return {(x + dx, y + dy) for x, y in pixels for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} - set(pixels)


def disc(size, x, y, r):
    return limb(size, [(x, y, r), (x + .01, y, r)])


MANE = [(486, 60), (560, 100), (650, 170), (700, 280), (712, 400), (690, 520), (672, 590), (628, 590), (622, 500),
        (640, 400), (632, 300), (596, 215), (540, 155), (488, 122)]
JAW_SHADE = [(300, 420), (362, 392), (402, 356), (452, 350), (505, 318), (532, 250), (508, 236), (478, 292), (412, 318),
             (345, 350), (300, 388)]
NECK_SHADE = [(448, 352), (505, 318), (532, 250), (520, 190), (566, 230), (572, 320), (520, 410), (440, 440), (415, 430)]


def inside(points, x, y):
    hit = False
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def stand(sprite, height, x0, y0, tones):
    """The owner's ivory knight, shaded by hand for a small grid and lit from the top left."""
    left, top, full = 256, 50, 855
    unit = full / height
    width = round(SOURCE.width * height / SOURCE.height)
    small = SOURCE.resize((width, height), Image.Resampling.BOX)
    solid = {(x, y) for y in range(height) for x in range(width) if small.getpixel((x, y))[3] >= 128}
    at = lambda sx, sy: (int((sx - left) / unit), int((sy - top) / unit))
    rows = {y: sorted(x for x, yy in solid if yy == y) for y in range(height)}
    tone = {}
    for x, y in solid:
        sx, sy = left + (x + .5) * unit, top + (y + .5) * unit
        across = (x - rows[y][0]) / max(1, len(rows[y]) - 1)
        if sy > 600:
            tone[x, y] = 2 if across < .08 else 3 if across < .5 else 2 if across < .78 else 1
        elif inside(MANE, sx, sy):
            tone[x, y] = 2
        elif inside(JAW_SHADE, sx, sy):
            tone[x, y] = 2
        elif inside(NECK_SHADE, sx, sy):
            tone[x, y] = 1
        elif sy > 330 or sx > 530:
            front, back = 455 - (sy - 340) * .38, 630
            across = (sx - front) / (back - front)
            tone[x, y] = 3 if across < .42 else 2 if across < .74 else 1
        else:
            tone[x, y] = 3
    # Locks of the mane: short dark cuts running out from the neck.
    count = max(5, height // 6)
    inner, outer = [(520, 140), (628, 300), (632, 420), (628, 580)], [(560, 85), (716, 300), (722, 430), (690, 610)]
    def along(path, t):
        t *= len(path) - 1
        i = min(int(t), len(path) - 2)
        return tuple(path[i][k] + (path[i + 1][k] - path[i][k]) * (t - i) for k in (0, 1))
    for lock in range(count):
        t = (lock + .5) / count
        (ax, ay), (bx, by) = along(inner, t), along(outer, t)
        for i in range(24):
            q = i / 23
            cell = at(ax + (bx - ax) * q, ay - 26 + (by - ay) * q)
            if cell in tone:
                tone[cell] = 0
    # The rings of the foot.
    for sy in (606, 662, 806):
        y = at(0, sy)[1]
        for x in rows[y][1:-1]:
            tone[x, y] = 0
    body = {(x + x0, y + y0): value for (x, y), value in tone.items()}
    put(sprite, rim(body), INK)
    for (x, y), value in body.items():
        if 0 <= x < sprite.w and 0 <= y < sprite.h:
            sprite.px(x, y, tones[value])
    # Face: eye, nostril, mouth and the hollow of the near ear.
    ex, ey = at(392, 205)
    big = height >= 42
    wide, tall = (4, 3) if height >= 70 else (3, 2) if big else (2, 2)
    sprite.rect(x0 + ex, y0 + ey, x0 + ex + wide - 1, y0 + ey + tall - 1, INK)
    if big:
        sprite.px(x0 + ex, y0 + ey, tones[3])
    nx, ny = at(290, 345)
    sprite.px(x0 + nx, y0 + ny, INK)
    mx, my = at(318, 392)
    for i in range(max(2, height // 14)):
        sprite.px(x0 + mx + i, y0 + my - i // 2, INK)
    hx, hy = at(455, 105)
    for i in range(max(2, height // 15)):
        sprite.px(x0 + hx, y0 + hy + i, tones[1])
    return set(body)


def sky(canvas, horizon):
    """Dithered from near black down to felt blue."""
    for y in range(horizon):
        for x in range(canvas.w):
            depth = y / horizon * 2
            step = min(1, int(depth))
            threshold = (BAYER[y % 4][x % 4] + .5) / 16
            canvas.px(x, y, FELT[step + (depth - step > threshold)])


def moon(canvas, x, y, r):
    size = max(canvas.w, canvas.h)
    face = disc(size, x, y, r)
    put(canvas, face, MOON)
    put(canvas, disc(size, x + r * .15, y + r * .15, r * .925), MOON_SHADE, face)
    for dx, dy, size_of in ((-.6, -.4, .13), (.6, .55, .15), (.7, -.25, .1)):
        put(canvas, disc(size, x + r * dx, y + r * dy, r * size_of), CRATER, face)


def floor(canvas, edges, center, spread, growth):
    """The chessboard, running away to the horizon."""
    horizon, rows = edges[0], len(edges) - 1
    for row, (y0, y1) in enumerate(zip(edges, edges[1:])):
        near = 4 - (rows - 1 - row)
        for y in range(y0, y1):
            width = spread + (y + .5 - horizon) * growth
            for x in range(canvas.w):
                light = (math.floor((x + .5 - center) / width + 100.5) + row) % 2 == 0
                canvas.px(x, y, FELT[max(2, min(5, near + 2))] if light else FELT[1 if near < 3 else 2])
    canvas.rect(0, horizon, canvas.w - 1, horizon, FELT[0])


def frame(canvas, radius):
    """Stepped round corners with a one-pixel edge."""
    n = canvas.w
    for y in range(radius):
        for x in range(radius):
            if (radius - x - .5) ** 2 + (radius - y - .5) ** 2 > radius ** 2:
                for a, b in ((x, y), (n - 1 - x, y), (x, n - 1 - y), (n - 1 - x, n - 1 - y)):
                    canvas.px(a, b, None)
    solid = {(x, y) for y in range(n) for x in range(n) if canvas.image.getpixel((x, y))[3]}
    for x, y in solid:
        if not {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} <= solid:
            canvas.px(x, y, INK)


def logo():
    canvas = Canvas(64, 64)
    sky(canvas, 42)
    for x, y in ((7, 8), (14, 21), (54, 6), (58, 17), (5, 31), (47, 12), (23, 5)):
        canvas.px(x, y, IVORY[1])
    moon(canvas, 33, 25, 20)
    floor(canvas, [42, 45, 49, 55, 64], 33, 5, .72)
    put(canvas, limb(64, [(42, 57.5, 2.4), (55, 56, 1.2)]), FELT[1])
    stand(canvas, 53, 18, 6, IVORY)
    frame(canvas, 8)
    return canvas.image


def small_icon():
    """A closer crop for tabs and title bars, where the full scene is too fine."""
    canvas = Canvas(32, 32)
    canvas.rect(0, 0, 31, 31, FELT[1])
    moon(canvas, 17, 15, 13)
    stand(canvas, 41, 6, 3, IVORY)
    frame(canvas, 5)
    return canvas.image


def scene():
    """The start screen. Wide enough to be cropped by any window."""
    canvas = Canvas(240, 150)
    sky(canvas, 98)
    for i in range(70):
        x, y = (i * 89 + 13) % 240, (i * i * 7 + i * 31 + 5) % 82
        canvas.px(x, y, IVORY[1] if i % 3 else FELT[4])
        if i % 14 == 0:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                canvas.px(x + dx, y + dy, FELT[4])
    moon(canvas, 122, 62, 30)
    floor(canvas, [98, 100, 103, 107, 113, 121, 133, 150], 121, 6, .78)
    put(canvas, limb(240, [(134, 110.5, 3.4), (162, 107.5, 1.4)]), FELT[1])
    stand(canvas, 78, 100, 35, IVORY)
    return canvas.image


def main():
    mark, small = logo(), small_icon()
    enlarge = lambda image, times: image.resize((image.width * times, image.height * times), Image.Resampling.NEAREST)
    enlarge(mark, 8).save(ASSETS / "logo.webp", lossless=True)
    enlarge(mark, 3).save(ASSETS / "icon.png", optimize=True)
    enlarge(mark, 8).save(ASSETS / "icon-512.png", optimize=True)
    small.save(ASSETS / "icon-32.png", optimize=True)
    sizes = [enlarge(mark, 4), enlarge(mark, 2), mark, mark.resize((48, 48), Image.Resampling.BOX), small,
             small.resize((16, 16), Image.Resampling.BOX)]
    sizes[0].save(ASSETS / "icon.ico", sizes=[image.size for image in sizes], append_images=sizes[1:])
    scene().save(ASSETS / "scene.png", optimize=True)


if __name__ == "__main__":
    main()
