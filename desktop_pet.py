"""Chick desktop pet for Windows.

  1 tap            sit and stay
  2 taps           roam freely
  3 taps           follow the mouse (press any mouse button to call it off)
  Peeping          when he asks for food he says it in a speech bubble and chirps
                   (switch the sound off in the menu)
  Ctrl+Alt         press both together, nothing else: a treat falls from a random
                   spot and he runs over to eat it. He also asks for food now and then.
  Rub its head     pet it (with or without holding the mouse button): hearts
  Drag and let go  pick it up and toss it
  Right-click      menu (actions, chase on/off, calm mode, hide, quit)
  Ctrl+Shift+CapsLock   send it away / call it back (works from any app)
  The crow         now and then one comes for him. Click it 3 times to drive it off.
                   If it gets away with him, only Ctrl+Shift+CapsLock brings him home.

Needs Python 3 + Pillow. Double-click "start_chick.pyw" to run without a console.
"""
import ctypes
import json
import os
import random
import sys
import threading
import time
import tkinter as tk
import winreg
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFont, ImageTk

import chick_sounds
from brain import Chick, Ledge, Rub, Taps, World, drop_food

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = os.path.join(HERE, "output", "chick_spritesheet.png")
META = os.path.join(HERE, "output", "chick_spritesheet.json")
KEY = "#ff00ff"          # this exact colour is invisible and click-through
KEY_RGB = (255, 0, 255)
HEAD = 14                # extra sprite pixels above the frame for emotes
HEAD_ZONE = HEAD + 29    # presses above this line (sprite pixels) are on the head
TICK_MS = 16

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

WM_HOTKEY = 0x0312
HOTKEY_MODS = 0x0002 | 0x0004 | 0x4000      # Ctrl, Shift, no auto-repeat
VK_CAPITAL = 0x14
HOTKEY_NAME = "Ctrl+Shift+CapsLock"
MOUSE_BUTTONS = (0x01, 0x02, 0x04, 0x05, 0x06)
# Ctrl+Alt counts only if no other key or mouse button is down. Left Alt is required,
# because AltGr (right Alt) presses Ctrl too and is used for typing symbols.
MODIFIER_KEYS = {0x11, 0x12, 0xA2, 0xA3, 0xA4, 0xA5}
OTHER_KEYS = [vk for vk in range(1, 255) if vk not in MODIFIER_KEYS]
WS_EX_TRANSPARENT, WS_EX_LAYERED = 0x20, 0x80000
CROW_FEET = 32                  # sprite row of the crow's talons inside its frame
HEART_SECONDS = 7.0
FOOD_W, FOOD_H = 17, 9          # treat picture size, in sprite pixels
FOOD_LEAD = 3                   # sprite pixels of the picture left of the beak tip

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


def window_ledges(own, floors, headroom):
    """Visible parts of other windows' top edges. Only positions are read."""
    ledges, above = [], []

    def cb(hwnd, _):
        if hwnd == own or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        cloaked = ctypes.c_int(0)
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value or class_name(hwnd) in SHELL_CLASSES:
            return True
        if not user32.GetWindowTextLengthW(hwnd):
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


def fullscreen_monitor_rect(own):
    """Monitor rect if the active app is fullscreen there (video, game, slideshow)."""
    fg = user32.GetForegroundWindow()
    if not fg or fg == own or class_name(fg) in SHELL_CLASSES:
        return None
    # A maximized window also covers the screen when the taskbar auto-hides.
    # It still has its title-bar style (WS_CAPTION), which true fullscreen drops.
    has_caption = user32.GetWindowLongPtrW(fg, -16) & 0xC00000 == 0xC00000
    if user32.IsZoomed(fg) and has_caption:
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


# ---------------------------------------------------------------- start with Windows
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart_command():
    runner = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(runner):
        runner = sys.executable
    return f'"{runner}" "{os.path.join(HERE, "start_chick.pyw")}" --startup'


def autostart_enabled(name="ChickPet"):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, name)[0] == autostart_command()
    except OSError:
        return False


def set_autostart(on, name="ChickPet"):
    """Add or remove the chick from this user's startup list (no admin needed)."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------- sprites
EMOTES = {
    "heart": (["##.##", "#####", "#####", ".###.", "..#.."], "ff5c7a"),
    "surprise": (["##", "##", "##", "..", "##"], "ffb020"),
    "note": (["..###", "..#.#", "..#..", "###..", "###.."], "5a7fe0"),
    "food": ([".##.", "####", "####", ".##."], "e8a317"),
    "angry": (["##.##", "#...#", ".....", "#...#", "##.##"], "e04a30"),
}


def emote_image(name):
    rows, colour = EMOTES[name]
    w, h = len(rows[0]) + 2, len(rows) + 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fill = tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    dots = {(x + 1, y + 1) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "#"}
    for x, y in dots:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                im.putpixel((x + dx, y + dy), (90, 40, 40, 255))
    for p in dots:
        im.putpixel(p, fill)
    return im


FOOD_LOOK = {   # picture rows, fill colour, shade colour
    "seeds": ([".dd.", "oood", ".oo."], "c9953c", "8c6020"),
    "corn": ([".oo.", "oooo", ".dd."], "ffd23c", "e0a010"),
    "worm": (["oOoOo", ".ddd."], "f08aa0", "d96a85"),
}
FOOD_SLOTS = [(0, 4), (5, 4), (10, 4), (2, 0), (7, 0), (11, 0)]


def food_image(kind, bites):
    """A little pile of treats; one piece disappears with every bite."""
    rows, fill, shade = FOOD_LOOK[kind]
    colours = {"o": fill, "O": shade, "d": shade}
    im = Image.new("RGBA", (FOOD_W, FOOD_H), (0, 0, 0, 0))
    for sx, sy in FOOD_SLOTS[:max(0, bites)]:
        dots = {(sx + x + 1, sy + y + 1): colours[ch]
                for y, row in enumerate(rows) for x, ch in enumerate(row) if ch in colours}
        for (x, y) in dots:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if q not in dots and 0 <= q[0] < FOOD_W and 0 <= q[1] < FOOD_H:
                        im.putpixel(q, (90, 58, 26, 255))
        for (x, y), col in dots.items():
            if 0 <= x < FOOD_W and 0 <= y < FOOD_H:
                im.putpixel((x, y), tuple(int(col[i:i + 2], 16) for i in (0, 2, 4)) + (255,))
    return im


INK, PAPER = (90, 58, 26), (255, 249, 224)


def speech_font(scale):
    for name in ("segoeuib.ttf", "arialbd.ttf", "verdanab.ttf"):
        try:
            return ImageFont.truetype(name, round(5.2 * scale))
        except OSError:
            continue
    return ImageFont.load_default(size=round(5.2 * scale))


def speech_image(full, shown, scale, tail_x, font):
    """A pixel-style speech bubble sized for the whole sentence, showing its first
    `shown` letters, so the bubble stays still while the words type in."""
    u = scale
    ascent, descent = font.getmetrics()
    text_w = round(font.getlength(full))
    w = text_w + 2 * (3 * u + u) + 2
    h = ascent + descent + 2 * (2 * u + u)
    im = Image.new("RGB", (w, h + 2 * u), KEY_RGB)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], fill=INK)
    d.rectangle([u, u, w - 1 - u, h - 1 - u], fill=PAPER)
    for cx, cy in ((0, 0), (w - u, 0), (0, h - u), (w - u, h - u)):      # clip the corners
        d.rectangle([cx, cy, cx + u - 1, cy + u - 1], fill=KEY_RGB)
    tail_x = int(min(max(tail_x, 5 * u), w - 5 * u))
    d.rectangle([tail_x - 3 * u, h - u, tail_x + 3 * u - 1, h - 1], fill=INK)
    d.rectangle([tail_x - 2 * u, h - u, tail_x + 2 * u - 1, h - 1], fill=PAPER)
    d.rectangle([tail_x - 2 * u, h, tail_x + 2 * u - 1, h + u - 1], fill=INK)
    d.rectangle([tail_x - u, h, tail_x + u - 1, h + u - 1], fill=PAPER)
    d.rectangle([tail_x - u, h + u, tail_x + u - 1, h + 2 * u - 1], fill=INK)
    d.text((4 * u, 3 * u - 1), full[:shown], font=font, fill=INK)
    return im


HEART = ["..####...####..", ".######.######.", "###############", "###############",
         "###############", ".#############.", "..###########..", "...#########...",
         "....#######....", ".....#####.....", "......###......", ".......#......."]
CRACK = [7, 7, 6, 7, 8, 7, 6, 7, 8, 7, 7, 7]
HEART_W, HEART_H = 44, 34


def broken_heart_image(age):
    """The heart beats, cracks down the middle, then the halves fall apart with tears."""
    im = Image.new("RGBA", (HEART_W, HEART_H), (0, 0, 0, 0))
    apart = max(0.0, age - 1.6)
    slide, drop = min(7.0, apart * 9), min(11.0, apart * apart * 7)
    beat = -1 if age < 1.0 and int(age * 6) % 2 else 0
    cracked = 0 if age < 1.0 else min(len(HEART), int((age - 1.0) * 24))
    dots = {}
    for y, row in enumerate(HEART):
        for x, ch in enumerate(row):
            if ch != "#":
                continue
            left = x < CRACK[y]
            if x == CRACK[y] and y < cracked:
                if apart:
                    continue
                dots[(14 + x, 5 + y + beat)] = (70, 12, 28, 255)
                continue
            lean = slide + (slide * 0.45) * (1 - y / len(HEART))        # tops tip outward
            px = 14 + x + round(-lean if left else lean)
            py = 5 + y + beat + round(drop * (1.0 if left else 0.85))
            shine = (x, y) in ((3, 2), (2, 3), (3, 3))
            dots[(px, py)] = (255, 190, 205, 255) if shine else (232, 62, 92, 255)
    inside = lambda q: 0 <= q[0] < HEART_W and 0 <= q[1] < HEART_H
    for (x, y) in dots:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in dots and inside(q):
                im.putpixel(q, (88, 18, 40, 255))
    for q, colour in dots.items():
        if inside(q):
            im.putpixel(q, colour)
    if apart > 0.3:
        for n, x in enumerate((19, 24, 22)):
            y = int(14 + ((apart * 17 + n * 7) % 18))
            for q in ((x, y), (x, y + 1), (x - 1, y + 1)):
                if inside(q) and q not in dots:
                    im.putpixel(q, (96, 170, 255, 255))
    return im


def overlay_style(hwnd, click_through):
    """No taskbar button, never takes focus, always on top."""
    style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    style = (style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_LAYERED)
    style = (style | WS_EX_TRANSPARENT) if click_through else style
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style & ~WS_EX_APPWINDOW)


def load_frames():
    """Cut the sheet into frames. Alpha is made all-or-nothing so no pink fringe shows."""
    with open(META) as fh:
        meta = json.load(fh)
    sheet = Image.open(SHEET).convert("RGBA")
    frames = {}
    for name, anim in meta["animations"].items():
        cut = []
        for i, (x, y, w, h) in enumerate(anim["rects"]):
            fr = sheet.crop((x, y, x + w, y + h))
            hard = fr.getchannel("A").point(lambda v: 255 if v >= 128 else 0)  # drops shadow
            fr.putalpha(hard)
            if name == "jump" and 1 <= i <= 5:
                # The sheet draws the jump height into the frame. The pet window does
                # the real movement, so put the feet back on the baseline.
                lift = h - fr.getbbox()[3]
                moved = Image.new("RGBA", fr.size, (0, 0, 0, 0))
                moved.paste(fr, (0, lift))
                fr = moved
            cut.append(fr)
        frames[name] = cut
    return frames, meta["frame_width"], meta["frame_height"]


# ---------------------------------------------------------------- application
class PetApp:
    def __init__(self):
        previous = user32.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("Chick")
        self.root.overrideredirect(True)
        self.root.config(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.root.attributes("-topmost", True)

        self.frames, self.fw, self.fh = load_frames()
        self.scale = max(2, round(2.4 * self.root.winfo_fpixels("1i") / 96))
        self.w, self.h = self.fw * self.scale, (self.fh + HEAD) * self.scale
        self.emotes = {n: emote_image(n) for n in EMOTES}
        self.cache = {}
        self.label = tk.Label(self.root, bd=0, bg=KEY, highlightthickness=0, cursor="hand2")
        self.label.pack()

        self.floors = work_areas()
        self.world = World(self.floors, cursor=cursor_pos())
        self.chick = Chick(self.world, self.scale)

        self.press = None
        self.dragging = False
        self.trail = []
        self.rub = Rub(4 * self.scale)
        self.on_head = self.petted = False
        self.taps = Taps()
        self.buttons = set()
        self.combo_start, self.combo_dirty = None, False
        self.speech_view = None         # [window, label, hwnd, picture key]
        self.speech_cache = {}
        self.font = speech_font(self.scale)
        try:
            self.peeps = chick_sounds.ensure_sounds(os.path.join(HERE, "output", "sounds"))
        except OSError:
            self.peeps = []
        self.crow_view = None           # [window, label, hwnd, picture key]
        self.crow_cache = {}
        self.heart = None               # [started, (x, y), window, label, hwnd, picture]
        try:
            self.effects = chick_sounds.ensure_effects(os.path.join(HERE, "output", "sounds"))
        except OSError:
            self.effects = {}
        self.food_views = {}            # id(food) -> (window, label, hwnd, picture key)
        self.food_cache = {}
        self.hidden_until = 0.0
        self.menu_open = False
        self.dismissed = False          # sent away with the hotkey
        self.called = False             # called by hotkey: show even over fullscreen
        self.hotkey = Hotkey()
        # Without the shortcut there would be no way to get him back, so no crows then.
        self.chick.crows = self.hotkey.ok
        self.visible = True
        self.last = time.perf_counter()
        self.next_scan = self.next_raise = 0.0
        self.last_geometry = self.last_image = None

        self.follow_var = tk.BooleanVar(value=False)
        self.asks_var = tk.BooleanVar(value=True)
        self.sound_var = tk.BooleanVar(value=True)
        self.crow_var = tk.BooleanVar(value=True)
        self.autostart_var = tk.BooleanVar(value=autostart_enabled())
        self.chase_var = tk.BooleanVar(value=False)
        self.calm_var = tk.BooleanVar(value=False)
        self.perch_var = tk.BooleanVar(value=True)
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
        m.add_checkbutton(
            label="Follow my mouse  (3 taps)", variable=self.follow_var,
            command=lambda: self.set_mode("follow" if self.follow_var.get() else "roam"))
        m.add_command(label="Sit and stay  (1 tap)", command=lambda: self.set_mode("sit"))
        m.add_command(label="Roam freely  (2 taps)", command=lambda: self.set_mode("roam"))
        m.add_separator()
        for label, action in (("Walk", "walk"), ("Run", "run"), ("Jump", "jump"),
                              ("Play", "play"), ("Stretch", "stretch"),
                              ("Sleep on taskbar", "sleep"),
                              ("Hop onto a window", "perch")):
            m.add_command(label=label, command=lambda a=action: self.menu_action(a))
        m.add_separator()
        m.add_checkbutton(label="Chase mouse by itself", variable=self.chase_var,
                          command=self.apply_options)
        m.add_checkbutton(label="Sit on window tops", variable=self.perch_var)
        m.add_checkbutton(label="Calm mode (stay quiet)", variable=self.calm_var,
                          command=self.apply_options)
        m.add_command(label="Give him food  (Ctrl+Alt)", command=self.give_food)
        m.add_checkbutton(label="He asks for food", variable=self.asks_var,
                          command=lambda: setattr(self.chick, "asks_food", self.asks_var.get()))
        m.add_checkbutton(label="Sounds", variable=self.sound_var)
        ready = "normal" if self.hotkey.ok else "disabled"
        m.add_checkbutton(label="Crow visits", variable=self.crow_var, state=ready,
                          command=lambda: setattr(self.chick, "crows", self.crow_var.get()))
        m.add_command(label="Call a crow now", state=ready, command=self.call_crow)
        m.add_checkbutton(label="Start with Windows", variable=self.autostart_var,
                          command=self.toggle_autostart)
        m.add_command(label="Hide for 15 minutes", command=lambda: self.hide_for(900))
        m.add_separator()
        if self.hotkey.ok:
            m.add_command(label=f"Send away  ({HOTKEY_NAME})", command=self.send_away)
        else:
            m.add_command(label=f"{HOTKEY_NAME} is used by another app", state="disabled")
        m.add_command(label="Quit", command=self.root.destroy)
        self.menu = m

    def set_mode(self, mode):
        self.chick.set_mode(mode, self.world)
        self.follow_var.set(self.chick.follow)

    def stop_following(self):
        self.follow_var.set(False)
        self.chick.set_follow(False)

    def apply_options(self):
        if self.calm_var.get():
            self.stop_following()
            self.chick.stay = False
        self.chick.chase_enabled = self.chase_var.get()
        self.chick.calm = self.calm_var.get()
        if self.chick.calm:
            self.chick.request("sit", self.world)

    def menu_action(self, action):
        self.stop_following()           # a direct order replaces following and staying
        self.chick.stay = False
        self.chick.request(action, self.world)

    def hide_for(self, seconds):
        if self.chick.crow:
            return
        self.hidden_until = time.time() + seconds

    def call_crow(self):
        if self.visible:
            self.chick.call_crow(self.world)

    def send_away(self):
        if self.chick.crow:
            return                      # no sneaking out from under the crow
        self.dismissed, self.called = True, False
        self.press, self.dragging = None, False
        self.chick.touched = False
        self.taps.count = 0
        self.scan()

    def call_back(self):
        """Appear beside the mouse cursor and drop down from there."""
        self.dismissed, self.called, self.hidden_until = False, True, 0.0
        if self.chick.state == "taken":
            self.chick.rescue()
            self.close_heart()
        x, y = cursor_pos()
        left, top, right, _ = self.world.floor_at(x, y)
        gap = 45 * self.scale
        side = -1 if x + gap > right - self.w / 2 else 1
        self.chick.drag_to(min(max(x + side * gap, left + self.w / 2), right - self.w / 2),
                           max(y, top + self.h))
        self.chick.dir = -side          # look at the cursor
        self.chick.release(0, 0)
        self.chick.say("heart", 2.0)
        self.last = time.perf_counter()
        self.draw()                     # move first, so it never flashes at the old spot
        self.scan()

    # ---------------------------------------------------------- mouse
    def on_menu(self, e):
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

    def on_press(self, e):
        cx, cy = cursor_pos()
        self.press = (cx, cy, self.chick.x - cx, self.chick.y - cy)
        self.dragging = self.petted = False
        self.on_head = e.y < HEAD_ZONE * self.scale
        self.chick.touched = True       # hold still while the button is down
        self.rub.reset()
        self.trail = []

    def on_drag(self, e):
        if not self.press:
            return
        cx, cy = cursor_pos()
        px, py, ox, oy = self.press
        if not self.dragging:
            if self.on_head:
                if self.rub.feed(cx, time.perf_counter()):
                    self.petted = True
                    self.chick.stroke()
                # Rubbing stays near the head; pulling away picks him up.
                room = (2 if self.petted else 1) * self.scale
                pick_up = abs(cx - px) > 24 * room or abs(cy - py) > 14 * room
            else:
                pick_up = abs(cx - px) + abs(cy - py) > 14
            if pick_up:
                self.dragging = True
                self.chick.grab()
        if self.dragging:
            self.chick.drag_to(cx + ox, cy + oy)
            now = time.perf_counter()
            self.trail = [p for p in self.trail if now - p[0] < 0.12] + [(now, cx, cy)]

    def on_release(self, e):
        self.chick.touched = False
        if self.dragging:
            vx = vy = 0.0
            now = time.perf_counter()
            recent = [p for p in self.trail if now - p[0] < 0.15]
            if len(recent) > 1 and recent[-1][0] > recent[0][0]:
                dt = recent[-1][0] - recent[0][0]
                vx = (recent[-1][1] - recent[0][1]) / dt
                vy = (recent[-1][2] - recent[0][2]) / dt
            self.chick.release(vx, vy)
            self.taps.count = 0
        elif self.press and not self.petted:
            px, py = self.press[:2]
            cx, cy = cursor_pos()
            if abs(cx - px) + abs(cy - py) <= 16:
                self.taps.add(time.perf_counter())
                self.chick.touched = True       # wait for the next tap
        self.press, self.dragging = None, False
        self.rub.reset()

    def on_hover(self, e):
        """Stroking over the head without pressing counts as petting too."""
        if self.press:
            return
        if e.y >= HEAD_ZONE * self.scale:
            self.rub.reset()
        elif self.rub.feed(e.x, time.perf_counter()):
            self.chick.stroke()

    # ---------------------------------------------------------- loop
    def image_for(self, anim, index, squash, facing, emote, bob):
        key = (anim, index, squash, facing, emote, bob)
        if key not in self.cache:
            fr = self.frames[anim][index]
            if facing < 0:
                fr = fr.transpose(Image.FLIP_LEFT_RIGHT)
            if squash != 1.0:
                narrow = fr.resize((max(1, round(self.fw * squash)), self.fh), Image.NEAREST)
                fr = Image.new("RGBA", (self.fw, self.fh), (0, 0, 0, 0))
                fr.paste(narrow, ((self.fw - narrow.width) // 2, 0))
            canvas = Image.new("RGBA", (self.fw, self.fh + HEAD), (0, 0, 0, 0))
            canvas.alpha_composite(fr, (0, HEAD))
            if emote == "love":             # a stream of hearts floating up
                heart = self.emotes["heart"]
                for n, dx in enumerate((-9, 8, -1)):
                    rise = (bob + n * 4) % 12
                    canvas.alpha_composite(
                        heart, ((self.fw - heart.width) // 2 + dx + (rise // 3) % 2,
                                HEAD + 3 - rise - (6 if n == 2 else 0)))
            elif emote:
                bubble = self.emotes[emote]
                canvas.alpha_composite(bubble, ((self.fw - bubble.width) // 2, HEAD - 6 + bob))
            flat = Image.new("RGB", canvas.size, KEY_RGB)
            flat.paste(canvas, (0, 0), canvas.getchannel("A"))
            self.cache[key] = ImageTk.PhotoImage(
                flat.resize((self.w, self.h), Image.NEAREST), master=self.root)
        return self.cache[key]

    def draw(self):
        c = self.chick
        anim, index, squash = c.pose()
        # The Z's are letters, so the sleeping pose is never mirrored.
        facing = 1 if anim == "sleep" else c.dir
        emote = c.emote if (c.emote in EMOTES or c.emote == "love") and c.emote_t > 0 else None
        if emote == "love":
            bob = int(c.clock * 12) % 12
        else:
            bob = int(c.clock * 4) % 2 if emote else 0
        img = self.image_for(anim, index, squash, facing, emote, bob)
        if img is not self.last_image:
            self.label.config(image=img)
            self.last_image = img
        geo = f"{self.w}x{self.h}+{round(c.x - self.w / 2)}+{round(c.y + c.hop - self.h)}"
        if geo != self.last_geometry:
            self.root.geometry(geo)
            self.last_geometry = geo
            self.root.update_idletasks()    # move now, don't wait for Tk to be idle

    def scan(self):
        self.floors = work_areas() or self.floors
        self.world.floors = self.floors
        self.world.ledges = (window_ledges(self.hwnd, self.floors, 40 * self.scale)
                             if self.perch_var.get() else [])
        full = fullscreen_monitor_rect(self.hwnd)
        covered = bool(full) and full[0] <= self.chick.x < full[2] and \
            full[1] <= self.chick.y - 1 < full[3]
        if not covered:
            self.called = False
        show = (not self.dismissed and time.time() >= self.hidden_until
                and (not covered or self.called))
        if not show and self.chick.crow:
            self.chick.cancel_crow(self.world)      # you couldn't defend him
        if show != self.visible:
            self.visible = show
            if show:
                self.root.deiconify()
                self.next_raise = 0.0
            else:
                self.root.withdraw()
                for view in list(self.food_views.values()) + \
                        [v for v in (self.speech_view, self.crow_view) if v]:
                    view[0].withdraw()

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

    def toggle_autostart(self):
        try:
            set_autostart(self.autostart_var.get())
        except OSError:
            self.autostart_var.set(autostart_enabled())
            self.chick.say("angry", 1.5)

    def sync_speech(self):
        """His words, in a click-through bubble above his head."""
        c = self.chick
        said = c.speaking() if self.visible else None
        if not said:
            if self.speech_view and self.speech_view[0].state() != "withdrawn":
                self.speech_view[0].withdraw()
            return
        text, age = said
        shown = min(len(text), int(age * 24) + 1)
        if self.speech_view is None:
            win = tk.Toplevel(self.root)
            win.withdraw()
            win.overrideredirect(True)
            win.config(bg=KEY)
            win.attributes("-transparentcolor", KEY)
            win.attributes("-topmost", True)
            label = tk.Label(win, bd=0, bg=KEY, highlightthickness=0)
            label.pack()
            win.update_idletasks()
            hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
            overlay_style(hwnd, click_through=True)
            self.speech_view = [win, label, hwnd, None]
        win, label, hwnd, shown_key = self.speech_view
        probe = speech_image(text, shown, self.scale, 0, self.font)
        w = probe.width
        area = self.world.floor_at(c.x, c.y)
        left = min(max(c.x - w / 2, area[0] + 4), area[2] - w - 4)
        tail_x = round((c.x - left) / (2 * self.scale)) * 2 * self.scale
        key = (text, shown, tail_x)
        if key != shown_key:
            if key not in self.speech_cache:
                if len(self.speech_cache) > 300:
                    self.speech_cache.clear()
                self.speech_cache[key] = ImageTk.PhotoImage(
                    speech_image(text, shown, self.scale, tail_x, self.font), master=self.root)
            label.config(image=self.speech_cache[key])
            self.speech_view[3] = key
        photo = self.speech_cache[key]
        top = max(area[1] + 2, c.y + c.hop - 32 * self.scale - photo.height())
        win.geometry(f"{photo.width()}x{photo.height()}+{round(left)}+{round(top)}")
        if win.state() == "withdrawn":
            win.deiconify()
        win.update_idletasks()

    def peep(self):
        if self.sound_var.get() and self.peeps:
            chick_sounds.play(random.choice(self.peeps))

    # ---------------------------------------------------------- crow
    def make_overlay(self, click_through):
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.config(bg=KEY)
        win.attributes("-transparentcolor", KEY)
        win.attributes("-topmost", True)
        label = tk.Label(win, bd=0, bg=KEY, highlightthickness=0)
        label.pack()
        win.update_idletasks()
        hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
        overlay_style(hwnd, click_through)
        return win, label, hwnd

    def photo(self, img, scale):
        flat = Image.new("RGB", img.size, KEY_RGB)
        flat.paste(img, (0, 0), img.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
        return ImageTk.PhotoImage(
            flat.resize((img.width * scale, img.height * scale), Image.NEAREST), master=self.root)

    def hit_crow(self, _event=None):
        if self.chick.crow:
            self.chick.crow.hit(self.world, self.chick)

    def sync_crow(self):
        """The crow's own window. Clicking the bird itself is a hit."""
        crow = self.chick.crow if self.visible else None
        if not crow:
            if self.crow_view and self.crow_view[0].state() != "withdrawn":
                self.crow_view[0].withdraw()
            return
        if self.crow_view is None:
            win, label, hwnd = self.make_overlay(click_through=False)
            label.config(cursor="crosshair")
            for button in ("<ButtonPress-1>", "<ButtonPress-2>", "<ButtonPress-3>"):
                label.bind(button, self.hit_crow)
            self.crow_view = [win, label, hwnd, None]
        win, label, hwnd, shown = self.crow_view
        big = self.scale + 1            # bigger than him, and easier to hit
        anim, index = crow.frame()
        key = (anim, index, crow.dir, crow.hits)
        if key != shown:
            if key not in self.crow_cache:
                img = self.frames[anim][index]
                if crow.dir < 0:
                    img = img.transpose(Image.FLIP_LEFT_RIGHT)
                img = img.copy()
                d = ImageDraw.Draw(img)
                for n in range(3):      # hits still needed
                    x = 13 + n * 5
                    fill = (235, 60, 70, 255) if n < 3 - crow.hits else (150, 150, 160, 255)
                    d.rectangle([x, 0, x + 3, 3], fill=(40, 20, 30, 255))
                    d.rectangle([x + 1, 1, x + 2, 2], fill=fill)
                self.crow_cache[key] = self.photo(img, big)
            label.config(image=self.crow_cache[key])
            self.crow_view[3] = key
        w, h = self.fw * big, self.fh * big
        win.geometry(f"{w}x{h}+{round(crow.x - w / 2)}+{round(crow.y - CROW_FEET * big)}")
        if win.state() == "withdrawn":
            win.deiconify()
            user32.SetWindowPos(hwnd, HWND(-1), 0, 0, 0, 0, 0x13)
        win.update_idletasks()

    def taken_away(self):
        """The crow got him: he's gone until the shortcut calls him home."""
        self.dismissed, self.called = True, False
        self.press, self.dragging = None, False
        self.chick.touched = False
        self.taps.count = 0
        self.close_heart()
        win, label, hwnd = self.make_overlay(click_through=True)
        spot = self.chick.grabbed_at or (self.chick.x, self.chick.y)
        self.heart = [time.perf_counter(), spot, win, label, hwnd, None]
        self.effect("sad")
        self.scan()

    def close_heart(self):
        if self.heart:
            self.heart[2].destroy()
            self.heart = None

    def sync_heart(self, now):
        if not self.heart:
            return
        started, (x, y), win, label, hwnd, _ = self.heart
        age = now - started
        if age > HEART_SECONDS:
            return self.close_heart()
        big = self.scale + 1
        art = broken_heart_image(age)
        art = art.resize((art.width * big, art.height * big), Image.NEAREST)
        note = "Press Ctrl+Shift+CapsLock to bring me back"
        bubble = speech_image(note, len(note), self.scale, 10 ** 6, self.font)
        bubble = speech_image(note, len(note), self.scale, bubble.width / 2, self.font)
        w = max(art.width, bubble.width)
        canvas = Image.new("RGB", (w, bubble.height + art.height), KEY_RGB)
        if age > 2.0:
            canvas.paste(bubble, ((w - bubble.width) // 2, 0))
        canvas.paste(art, ((w - art.width) // 2, bubble.height), art.getchannel("A"))
        picture = ImageTk.PhotoImage(canvas, master=self.root)
        label.config(image=picture)
        self.heart[5] = picture
        area = self.world.floor_at(x, y)
        left = min(max(x - w / 2, area[0] + 4), area[2] - w - 4)
        top = min(max(y - canvas.height, area[1] + 4), area[3] - canvas.height)
        win.geometry(f"{w}x{canvas.height}+{round(left)}+{round(top)}")
        if win.state() == "withdrawn":
            win.deiconify()
            user32.SetWindowPos(hwnd, HWND(-1), 0, 0, 0, 0, 0x13)
        win.update_idletasks()

    def effect(self, name):
        if self.sound_var.get() and name in self.effects:
            chick_sounds.play(self.effects[name])

    def give_food(self):
        if self.visible:
            drop_food(self.world, self.scale, random)

    def sync_foods(self):
        """One small click-through window per treat; they never block your mouse."""
        alive = {id(f): f for f in self.world.foods if f.bites > 0}
        for key in [k for k in self.food_views if k not in alive]:
            self.food_views.pop(key)[0].destroy()
        w, h = FOOD_W * self.scale, FOOD_H * self.scale
        for key, f in alive.items():
            if key not in self.food_views:
                win = tk.Toplevel(self.root)
                win.withdraw()
                win.overrideredirect(True)
                win.config(bg=KEY)
                win.attributes("-transparentcolor", KEY)
                win.attributes("-topmost", True)
                label = tk.Label(win, bd=0, bg=KEY, highlightthickness=0)
                label.pack()
                win.update_idletasks()
                hwnd = user32.GetParent(win.winfo_id()) or win.winfo_id()
                overlay_style(hwnd, click_through=True)
                self.food_views[key] = [win, label, hwnd, None]
            win, label, hwnd, shown = self.food_views[key]
            pic = (f.kind, f.bites)
            if pic != shown:
                if pic not in self.food_cache:
                    flat = Image.new("RGB", (FOOD_W, FOOD_H), KEY_RGB)
                    img = food_image(*pic)
                    flat.paste(img, (0, 0), img.getchannel("A"))
                    self.food_cache[pic] = ImageTk.PhotoImage(
                        flat.resize((w, h), Image.NEAREST), master=self.root)
                label.config(image=self.food_cache[pic])
                self.food_views[key][3] = pic
            win.geometry(f"{w}x{h}+{round(f.x - FOOD_LEAD * self.scale)}+{round(f.y - h)}")
            if win.state() == "withdrawn":
                win.deiconify()
            win.update_idletasks()

    def poll_buttons(self):
        """True when a mouse button (left, right, middle or side) has just gone down."""
        down = {vk for vk in MOUSE_BUTTONS if user32.GetAsyncKeyState(vk) & 0x8000}
        new = bool(down - self.buttons)
        self.buttons = down
        return new

    def tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        try:
            self.world.mouse_pressed = self.poll_buttons()
            if self.poll_combo(now):
                self.give_food()
            if self.hotkey.pressed.is_set():
                self.hotkey.pressed.clear()
                if not self.chick.crow:         # while a crow is here, only hits help
                    self.send_away() if self.visible else self.call_back()
            taps = self.taps.take(now, button_down=bool(self.press))
            if taps:
                self.chick.touched = False
                self.chick.tapped(taps, self.world)
                self.follow_var.set(self.chick.follow)
            if now >= self.next_scan:
                self.next_scan = now + 0.25
                self.scan()
            if self.visible:
                self.world.cursor = cursor_pos()
                self.world.user_idle = user_idle_seconds()
                self.world.mouse_down = bool(user32.GetAsyncKeyState(1) & 0x8000)
                self.chick.update(dt, self.world)
                for event in self.chick.events:
                    if event == "peep":
                        self.peep()
                    elif event == "caw":
                        self.effect("caw")
                    elif event == "taken":
                        self.taken_away()
                self.chick.events.clear()
                self.sync_foods()
                self.sync_speech()
                self.sync_crow()
                if self.follow_var.get() != self.chick.follow:
                    self.follow_var.set(self.chick.follow)
                self.draw()
                if now >= self.next_raise and not self.menu_open:      # stay above newly opened topmost windows
                    self.next_raise = now + 1.0
                    # HWND_TOPMOST, with NOSIZE | NOMOVE | NOACTIVATE
                    extra = [v[2] for v in (self.speech_view, self.crow_view) if v]
                    for h in [self.hwnd] + [v[2] for v in self.food_views.values()] + extra:
                        user32.SetWindowPos(h, HWND(-1), 0, 0, 0, 0, 0x13)
            self.sync_heart(now)
        finally:
            if self.root.winfo_exists():
                delay = 8 if self.chick.follow or self.chick.crow else TICK_MS
                self.root.after(delay if self.visible else 60, self.tick)

    def run(self):
        self.root.mainloop()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # crisp pixels, true coordinates
    except (AttributeError, OSError):
        pass
    if "--startup" in sys.argv:                          # let the desktop finish loading
        time.sleep(8)
    kernel32.CreateMutexW(None, False, "ChickDesktopPet")
    if ctypes.get_last_error() == 183:                   # already running
        sys.exit(0)
    PetApp().run()


if __name__ == "__main__":
    main()
