"""The cleaner, on fake folders only: python test_junk.py"""
import contextlib
import os
import subprocess
import tempfile
from unittest.mock import Mock, patch

import desktop_pet
import junk
from brain import DEFAULTS, MEMORY_FULL, Care, Cat, World
from test_brain import DT, EYES, FLOOR, MOVES

junk.CHECK_SECONDS = 0          # look for an open browser before every file

NOT_ON_THE_LIST = [r"Local\Google\Chrome\User Data\Default\Service Worker\x",
                   r"Local\Google\Chrome\User Data\Default\Cookies",
                   r"Local\Google\Chrome\User Data\ShaderCache\x",
                   r"Local\Temp\x", r"Local\CrashDumps\x", r"Local\npm-cache\_npx\x",
                   r"Roaming\Code\User\settings.json", r"home\Downloads\x", r"home\.gradle\gradle.properties",
                   r"home\.android\avd\x"]


def write(root, path, size=10):
    path = os.path.join(root, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x" * size)
    return path


def fake(tmp):
    """A laptop in a temp folder, with every browser closed."""
    root = os.path.realpath(tmp)
    env = {"LOCALAPPDATA": os.path.join(root, "Local"), "APPDATA": os.path.join(root, "Roaming"),
           "USERPROFILE": os.path.join(root, "home")}
    items = {i.key: i for i in junk.catalog(env) + [junk.gradle(env)]}
    for key in ("chrome", "edge", "brave", "gradle"):
        items[key].busy = lambda: False
    return root, items


def junction(link, target):
    subprocess.run(["cmd", "/c", "mklink", "/J", link, target], check=True, capture_output=True)


def test_only_the_listed_folders_are_emptied():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        keep = [write(root, p) for p in NOT_ON_THE_LIST]
        gradle = write(root, r"home\.gradle\caches\modules\a.jar")
        gone = [write(root, p, 100) for p in (
            r"Local\Google\Chrome\User Data\Default\Cache\Cache_Data\f_1",
            r"Local\Google\Chrome\User Data\Profile 1\Code Cache\js\a",
            r"Local\Microsoft\Edge\User Data\Default\GPUCache\a",
            r"Local\BraveSoftware\Brave-Browser\User Data\Default\Cache\a",
            r"Local\NVIDIA\DXCache\a", r"Local\NVIDIA\GLCache\a", r"Local\AMD\DxCache\a",
            r"Local\D3DSCache\a\b\c", r"Roaming\Code\CachedExtensionVSIXs\ext.vsix")]
        eaten = [i for k, i in items.items() if k not in ("npm", "pip", "gradle")]
        assert sum(junk.measure(eaten).values()) == 900
        meal = junk.Meal(eaten)
        meal.join(20)
        assert meal.done and meal.freed == 900 and not meal.later, (meal.freed, meal.later)
        assert not any(os.path.exists(p) for p in gone)
        assert all(os.path.exists(p) for p in keep), [p for p in keep if not os.path.exists(p)]
        assert os.path.exists(gradle), "Gradle is left alone unless asked for by itself"
        assert os.path.isdir(os.path.join(root, r"Local\D3DSCache")), "the folder itself stays"
        assert os.path.isdir(os.path.join(root, r"Local\Google\Chrome\User Data\Default\Cache"))


def test_links_are_never_followed():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        photo = write(root, r"home\Pictures\cat.jpg")
        write(root, r"Local\D3DSCache\junk")
        junction(os.path.join(root, r"Local\D3DSCache\pictures"), os.path.dirname(photo))
        # a whole cache folder that is really somewhere else
        os.makedirs(os.path.join(root, r"Local\NVIDIA"))
        junction(os.path.join(root, r"Local\NVIDIA\DXCache"), os.path.dirname(photo))
        # and a parent that is a link, so the real path is not the expected one
        other = write(root, r"elsewhere\DxCache\keep")
        junction(os.path.join(root, r"Local\AMD"), os.path.dirname(os.path.dirname(other)))
        assert junk.size(items["graphics"]) == 10
        freed, finished = junk.eat(items["graphics"])
        assert freed == 10 and finished
        assert os.path.exists(photo) and os.path.exists(other)
        assert os.path.exists(os.path.join(root, r"Local\D3DSCache\pictures\cat.jpg"))


def test_a_file_in_use_is_skipped():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        held = write(root, r"Local\D3DSCache\a\held", 7)
        free = [write(root, rf"Local\D3DSCache\{n}") for n in ("b", "c")]
        with open(held, "rb"):
            freed, finished = junk.eat(items["graphics"])
            assert os.path.exists(held) and freed == 20 and finished
        assert not any(map(os.path.exists, free))


def test_long_paths_are_eaten_too():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        deep = os.path.join(root, r"home\.gradle\caches", *["d" * 60] * 5)
        os.makedirs(junk.long_path(deep))
        with open(junk.long_path(os.path.join(deep, "a.class")), "wb") as f:
            f.write(b"x" * 5)
        assert junk.eat(items["gradle"]) == (5, True)
        assert os.listdir(os.path.join(root, r"home\.gradle\caches")) == []


def test_a_browser_that_opens_halfway_stops_him():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        files = [write(root, rf"Local\Google\Chrome\User Data\Default\Cache\f{n}") for n in range(20)]
        looks = []
        items["chrome"].busy = lambda: looks.append(1) or len(looks) > 7
        meal = junk.Meal([items["chrome"]])
        meal.join(20)
        left = sum(map(os.path.exists, files))
        assert left == 15 and meal.freed == 50 and meal.later == [items["chrome"]], (left, meal.freed)
        items["chrome"].busy = lambda: True                 # still open: nothing at all
        assert junk.eat(items["chrome"]) == (0, False) and sum(map(os.path.exists, files)) == 15
        items["chrome"].busy = lambda: False                # closed: the rest
        assert junk.eat(items["chrome"]) == (150, True)


def test_a_browsers_lock_file_stops_him_at_once():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        files = [write(root, rf"Local\Google\Chrome\User Data\Default\Cache\f{n}") for n in range(20)]
        removed, real, slow = [], os.remove, junk.CHECK_SECONDS

        def remove(path):
            real(path)
            removed.append(path)
            if len(removed) == 3:
                write(root, items["chrome"].lock)       # Chrome starts, between two looks at processes
        junk.os.remove, junk.CHECK_SECONDS = remove, 60
        try:
            assert junk.eat(items["chrome"]) == (30, False)
        finally:
            junk.os.remove, junk.CHECK_SECONDS = real, slow
        assert sum(map(os.path.exists, files)) == 17 and items["chrome"].in_use()


def test_npm_and_pip_use_their_own_commands():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        cached = write(root, r"Local\npm-cache\_cacache\a", 30)
        called = []
        real, junk.run_command = junk.run_command, lambda name: (called.append(name), os.remove(cached))
        try:
            assert junk.eat(items["npm"]) == (30, True) and called == ["npm"]
            assert junk.eat(items["pip"]) == (0, True) and called == ["npm"], "no cache, no command"
        finally:
            junk.run_command = real


def test_not_now_deletes_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        junked = write(root, r"Local\D3DSCache\a")
        world = World(FLOOR)
        cat = Cat(world, MOVES, eyes=EYES)
        fed = []

        def yes():
            fed.append(junk.Meal([items["graphics"]]))

        def until(done):
            for _ in range(60 * 30):
                cat.update(DT, world)
                if done():
                    return
            raise AssertionError("never happened")

        until(cat.free)
        cat.ask("Too much junk! Can I eat it?", yes, angry=True)
        until(lambda: cat.question)
        assert [label for label, _ in cat.question[1]] == ["Yes, eat it", "Not now"]
        assert os.path.exists(junked), "asking deletes nothing"
        dict(cat.question[1])["Not now"]()
        for _ in range(600):
            cat.update(DT, world)
        assert not fed and os.path.exists(junked) and cat.question is None


def test_gradle_waits_for_android_studio():
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        jar = write(root, r"home\.gradle\caches\a.jar")
        items["gradle"].busy = lambda: True
        assert junk.eat(items["gradle"]) == (0, False) and os.path.exists(jar)


def test_system_apps_claude_and_himself_are_never_closed():
    def p(pid, ppid, exe, rss=100):
        return {"pid": pid, "ppid": ppid, "name": os.path.basename(exe or "x"), "exe": exe, "rss": rss}
    procs = [p(1, 0, r"C:\Windows\explorer.exe", 900), p(2, 1, r"C:\Program Files\Google\chrome.exe", 500),
             p(3, 2, r"C:\Program Files\Google\chrome.exe", 500), p(4, 1, r"C:\Apps\Claude\claude.exe", 800),
             p(5, 1, r"C:\Apps\WindowsTerminal.exe", 700), p(6, 5, r"C:\Python314\pythonw.exe", 50),
             p(7, 1, r"C:\Apps\Code\Code.exe", 600), p(8, 7, r"C:\tools\claude.exe", 90),
             p(9, 1, r"C:\Apps\Hidden.exe", 999), p(10, 1, "", 999), p(11, 1, r"C:\Apps\notepad.exe", 20)]
    with_window = {1, 2, 4, 5, 7, 8, 10, 11}
    apps = junk.top_apps(procs, with_window, me=6, windir=r"C:\Windows")
    assert apps == [("Chrome", 1000, [2, 3], r"c:\program files\google\chrome.exe"),
                    ("Notepad", 20, [11], r"c:\apps\notepad.exe")], apps


def test_claude_running_on_node_keeps_its_terminal_open():
    def p(pid, ppid, name, cmdline=""):
        return {"pid": pid, "ppid": ppid, "name": name, "exe": rf"C:\Apps\{name}", "rss": 10, "cmdline": cmdline}
    procs = [p(1, 0, "WindowsTerminal.exe"), p(2, 1, "node.exe", r"node C:\npm\@anthropic-ai\claude-code\cli.js"),
             p(3, 0, "Server.exe"), p(4, 3, "node.exe", "node server.js")]
    apps = junk.top_apps(procs, {1, 3}, me=99, windir=r"C:\Windows")
    assert [a[0] for a in apps] == ["Server"], apps


def test_only_the_ticked_app_is_closed():
    one, two = r"c:\one\electron.exe", r"c:\two\electron.exe"      # two apps, one name
    rows = [("Electron", 9, [1], one), ("Electron", 8, [2], two)]
    asked = []
    with patch.multiple(desktop_pet, top_apps=lambda count: rows, app_windows=lambda: {1: [10], 2: [20]}), \
            patch.object(desktop_pet.user32, "PostMessageW", lambda hwnd, *_: asked.append(hwnd)):
        desktop_pet.PetApp.close_apps(Mock(), {two})
    assert asked == [20], asked


@contextlib.contextmanager
def laptop(chrome_open=True, closes=True, junked=True):
    """The real app's methods, with a fake Chrome, fake folders, fake windows and no screen."""
    with tempfile.TemporaryDirectory() as tmp:
        root, items = fake(tmp)
        state = {"open": chrome_open, "asked": []}
        items["chrome"].busy = lambda: state["open"]
        food = [items["chrome"], items["graphics"]]
        paths = {}
        if junked:
            paths["chrome"] = write(root, r"Local\Google\Chrome\User Data\Default\Cache\a", junk.MB)
            paths["graphics"] = write(root, r"Local\D3DSCache\a", junk.MB)

        def post(hwnd, message, *_):
            state["asked"].append((hwnd, message))
            if closes:
                state["open"] = False

        app = desktop_pet.PetApp.__new__(desktop_pet.PetApp)
        app.world = World(FLOOR, user_idle=1)
        app.cat = Cat(app.world, MOVES, eyes=EYES)
        app.care = Care(dict(DEFAULTS, nudge_minutes=0), 0)
        app.visible, app.front, app.closing, app.asked_chrome = True, False, False, False
        app.sizes, app.later, app.meal, app.news, app.next_later = junk.measure(food), {}, None, None, 0.0
        app.background = lambda work, done: done(work())
        app.measure = lambda: None
        chrome_exe = r"c:\program files\google\chrome\application\chrome.exe"
        rows = [("Chrome", 9, [1], chrome_exe), ("Notepad", 1, [2], r"c:\apps\notepad.exe")]
        until(app, app.cat.free)
        with patch.object(junk, "catalog", lambda: food), patch.object(junk, "memory_used", lambda exe: 2 * junk.GB), \
                patch.multiple(desktop_pet, top_apps=lambda count: rows, app_windows=lambda: {1: [10], 2: [20]},
                               CHROME_WAIT=0.3), \
                patch.object(desktop_pet.user32, "PostMessageW", post):
            yield app, state, paths


def until(app, done, seconds=30):
    for _ in range(60 * seconds):
        app.cat.update(DT, app.world)
        if done():
            return
    raise AssertionError("never happened")


def answer(app, label):
    until(app, lambda: app.cat.question)
    dict(app.cat.question[1])[label]()
    if app.meal:
        app.meal.join(20)
        app.finish_meal()


def labels(app):
    until(app, lambda: app.cat.question)
    return [label for label, _ in app.cat.question[1]]


def test_the_buttons_with_chrome_open_and_closed():
    three = ["Close Chrome and clean", "Just clean", "Not now"]
    for chrome_open, junked, expected in ((True, True, three), (True, False, ["Close Chrome", "Not now"]),
                                          (False, True, ["Show apps", "Just clean", "Not now"]),
                                          (False, False, ["Show apps", "Not now"])):
        with laptop(chrome_open, junked=junked) as (app, state, _):
            app.check_memory()
            assert labels(app) == expected, (chrome_open, junked, labels(app))
            words = app.cat.question[0]
            assert words.startswith(MEMORY_FULL)
            assert ("Chrome is using 2.0 GB" in words and "Incognito" in words) == chrome_open, words
            assert not state["asked"], "asking closes nothing"
    for chrome_open, expected in ((True, three), (False, ["Yes, eat it", "Not now"])):
        with laptop(chrome_open) as (app, state, _):
            app.alarm(4 * junk.GB)
            assert labels(app) == expected, (chrome_open, labels(app))


def test_memory_stays_quiet_for_an_hour_after_the_question():
    for way in ("Not now", "unanswered", "Show apps"):
        clock = [1000.0]
        with laptop(chrome_open=False) as (app, _, _), patch("time.monotonic", lambda: clock[0]):
            app.open_refresh = lambda: None
            app.world.memory_full = True
            app.care_step(0)
            until(app, lambda: app.cat.question)
            clock[0] += 100
            app.care_step(1)
            if way == "unanswered":
                until(app, lambda: not app.cat.question, seconds=150)
            else:
                answer(app, way)
            for later, asks in ((3599, False), (3601, True)):
                until(app, app.cat.free)
                clock[0] = 1100 + later
                app.care_step(2)
                assert app.cat.asking("memory") == asks, (way, later)


def test_close_chrome_and_clean_waits_then_eats_chromes_junk_too():
    with laptop() as (app, state, paths):
        app.later["chrome"] = (junk.catalog()[0], None)
        app.check_memory()
        answer(app, "Close Chrome and clean")
        assert state["asked"] == [(10, desktop_pet.WM_CLOSE)], "Chrome only, with the normal close"
        assert not any(os.path.exists(p) for p in paths.values()) and not app.later
        assert app.news == "Yum. 2 MB back!", app.news


def test_chrome_that_stays_open_keeps_its_junk_until_it_closes():
    with laptop(closes=False) as (app, state, paths):
        app.alarm(4 * junk.GB)
        answer(app, "Close Chrome and clean")
        assert os.path.exists(paths["chrome"]) and not os.path.exists(paths["graphics"])
        assert list(app.later) == ["chrome"] and app.news.startswith(desktop_pet.CHROME_STAYED), app.news
        state["open"] = False
        app.eat_later()
        app.meal.join(20)
        assert not os.path.exists(paths["chrome"])


def test_just_clean_never_closes_anything():
    with laptop() as (app, state, paths):
        app.check_memory()
        answer(app, "Just clean")
        assert not state["asked"] and state["open"]
        assert os.path.exists(paths["chrome"]) and not os.path.exists(paths["graphics"])
        assert list(app.later) == ["chrome"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
