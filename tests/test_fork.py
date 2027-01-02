"""Checks what this fork adds, with made-up device files. Run: python3 tests/test_fork.py"""
import asyncio
import logging
import json
import os
import pwd
import sys
import socket
import struct
import tempfile
import time
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "py_modules")]
sys.dont_write_bytecode = True
decky = types.ModuleType("decky")
decky.logger = logging.getLogger("test")
decky.logger.disabled = True
decky.DECKY_USER = pwd.getpwuid(os.getuid()).pw_name
sys.modules["decky"] = decky

import atlas_back as back  # noqa: E402
import atlas_buttons as buttons  # noqa: E402
import atlas_clock as clock  # noqa: E402
import atlas_power as power  # noqa: E402
import atlas_profile as profile  # noqa: E402
import atlas_quiet_sleep as quiet  # noqa: E402
import atlas_sleep_signal as signal  # noqa: E402
import atlas_sleep_sound as sound  # noqa: E402
import atlas_update as update  # noqa: E402
import main  # noqa: E402

GAME = 990080
RULE = """ACTION=="add", SUBSYSTEM=="serio", ATTR{description}=="i8042 KBD port", ATTR{[dmi/id]product_name}=="Predator PA08-I51", ATTR{power/wakeup}="disabled\""""


def write(path, value):
    with open(path, "w") as f:
        f.write(str(value))


def read(path):
    with open(path) as f:
        return f.read()


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        p = self.plugin = main.Plugin()
        p.path, p.supported, p.lowest, p.clock_error = f"{self.folder}/settings.json", True, False, None
        p.lock, p.quiet_lock, p.quiet_errors = asyncio.Lock(), asyncio.Lock(), {}
        p.away, p.dock = types.SimpleNamespace(home=False), types.SimpleNamespace(docked=False)
        p.settings = {"gpu_min": 0, "gpu_before": None, "mode": "custom", "keep": True, "boot": None, "home_quiet": True,
                      "dock": {"mode": None}, "custom": {"watts": 18, "boost": 21, "speed": "balanced"}, "fan": "auto",
                      "profiles": {str(GAME): {"on": True, "own": {"gpu_min": 2000}}}, "hibernate": 0, "quiet_sleep": dict(quiet.OFF)}


class LowestClock(Case):
    def setUp(self):
        super().setUp()
        write(f"{self.folder}/min_freq", 1000)
        write(f"{self.folder}/max_freq", 2300)
        before = power._clock_folder
        power._clock_folder = lambda: self.folder
        self.addCleanup(setattr, power, "_clock_folder", before)

    def clock(self, **changes):
        for name, value in changes.items():
            setattr(self.plugin, name, value)
        self.plugin._keep_clock()
        return int(read(f"{self.folder}/min_freq"))

    def test_only_during_the_game(self):
        self.assertEqual(self.clock(), 1000)
        self.assertEqual(self.clock(game=GAME), 2000)
        self.assertEqual(self.clock(game=None), 1000)
        self.assertIsNone(self.plugin.settings["gpu_before"])

    def test_rests_in_the_menu_and_with_the_screen_off(self):
        self.clock(game=GAME)
        self.plugin.away.home = True
        self.assertEqual(self.clock(), 1000)
        self.plugin.away.home = False
        self.assertEqual(self.clock(), 2000)
        self.assertEqual(self.clock(lowest=True), 1000)

    def test_goes_back_when_the_plugin_stops(self):
        self.clock(game=GAME)
        self.plugin._keep_clock(True)
        self.assertEqual(int(read(f"{self.folder}/min_freq")), 1000)

    def test_restart_forgets_the_old_value(self):
        self.clock(game=GAME)
        self.plugin.settings["gpu_before"]["boot"] = "another"
        write(f"{self.folder}/min_freq", 900)
        self.assertEqual(self.clock(game=None), 900)

    def test_never_above_the_highest_clock(self):
        write(f"{self.folder}/max_freq", 1500)
        self.assertEqual(self.clock(game=GAME), 1500)

    def test_choices(self):
        self.assertTrue(asyncio.run(self.plugin.set_gpu_min(1800))["ok"])
        self.assertEqual(self.clock(), 1800)
        self.assertFalse(asyncio.run(self.plugin.set_gpu_min(5000))["ok"])
        stored = {"1": {"on": True, "own": {"gpu_min": 2000}}, "2": {"on": True, "own": {"gpu_min": 77}}}
        cleaned = profile.clean(stored, ("custom",), ("auto",), lambda v: v)
        self.assertEqual([cleaned[a]["own"] for a in "12"], [{"gpu_min": 2000}, {}])
        self.assertEqual(profile.groups({"gpu_min": 2000}), ["clock"])


class QuietSleep(Case):
    def setUp(self):
        super().setUp()
        f = self.folder
        places = {"FOLDER": f"{f}/run", "UNITS": f"{f}/units", "WANTS": f"{f}/units/wants", "VOLUME": f"{f}/wakeup", "OLD": f"{f}/old",
                  "SOUND_FOLDER": f"{f}/sound", "SOUND_WANTS": f"{f}/units/sound-wants", "SOUND_RULE": f"{f}/wireplumber/conf.d/sound.conf",
                  "MODULE": f"{f}/module", "tool": self.tool, "known": lambda: True, "RULES": tuple(f"{f}/rules-{n}" for n in range(3))}
        for name, value in places.items():
            self.addCleanup(setattr, quiet, name, getattr(quiet, name))
            setattr(quiet, name, value)
        write(quiet.VOLUME, "enabled")
        os.mkdir(quiet.MODULE)
        quiet._volume_rule.cache_clear()
        self.addCleanup(quiet._volume_rule.cache_clear)
        self.addCleanup(setattr, quiet.system, "name", quiet.system.name)
        quiet.system.name = lambda: ("test", "Test OS 45")
        self.calls, self.link = [], f"{quiet.WANTS}/{quiet.UNIT}"

    def tool(self, *command):
        self.calls.append(command)
        if command[0] == "modprobe":
            (os.rmdir if "-r" in command else os.mkdir)(quiet.MODULE)

    def set(self, name, on):
        return asyncio.run(self.plugin.set_quiet_sleep(name, on))["ok"]

    def test_light(self):
        self.assertTrue(self.set("light", True))
        self.assertIn("signal.py sleep", read(self.link))
        self.assertEqual(read(f"{quiet.FOLDER}/signal.py"), read(signal.__file__))
        count = len(self.calls)
        self.plugin._quiet_again()
        self.assertEqual(len(self.calls), count)
        self.assertTrue(self.set("light", False))
        self.assertFalse(os.path.lexists(self.link) or os.path.exists(quiet.FOLDER))

    def test_light_not_with_hibernation(self):
        self.set("light", True)
        self.plugin.settings["hibernate"] = 30
        self.plugin._quiet_again()
        self.assertFalse(os.path.lexists(self.link))
        self.assertFalse(self.set("light", True))

    def test_light_not_twice(self):
        write(quiet.OLD, "")
        self.assertFalse(self.set("light", True))

    def test_volume_and_driver(self):
        for on in (True, False):
            self.assertTrue(self.set("volume", on) and self.set("usbc", on))
            self.assertEqual(read(quiet.VOLUME), "disabled" if on else "enabled")
            self.assertEqual(os.path.isdir(quiet.MODULE), not on)

    def rule(self, folder, content, name="50-volume.rules"):
        os.makedirs(folder, exist_ok=True)
        write(f"{folder}/{name}", content)
        quiet._volume_rule.cache_clear()

    def test_volume_fixed_by_the_system(self):
        self.rule(quiet.RULES[0], RULE)
        write(quiet.VOLUME, "disabled")
        self.assertEqual(self.plugin._quiet_sleep()["volume"]["fixed"], "Test OS 45")
        for on in (True, False):
            self.assertTrue(self.set("volume", on))
            self.assertEqual(read(quiet.VOLUME), "disabled")

    def test_volume_rule_that_does_not_work(self):
        self.rule(quiet.RULES[0], RULE)
        self.assertIsNone(self.plugin._quiet_sleep()["volume"]["fixed"])
        self.assertTrue(self.set("volume", True))
        self.assertEqual(read(quiet.VOLUME), "disabled")

    def test_volume_other_rules(self):
        write(quiet.VOLUME, "disabled")
        for content in ("", f"# {RULE}", RULE.replace("PA08-I51", "PA16"), RULE.replace("disabled", "enabled")):
            self.rule(quiet.RULES[0], content)
            self.assertIsNone(quiet.fixed("volume"))

    def test_volume_rule_turned_off_by_the_owner(self):
        self.rule(quiet.RULES[0], RULE)
        self.rule(quiet.RULES[2], "")
        write(quiet.VOLUME, "disabled")
        self.assertIsNone(quiet.fixed("volume"))

    def test_only_volume_is_fixed(self):
        self.rule(quiet.RULES[0], RULE)
        write(quiet.VOLUME, "disabled")
        self.assertIsNone(quiet.fixed("light") or quiet.fixed("usbc"))

    def test_sound(self):
        self.addCleanup(setattr, quiet.system, "has", quiet.system.has)
        quiet.system.has = lambda program: True
        link = f"{quiet.SOUND_WANTS}/{quiet.SOUND_UNIT}"
        self.assertTrue(self.set("light", True) and self.set("sound", True))
        self.assertIn(f"User={decky.DECKY_USER}\n", read(link))
        self.assertIn(f"XDG_RUNTIME_DIR=/run/user/{os.getuid()}\n", read(link))
        self.assertEqual(read(f"{quiet.SOUND_FOLDER}/sound.py"), read(sound.__file__))
        self.assertEqual(read(quiet.SOUND_RULE), quiet.SOUND_RULE_TEXT)
        self.assertTrue(self.set("light", False))
        self.assertTrue(os.path.exists(link) and os.path.exists(quiet.SOUND_FOLDER) and os.path.exists(quiet.SOUND_RULE))
        self.assertTrue(self.set("sound", False))
        self.assertFalse(os.path.lexists(link) or os.path.exists(quiet.SOUND_FOLDER) or os.path.exists(quiet.SOUND_RULE))
        quiet.system.has = lambda program: False
        self.assertFalse(self.set("sound", True))

    def test_unknown(self):
        self.assertFalse(self.set("nonsense", True))


class SoundCard(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in {"_run": self.run_tool, "PAUSE": 0}.items():
            self.addCleanup(setattr, sound, name, getattr(sound, name))
            setattr(sound, name, value)
        before = os.environ.get("XDG_RUNTIME_DIR")
        self.addCleanup(lambda: os.environ.pop("XDG_RUNTIME_DIR") if before is None else os.environ.update(XDG_RUNTIME_DIR=before))
        os.environ["XDG_RUNTIME_DIR"] = folder.name
        self.profile, self.ignored, self.name = 1, 0, "alsa_card.pci-0000_00_1f.3-platform-sof_sdw"

    def run_tool(self, *command):
        if command[0] == "pw-dump":
            profiles = [{"index": 0, "name": "off"}, {"index": 1, "name": "HiFi"}, {"index": 2, "name": "pro-audio"}]
            device = {"props": {"media.class": "Audio/Device", "device.name": self.name}, "params": {"EnumProfile": profiles, "Profile": [profiles[self.profile]]}}
            return json.dumps([{"id": 0, "info": None}, {"id": 7, "info": {"props": {}}}, {"id": 43, "info": device}])
        self.assertEqual(command[:4], ("pw-cli", "set-param", "43", "Profile"))
        self.assertIn("save: false", command[4])
        if self.ignored:
            self.ignored -= 1
        else:
            self.profile = int(command[4].split("index: ")[1].split(",")[0])

    def test_off_and_on(self):
        for profile in (1, 2):
            self.profile = profile
            sound.sleep()
            self.assertEqual(self.profile, 0)
            sound.wake()
            self.assertEqual(self.profile, profile)
            self.assertFalse(os.path.exists(sound._memo()))

    def test_stays_off_if_the_owner_turned_it_off(self):
        self.profile = 0
        sound.sleep()
        sound.wake()
        self.assertEqual(self.profile, 0)

    def test_tries_again(self):
        sound.sleep()
        self.ignored = 2
        sound.wake()
        self.assertEqual(self.profile, 1)

    def test_gives_up(self):
        sound.sleep()
        self.ignored = 99
        self.assertRaises(RuntimeError, sound.wake)

    def test_another_card(self):
        self.name = "alsa_card.usb-headset"
        self.assertRaises(RuntimeError, sound.sleep)
        self.assertEqual(self.profile, 1)


class ButtonMap(unittest.TestCase):
    """What InputPlumber is told, and what this plugin does itself"""
    def setUp(self):
        self.native, buttons.native = buttons.native, lambda: False

    def tearDown(self):
        buttons.native = self.native

    def test_there_and_back(self):
        for mapping in ({"RightPaddle1": "LeftBumper+RightBumper"}, {"GuideTap": "Guide"}, {"LeftPaddle1": "Keyboard", "South": "Keyboard"},
                        {"RightPaddle1": "RightPaddle1", "LeftPaddle1": "None", "SelectHold": "Keyboard"}, {"LeftPaddle1": "RightTrigger"}):
            self.assertEqual(buttons.clean(mapping), mapping)
            self.assertEqual(buttons.from_profile(buttons.to_profile(mapping)), (buttons.NAME, mapping))

    def test_usual_is_no_change(self):
        self.assertEqual(buttons.clean({"RightPaddle1": "Stored", "GuideTap": "None", "South": "South"}), {})

    def test_refused(self):
        for source, target in (("South", "East+North"), ("RightPaddle1", "East+East"), ("RightPaddle1", "East+North+West+South"),
                               ("RightPaddle1", "East+Keyboard"), ("GuideTap", "Stored"), ("South", "RightTrigger"), ("Nonsense", "South")):
            with self.assertRaises(ValueError):
                buttons.clean({source: target})

    def test_keyboard_as_steam_wants_it(self):
        block = buttons.to_profile({"South": "Keyboard"}).split("- name: South")[1].split("- name:")[0]
        self.assertEqual([line.split()[-1] for line in block.splitlines() if "button:" in line], ["South", "Guide", "North"])

    def test_old_profile_is_loaded_again(self):
        old = "name: Atlas Control\nmapping:\n- name: LeftPaddle1\n  source_event:\n    gamepad:\n      button: LeftPaddle1\n  target_events:\n  - gamepad:\n      button: Keyboard\n"
        self.assertEqual(buttons.from_profile(old), (buttons.NAME, {}))

    def test_own(self):
        mapping = {"RightPaddle1": "North+Guide", "LeftPaddle1": "None", "GuideTap": "Guide", "South": "East"}
        self.assertEqual(buttons.own(mapping), {"RightPaddle1": ["Guide", "North"], "LeftPaddle1": [], "GuideTap": ["Guide"]})
        buttons.native = lambda: True  # InputPlumber does the short press by now
        self.assertNotIn("GuideTap", buttons.own(mapping))


class FakePad:
    """The controller's settings"""
    values, mode, fails = {}, 0, False

    def __enter__(self):
        if self.fails:
            raise AssertionError("nothing to do here")
        return self

    def __exit__(self, *_):
        pass

    def back(self):
        return dict(FakePad.values)

    def set_back(self, button, value):
        FakePad.values[button] = value

    def back_mode(self, wanted=None):
        FakePad.mode = FakePad.mode if wanted is None else wanted
        return FakePad.mode


class BackKeys(Case):
    def setUp(self):
        super().setUp()
        self.real, main.RingLights = main.RingLights, FakePad
        self.theirs = {"RightPaddle1": bytes.fromhex("0104000500000000"), "LeftPaddle1": bytes.fromhex("01040c9c00000000")}
        FakePad.values, FakePad.mode, FakePad.fails = dict(self.theirs), 0, False
        self.plugin = main.Plugin()
        self.plugin.settings, self.plugin._save = {"back_before": {}}, lambda: None

    def tearDown(self):
        main.RingLights = self.real
        super().tearDown()

    def test_there_and_back(self):
        self.plugin._write_back(["LeftPaddle1"])
        self.assertEqual(FakePad.values, {**self.theirs, "LeftPaddle1": main.BACK_KEYS["LeftPaddle1"]})
        self.plugin._write_back(["RightPaddle1", "LeftPaddle1"])
        self.assertEqual(FakePad.values, main.BACK_KEYS)
        self.plugin._write_back([])
        self.assertEqual((FakePad.values, self.plugin.settings), (self.theirs, {"back_before": {}}))

    def test_mode_that_stops_the_sticks(self):
        FakePad.mode = 1
        self.plugin._write_back(["RightPaddle1"])
        self.assertEqual(FakePad.mode, 0)
        self.plugin._write_back(["RightPaddle1"])  # again, for example after sleep
        self.plugin._write_back([])
        self.assertEqual((FakePad.mode, FakePad.values), (1, self.theirs))

    def test_after_a_crash(self):
        self.plugin._write_back(["RightPaddle1"])
        self.plugin.settings["back_before"] = {}  # settings lost, keys still ours
        self.plugin._write_back(["RightPaddle1"])
        self.plugin._write_back([])
        self.assertEqual(FakePad.values["RightPaddle1"].hex(), main.BACK_FACTORY["RightPaddle1"])

    def test_not_touched_without_need(self):
        FakePad.fails = True
        self.plugin._write_back([])

    def test_start(self):
        """The check for a reconnected controller comes while the buttons are being set."""
        async def start(mapping):
            self.plugin.light_lock = asyncio.Lock()
            self.plugin.settings["buttons"] = mapping
            async with self.plugin.light_lock:  # the lights are being set
                chosen = asyncio.create_task(self.plugin._set_back(["RightPaddle1", "LeftPaddle1"]))
                await asyncio.sleep(0)
                again = asyncio.create_task(self.plugin._set_back())
                await asyncio.sleep(0)
            await asyncio.gather(chosen, again)

        asyncio.run(start({"RightPaddle1": "South", "LeftPaddle1": "East"}))
        self.assertEqual(FakePad.values, main.BACK_KEYS)

    def test_reconnect(self):
        async def again(mapping, wanted=None):
            self.plugin.light_lock, self.plugin.back_wanted = asyncio.Lock(), wanted
            self.plugin.settings["buttons"] = mapping
            await self.plugin._set_back()

        asyncio.run(again({"RightPaddle1": "South"}))  # not set yet since the start
        self.assertEqual(FakePad.values, self.theirs)
        asyncio.run(again({"RightPaddle1": "South"}, ["RightPaddle1"]))
        self.assertEqual(FakePad.values["RightPaddle1"], main.BACK_KEYS["RightPaddle1"])
        asyncio.run(again(None))  # left by a plugin that was not stopped properly
        self.assertEqual((FakePad.values, self.plugin.settings["back_before"]), (self.theirs, {}))


class FakeBus:
    log = []

    def __init__(self, address):
        self.socket, self.other = socket.socketpair()

    def call(self, service, path, interface, method, signature="", body=b""):
        FakeBus.log.append((time.monotonic(), method, signature, body))


def pressed():
    """-> [(button, down)] or [(chord,)]"""
    found = []
    for _, method, signature, body in FakeBus.log:
        name = body[4:4 + struct.unpack("<I", body[:4])[0]].decode()
        if method == "SendEvent":
            value = struct.unpack("<d", body[-8:])[0] if ":Trigger:" in name else struct.unpack("<I", body[-4:])[0]
            found.append((name.split(":")[-1], bool(value)))
        else:
            found.append((body[4:].replace(b"\0", b"").decode(errors="replace"),))
    return found


class Listener(unittest.TestCase):
    def setUp(self):
        self.bus, back.Bus, FakeBus.log = back.Bus, FakeBus, []
        self.keys, self.pad = os.pipe(), os.pipe()
        self.back = back.Back(None)
        self.back._open = lambda: {os.dup(self.keys[0]): "keys", os.dup(self.pad[0]): "pad"}

    def tearDown(self):
        self.back.set(None, {})
        back.Bus = self.bus
        for fd in (*self.keys, *self.pad):
            try:
                os.close(fd)
            except OSError:
                pass

    def key(self, source, value):
        os.write(self.keys[1], back.EVENT.pack(0, 0, 1, back.KEYS[source], value) + back.EVENT.pack(0, 0, 0, 0, 0))
        time.sleep(0.03)

    def test_held_as_long_as_the_button(self):
        self.back.set("/x", {"RightPaddle1": ["LeftBumper", "RightTrigger"]})
        self.key("RightPaddle1", 1)
        self.key("RightPaddle1", 2)  # the keyboard repeats itself
        self.assertEqual(pressed(), [("LeftBumper", True), ("RightTrigger", True)])
        self.key("LeftPaddle1", 1)  # not remapped
        self.key("RightPaddle1", 0)
        self.assertEqual(pressed()[2:], [("RightTrigger", False), ("LeftBumper", False)])

    def test_guide_comes_first(self):
        self.back.set("/x", {"LeftPaddle1": ["Guide", "South"]})
        self.key("LeftPaddle1", 1)
        self.key("LeftPaddle1", 0)
        time.sleep(0.3)
        self.assertEqual(pressed(), [("Guide", True), ("South", True), ("South", False), ("Guide", False)])
        times = [entry[0] for entry in FakeBus.log]
        self.assertGreater(times[1] - times[0], 0.07)
        self.assertGreater(times[2] - times[1], 0.07)

    def test_keyboard(self):
        self.back.set("/x", {"LeftPaddle1": ["Keyboard"]})
        self.key("LeftPaddle1", 1)
        self.key("LeftPaddle1", 0)
        self.assertEqual([entry[1:3] for entry in FakeBus.log], [("SendButtonChord", "as")])

    def test_short_guide_press(self):
        self.back.set("/x", {"GuideTap": ["Guide"]})
        for message in (b"\x10\0\0\x3c\x05", b"\x9a\x04", b"\x9e\0\0\x05" + bytes(12)):
            os.write(self.pad[1], message)
            time.sleep(0.03)
        time.sleep(0.15)
        self.assertEqual(pressed(), [("Guide", True), ("Guide", False)])
        self.assertGreater(FakeBus.log[1][0] - FakeBus.log[0][0], 0.07)

    def test_nothing_stays_pressed(self):
        self.back.set("/x", {"RightPaddle1": ["South"]})
        self.key("RightPaddle1", 1)
        self.back.set("/x", {})
        self.assertEqual(pressed(), [("South", True), ("South", False)])
        self.assertIsNone(self.back.thread)

    def test_missing_controller(self):
        def gone():
            raise OSError("controller not found")
        self.back._open = gone
        began = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "controller not found"):
            self.back.set("/x", {"RightPaddle1": ["South"]})
        self.assertLess(time.monotonic() - began, 6)


class DeepSleep(unittest.TestCase):
    def minutes(self, start, now):
        return clock.deep_minutes(dict(zip(("idle", "deep"), start)), dict(zip(("idle", "deep"), now)))

    def test_longer_than_the_kernel_can_count(self):
        slept, limit = 5236882452, 2 ** 32
        self.assertAlmostEqual(self.minutes((27650246863, 6176528546), (27650246863 + slept, 6176528546 + slept - limit)), 87.28, 2)

    def test_without_the_processors_counter(self):
        self.assertEqual(self.minutes((None, 0), (None, 6e7)), 1)
        self.assertEqual(self.minutes((9e7, 0), (3e7, 6e7)), 1)
        self.assertIsNone(self.minutes((None, None), (None, None)))

    def test_both_counters_are_read(self):
        self.assertLessEqual({"idle", "deep"}, set(clock.look()))


class Fork(unittest.TestCase):
    def test_updates_come_from_here(self):
        self.assertEqual(update.REPO, "saketsawrav/atlas-control")


if __name__ == "__main__":
    unittest.main()
