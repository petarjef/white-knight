"""Make the wooden move sounds in web/assets/sounds.

    python tools/build_sounds.py [style] [folder]

No recordings. A knock is worked out the way wood behaves: the hit sets off dozens of vibrations spread
evenly over the board, and wood swallows each one within about ten swings, so high ones die first and no
clear note is left.
"""
import sys
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "web" / "assets" / "sounds"
RATE = 44100
# lowest vibration (Hz), spacing (Hz), how soon it fades (loss), how hard the contact is (Hz), piece's own knock
STYLES = {
    "walnut": (150, 74, .034, 1150, .30),   # thick dark board, deep and round
    "maple": (205, 96, .036, 1750, .45),    # club board, dry
    "boxwood": (290, 130, .038, 2700, .70),  # small hard board, crisp
    "felt": (135, 70, .046, 620, .12),      # weighted piece with felt underneath, soft
}


def vibrations(rng, low, spacing, loss, hardness, size, top=7000):
    """Many short vibrations, louder where the contact reaches them."""
    t = np.arange(size) / RATE
    f = np.arange(low, top, spacing)
    f = f * (1 + rng.uniform(-.018, .018, f.size)) + rng.uniform(-.38, .38, f.size) * spacing
    f[0] = low * rng.uniform(.98, 1.02)
    level = np.exp(-(f / hardness) ** 1.15) * rng.uniform(.45, 1.0, f.size)
    level[0] *= .8
    fade = 1 / (np.pi * f * loss)
    phase = rng.uniform(-.5, .5, f.size)
    return (level[:, None] * np.sin(2 * np.pi * f[:, None] * t + phase[:, None]) * np.exp(-t / fade[:, None])).sum(0)


def knock(rng, style, pitch=1.0, force=1.0, piece=1.0, length=.3):
    low, spacing, loss, hardness, body = STYLES[style]
    size = int(RATE * length)
    board = vibrations(rng, low * pitch, spacing * pitch, loss, hardness * force, size)
    own = vibrations(rng, 980 * pitch, 610, .055, hardness * 1.7 * force, size)  # the piece itself is small and stiff
    sound = board / np.abs(board).max() + body * piece * own / np.abs(own).max()
    t = np.arange(size) / RATE
    return sound * np.sin(np.pi / 2 * np.minimum(1, t / .0007)) ** 2


def mix(*parts, length=.4):
    out = np.zeros(int(RATE * length))
    for at, level, sound in parts:
        start = int(RATE * at)
        piece = sound[:out.size - start]
        out[start:start + piece.size] += level * piece
    return out


def save(folder, name, sound, peak):
    # A little of the room: three faint, dull echoes.
    dull = np.convolve(sound, np.hanning(41) / np.hanning(41).sum(), "same")
    for delay, level in ((.0071, .10), (.0127, .07), (.0213, .045)):
        shift = int(RATE * delay)
        sound = sound + level * np.r_[np.zeros(shift), dull[:-shift]]
    sound = sound / np.abs(sound).max() * peak
    end = np.nonzero(np.abs(sound) > .0008)[0][-1] + 1
    sound = sound[:end] * np.minimum(1, np.arange(end, 0, -1) / 300)
    with wave.open(str(folder / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    power = np.abs(np.fft.rfft(sound, 1 << 15)) ** 2
    energy = np.cumsum(sound[::-1] ** 2)[::-1]
    fall = np.argmax(energy < energy[0] * 1e-2) / RATE * 1000
    strongest = power.max() / power.sum()
    print(f"{name}: {1000 * end / RATE:.0f} ms, down 20 dB in {fall:.0f} ms, "
          f"centre {(np.fft.rfftfreq(1 << 15, 1 / RATE) * power).sum() / power.sum():.0f} Hz, purest tone {strongest:.3f}")


def main(style="maple", folder=OUT):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(64)

    def place(pitch=1.0):
        # One edge of the base lands first and the piece settles right after.
        return mix((0, 1, knock(rng, style, pitch)), (rng.uniform(.030, .040), .20, knock(rng, style, pitch * 1.06, .8, .6)))

    for number, pitch in enumerate((1.0, .95, 1.05), 1):
        save(folder, f"move-{number}", place(pitch), .7)
    clack = knock(rng, style, 1.55, 1.5, 2.2)  # piece against piece
    save(folder, "capture", mix((0, .55, clack), (.068, 1, place(.93))), .85)
    save(folder, "castle", mix((0, .85, place(1.02)), (.135, 1, place(.92)), length=.5), .72)


if __name__ == "__main__":
    main(*sys.argv[1:])
