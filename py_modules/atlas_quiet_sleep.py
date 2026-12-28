"""Four things that go wrong with sleep on the Atlas 8, each with its own switch:

light    The power light stays on. See atlas_sleep_signal.py. A systemd unit does it, because it has to be the last thing
         before sleep, and has to be undone also if the plugin is gone by then.
volume   The volume buttons wake the device.
usbc     The driver ucsi_acpi gets endless events for a USB-C port it does not know ("bogus connector number in CCI: 2").
         They kept the device out of deep sleep most of the time: 34 % deep sleep with the driver, 97 % without it.
         Charging and a monitor over USB-C worked without it on the device this was tried on.
sound    The sound can get stuck, see atlas_sleep_sound.py. Also a systemd unit, for the same reason as the light. While awake
         a short hiccup is enough if all outputs are on. Bazzite never turns them off once they were used, so a rule for
         WirePlumber does that. It counts from the next restart.

Everything but that rule is in /run or in the kernel's memory, so nothing else is left after a restart.

Systems can bring their own fix for the volume buttons, as a udev rule. The switch then leaves the buttons alone.
"""
import functools
import os
import pwd
import shutil
import subprocess

import atlas_sleep_signal as signal
import atlas_sleep_sound as sound
import atlas_system as system

FOLDER, UNITS = "/run/atlas-quiet-sleep", "/run/systemd/system"
UNIT = "atlas-quiet-sleep.service"
WANTS = f"{UNITS}/systemd-suspend.service.wants"
OLD = "/etc/systemd/system/atlas-sleep-signal.service"  # the same thing, set up by hand before the plugin could do it
VOLUME = "/sys/devices/platform/i8042/serio0/power/wakeup"
RULES = ("/usr/lib/udev/rules.d", "/run/udev/rules.d", "/etc/udev/rules.d")  # the last one wins
VOLUME_RULE = ("PA08-I51", "serio", 'ATTR{power/wakeup}="disabled"')
DRIVER, MODULE = "ucsi_acpi", "/sys/module/ucsi_acpi"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
NAMES = ("light", "volume", "usbc", "sound")
OFF = dict.fromkeys(NAMES, False)
TEXT = f"""[Unit]
Description=Atlas Control: power light off during sleep
Before=systemd-suspend.service
StopWhenUnneeded=yes

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/python3 -I {FOLDER}/signal.py sleep
ExecStop=/usr/bin/python3 -I {FOLDER}/signal.py wake
TimeoutSec=5
"""
SOUND_FOLDER, SOUND_UNIT = "/run/atlas-sound-sleep", "atlas-sound-off.service"
SOUND_WANTS = f"{UNITS}/sleep.target.wants"  # also before hibernation
# The minus: also turn the card on again if turning it off had a problem
SOUND_TEXT = """[Unit]
Description=Atlas Control: sound card off during sleep
Before=sleep.target
StopWhenUnneeded=yes

[Service]
Type=oneshot
RemainAfterExit=yes
User={user}
Environment=XDG_RUNTIME_DIR=/run/user/{uid}
ExecStart=-/usr/bin/python3 -I {folder}/sound.py sleep
ExecStop=-/usr/bin/python3 -I {folder}/sound.py wake
TimeoutStartSec=8
TimeoutStopSec=30
"""
SOUND_RULE = "/etc/wireplumber/wireplumber.conf.d/90-atlas-control-sound.conf"
SOUND_RULE_TEXT = """# Atlas Control, "Protect the sound": headphone and HDMI outputs go off after 5 seconds without use.
monitor.alsa.rules = [
  {
    matches = [
      { node.name = "~alsa_output.*sof_sdw.HiFi__Headphones__sink" }
      { node.name = "~alsa_output.*sof_sdw.HiFi__HDMI[0-9]+__sink" }
    ]
    actions = { update-props = { session.suspend-timeout-seconds = 5 } }
  }
]
"""


def tool(*command):
    done = subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise RuntimeError(f"{command[0]}: {(done.stderr or done.stdout).strip()[-200:] or 'did not work'}")


def clean(value):
    return {name: bool(value.get(name)) for name in NAMES}


known = functools.cache(signal.supported)  # reads the whole firmware table


def _rules():
    """-> {file name: path}. A file replaces the one with the same name in a folder before it."""
    return {name: f"{folder}/{name}" for folder in RULES if os.path.isdir(folder) for name in os.listdir(folder) if name.endswith(".rules")}


@functools.cache  # the rules only change with a system update, which needs a restart
def _volume_rule():
    """-> who brought the rule that keeps the volume buttons from waking the device, or None"""
    for path in _rules().values():
        rule = "\n".join(line for line in (system.read(path) or "").splitlines() if not line.lstrip().startswith("#"))
        if all(part in rule for part in VOLUME_RULE):
            return system.name()[1] if path.startswith(RULES[0]) else os.path.basename(path)
    return None


def fixed(name):
    """-> who already takes care of it, or None. Only if it works, or the switch is still needed."""
    return _volume_rule() if name == "volume" and system.read(VOLUME) == "disabled" else None


def missing(name):
    """-> why it cannot work on this system, or None"""
    if name == "light":
        if os.path.exists(OLD):
            return "atlas-sleep-signal.service already does it"
        return None if known() else "this firmware is not known"
    if name == "volume":
        return None if os.path.exists(VOLUME) else "the buttons were not found"
    if name == "sound":
        return None if system.has("pw-dump") and system.has("pw-cli") else "pw-dump or pw-cli is missing"
    if any(word.startswith("module_blacklist=") and DRIVER in word.split("=", 1)[1].split(",") for word in (system.read("/proc/cmdline") or "").split()):
        return "the driver is already turned off when the Atlas starts"
    return None if system.has("modprobe") else "modprobe is missing"


def _write(path, content):
    """-> has it changed?"""
    if system.read(path) == content.strip():
        return False
    with open(path, "w") as f:
        f.write(content)
    return True


def _around_sleep(on, folder, script, source, name, text, wants):
    """A systemd unit that runs our script before and after sleep"""
    unit, link = f"{UNITS}/{name}", f"{wants}/{name}"
    if on:
        os.makedirs(folder, 0o755, exist_ok=True)
        os.makedirs(wants, 0o755, exist_ok=True)
        changed = [_write(f"{folder}/{script}", system.read(source) + "\n"), _write(unit, text), not os.path.islink(link)]
        if changed[2]:
            os.symlink(unit, link)
        if any(changed):
            tool("systemctl", "daemon-reload")
        return
    found = [path for path in (link, unit) if os.path.lexists(path)]
    for path in found:
        os.remove(path)
    if found:
        tool("systemctl", "daemon-reload")
    shutil.rmtree(folder, ignore_errors=True)


def _light(on, user):
    _around_sleep(on, FOLDER, "signal.py", signal.__file__, UNIT, TEXT, WANTS)


def _sound(on, user):
    text = SOUND_TEXT.format(user=user, uid=pwd.getpwnam(user).pw_uid, folder=SOUND_FOLDER)
    _around_sleep(on, SOUND_FOLDER, "sound.py", sound.__file__, SOUND_UNIT, text, SOUND_WANTS)
    if on:
        os.makedirs(os.path.dirname(SOUND_RULE), 0o755, exist_ok=True)
        _write(SOUND_RULE, SOUND_RULE_TEXT)
    elif os.path.exists(SOUND_RULE):
        os.remove(SOUND_RULE)


def _volume(on, user):
    want = "disabled" if on else "enabled"
    if system.read(VOLUME) != want:
        with open(VOLUME, "w") as f:
            f.write(want)
        system.need(system.read(VOLUME) == want, "Linux did not accept the change")


def _usbc(on, user):
    if os.path.isdir(MODULE) == on:
        tool("modprobe", *(("-r",) if on else ()), DRIVER)
        system.need(os.path.isdir(MODULE) != on, "Linux did not accept the change")


JOBS = {"light": _light, "volume": _volume, "usbc": _usbc, "sound": _sound}


def use(name, on, user):
    if fixed(name):
        return
    if on and (why := missing(name)):
        raise RuntimeError(why)
    JOBS[name](on, user)
