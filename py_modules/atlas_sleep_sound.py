"""Turns the sound card off before sleep and on again after waking.

After sleep all sound outputs that were on have run empty. PipeWire repairs them one after the other, and the sound waits
meanwhile. With all five outputs of the Atlas on, the first is empty again before the last one is repaired. That never
ends: no sound, and games hang because PipeWire does not answer them. A card that is off can't run empty.

Run by a systemd unit as the user, see atlas_quiet_sleep.py: atlas_sleep_sound.py sleep|wake
"""
import json
import os
import subprocess
import sys
import time

CARD = "sof_sdw"
TRIES, PAUSE = 4, 0.3


def _run(*command):
    return subprocess.run(command, capture_output=True, text=True, timeout=3, check=True, stdin=subprocess.DEVNULL).stdout


def _memo():
    return os.path.join(os.environ["XDG_RUNTIME_DIR"], "atlas-sound-profile")


def card():
    """-> (number of the card, its profile now, the profile that is off)"""
    for thing in json.loads(_run("pw-dump")):
        info = thing.get("info") or {}
        props = info.get("props") or {}
        if props.get("media.class") == "Audio/Device" and CARD in str(props.get("device.name")):
            params = info["params"]
            return thing["id"], params["Profile"][0]["index"], next(p["index"] for p in params["EnumProfile"] if p["name"] == "off")
    raise RuntimeError("the sound card was not found")


def _use(number, profile):
    """Not saved, so the card is always on again after a restart"""
    _run("pw-cli", "set-param", str(number), "Profile", f"{{ index: {profile}, save: false }}")


def sleep():
    number, now, off = card()
    if now == off:
        return "was already off"
    with open(_memo(), "w") as f:
        f.write(str(now))
    _use(number, off)
    return "off"


def wake():
    try:
        with open(_memo()) as f:
            before = int(f.read())
    except FileNotFoundError:
        return "nothing to turn on"
    problem = "it stayed off"
    for _ in range(TRIES):
        try:
            number, now, _ = card()
            if now == before:
                os.remove(_memo())
                return "on"
            _use(number, before)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
            problem = e
        time.sleep(PAUSE)
    raise RuntimeError(f"not on again: {problem}")


if __name__ == "__main__":
    try:
        print("sound card:", {"sleep": sleep, "wake": wake}[sys.argv[1]]())
    except Exception as error:
        sys.exit(f"sound card: {error}")
