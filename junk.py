"""The junk Abu Karsh may eat, and nothing else.

Only cache folders on the fixed list in `catalog` are ever emptied. The folders themselves stay,
links and junctions are never followed, and files in use are left where they are.
Nothing here runs without your click for that clean.
"""
import os
import shutil
import stat
import subprocess
import sys
import threading
import time

import psutil

MB, GB = 1024 ** 2, 1024 ** 3
CHECK_SECONDS = 1.0         # how often to look again for an open browser while eating
LINK = stat.FILE_ATTRIBUTE_REPARSE_POINT        # links and junctions

BROWSERS = (("chrome", "Chrome", "chrome.exe", r"Google\Chrome\User Data"),
            ("edge", "Edge", "msedge.exe", r"Microsoft\Edge\User Data"),
            ("brave", "Brave", "brave.exe", r"BraveSoftware\Brave-Browser\User Data"))
BROWSER_CACHES = ("Cache", "Code Cache", "GPUCache")


class Item:
    def __init__(self, key, name, folders, busy=None, command=None, app=None, lock=None):
        self.key, self.name = key, name
        self.folders = folders if callable(folders) else lambda: folders
        self.busy = busy            # true while it must not be touched
        self.command = command      # the tool's own clean command, instead of deleting
        self.app = app              # what to close first, for messages
        self.lock = lock            # a file that exists while it runs, quick to look for

    def in_use(self):
        return watcher(self.busy, self.lock)()


def running(exe):
    return any((p.info["name"] or "").lower() == exe for p in psutil.process_iter(["name"]))


def memory_used(exe):
    return sum(p.info["memory_info"].rss for p in psutil.process_iter(["name", "memory_info"])
               if (p.info["name"] or "").lower() == exe and p.info["memory_info"])


def gradle_busy():
    """True while Android Studio or anything of Gradle's is running."""
    for p in psutil.process_iter(["name"]):
        name = (p.info["name"] or "").lower()
        if name in ("studio64.exe", "studio.exe", "gradle.exe"):
            return True
        if name in ("java.exe", "javaw.exe"):
            try:
                if "gradle" in " ".join(p.cmdline()).lower():
                    return True
            except psutil.Error:
                return True         # can't tell, so leave Gradle alone
    return False


def profile_caches(user_data):
    try:
        profiles = [e.path for e in os.scandir(user_data) if e.is_dir(follow_symlinks=False)]
    except OSError:
        return []
    return [path for p in profiles for c in BROWSER_CACHES
            if os.path.isdir(path := os.path.join(p, c))]


# ---------------------------------------------------------------- the fixed list
def catalog(env=os.environ):
    """Everything behind "Eat it" and the junk alarm."""
    local, roaming, j = env["LOCALAPPDATA"], env["APPDATA"], os.path.join
    items = [Item(key, name + " cache", lambda root=j(local, data): profile_caches(root),
                  busy=lambda exe=exe: running(exe), app=name, lock=j(local, data, "lockfile"))
             for key, name, exe, data in BROWSERS]
    return items + [
        Item("npm", "npm cache", [j(local, "npm-cache", "_cacache")], command="npm"),
        Item("pip", "pip cache", [j(local, "pip", "cache")], command="pip"),
        Item("graphics", "Graphics cache", [j(local, "NVIDIA", "DXCache"), j(local, "NVIDIA", "GLCache"),
                                            j(local, "AMD", "DxCache"), j(local, "D3DSCache")]),
        Item("vscode", "Old VS Code installers", [j(roaming, "Code", "CachedExtensionVSIXs")]),
    ]


def gradle(env=os.environ):
    """Asked for on its own, with its own yes."""
    return Item("gradle", "Gradle cache", [os.path.join(env["USERPROFILE"], ".gradle", "caches")],
                busy=gradle_busy, app="Android Studio and Gradle")


# ---------------------------------------------------------------- measuring and eating
def safe(folder):
    """A real folder, exactly where it is expected to be."""
    try:
        st = os.lstat(folder)
    except OSError:
        return False
    if st.st_file_attributes & LINK or not stat.S_ISDIR(st.st_mode):
        return False
    return os.path.normcase(os.path.realpath(folder)) == os.path.normcase(os.path.abspath(folder))


def walk(folder):
    """(path, size) of everything inside, contents before their folder; size None for folders."""
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return
    for e in entries:
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if st.st_file_attributes & LINK:
            continue                # neither the link nor anything it leads to
        if stat.S_ISDIR(st.st_mode):
            yield from walk(e.path)
            yield e.path, None
        else:
            yield e.path, st.st_size


def long_path(path):
    """Gradle's files are often deeper than Windows' old 260-character limit."""
    return "\\\\?\\" + os.path.abspath(path)


def size(item):
    return sum(n or 0 for folder in item.folders() if safe(folder) for _, n in walk(long_path(folder)))


def measure(items):
    return {item.key: size(item) for item in items}


def watcher(check, lock=None):
    """Is it in use? True for good once it is. The lock file is looked for every time; check() is
    slow, so it is asked at most once every CHECK_SECONDS, or when now=True."""
    seen = {"at": -1e9, "busy": False}

    def busy(now=False):
        if not seen["busy"]:
            if lock and os.path.exists(lock):
                seen["busy"] = True
            elif check and (now or time.monotonic() - seen["at"] >= CHECK_SECONDS):
                seen["at"], seen["busy"] = time.monotonic(), check()
        return seen["busy"]
    return busy


def empty(folder, busy):
    """Delete the folder's contents, not the folder. Returns the bytes freed."""
    freed = 0
    for path, n in walk(long_path(folder)):
        if busy():
            break
        try:
            if n is None:
                os.rmdir(path)
            else:
                os.remove(path)
                freed += n
        except OSError:
            pass                    # in use: leave it and carry on
    return freed


def run_command(name):
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if name == "npm":
        npm = shutil.which("npm")
        command = npm and [npm, "cache", "clean", "--force"]
    else:
        command = [python, "-I", "-m", "pip", "cache", "purge"]
    if command:
        try:
            subprocess.run(command, cwd=os.path.dirname(python), capture_output=True, timeout=600,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            pass


def eat(item):
    """Returns (bytes freed, finished). Not finished means: try again once it is closed."""
    busy = watcher(item.busy, item.lock)
    if busy():
        return 0, False
    folders = [f for f in item.folders() if safe(f)]
    if item.command:
        if not folders:
            return 0, True
        before = size(item)
        run_command(item.command)
        return max(0, before - size(item)), True
    freed = sum(empty(folder, busy) for folder in folders if not busy(now=True))
    return freed, not busy()


class Meal(threading.Thread):
    """One clean you said yes to, on its own thread so he stays smooth."""

    def __init__(self, items):
        super().__init__(daemon=True)
        self.items = list(items)
        self.freed, self.later, self.done = 0, [], False
        self.start()

    def run(self):
        try:
            for item in self.items:
                freed, finished = eat(item)
                self.freed += freed
                if not finished:
                    self.later.append(item)
        finally:
            self.done = True


def text(n):
    return f"{n / GB:.1f} GB" if n >= GB else f"{n / MB:.0f} MB"


# ---------------------------------------------------------------- apps using memory
SYSTEM_APPS = {"explorer.exe", "applicationframehost.exe", "systemsettings.exe", "textinputhost.exe",
               "shellexperiencehost.exe", "startmenuexperiencehost.exe", "searchhost.exe",
               "searchapp.exe", "lockapp.exe", "taskmgr.exe"}
NICE_NAMES = {"msedge": "Edge", "chrome": "Chrome", "code": "VS Code", "studio64": "Android Studio",
              "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint"}


def top_apps(procs, with_window, me, windir, count=6):
    """The apps using most memory that he may offer to close: (name, bytes, pids, exe).

    procs: dicts with pid, ppid, name, exe, rss and, for node.exe, cmdline. System apps, Claude, he himself and whatever
    any of those are running inside are never offered.
    """
    parent = {p["pid"]: p["ppid"] for p in procs}
    keep = set()
    for p in procs:
        name = (p["name"] or "").lower()
        claude = name == "claude.exe" or (name == "node.exe" and "claude" in p.get("cmdline", "").lower())
        if p["pid"] == me or claude:
            pid = p["pid"]
            while pid and pid not in keep:
                keep.add(pid)
                pid = parent.get(pid)
    windows = os.path.normcase(windir) + os.sep
    apps = {}
    for p in procs:
        if p["exe"]:                # no path means a system or elevated process
            apps.setdefault(os.path.normcase(p["exe"]), []).append(p)
    found = []
    for exe, group in apps.items():
        base = os.path.basename(exe).lower()
        pids = [p["pid"] for p in group]
        if (exe.startswith(windows) or base in SYSTEM_APPS or base == "claude.exe"
                or keep.intersection(pids) or not with_window.intersection(pids)):
            continue
        stem = os.path.splitext(os.path.basename(group[0]["exe"]))[0]
        name = NICE_NAMES.get(stem.lower(), stem[:1].upper() + stem[1:])
        found.append((name, sum(p["rss"] for p in group), pids, exe))
    return sorted(found, key=lambda a: -a[1])[:count]
