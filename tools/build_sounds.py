"""Make the wooden move sounds in web/assets/sounds.

    python tools/build_sounds.py

No recordings: each knock is a few quickly fading tones of a small wooden body on a wooden board,
plus a very short burst of noise for the moment of contact.
"""
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "web" / "assets" / "sounds"
RATE = 44100
# Frequency in Hz, fade time in seconds, strength. Wood is uneven and dies out fast, high tones first.
BODY = ((196, .030, .80), (412, .024, 1.0), (733, .016, .75), (1180, .011, .55), (1890, .007, .34), (2960, .004, .18))


def knock(rng, pitch=1.0, bright=1.0, length=.22):
    t = np.arange(int(RATE * length)) / RATE
    sound = np.zeros_like(t)
    for index, (frequency, fade, strength) in enumerate(BODY):
        frequency *= pitch * rng.uniform(.975, 1.025)
        strength *= rng.uniform(.85, 1.15) * bright ** (index - 1)
        sound += strength * np.sin(2 * np.pi * frequency * t) * np.exp(-t / fade)
    noise = np.convolve(rng.standard_normal(t.size), np.hanning(9) / np.hanning(9).sum(), "same")
    sound += 1.1 * bright * noise * np.exp(-t / .0022)
    return sound * np.minimum(1, t / .0006)


def mix(*parts, length=.34):
    out = np.zeros(int(RATE * length))
    for at, level, sound in parts:
        start = int(RATE * at)
        piece = sound[:out.size - start]
        out[start:start + piece.size] += level * piece
    return out


def save(name, sound, peak):
    sound = sound / np.abs(sound).max() * peak
    end = np.nonzero(np.abs(sound) > .0008)[0][-1] + 1
    sound = sound[:end] * np.minimum(1, np.arange(end, 0, -1) / 200)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    spectrum = np.abs(np.fft.rfft(sound)) ** 2
    centre = (np.fft.rfftfreq(sound.size, 1 / RATE) * spectrum).sum() / spectrum.sum()
    print(f"{name}: {1000 * sound.size / RATE:.0f} ms, centre {centre:.0f} Hz, peak {np.abs(sound).max():.2f}")


def main():
    OUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(19)
    # The foot of the piece lands, then settles with a much softer second touch.
    place = lambda pitch=1.0: mix((0, 1, knock(rng, pitch)), (.026, .22, knock(rng, pitch * 1.22)))
    for number, pitch in enumerate((1.0, .94, 1.07), 1):
        save(f"move-{number}", place(pitch), .62)
    # Piece against piece first, then the capturing piece on the board.
    save("capture", mix((0, .62, knock(rng, 1.75, 1.18)), (.017, .28, knock(rng, 2.1, 1.15)), (.075, 1, place(.95))), .8)
    save("castle", mix((0, .9, place(1.0)), (.125, 1, place(.9)), length=.42), .66)


if __name__ == "__main__":
    main()
