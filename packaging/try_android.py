"""Use the Android app on a running emulator like a person would: find a player, open a game, wait for the review.

    python packaging/try_android.py White-Knight-Android.apk
"""
import re
import subprocess
import sys
import time


WAIT = r"^Wait\b"


def adb(*words, check=True):
    return subprocess.run(["adb", *words], capture_output=True, text=True, check=check, timeout=120).stdout


def screen():
    adb("shell", "uiautomator", "dump", "/sdcard/screen.xml", check=False)
    return adb("shell", "cat", "/sdcard/screen.xml", check=False)


def wait_for(pattern, seconds):
    """The middle of the first element whose text matches."""
    end = time.time() + seconds
    seen = ""
    while time.time() < end:
        seen = screen()
        # A slow emulator puts a message about its own home screen over the app. One about our app stays.
        busy = re.search(r'text="(Pixel Launcher|System UI) isn\'t responding"', seen.replace("&apos;", "'").replace("&#39;", "'"))
        if busy and pattern != WAIT:
            tap(wait_for(WAIT, 5))
            continue
        for node in re.findall(r"<node [^>]*>", seen):
            text = re.search(r' text="([^"]*)"', node)[1] + " " + re.search(r'content-desc="([^"]*)"', node)[1]
            text += " " + re.search(r' class="([^"]*)"', node)[1]
            box = [int(n) for n in re.findall(r"\d+", re.search(r'bounds="([^"]*)"', node)[1])]
            if re.search(pattern, text) and len(box) == 4 and box[3] > box[1]:
                return (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        time.sleep(1)
    texts = [t for t in re.findall(r' text="([^"]+)"', seen)]
    log = adb("logcat", "-d", "-s", "WhiteKnight:*", "AndroidRuntime:E", check=False)
    message = f"Never saw {pattern!r}. On screen: {texts[:25]}. Log: {log[-600:]}".replace("\n", " | ")
    print(f"::error::{message}")
    sys.exit(1)


def tap(place):
    adb("shell", "input", "tap", *map(str, place))
    time.sleep(1)


adb("install", "-r", sys.argv[1])
adb("shell", "am", "start", "-n", "com.petarjef.whiteknight/.MainActivity")
button = wait_for(r"Get my last 20 games", 90)
tap(wait_for(r"^\s*Lichess\b", 10))
tap(wait_for(r"EditText", 10))
adb("shell", "input", "text", "thibault")
adb("shell", "input", "keyevent", "66")
wait_for(r"thibault on Lichess", 60)
print("Games arrived.")
tap(wait_for(r"Review", 10))
wait_for(r"Looking deeper", 240)
print("The first report is there and Stockfish is looking deeper.")
if "small Stockfish" in adb("logcat", "-d", "-s", "WhiteKnight:*", check=False):
    print("::warning::The full Stockfish did not run on this emulator, so the small one took over.")
adb("shell", "input", "keyevent", "4")
wait_for(r"thibault on Lichess", 15)
print("The phone's Back button returns to the games. The Android app works.")
