"""Abu Karsh, a cat desktop pet for Windows who also looks after the laptop.

  1 tap            sit and stay
  2 taps           roam freely
  3 taps           follow the mouse (press any mouse button to call it off)
  Rub his head     pet him (with or without holding the mouse button): he purrs
  Drag and let go  pick him up; he lands on his feet
  Ctrl+Alt         press both together, nothing else: a treat falls and he runs to eat it
  Right-click      menu (refresh, focus timer, reminders, junk, sounds, hide, quit)
  Ctrl+Shift+CapsLock   send him away / call him back (works from any app)

Needs Python 3, Pillow and psutil. Double-click "abu_karsh.pyw" to run without a console.
"""
import ctypes
import datetime
import json
import os
import queue
import random
import sys
import threading
import time
import tkinter as tk
import winreg
import winsound
from ctypes import wintypes

import psutil
from PIL import Image, ImageTk

import junk
from brain import (AWAY, DEFAULTS, MEMORY_FULL, MEMORY_QUIET, Care, Cat, Ledge, Rub, Taps, World,
                   drop_food)

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = os.path.join(HERE, "output", "abu_karsh.png")
META = os.path.join(HERE, "output", "abu_karsh.json")
SOUNDS = os.path.join(HERE, "sounds")
SETTINGS = os.path.join(HERE, "settings.json")
NAME = "AbuKarsh"
KEY = "#ff00ff"          # this exact colour is invisible and click-through
KEY_RGB = (255, 0, 255)
SCALE = 2                # screen pixels per art pixel
TICK_MS = 16
CHOICES = {"limit_gb": (1, 3, 5, 10), "nudge_minutes": (15, 30, 45, 60, 0)}
MEASURE_AFTER, MEASURE_EVERY = 180, 3 * 3600
RESTART_DAYS = 7
CHROME_EXE = r"google\chrome\application\chrome.exe"
CHROME_WAIT = 15        # seconds he gives Chrome to close before eating the rest
CHROME_WARNING = "Save what you are typing in Chrome first. Incognito tabs won't come back."
CHROME_STAYED = "Chrome is still open: a save question, or it runs in the background."
# bubbles and the Refresh window
PAPER, TEXT, BORDER, MAIN, BUTTON_EDGE = "#fffdf8", "#2a1a12", "#43190e", "#bf4d0c", "#b99a86"
FONT, SMALL = ("Segoe UI Semibold", 11), ("Segoe UI", 10)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

HWND, LONG_PTR = wintypes.HWND, ctypes.c_ssize_t
ENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, wintypes.LPARAM)
MONPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                             ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def _sig(fn, res, *args):
    fn.restype, fn.argtypes = res, list(args)


_sig(user32.GetParent, HWND, HWND)
_sig(user32.GetWindow, HWND, HWND, wintypes.UINT)
_sig(user32.GetWindowThreadProcessId, wintypes.DWORD, HWND, ctypes.POINTER(wintypes.DWORD))
_sig(user32.PostMessageW, wintypes.BOOL, HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.GetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int)
_sig(user32.SetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int, LONG_PTR)
_sig(user32.SetWindowPos, wintypes.BOOL, HWND, HWND, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, ctypes.c_int, wintypes.UINT)
_sig(user32.GetForegroundWindow, HWND)
_sig(user32.SetForegroundWindow, wintypes.BOOL, HWND)
_sig(user32.GetCursorPos, wintypes.BOOL, ctypes.POINTER(wintypes.POINT))
_sig(user32.GetAsyncKeyState, ctypes.c_short, ctypes.c_int)
_sig(user32.EnumWindows, wintypes.BOOL, ENUMPROC, wintypes.LPARAM)
_sig(user32.IsWindowVisible, wintypes.BOOL, HWND)
_sig(user32.IsIconic, wintypes.BOOL, HWND)
_sig(user32.IsZoomed, wintypes.BOOL, HWND)
_sig(user32.GetWindowRect, wintypes.BOOL, HWND, ctypes.POINTER(wintypes.RECT))
_sig(user32.GetClassNameW, ctypes.c_int, HWND, wintypes.LPWSTR, ctypes.c_int)
_sig(user32.GetWindowTextLengthW, ctypes.c_int, HWND)
_sig(user32.MonitorFromWindow, wintypes.HMONITOR, HWND, wintypes.DWORD)
_sig(user32.GetMonitorInfoW, wintypes.BOOL, wintypes.HMONITOR, ctypes.POINTER(MONITORINFO))
_sig(user32.EnumDisplayMonitors, wintypes.BOOL, wintypes.HDC, ctypes.c_void_p,
     MONPROC, wintypes.LPARAM)
_sig(user32.GetLastInputInfo, wintypes.BOOL, ctypes.POINTER(LASTINPUTINFO))
_sig(kernel32.GetTickCount, wintypes.DWORD)
_sig(kernel32.CreateMutexW, wintypes.HANDLE, ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
_sig(dwmapi.DwmGetWindowAttribute, ctypes.c_long, HWND, wintypes.DWORD,
     ctypes.c_void_p, wintypes.DWORD)

_sig(user32.RegisterHotKey, wintypes.BOOL, HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
_sig(user32.GetMessageW, wintypes.BOOL, ctypes.POINTER(wintypes.MSG), HWND,
     wintypes.UINT, wintypes.UINT)
_sig(kernel32.GetCurrentThreadId, wintypes.DWORD)

WM_HOTKEY, WM_CLOSE = 0x0312, 0x0010
HOTKEY_MODS = 0x0002 | 0x0004 | 0x4000      # Ctrl, Shift, no auto-repeat
VK_CAPITAL = 0x14
HOTKEY_NAME = "Ctrl+Shift+CapsLock"
MOUSE_BUTTONS = (0x01, 0x02, 0x04, 0x05, 0x06)
# Ctrl+Alt counts only if no other key or mouse button is down. Left Alt is required,
# because AltGr (right Alt) presses Ctrl too and is used for typing symbols.
MODIFIER_KEYS = {0x11, 0x12, 0xA2, 0xA3, 0xA4, 0xA5}
OTHER_KEYS = [vk for vk in range(1, 255) if vk not in MODIFIER_KEYS]
WS_EX_TRANSPARENT, WS_EX_LAYERED = 0x20, 0x80000

GWL_EXSTYLE = -20
WS_EX_TOPMOST, WS_EX_TOOLWINDOW = 0x8, 0x80
WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x40000, 0x08000000
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                 "Windows.UI.Core.CoreWindow", "XamlExplorerHostIslandWindow"}


# ---------------------------------------------------------------- Windows queries
def monitor_info(handle):
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.GetMonitorInfoW(handle, ctypes.byref(mi))
    return mi


def work_areas():
    """Usable area of every monitor; the bottom edge is the top of the taskbar."""
    found = []

    def cb(hmon, *_):
        mi = monitor_info(hmon)
        w = mi.rcWork
        area = (w.left, w.top, w.right, w.bottom)
        found.insert(0, area) if mi.dwFlags & 1 else found.append(area)  # primary first
        return True

    user32.EnumDisplayMonitors(None, None, MONPROC(cb), 0)
    return found


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value


def window_rect(hwnd):
    r = wintypes.RECT()
    # 9 = DWMWA_EXTENDED_FRAME_BOUNDS (the visible frame, without the drop shadow)
    if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def on_screen(hwnd):
    """A window you could be looking at, not a tool window, bubble or hidden one."""
    if not user32.IsWindowVisible(hwnd) or not user32.GetWindowTextLengthW(hwnd):
        return False
    cloaked = ctypes.c_int(0)
    dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
    return not cloaked.value and not user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW


def window_ledges(own, floors, headroom):
    """Visible parts of other windows' top edges. Only positions are read."""
    ledges, above = [], []

    def cb(hwnd, _):
        if hwnd == own or user32.IsIconic(hwnd) or not on_screen(hwnd) \
                or class_name(hwnd) in SHELL_CLASSES:
            return True
        l, t, r, b = window_rect(hwnd)
        if r - l < 200 or b - t < 80:
            return True
        usable = not user32.IsZoomed(hwnd) and any(
            f[1] + headroom < t < f[3] - headroom / 2 and l < f[2] and r > f[0] for f in floors)
        if usable:
            spans = [(l, r)]
            for al, at, ar, ab in above:        # cut away parts hidden by windows in front
                if at <= t < ab:
                    spans = [piece for s0, s1 in spans
                             for piece in ((s0, min(s1, al)), (max(s0, ar), s1))
                             if piece[1] - piece[0] > 0]
            for n, (s0, s1) in enumerate(spans):
                ledges.append(Ledge((hwnd, n), s0, s1, t))
        above.append((l, t, r, b))
        return True

    user32.EnumWindows(ENUMPROC(cb), 0)
    return ledges


def app_windows():
    """process id -> its main windows, the ones a normal close message goes to."""
    found = {}

    def cb(hwnd, _):
        if on_screen(hwnd) and not user32.GetWindow(hwnd, 4):       # 4 = GW_OWNER
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            found.setdefault(pid.value, []).append(hwnd)
        return True

    user32.EnumWindows(ENUMPROC(cb), 0)
    return found


def top_apps(count=6):
    procs = []
    for p in psutil.process_iter(["pid", "ppid", "name", "exe", "memory_info"]):
        memory, cmdline = p.info["memory_info"], ""
        if (p.info["name"] or "").lower() == "node.exe":     # Claude Code may run on Node
            try:
                cmdline = " ".join(p.cmdline())
            except psutil.Error:
                cmdline = "claude"      # can't tell, so leave it and its terminal alone
        procs.append({**p.info, "rss": memory.rss if memory else 0, "cmdline": cmdline})
    return junk.top_apps(procs, set(app_windows()), os.getpid(), os.environ["SystemRoot"], count)


def ask_to_close(wanted):
    """A normal close message to the apps whose path is wanted, so save questions still appear.
    Never forced."""
    windows = app_windows()
    for _, _, pids, exe in top_apps(count=None):    # look again: an older list may be out of date
        if wanted(exe):                             # not the name: two apps can share one
            for pid in pids:
                for hwnd in windows.get(pid, []):
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)


def chrome_item():
    return next(i for i in junk.catalog() if i.key == "chrome")


def fullscreen_monitor_rect(own):
    """Monitor rect if the active app is fullscreen there (video, game, slideshow)."""
    fg = user32.GetForegroundWindow()
    if not fg or fg == own or class_name(fg) in SHELL_CLASSES:
        return None
    # A big window also covers the screen when the taskbar auto-hides (maximized, or just sized
    # that way). It still has its title-bar style (WS_CAPTION), which true fullscreen drops.
    if user32.GetWindowLongPtrW(fg, -16) & 0xC00000 == 0xC00000:
        return None
    m = monitor_info(user32.MonitorFromWindow(fg, 2)).rcMonitor
    r = wintypes.RECT()
    user32.GetWindowRect(fg, ctypes.byref(r))
    if r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom:
        return m.left, m.top, m.right, m.bottom
    return None


def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def user_idle_seconds():
    info = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO))
    user32.GetLastInputInfo(ctypes.byref(info))
    return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0


class Hotkey(threading.Thread):
    """Listens for the global shortcut. Only this key combination is reported to us."""

    def __init__(self):
        super().__init__(daemon=True)
        self.pressed = threading.Event()
        self.ready = threading.Event()
        self.ok = False
        self.thread_id = 0
        self.start()
        self.ready.wait(2)

    def run(self):
        # The hotkey belongs to the thread that registers it, so it needs its own loop;
        # Tk's loop would otherwise swallow the message.
        self.thread_id = kernel32.GetCurrentThreadId()
        self.ok = bool(user32.RegisterHotKey(None, 1, HOTKEY_MODS, VK_CAPITAL))
        self.ready.set()
        msg = wintypes.MSG()
        while self.ok and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.pressed.set()


def overlay_style(hwnd, click_through):
    """No taskbar button, never takes focus, always on top."""
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    style = (style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_LAYERED)
    style = (style | WS_EX_TRANSPARENT) if click_through else style
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style & ~WS_EX_APPWINDOW)


# ---------------------------------------------------------------- start with Windows, settings
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command():
    runner = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(runner):
        runner = sys.executable
    return f'"{runner}" "{os.path.join(HERE, "abu_karsh.pyw")}" --startup'


def autostart_enabled(name=NAME):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, name)[0] == autostart_command()
    except OSError:
        return False


def set_autostart(on, name=NAME):
    """Add or remove him from this user's startup list (no admin needed)."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


def load_settings(path=SETTINGS):
    settings = dict(DEFAULTS)
    try:
        with open(path, encoding="utf-8") as fh:
            for key, value in json.load(fh).items():
                if key in DEFAULTS and type(value) is type(DEFAULTS[key]) \
                        and value in CHOICES.get(key, (value,)):
                    settings[key] = value
    except (OSError, ValueError, AttributeError):
        pass
    return settings


def save_settings(settings, path=SETTINGS):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, indent=1)
    except OSError:
        pass


def meal_words(freed, later):
    words = f"Yum. {junk.text(freed)} back!" if freed else ""
    if later:
        words += f" Close {' and '.join(i.app for i in later)} and I'll eat the rest."
    return words.strip() or "Nothing there that I can eat."


# ---------------------------------------------------------------- application
class PetApp:
    def __init__(self):
        previous = user32.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Abu Karsh")
        self.root.overrideredirect(True)
        self.root.config(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.root.attributes("-topmost", True)
        self.dpi = self.root.winfo_fpixels("1i") / 96

        with open(META) as fh:
            self.info = json.load(fh)
        self.sheet = Image.open(SHEET).convert("RGBA")
        self.s = SCALE
        self.w, self.h = self.info["width"] * SCALE, self.info["height"] * SCALE
        self.cache, self.cells = {}, {}
        self.label = tk.Label(self.root, bd=0, bg=KEY, highlightthickness=0, cursor="hand2")
        self.label.pack()

        self.settings = load_settings()
        self.floors = work_areas()
        self.world = World(self.floors, cursor=cursor_pos())
        self.cat = Cat(self.world, self.info["moves"], SCALE, eyes=self.info["eyes"])
        self.care = Care(self.settings, time.monotonic())

        self.press = None
        self.dragging = False
        self.rub = Rub(6 * SCALE)
        self.on_head = self.petted = False
        self.taps = Taps()
        self.buttons = set()
        self.combo_start, self.combo_dirty = None, False
        self.food_views = {}            # id(food) -> (window, label, hwnd)
        self.bed_view = None            # (window, picture, hwnd)
        self.bubble, self.shown = None, None    # (window, hwnd) and what it says
        self.panel = None               # the Refresh window
        self.sounding = False
        self.front = False              # a full-screen app is in front
        self.inbox = queue.Queue()      # results from background threads
        self.sizes, self.measuring = {}, False
        self.meal, self.news = None, None
        self.closing = False            # waiting for Chrome to close, to eat its junk too
        self.asked_chrome = False       # so the meal can say that it stayed open
        self.later = {}                 # key -> (item, day): eat once it is closed
        self.menu_open = False
        self.dismissed = False          # sent away with the hotkey
        self.called = False             # called by hotkey: show even over fullscreen
        self.hotkey = Hotkey()
        self.visible = True
        self.last = time.perf_counter()
        self.next_scan = self.next_raise = self.next_load = self.next_care = self.next_later = 0.0
        self.next_measure = self.last + MEASURE_AFTER
        self.last_geometry = self.last_image = None

        self.sound_var = tk.BooleanVar(value=self.settings["sounds"])
        self.autostart_var = tk.BooleanVar(value=self.settings["autostart"])
        self.focus_var = tk.BooleanVar(value=False)
        self.nudge_var = tk.IntVar(value=self.settings["nudge_minutes"])
        self.limit_var = tk.IntVar(value=self.settings["limit_gb"])
        self.bed_var = tk.BooleanVar(value=self.settings["bed"])
        self.apply_autostart()
        self.build_menu()
        self.label.bind("<ButtonPress-1>", self.on_press)
        self.label.bind("<B1-Motion>", self.on_drag)
        self.label.bind("<ButtonRelease-1>", self.on_release)
        self.label.bind("<Motion>", self.on_hover)
        self.label.bind("<Button-3>", self.on_menu)

        self.draw()
        self.root.update_idletasks()
        self.hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        # No taskbar button, no Alt+Tab entry, and clicking it never takes focus.
        style = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST) & ~WS_EX_APPWINDOW
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, style)
        self.root.deiconify()
        if previous:
            user32.SetForegroundWindow(previous)
        self.tick()

    def build_menu(self):
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Refresh", command=self.open_refresh)
        m.add_checkbutton(label="Focus for 25 minutes", variable=self.focus_var,
                          command=self.toggle_focus)
        m.add_separator()
        for label, mode in (("Sit and stay  (1 tap)", "sit"), ("Roam freely  (2 taps)", "roam"),
                            ("Follow my mouse  (3 taps)", "follow")):
            m.add_command(label=label, command=lambda mode=mode: self.cat.set_mode(mode))
        m.add_command(label="Give him a treat  (Ctrl+Alt)", command=self.give_treat)
        m.add_separator()
        m.add_checkbutton(label="Sounds", variable=self.sound_var, command=self.apply_options)
        for title, var, key, unit in (("Remind me every", self.nudge_var, "nudge_minutes", "minutes"),
                                      ("Junk alarm over", self.limit_var, "limit_gb", "GB")):
            sub = tk.Menu(m, tearoff=0)
            for n in CHOICES[key]:
                sub.add_radiobutton(label=f"{n} {unit}" if n else "Off", value=n, variable=var,
                                    command=self.apply_options)
            m.add_cascade(label=title, menu=sub)
        m.add_command(label="Eat Gradle's junk...", command=self.eat_gradle)
        m.add_checkbutton(label="Cat bed", variable=self.bed_var, command=self.apply_options)
        m.add_checkbutton(label="Start with Windows", variable=self.autostart_var,
                          command=self.apply_options)
        m.add_separator()
        if self.hotkey.ok:
            m.add_command(label=f"Hide  ({HOTKEY_NAME})", command=self.send_away)
        else:
            m.add_command(label=f"{HOTKEY_NAME} is used by another app", state="disabled")
        m.add_command(label="Quit", command=self.quit)
        self.menu = m

    def apply_options(self):
        if self.settings["nudge_minutes"] != self.nudge_var.get():
            self.settings["nudge_minutes"] = self.nudge_var.get()
            self.care.restart(time.monotonic())
        self.settings["limit_gb"] = self.limit_var.get()
        self.settings["sounds"] = self.sound_var.get()
        self.settings["bed"] = self.bed_var.get()
        if not self.settings["sounds"]:
            self.hush()
        if self.settings["autostart"] != self.autostart_var.get():
            self.settings["autostart"] = self.autostart_var.get()
            self.apply_autostart()
        save_settings(self.settings)

    def apply_autostart(self):
        try:
            set_autostart(self.settings["autostart"])
        except OSError:
            self.autostart_var.set(autostart_enabled())

    def toggle_focus(self):
        on = self.focus_var.get()
        self.care.focus(time.monotonic(), on)
        if on:
            self.hush()
        self.cat.set_focus(on)

    def quit(self):
        self.hush()
        self.root.destroy()

    # ---------------------------------------------------------- sound
    def play(self, name, loop):
        if not self.settings["sounds"] or self.care.quiet(self.front or not self.visible):
            return
        flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        winsound.PlaySound(os.path.join(SOUNDS, name + ".wav"), flags | (winsound.SND_LOOP if loop else 0))
        self.sounding = True

    def hush(self):
        if self.sounding:
            winsound.PlaySound(None, 0)
            self.sounding = False

    def sync_sound(self):
        for event in self.cat.events:
            if event[0] == "hush":
                self.hush()
            else:
                self.play(event[1], event[0] == "loop")
        self.cat.events.clear()

    # ---------------------------------------------------------- hide and call back
    def send_away(self):
        self.dismissed, self.called = True, False
        self.press, self.dragging = None, False
        self.cat.touched = False
        self.taps.count = 0
        self.hush()
        self.scan()

    def call_back(self):
        """Appear beside the mouse cursor and drop down from there."""
        self.dismissed, self.called = False, True
        x, y = cursor_pos()
        left, top, right, _ = self.world.floor_at(x, y)
        gap = 70 * self.s
        side = -1 if x + gap > right - self.w / 2 else 1
        self.cat.drag_to(min(max(x + side * gap, left + self.w / 2), right - self.w / 2),
                         max(y, top + self.h))
        self.cat.dir = -side            # look at the cursor
        self.cat.release()
        self.last = time.perf_counter()
        self.draw()                     # move first, so it never flashes at the old spot
        self.scan()

    # ---------------------------------------------------------- mouse
    def on_menu(self, e):
        self.focus_var.set(self.care.focus_until is not None)
        # A menu only closes on an outside click if its owner is in the foreground.
        previous = user32.GetForegroundWindow()
        user32.SetForegroundWindow(self.hwnd)
        self.menu_open = True
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()
            self.menu_open = False
            if previous and user32.GetForegroundWindow() == self.hwnd:
                user32.SetForegroundWindow(previous)

    def over_head(self, y):
        """Whether window row y is on the upper part of him, as he is drawn now."""
        box = self.cell(self.cat.frame).getbbox()
        return bool(box) and y < (box[1] + 0.6 * (box[3] - box[1])) * self.s

    def on_press(self, e):
        cx, cy = cursor_pos()
        self.press = (cx, cy)
        self.dragging = self.petted = False
        self.on_head = self.over_head(e.y)
        self.cat.touched = True         # hold still while the button is down
        self.rub.reset()

    def on_drag(self, e):
        if not self.press:
            return
        cx, cy = cursor_pos()
        px, py = self.press
        if not self.dragging:
            if self.on_head:
                if self.petted or self.rub.feed(cx, time.perf_counter()):
                    self.petted = True
                    self.cat.stroke()
                # Rubbing stays near the head; pulling away picks him up.
                room = (2 if self.petted else 1) * self.s
                pick_up = abs(cx - px) > 36 * room or abs(cy - py) > 21 * room
            else:
                pick_up = abs(cx - px) + abs(cy - py) > 14
            if pick_up:
                self.dragging = True
                self.cat.grab()
        if self.dragging:
            self.cat.drag_to(cx, cy + 46 * self.s)      # you hold him by the back

    def on_release(self, e):
        self.cat.touched = False
        if self.dragging:
            self.cat.release()
            self.taps.count = 0
        elif self.press and not self.petted:
            px, py = self.press
            cx, cy = cursor_pos()
            if abs(cx - px) + abs(cy - py) <= 16:
                self.taps.add(time.perf_counter())
                self.cat.touched = True         # wait for the next tap
        self.press, self.dragging = None, False
        self.rub.reset()

    def on_hover(self, e):
        """Stroking over the head without pressing counts as petting too."""
        if self.press:
            return
        if self.cat.doing == "petted":      # once he purrs, any touch anywhere keeps him going
            self.cat.stroke()
        elif not self.over_head(e.y):
            self.rub.reset()
        elif self.rub.feed(e.x, time.perf_counter()):
            self.cat.stroke()

    # ---------------------------------------------------------- drawing
    def cell(self, n):
        if n not in self.cells:
            w, h, cols = self.info["width"], self.info["height"], self.info["columns"]
            x, y = n % cols * w, n // cols * h
            self.cells[n] = self.sheet.crop((x, y, x + w, y + h))
        return self.cells[n]

    def photo(self, img):
        flat = Image.new("RGB", img.size, KEY_RGB)
        flat.paste(img, (0, 0), img.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
        return ImageTk.PhotoImage(
            flat.resize((img.width * self.s, img.height * self.s), Image.NEAREST), master=self.root)

    def image_for(self, cell, facing, gaze, in_bed=False):
        key = (cell, facing, gaze, in_bed)
        if key not in self.cache:
            img = self.cell(cell)
            if gaze:                    # his eyes follow the mouse
                g = self.info["gaze"]
                x, y = (gaze[0] + 1) * g["step"], (gaze[1] + 1) * g["step"]
                eye = self.cell(g["cell"]).crop((x, y, x + g["width"], y + g["height"]))
                img = img.copy()
                spots = self.info["eyes"][str(cell)]
                for i in (0, 2):
                    img.alpha_composite(eye, (spots[i], spots[i + 1]))
            if facing < 0:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            if in_bed:                  # up on the cushion, with the front of the basket over him
                seat = Image.new("RGBA", img.size)
                seat.paste(img, (0, -self.info["bed"]["lift"]))
                shift = self.info["width"] - 2 * self.info["centre"] if facing < 0 else 0
                seat.alpha_composite(self.cell(self.info["bed"]["front"]), (shift, 0))
                img = seat
            self.cache[key] = self.photo(img)
        return self.cache[key]

    def draw(self):
        c = self.cat
        img = self.image_for(c.frame, c.dir, c.gaze(), c.in_bed and self.world.bed is not None)
        if img is not self.last_image:
            self.label.config(image=img)
            self.last_image = img
        centre = self.info["centre"] if c.dir > 0 else self.info["width"] - self.info["centre"]
        geo = (f"{self.w}x{self.h}+{round(c.x - centre * self.s)}"
               f"+{round(c.y - self.info['ground'] * self.s)}")
        if geo != self.last_geometry:
            self.root.geometry(geo)
            self.last_geometry = geo
            self.root.update_idletasks()    # move now, don't wait for Tk to be idle

    # ---------------------------------------------------------- treats and bubbles
    def make_overlay(self):
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.config(bg=KEY)
        win.attributes("-transparentcolor", KEY)
        win.attributes("-topmost", True)
        return win

    def show_overlay(self, win, click_through):
        win.update_idletasks()
        hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
        overlay_style(hwnd, click_through)
        return hwnd

    def sync_bed(self, full):
        """His basket in the bottom right corner. Clicks go through it."""
        area = self.floors[0]
        x, floor = area[2] - 35 * self.s, area[3]       # half his basket, so it touches the edge
        self.world.bed = x if self.settings["bed"] else None
        covered = bool(full) and full[0] <= x < full[2] and full[1] <= floor - 1 < full[3]
        if not (self.visible and self.settings["bed"]) or covered:
            if self.bed_view and self.bed_view[0].state() != "withdrawn":
                self.bed_view[0].withdraw()
            return
        if not self.bed_view:
            win = self.make_overlay()
            picture = self.photo(self.cell(self.info["bed"]["whole"]))
            tk.Label(win, image=picture, bd=0, bg=KEY, highlightthickness=0).pack()
            self.bed_view = (win, picture, self.show_overlay(win, click_through=True))
        win = self.bed_view[0]
        win.geometry(f"{self.w}x{self.h}+{round(x - self.info['centre'] * self.s)}"
                     f"+{round(floor - self.info['ground'] * self.s)}")
        if win.state() == "withdrawn":
            win.deiconify()
            self.next_raise = 0.0       # so that he goes back on top of it
        win.update_idletasks()

    def give_treat(self):
        if self.visible:
            drop_food(self.world, self.s, random, area=self.world.floor_at(self.cat.x, self.cat.y))

    def sync_foods(self):
        """One small click-through window per treat; they never block your mouse."""
        alive = {id(f): f for f in self.world.foods if f.bites > 0}
        for key in [k for k in self.food_views if k not in alive]:
            self.food_views.pop(key)[0].destroy()
        for key, f in alive.items():
            if key not in self.food_views:
                win = self.make_overlay()
                treat = self.cell(self.info["treats"][f.kind])
                picture = self.photo(treat.crop(treat.getbbox()))
                label = tk.Label(win, image=picture, bd=0, bg=KEY, highlightthickness=0)
                label.pack()
                hwnd = self.show_overlay(win, click_through=True)
                self.food_views[key] = (win, picture, hwnd)
            win, picture, _ = self.food_views[key]
            win.geometry(f"{picture.width()}x{picture.height()}+{round(f.x - picture.width() / 2)}"
                         f"+{round(f.y - picture.height())}")
            if win.state() == "withdrawn":
                win.deiconify()
            win.update_idletasks()

    def button(self, parent, label, command, main=False):
        """A button in the preview's style. Returns the thing to pack."""
        edge = tk.Frame(parent, bg=MAIN if main else BUTTON_EDGE, padx=1, pady=1)
        bg, fg = (MAIN, "white") if main else ("white", TEXT)
        tk.Button(edge, text=label, command=command, font=FONT, bg=bg, fg=fg, relief="flat", bd=0,
                  activebackground=bg, activeforeground=fg, cursor="hand2",
                  padx=round(9 * self.dpi), pady=round(2 * self.dpi)).pack()
        return edge

    def build_bubble(self, words, buttons):
        px = lambda n: round(n * self.dpi)
        win = self.make_overlay()
        box = tk.Frame(win, bg=PAPER, padx=px(12), pady=px(8), highlightthickness=px(2),
                       highlightbackground=BORDER, highlightcolor=BORDER)
        box.pack()
        tk.Label(box, text=words, bg=PAPER, fg=TEXT, font=FONT, wraplength=px(270),
                 justify="center").pack()
        if buttons:
            row = tk.Frame(box, bg=PAPER)
            row.pack(pady=(px(7), 0))
            for n, (label, action) in enumerate(buttons):
                self.button(row, label, action, main=n == 0).pack(side="left", padx=px(3))
        hwnd = self.show_overlay(win, click_through=not buttons)
        return win, hwnd

    def sync_bubble(self):
        said = (self.cat.bubble or self.cat.question) if self.visible else None
        if said != self.shown:
            if self.bubble:
                self.bubble[0].destroy()
            self.shown, self.bubble = said, self.build_bubble(*said) if said else None
        if not self.bubble:
            return
        win, c = self.bubble[0], self.cat
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        area = self.world.floor_at(c.x, c.y)
        above = 58 if c.base == "stand" else 64
        left = min(max(c.x + c.dir * 8 * self.s - w / 2, area[0] + 4), area[2] - w - 4)
        top = max(area[1] + 4, c.y - above * self.s - h)
        win.geometry(f"+{round(left)}+{round(top)}")
        if win.state() == "withdrawn":
            win.deiconify()
        win.update_idletasks()

    def say(self, words):
        """Answer something you just asked for."""
        if self.visible and not self.cat.air:
            self.cat.cheer(words)
        else:
            self.news = words

    # ---------------------------------------------------------- junk
    def background(self, work, done):
        def job():
            try:
                result = work()
            except Exception:           # nothing may stop the pet; done() gets None
                result = None
            self.inbox.put((done, result))
        threading.Thread(target=job, daemon=True).start()

    def measure(self):
        if not self.measuring:
            self.measuring = True
            self.background(lambda: junk.measure(junk.catalog()), self.measured)

    def measured(self, sizes):
        self.measuring = False
        if sizes is not None:
            self.sizes = sizes

    def junk_total(self):
        return sum(n for key, n in self.sizes.items() if key not in self.later)

    def chrome_choices(self, food=None):
        return [("Close Chrome and clean", lambda: self.close_chrome(food)),
                ("Just clean", lambda: self.eat_junk(food))]

    def alarm(self, total):
        words = f"Too much junk! {junk.text(total)}. Can I eat it?"
        if self.sizes.get("chrome", 0) >= junk.MB and chrome_item().in_use():
            self.cat.offer(f"{words} {CHROME_WARNING}", self.chrome_choices(), "angry")
        else:
            self.cat.ask(words, self.eat_junk, angry=True)

    def check_memory(self):
        """Look at Chrome and the junk off the screen's thread, then ask."""
        def look():
            is_open = chrome_item().in_use()
            return (junk.measure(junk.catalog()), is_open,
                    junk.memory_used("chrome.exe") if is_open else 0)
        self.background(look, self.memory_question)

    def memory_question(self, report):
        if report is None:
            return
        if (self.meal or self.closing or not self.visible or not self.cat.free()
                or self.care.quiet(self.front) or self.world.user_idle > AWAY):
            self.care.memory_at = 0     # not a good moment after all: try again
            return
        self.sizes, is_open, used = report
        food = any(n >= junk.MB for n in self.sizes.values())
        words = MEMORY_FULL
        if is_open:
            words += f" Chrome is using {junk.text(used)}. {CHROME_WARNING}"
            buttons = self.chrome_choices() if food else [("Close Chrome", lambda: self.close_chrome([]))]
        else:
            buttons = [("Show apps", self.open_refresh)]
            if food:
                buttons.append(("Just clean", self.eat_junk))
        self.cat.offer(words, buttons, "tired", topic="memory")

    def close_chrome(self, food=None):
        """Only ever from your click: ask Chrome to close, wait for it, then eat."""
        if self.meal or self.closing:
            return self.say("Wait, I'm still eating.")
        chrome = chrome_item()
        self.closing = True
        if food != []:
            self.later.pop("chrome", None)      # it is part of this meal now
        ask_to_close(lambda exe: exe.endswith(CHROME_EXE))
        self.say("Closing Chrome.")

        def wait():
            end = time.monotonic() + CHROME_WAIT
            while chrome.in_use() and time.monotonic() < end:
                time.sleep(0.2)
            return chrome.in_use()
        self.background(wait, lambda stayed: self.chrome_waited(food, stayed))

    def chrome_waited(self, food, stayed):
        self.closing = False
        if food == []:                  # no junk: closing it was all you asked for
            self.news = CHROME_STAYED if stayed else "Chrome is closed."
        else:
            self.asked_chrome = True
            self.eat_junk(food)         # still open: its part waits in self.later

    def eat_junk(self, items=None):
        """Only ever called from a button you clicked."""
        if self.meal or self.closing:
            return self.say("Wait, I'm still eating.")
        items = items or [i for i in junk.catalog() if self.sizes.get(i.key, 1)]
        self.meal = junk.Meal(items)
        self.cat.eat_junk()

    def finish_meal(self):
        meal, self.meal = self.meal, None
        today = datetime.date.today()
        browsers = [i for i in meal.later if i.key != "gradle"]
        for item in browsers:
            self.later[item.key] = (item, today)
        self.news = meal_words(meal.freed, browsers)
        if self.asked_chrome and any(i.key == "chrome" for i in browsers):
            self.news = f"{CHROME_STAYED} {self.news}"
        self.asked_chrome = False
        if len(browsers) < len(meal.later):
            self.news = "Gradle started running, so I left the rest of its junk."
        for item in meal.items:
            self.sizes.pop(item.key, None)
        self.measure()

    def eat_later(self):
        """The part of a yes that waited for a browser to close. It ends with the day."""
        today = datetime.date.today()
        self.later = {k: v for k, v in self.later.items() if v[1] == today}
        ready = [item for item, _ in self.later.values() if not item.in_use()]
        if ready:
            for item in ready:
                del self.later[item.key]
            self.eat_junk(ready)

    def eat_gradle(self):
        item = junk.gradle()
        if self.meal:
            return self.say("Wait, I'm still eating.")
        if item.busy():
            return self.say("Close Android Studio first. Gradle is still running.")
        self.say("Let me count Gradle's junk. It can take a minute.")
        self.background(lambda: junk.size(item), lambda n: self.ask_gradle(item, n))

    def ask_gradle(self, item, n):
        if not n or n < junk.MB:
            return self.say("There is no Gradle junk to eat.")
        words = f"Eat Gradle's junk? {junk.text(n)}. Your next build downloads it again."
        self.cat.ask(words, lambda: self.eat_junk([item]))

    # ---------------------------------------------------------- the Refresh window
    def open_refresh(self):
        if self.panel and self.panel.winfo_exists():
            self.panel.destroy()
        win = self.panel = tk.Toplevel(self.root)
        win.title("Abu Karsh - Refresh")
        win.config(bg=PAPER, padx=round(18 * self.dpi), pady=round(14 * self.dpi))
        win.resizable(False, False)
        win.attributes("-topmost", True)
        area = self.floors[0]
        win.geometry(f"+{area[2] - round(430 * self.dpi)}+{area[1] + round(90 * self.dpi)}")
        tk.Label(win, text="Looking around...", bg=PAPER, fg=TEXT, font=FONT).pack()

        def look():
            items = junk.catalog()
            return (items, junk.measure(items), {i.key for i in items if i.in_use()},
                    top_apps(), int((time.time() - psutil.boot_time()) // 86400))
        self.background(look, lambda report: self.fill_refresh(win, report))

    def fill_refresh(self, win, report):
        if not win.winfo_exists():
            return
        for child in win.winfo_children():
            child.destroy()
        px = lambda n: round(n * self.dpi)

        def text(words, font=SMALL, **place):
            tk.Label(win, text=words, bg=PAPER, fg=TEXT, font=font, justify="left",
                     wraplength=px(360)).pack(anchor="w", **place)
        if report is None:
            return text("I couldn't look around just now. Try again.")
        items, sizes, busy, apps, days = report
        self.sizes = dict(sizes)

        text("Junk I can eat", FONT)
        food = [i for i in items if sizes[i.key] >= junk.MB]
        for item in food:
            note = f"  (after you close {item.app})" if item.key in busy else ""
            text(f"{item.name}: {junk.text(sizes[item.key])}{note}")
        if food:
            def then(action):
                return lambda: (win.destroy(), action())
            if "chrome" in busy and any(i.key == "chrome" for i in food):
                text(CHROME_WARNING, pady=(px(6), 0))
                row = tk.Frame(win, bg=PAPER)
                row.pack(anchor="w", pady=px(6))
                for n, (label, action) in enumerate(self.chrome_choices(food)):
                    self.button(row, label, then(action), main=n == 0).pack(side="left", padx=(0, px(6)))
            else:
                self.button(win, "Eat it", then(lambda: self.eat_junk(food)),
                            main=True).pack(anchor="w", pady=px(6))
        else:
            text("No junk worth eating.")

        text("Using the most memory", FONT, pady=(px(12), 0))
        ticks = []
        for name, used, _, exe in apps:
            tick = tk.BooleanVar(value=False)
            tk.Checkbutton(win, text=f"{name}: {junk.text(used)}", variable=tick, bg=PAPER, fg=TEXT,
                           activebackground=PAPER, font=SMALL).pack(anchor="w")
            ticks.append((exe, tick))
        if apps:
            def close():
                exes = {exe for exe, tick in ticks if tick.get()}
                if exes:
                    win.destroy()
                    self.close_apps(exes)
            self.button(win, "Close ticked", close).pack(anchor="w", pady=px(6))
        else:
            text("Nothing open that I may close.")
        if days >= RESTART_DAYS:
            text(f"A restart would help. The last one was {days} days ago.", pady=(px(10), 0))

    def close_apps(self, exes):
        ask_to_close(exes.__contains__)
        self.say("I asked them to close. Answer any save questions.")

    # ---------------------------------------------------------- loop
    def scan(self):
        self.floors = work_areas() or self.floors
        self.world.floors = self.floors
        self.world.ledges = window_ledges(self.hwnd, self.floors, 90 * self.s)
        full = fullscreen_monitor_rect(self.hwnd)
        self.front = bool(full)
        covered = bool(full) and full[0] <= self.cat.x < full[2] and full[1] <= self.cat.y - 1 < full[3]
        if not covered:
            self.called = False
        show = not self.dismissed and (not covered or self.called)
        if show != self.visible:
            self.visible = show
            if show:
                self.root.deiconify()
                self.next_raise = 0.0
            else:
                self.hush()
                self.root.withdraw()
                for view in self.food_views.values():
                    view[0].withdraw()
                self.sync_bubble()
        self.sync_bed(full)

    def poll_combo(self, now):
        """True once when Ctrl and Alt were pressed together, with nothing else, and let go."""
        down = lambda vk: bool(user32.GetAsyncKeyState(vk) & 0x8000)
        if (down(0xA2) or down(0xA3)) and down(0xA4):
            if self.combo_start is None:
                self.combo_start, self.combo_dirty = now, False
            if not self.combo_dirty:        # only checks that nothing else is held down
                self.combo_dirty = any(down(vk) for vk in OTHER_KEYS)
            return False
        fire = (self.combo_start is not None and not self.combo_dirty
                and now - self.combo_start < 2.0)
        self.combo_start = None
        return fire

    def poll_buttons(self):
        """True when a mouse button (left, right, middle or side) has just gone down."""
        down = {vk for vk in MOUSE_BUTTONS if user32.GetAsyncKeyState(vk) & 0x8000}
        new = bool(down - self.buttons)
        self.buttons = down
        return new

    def care_step(self, now):
        """Anything to tell you? Only when he can be interrupted."""
        # While you are away he sleeps and can't be interrupted, but Care must still hear the
        # time pass, so the reminders you miss are skipped.
        away = self.world.user_idle > AWAY
        if self.cat.asking("memory"):   # the quiet hour starts when the question goes
            self.care.memory_at = time.monotonic() + MEMORY_QUIET
        if not away and not self.cat.free():
            return
        quiet = self.care.quiet(self.front)
        if self.news and not quiet and not away:
            self.cat.cheer(self.news)
            self.news = None
            return
        if self.later and not quiet and not away and not self.meal and not self.closing and now >= self.next_later:
            self.next_later = now + 10
            self.eat_later()
            return
        due = self.care.due(time.monotonic(), datetime.date.today().isoformat(),
                            away, self.front,
                            0 if self.meal or self.closing else self.junk_total(),
                            self.world.memory_full and not (self.meal or self.closing))
        if not due:
            return
        what, detail = due
        if what == "junk":
            save_settings(self.settings)        # remember that today's alarm happened
            self.alarm(detail)
        elif what == "memory":
            self.check_memory()
        elif what == "nudge":
            self.cat.nudge(detail)
        else:
            self.cat.set_focus(False)
            self.cat.cheer(detail)

    def tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        try:
            self.world.mouse_pressed = self.poll_buttons()
            if self.poll_combo(now):
                self.give_treat()
            if self.hotkey.pressed.is_set():
                self.hotkey.pressed.clear()
                self.send_away() if self.visible else self.call_back()
            taps = self.taps.take(now, button_down=bool(self.press))
            if taps:
                self.cat.touched = False
                self.cat.tapped(taps)
            if now >= self.next_scan:
                self.next_scan = now + 0.25
                self.scan()
            while not self.inbox.empty():
                done, result = self.inbox.get()
                done(result)
            if self.meal and self.meal.done and self.cat.doing != "eat":
                self.finish_meal()
            if now >= self.next_load:       # his moods follow the laptop's
                self.next_load = now + 2.0
                self.world.busy = psutil.cpu_percent(None) >= 60
                self.world.memory_full = psutil.virtual_memory().percent >= 90
            if now >= self.next_measure:
                self.next_measure = now + MEASURE_EVERY
                self.measure()
            if self.visible:
                self.world.cursor = cursor_pos()
                self.world.user_idle = user_idle_seconds()
                self.cat.update(dt, self.world)
                if now >= self.next_care:
                    self.next_care = now + 1.0
                    self.care_step(now)
                self.sync_sound()           # in the same tick as the move
                self.sync_foods()
                self.draw()
                self.sync_bubble()
                if now >= self.next_raise and not self.menu_open:      # stay above newly opened topmost windows
                    self.next_raise = now + 1.0
                    # HWND_TOPMOST, with NOSIZE | NOMOVE | NOACTIVATE
                    handles = [self.bed_view[2]] if self.bed_view else []      # first, so under him
                    handles += [self.hwnd] + [v[2] for v in self.food_views.values()]
                    for h in handles + ([self.bubble[1]] if self.bubble else []):
                        user32.SetWindowPos(h, HWND(-1), 0, 0, 0, 0, 0x13)
            else:
                self.cat.events.clear()
        finally:
            if self.root.winfo_exists():
                self.root.after(TICK_MS if self.visible else 60, self.tick)

    def run(self):
        self.root.mainloop()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # crisp pixels, true coordinates
    except (AttributeError, OSError):
        pass
    if "--startup" in sys.argv:                          # let the desktop finish loading
        time.sleep(8)
    kernel32.CreateMutexW(None, False, "AbuKarshDesktopPet")
    if ctypes.get_last_error() == 183:                   # already running
        sys.exit(0)
    PetApp().run()


if __name__ == "__main__":
    main()
