"""The back buttons M1 and M2, and a short press of the Guide button. InputPlumber does not pass these on.

M1 and M2: the controller itself decides what they do. From the factory they act as another button or a keyboard key. While
they are remapped here, each sends a keyboard key of its own (main.py sets that), and this turns the key into what was
chosen. The controller could also report them directly, but then the sticks stop for as long as one is held.

Guide: a short press is a message without an end, which InputPlumber 0.86 ignores."""
import fcntl
import functools
import glob
import heapq
import os
import select
import struct
import threading
import time

from atlas_hold import KEYBOARD, Bus, chord, event

KEYS = {"RightPaddle1": 97, "LeftPaddle1": 54}  # Linux' numbers of right Ctrl and right Shift: nothing by themselves
GUIDE_TAP = b"\x9e\0\0\x05"
SOURCES = (*KEYS, "GuideTap")
INPUTPLUMBER = "/usr/bin/inputplumber"
EVIOCGRAB = 0x40044590
EVENT = struct.Struct("@llHHi")
TAP_SECONDS = 0.08  # also between Guide and the rest of a combination, or Steam misses it


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def find_keys(base="/sys/class/input"):
    """The controller's keyboard, or None"""
    for node in sorted(glob.glob(f"{base}/event*")):
        device = f"{node}/device"
        if (_read(f"{device}/id/vendor"), _read(f"{device}/id/product")) != ("0502", "f901"):
            continue
        words = [int(word, 16) for word in reversed(_read(f"{device}/capabilities/key").split())]
        if all(code // 64 < len(words) and words[code // 64] >> code % 64 & 1 for code in KEYS.values()):
            return f"/dev/input/{os.path.basename(node)}"
    return None


@functools.cache
def native(path=INPUTPLUMBER):
    """A newer InputPlumber (its pull request 840) knows this controller, and passes the short press on itself."""
    try:
        with open(path, "rb") as f:
            return b"Acer Atlas controller" in f.read()
    except OSError:
        return False


class Back:
    def __init__(self, find_pad, address="/run/dbus/system_bus_socket", keys=find_keys):
        self.find_pad, self.address, self.find_keys = find_pad, address, keys
        self.path, self.config, self.problem = None, {}, None  # config: source -> buttons to press
        self.lock = threading.Lock()
        self.thread, self.quit, self.ready = None, False, threading.Event()
        self.wake = os.pipe()

    def set(self, path, config):
        """Start or stop listening. An empty config lets go of everything."""
        with self.lock:
            if (path, config) == (self.path, self.config) and bool(config) == bool(self.thread and self.thread.is_alive()):
                return
            if self.thread:
                self.quit = True
                os.write(self.wake[1], b"x")
                self.thread.join(3)
                self.thread = None
            self.path, self.config, self.problem, self.quit = path, dict(config), None, False
            if not config:
                return
            self.ready.clear()
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        if not self.ready.wait(4):
            raise RuntimeError(self.problem or "the back buttons are not answering")

    def _open(self):
        """-> {file: "pad" or "keys"}"""
        files = {}
        try:
            if "GuideTap" in self.config:
                pad = self.find_pad()
                if not pad:
                    raise OSError("controller not found")
                files[os.open(pad, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)] = "pad"
            if any(source in KEYS for source in self.config):
                keys = self.find_keys()
                if not keys:
                    raise OSError("the controller's keyboard was not found")
                fd = os.open(keys, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
                files[fd] = "keys"
                try:
                    fcntl.ioctl(fd, EVIOCGRAB, 1)  # else games see a keyboard and show its keys
                except OSError:
                    pass  # another program has it
        except BaseException:
            for fd in files:
                os.close(fd)
            raise
        return files

    def _run(self):
        while not self.quit:
            files, bus = {}, None
            try:
                files = self._open()
                bus = Bus(self.address)
                self.problem = None
                self.ready.set()
                self._listen(bus, files)
            except (OSError, ValueError, struct.error) as e:  # such as after sleep, when the controller connects again
                self.problem = str(e)
            finally:
                for fd in files:
                    os.close(fd)
                if bus:
                    bus.socket.close()
            if not self.quit and select.select([self.wake[0]], [], [], 2)[0]:
                os.read(self.wake[0], 100)

    def _listen(self, bus, files):
        queue, count, free, sent, down = [], 0, {}, [], set()

        def plan(when, button, pressed):
            nonlocal count
            count += 1
            heapq.heappush(queue, (when, count, button, pressed))

        def press(source, now):
            buttons = self.config.get(source) or []
            when = max(now, free.get(source, 0))
            apart = TAP_SECONDS if buttons[:1] == ["Guide"] and len(buttons) > 1 else 0
            for i, button in enumerate(buttons):
                plan(when + apart * i, button, True)
            last = when + apart * max(0, len(buttons) - 1)
            free[source] = last + TAP_SECONDS if apart or source == "GuideTap" else last

        def release(source, now):
            when = max(now, free.get(source, 0))
            for button in reversed(self.config.get(source) or []):
                plan(when, button, False)
            free[source] = when

        def send(button, pressed):
            if button == "Keyboard":
                if pressed:
                    chord(bus, self.path, KEYBOARD)
                return
            if pressed:
                sent.append(button)
            elif button in sent:
                sent.remove(button)
            event(bus, self.path, button, pressed)

        try:
            while not self.quit:
                now = time.monotonic()
                while queue and queue[0][0] <= now:
                    _, _, button, pressed = heapq.heappop(queue)
                    send(button, pressed)
                ready, _, _ = select.select([*files, bus.socket, self.wake[0]], [], [], max(0, queue[0][0] - time.monotonic()) if queue else None)
                if self.wake[0] in ready:
                    os.read(self.wake[0], 100)
                if bus.socket in ready and not bus.socket.recv(65536):
                    raise OSError("the system bus closed the connection")
                now = time.monotonic()
                for fd in (f for f in files if f in ready):
                    data = os.read(fd, EVENT.size * 64 if files[fd] == "keys" else 64)
                    if not data:
                        raise OSError("the controller is gone")
                    if files[fd] == "pad":
                        if data[:4] == GUIDE_TAP and not any(data[4:]) and free.get("GuideTap", 0) <= now:
                            press("GuideTap", now)
                            release("GuideTap", now)
                        continue
                    for _, _, kind, code, value in EVENT.iter_unpack(data[:len(data) // EVENT.size * EVENT.size]):
                        source = next((s for s, key in KEYS.items() if key == code), None)
                        if kind != 1 or source not in self.config:
                            continue
                        if value == 1 and source not in down:
                            down.add(source)
                            press(source, now)
                        elif value == 0 and source in down:
                            down.discard(source)
                            release(source, now)
        finally:
            try:
                for button in sent[::-1]:
                    event(bus, self.path, button, False)
            except OSError:
                pass
