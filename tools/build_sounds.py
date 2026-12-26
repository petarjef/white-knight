"""Cut the move sounds in web/assets/sounds from a recording of a real board.

    python tools/build_sounds.py recording.wav

The recording is "Chess Pieces Move (Close)" by JJTaynos, https://freesound.org/s/733927/, CC0.
Save it as a mono 44100 Hz, 16-bit WAV first.
"""
import sys
import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "web" / "assets" / "sounds"
RATE = 44100
MOVES = ((24.402, .16), (30.124, .16), (40.944, .16))  # where a clean knock starts, and how long it lasts (seconds)
CAPTURE = (38.435, .20)
ROOK_AFTER = .15  # castling is two knocks, the king and then the rook
LOUDNESS = .13    # every knock gets the same power over its strongest 40 ms


def without_rumble(sound, below=90):
    """Take out the hum of the room, which sits lower than any knock."""
    spectrum = np.fft.rfft(sound, 2 * sound.size)
    ratio = np.fft.rfftfreq(2 * sound.size, 1 / RATE) / below
    return np.fft.irfft(spectrum * ratio ** 2 / np.sqrt(1 + ratio ** 4))[:sound.size]


def cut(recording, start, length):
    first, size = round(start * RATE), round(length * RATE)
    around = RATE // 5
    knock = without_rumble(recording[first - around:first + size + around])[around:around + size]
    window = round(.04 * RATE)
    power = np.convolve(knock ** 2, np.ones(window), "valid").max() / window
    knock = knock * min(LOUDNESS / np.sqrt(power), .95 / np.abs(knock).max())
    fade_in, fade_out = round(.002 * RATE), round(.3 * size)
    knock[:fade_in] *= np.linspace(0, 1, fade_in)
    knock[-fade_out:] *= np.linspace(1, 0, fade_out)
    return knock


def save(name, sound):
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(f"{name}: {1000 * sound.size / RATE:.0f} ms, peak {np.abs(sound).max():.2f}")


def main(path):
    with wave.open(path) as file:
        if (file.getnchannels(), file.getframerate(), file.getsampwidth()) != (1, RATE, 2):
            raise SystemExit("The recording must be a mono 44100 Hz, 16-bit WAV.")
        recording = np.frombuffer(file.readframes(file.getnframes()), "<i2") / 32768
    moves = [cut(recording, *place) for place in MOVES]
    for number, knock in enumerate(moves, 1):
        save(f"move-{number}", knock)
    save("capture", cut(recording, *CAPTURE))
    gap = round(ROOK_AFTER * RATE)
    castle = np.zeros(gap + moves[2].size)
    castle[:moves[0].size] += moves[0]
    castle[gap:] += moves[2]
    save("castle", castle)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
