"""Headless checks with a fake clock and no screen: python test_brain.py"""
import json
import math
import os
import random
from collections import Counter

from brain import (AWAY, BED_EVERY, BED_SLEEP, DEFAULTS, GB, NUDGES, REACH, Care, Cat, Ledge, Rub, Taps, World,
                   drop_food)

FLOOR = [(0, 0, 1920, 1032)]
DT = 1 / 60
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "abu_karsh.json")) as fh:
    INFO = json.load(fh)
MOVES, EYES = INFO["moves"], INFO["eyes"]


def run(c, w, seconds, seen=None, until=None):
    for _ in range(int(seconds / DT)):
        c.update(DT, w)
        assert -100 <= c.x <= 3900 and -200 <= c.y <= 2200, (c.x, c.y, c.doing)
        assert 0 <= c.frame < INFO["gaze"]["cell"], c.frame
        c.gaze()
        if seen is not None:
            seen[c.doing] += 1
        if until and until():
            return True
    return False


def fresh(seed=1, ledges=(), floors=FLOOR, mode="roam"):
    w = World(floors, ledges, cursor=(900, 500), user_idle=1)
    c = Cat(w, MOVES, 2, random.Random(seed), EYES)
    assert run(c, w, 10, until=c.free)
    if mode != "roam":
        c.set_mode(mode)
    return c, w


def test_drops_in_and_says_hello():
    w = World(FLOOR)
    c = Cat(w, MOVES, rng=random.Random(1))
    assert c.air and c.y < 1032
    run(c, w, 6)
    assert c.y == 1032 and ("sound", "hello") in c.events and c.free()


def test_long_random_life():
    seen = Counter()
    ledges = [Ledge(1, 300, 900, 700), Ledge(2, 1100, 1700, 500)]
    on_ledge = 0
    for seed in range(12):
        c, w = fresh(seed, ledges)
        for _ in range(240):
            run(c, w, 2, seen)
            on_ledge += c.ledge is not None
            assert 0 <= c.x <= 1920 and c.y <= 1032
    assert seen["roam"] and on_ledge > 50, on_ledge


def test_paws_never_slide():
    c, w = fresh()
    c.x = 200
    c.do("roam", c.go("walk", 1500))
    stride = MOVES["walk"]["stride"] * 2
    cells = [f for f, _ in MOVES["walk"]["frames"]]
    changes, last, at = [], None, 0.0
    for _ in range(60 * 8):
        c.update(DT, w)
        if c.frame in cells and c.frame != last:
            changes.append(c.x)
            last = c.frame
    gaps = [b - a for a, b in zip(changes[3:], changes[4:-3])]
    assert gaps and all(abs(g - stride / len(cells)) < 1.2 for g in gaps), gaps[:8]


def test_busy_laptop_makes_him_quicker():
    def seconds(busy):
        c, w = fresh()
        c.x, w.busy = 200, busy
        c.do("test", c.go("walk", 1500))
        for n in range(60 * 60):
            c.update(DT, w)
            if c.doing != "test":
                return n * DT
    assert seconds(True) < seconds(False) * 0.75


def test_falls_when_window_closes_and_lands_on_windows():
    ledge = Ledge(7, 600, 1300, 700)
    c, w = fresh(ledges=[ledge])
    c.set_mode("sit")
    c.x = 900
    c.do("test", c.perch())
    assert run(c, w, 8, until=lambda: c.ledge == 7 and c.y == 700), (c.ledge, c.y, c.x)
    run(c, w, 2)
    w.ledges = []
    c.update(DT, w)
    assert c.doing == "fall"
    run(c, w, 4)
    assert c.ledge is None and c.y == 1032


def test_tap_modes():
    c, w = fresh(ledges=[Ledge(1, 300, 900, 700)])
    c.tapped(1)                             # sit and stay, for minutes
    run(c, w, 8)
    spot = (c.x, c.y)
    seen = Counter()
    run(c, w, 120, seen)
    assert set(seen) == {"sit"} and (c.x, c.y) == spot and c.base == "sit", seen
    c.tapped(2)
    xs = []
    for _ in range(120):
        run(c, w, 1)
        xs.append(c.x)
    assert max(xs) - min(xs) > 300 and c.mode == "roam"
    c.tapped(3)
    assert c.mode == "follow"


def test_follows_the_mouse_on_foot_and_any_button_calls_him_off():
    c, w = fresh(mode="follow")
    for x in (1600, 250, 1100):
        w.cursor = (x, 900)
        assert run(c, w, 15, until=lambda: abs(c.x - x) < 190 and c.base == "sit"), (x, c.x)
        assert c.y == 1032, "a cat can't fly"
    w.mouse_pressed = True
    c.update(DT, w)
    w.mouse_pressed = False
    assert c.mode == "sit"


def test_out_of_reach_he_watches_then_jumps():
    c, w = fresh(mode="follow")
    w.cursor = (900, 500)
    assert run(c, w, 15, until=lambda: c.base == "sit" and abs(c.x - 900) < 190)
    top = [c.y]
    for _ in range(60 * 8):
        c.update(DT, w)
        top.append(c.y)
    assert min(top) < 1032 - 60 and c.mode == "follow", min(top)
    run(c, w, 3)
    assert c.y == 1032


def test_resting_mouse_gets_stalked_and_pounced():
    c, w = fresh(mode="follow")
    w.cursor = (1400, 1000)
    cells = {f for f, _ in MOVES["pounce"]["frames"]}
    assert run(c, w, 30, until=lambda: c.frame in cells)
    run(c, w, 4)
    assert abs(c.x - 1400) < 200 and c.y == 1032
    pounces = 0
    was = False
    for _ in range(60 * 30):                # it doesn't move, so only the once
        c.update(DT, w)
        now = c.frame in cells
        pounces += now and not was
        was = now
    assert pounces == 0, pounces


def test_loafs_sleeps_and_wakes_when_you_return():
    c, w = fresh()
    w.user_idle = AWAY + 1
    assert run(c, w, 20, until=lambda: c.base == "loaf")
    assert run(c, w, 80, until=lambda: c.base == "sleep")
    run(c, w, 300)
    assert c.base == "sleep" and c.doing == "nap"
    w.user_idle, c.events = 0, []
    cells = {name: {f for f, _ in MOVES[name]["frames"]} for name in ("uncurl", "stretch")}
    seen = set()
    for _ in range(60 * 8):
        c.update(DT, w)
        seen |= {name for name, f in cells.items() if c.frame in f}
    assert seen == {"uncurl", "stretch"} and ("sound", "yawn") in c.events, seen


def test_petting_purrs_and_holds_still():
    c, w = fresh()
    c.events = []
    for _ in range(60 * 4):
        c.stroke()
        c.update(DT, w)
    assert c.doing == "petted" and c.events.count(("loop", "purr")) == 1
    spot = c.x
    assert run(c, w, 3, until=lambda: c.doing != "petted")      # before he wanders off
    assert ("hush",) in c.events and abs(c.x - spot) < 5


def test_he_purrs_for_as_long_as_you_rub():
    """Quick strokes start it; then slow ones that wander down his back keep it going."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import desktop_pet as dp
    for pressed in (False, True):
        c, w = fresh()
        c.events = []
        mouse, now = [900, 500], [0.0]
        app = Fake(cat=c, s=2, rub=Rub(12), press=(900, 500) if pressed else None, on_head=True, petted=False,
                   dragging=False, over_head=lambda y: y < 60)
        move = dp.PetApp.on_drag if pressed else dp.PetApp.on_hover
        with patch.object(dp, "cursor_pos", lambda: tuple(mouse)), \
                patch("time.perf_counter", lambda: now[0]):
            for n in range(60 * 60):
                now[0] = n * DT
                pace = 0.5 if n < 120 else 3.0          # seconds there and back
                mouse[0] = 900 + 25 * math.sin(now[0] * 2 * math.pi / pace)
                move(app, Fake(x=mouse[0], y=40 if n < 300 else 90))
                c.update(DT, w)
                assert n < 120 or c.doing == "petted", (pressed, round(now[0], 1), "seconds")
        assert c.events.count(("loop", "purr")) == 1 and c.events[-1] == ("loop", "purr"), c.events
        assert run(c, w, 3, until=lambda: c.doing != "petted"), "and he stops when you do"


def test_drag_and_drop_lands_on_his_feet():
    c, w = fresh(ledges=[Ledge(1, 300, 900, 700)])
    for x, y, ledge in ((1500, 200, None), (600, 300, 1)):
        c.grab()
        c.drag_to(x, y)
        run(c, w, 1)
        assert c.doing == "held" and (c.x, c.y) == (x, y) and not c.free()
        c.release()
        assert run(c, w, 5, until=lambda: c.doing != "fall")       # before he wanders off
        assert c.ledge == ledge and c.y == (700 if ledge else 1032), (c.ledge, c.y)


def test_treat_is_eaten_from_any_mode():
    for mode in ("roam", "sit", "follow"):
        for x in (300, 1700):
            c, w = fresh(ledges=[Ledge(1, 300, 900, 700)], mode=mode)
            run(c, w, 2)
            food = drop_food(w, 2, random.Random(5))
            food.x = x
            assert run(c, w, 30, until=lambda: c.doing == "fetch" and ("loop", "munch") in c.events), (mode, x)
            assert abs(abs(food.x - c.x) - REACH * 2) < 6 and (food.x - c.x) * c.dir > 0, (c.x, x)
            assert run(c, w, 10, until=lambda: not w.foods)
            run(c, w, 3)
            assert c.mode == mode and c.doing != "fetch"
    w = World(FLOOR)
    assert [drop_food(w, 2, random.Random(1)) is None for _ in range(4)] == [False] * 3 + [True]


def test_nudge_bubble():
    c, w = fresh()
    c.events = []
    c.nudge(NUDGES[0])
    assert run(c, w, 8, until=lambda: c.bubble) and c.bubble[0] == NUDGES[0]
    assert ("sound", "soft") in c.events
    run(c, w, 12)
    assert c.bubble is None


def test_memory_is_mentioned_at_most_once_an_hour():
    care = Care(dict(DEFAULTS), 0)
    care.settings["nudge_minutes"] = 0

    def due(now, away=False, covered=False):
        return care.due(now, "d1", away, covered, 0, memory=True)
    assert due(1, away=True) is None and due(2, covered=True) is None
    care.focus(3, True)
    assert due(4) is None, "not in focus time"
    care.focus_until = None
    assert due(5) == ("memory", None)
    assert due(5 + 3599) is None and due(5 + 3600) == ("memory", None)


def test_a_question_has_your_buttons_and_not_now():
    for mode in ("sit", "follow"):
        c, w = fresh(mode=mode)
        pressed = []
        c.offer("Full.", [("Show apps", lambda: pressed.append(1))], "tired", topic="memory")
        assert c.asking("memory")
        assert run(c, w, 3, until=lambda: c.question), mode
        assert [label for label, _ in c.question[1]] == ["Show apps", "Not now"]
        dict(c.question[1])["Show apps"]()
        assert pressed == [1] and c.question is None and not c.asking("memory")
        assert run(c, w, 4, until=lambda: c.doing == mode), c.doing


def cells(move):
    return {f for f, _ in MOVES[move]["frames"]}


def test_eating_shows_the_pile_shrinking_to_nothing():
    c, w = fresh()
    c.eat_junk()
    seen = []
    for _ in range(60 * 4):
        c.update(DT, w)
        if c.doing != "eat":
            break
        stage = next((m for m in ("eat", "eat_2", "eat_1", "eat_0") if c.frame in cells(m)), None)
        if stage and stage not in seen:
            seen.append(stage)
    assert seen == ["eat", "eat_2", "eat_1", "eat_0"], seen


def test_the_junk_question_stays_until_answered():
    for poke in ("tap", "drag", "tap before he has asked"):
        c, w = fresh()
        c.ask("Can I eat it?", lambda: None, angry=True)
        if poke != "tap before he has asked":
            assert run(c, w, 8, until=lambda: c.question)
        if poke == "drag":
            c.grab()
            c.drag_to(900, 300)
            run(c, w, 1)
            c.release()
        else:
            c.tapped(1 if poke == "tap" else 2)
        run(c, w, 20)
        assert c.question and c.question[0] == "Can I eat it?" and not c.free(), poke
    run(c, w, 120)
    assert c.question is None and c.free(), "it gives up after two minutes"
    fed = []
    c.ask("x", lambda: fed.append(1))
    assert run(c, w, 8, until=lambda: c.question)
    dict(c.question[1])["Yes, eat it"]()
    assert fed == [1] and c.question is None


def test_mouse_on_another_screen_he_watches_and_jumps():
    c, w = fresh(floors=[(0, 0, 1920, 1032), (1920, 0, 3840, 1032)])
    c.x = 900
    c.set_mode("follow")
    w.cursor = (3000, 900)
    assert run(c, w, 20, until=lambda: c.base == "sit")
    top, seen = c.y, set()
    for _ in range(60 * 8):
        c.update(DT, w)
        top = min(top, c.y)
        seen.add(c.frame)
    assert top < 1032 - 40 and len(seen) > 10, (top, len(seen))
    run(c, w, 3)
    assert c.y == 1032 and c.x < 1920


def test_reminders_missed_while_asleep_are_skipped():
    import types
    import desktop_pet as dp
    said = []
    cat = types.SimpleNamespace(free=lambda: False, nudge=said.append,     # napping
                                asking=lambda topic: False)
    app = types.SimpleNamespace(cat=cat, care=Care(dict(DEFAULTS), 0), front=False, news=None,
                                later={}, meal=None, closing=False, junk_total=lambda: 0,
                                world=types.SimpleNamespace(user_idle=AWAY + 1, memory_full=False))
    app.care.nudge_at = 0                                       # one is due while you are away
    dp.PetApp.care_step(app, 0)
    app.world.user_idle, cat.free = 0, lambda: True             # you come back
    dp.PetApp.care_step(app, 1)
    assert not said


def test_eating_junk_takes_about_two_seconds():
    c, w = fresh()
    c.set_mode("sit")
    run(c, w, 3)
    c.events = []
    c.eat_junk()
    run(c, w, 1.5)
    assert c.doing == "eat" and ("loop", "munch") in c.events and not c.free()
    assert run(c, w, 2, until=lambda: c.doing != "eat"), "gets up, two mouthfuls, done"
    assert ("hush",) in c.events
    c.events = []
    c.cheer("Yum. 5.9 GB back!")
    assert run(c, w, 3, until=lambda: c.bubble) and c.bubble[0].startswith("Yum")
    assert ("sound", "hello") in c.events   # he gets up first, then chirps


def test_focus_rests_quietly():
    c, w = fresh()
    c.set_focus(True)
    run(c, w, 20)
    spot = c.x
    seen = Counter()
    w.user_idle = 9999                      # reading: he stays loafing, no nap
    run(c, w, 120, seen)
    assert set(seen) == {"focus"} and c.base == "loaf" and c.x == spot
    c.set_focus(False)
    assert c.doing != "focus"


def abed(c):
    return c.in_bed and c.base == "sleep"


def test_at_bedtime_he_sleeps_in_his_bed_and_gets_out():
    c, w = fresh()
    w.bed, c.x, c.bed_next = 1850, 400, 0
    assert run(c, w, 60, until=lambda: abed(c)), (c.doing, c.x)
    assert abs(c.x - 1850) < 1 and c.dir == 1 and c.y == 1032 and c.free()
    run(c, w, BED_SLEEP[0] - 20)
    assert abed(c), "he stays for a while"
    frames = MOVES["stretch"]["frames"]
    deep = frames[len(frames) // 2][0]
    assert run(c, w, BED_SLEEP[1], until=lambda: not c.in_bed or c.frame == deep)
    assert not c.in_bed, "he gets out before he stretches: the screen edge would cut him off"
    run(c, w, 10)
    assert c.doing == "roam" and c.bed_next - c.clock > BED_EVERY[0] - 60


def test_a_tap_or_a_treat_gets_him_out_of_bed():
    for wake in ("tap", "treat"):
        c, w = fresh()
        w.bed, c.bed_next = 1850, 0
        assert run(c, w, 60, until=lambda: abed(c))
        c.tapped(2) if wake == "tap" else drop_food(w, 2, random.Random(5))
        assert run(c, w, 10, until=lambda: c.base == "stand" and not c.in_bed), wake
        seen = Counter()
        run(c, w, 120, seen)
        assert not seen["bed"], "he does not go straight back"


def test_dropped_on_his_bed_he_lands_in_it_with_a_soft_thump():
    def drop(x, bed=1850, ledges=()):
        c, w = fresh(ledges=ledges)
        w.bed = bed
        c.grab()
        c.dir = -1
        c.drag_to(x, 300)
        run(c, w, 0.3)
        c.events.clear()
        c.release()
        assert run(c, w, 5, until=lambda: not c.air)
        return c, w, ("sound", "flump") in c.events
    for x in (1800, 1850, 1900):
        c, w, thump = drop(x)
        assert thump and c.in_bed and (c.x, c.y) == (1850, 1032), (x, c.x, c.y)
        assert run(c, w, 10, until=lambda: abed(c)) and c.dir == 1, "then he naps"
    for x, bed, ledges in ((1500, 1850, ()), (1850, None, ()), (1850, 1850, [Ledge(1, 1600, 1900, 700)])):
        c, w, thump = drop(x, bed, ledges)
        assert not thump and not c.in_bed, (x, bed)


def test_when_you_are_away_he_goes_to_bed():
    c, w = fresh()
    w.bed, c.x = 1850, 300
    w.user_idle = AWAY + 1
    assert run(c, w, 60, until=lambda: abed(c))
    run(c, w, BED_SLEEP[1] + 60)
    assert abed(c) and c.doing == "nap", "until you are back"
    w.user_idle = 0
    assert run(c, w, 10, until=lambda: not c.in_bed and c.doing != "nap")


def test_no_bed_when_told_to_sit_or_follow_or_switched_off():
    for mode, bed in (("sit", 1850), ("follow", 1850), ("roam", None)):
        c, w = fresh(mode=mode)
        w.bed, c.bed_next = bed, 0
        seen = Counter()
        run(c, w, 60, seen)
        assert not seen["bed"] and not c.in_bed, (mode, bed)
    c, w = fresh(mode="sit")
    w.bed, w.user_idle = 1850, AWAY + 1
    assert run(c, w, 80, until=lambda: c.base == "sleep") and not c.in_bed, "told to stay, he stays"


def test_reminders_on_a_fake_clock():
    def due(now, away=False, covered=False, junk=0, day="d1"):
        return care.due(now, day, away, covered, junk)
    care = Care(dict(DEFAULTS), 0)
    assert due(1799) is None
    assert due(1800) == ("nudge", NUDGES[0]) and due(1801) is None
    assert due(3600) == ("nudge", NUDGES[1])
    assert due(5400, away=True) is None and due(5401) is None, "skipped while away"
    assert due(7200, covered=True) is None and due(7300)[0] == "nudge", "waits for full screen"
    assert due(7301, junk=3 * GB) is None
    assert due(7302, junk=5 * GB, away=True) is None and due(7303, junk=5 * GB, covered=True) is None
    assert due(7304, junk=5 * GB) == ("junk", 5 * GB)
    assert due(7305, junk=9 * GB) is None, "once a day"
    assert due(7306, junk=9 * GB, day="d2") == ("junk", 9 * GB)
    care.settings["limit_gb"] = 10
    assert due(7307, junk=9 * GB, day="d3") is None
    care.focus(8000, True)
    assert care.quiet(False)
    assert due(9100, junk=50 * GB, day="d4") is None, "nothing during focus"
    assert due(8000 + 25 * 60, covered=True) is None
    assert due(8000 + 25 * 60 + 1)[0] == "focus_done" and not care.quiet(False)
    assert due(8000 + 25 * 60 + 2, junk=50 * GB, day="d4")[0] == "junk", "it waited"
    assert due(8000 + 25 * 60 + 3)[0] == "nudge", "it waited"
    care.settings["nudge_minutes"] = 0
    care.restart(20000)
    assert due(99999) is None


def test_random_pokes_never_break_him():
    for seed in range(10):
        c, w = fresh(seed, [Ledge(1, 300, 900, 700)])
        rng = random.Random(seed)
        for _ in range(200):
            w.cursor = (rng.randrange(1920), rng.randrange(1080))
            w.user_idle = rng.choice((0, 0, 0, AWAY + 9))
            poke = rng.randrange(14)
            if poke == 0:
                c.tapped(rng.randint(1, 3))
            elif poke == 1:
                c.grab()
                c.drag_to(rng.randrange(1920), rng.randrange(1000))
                run(c, w, 0.3)
                c.release()
            elif poke == 2:
                c.stroke()
            elif poke == 3:
                drop_food(w, 2, rng)
            elif poke == 4 and c.free():
                c.nudge("x")
            elif poke == 5 and c.free():
                c.ask("x", lambda: None, angry=rng.random() < 0.5)
            elif poke == 6 and c.free():
                c.cheer("x")
            elif poke == 7:
                c.set_focus(not c.focus)
            elif poke == 9:
                w.bed = rng.choice((None, 1850))
                c.bed_next = 0
            elif poke == 8:
                w.ledges = [Ledge(1, 300, 900, rng.choice((500, 700)))] if rng.random() < 0.7 else []
            run(c, w, rng.random() * 4)
        w.user_idle, w.foods[:] = 0, []
        c.set_focus(False)
        c.tapped(2)
        c.not_now()                         # a question left unanswered would wait
        assert run(c, w, 30, until=c.free) and 0 <= c.x <= 1920 and c.y <= 1032


def test_rub_and_tap_counting():
    rub = Rub(12)
    assert any([rub.feed(x, i * 0.05) for i, x in enumerate([0, 20, 40, 15, 0, 25, 45, 20, 0])])
    for path in ([0, 10, 20, 40, 80, 120], [0, 3, 0, 3, 0, 3], [0, 40, 0]):
        rub.reset()
        assert not any(rub.feed(x, i * 0.05) for i, x in enumerate(path)), path
    t = Taps()
    t.add(1.0)
    assert t.take(1.2) == 0 and t.take(1.5) == 1 and t.take(2.0) == 0
    t.add(3.0)
    t.add(3.3)
    assert t.take(3.5) == 0 and t.take(3.8) == 2
    for now in (5.0, 5.2, 5.4):
        t.add(now)
    assert t.take(5.4, button_down=True) == 0 and t.take(5.41) == 3


def test_autostart_switch_on_and_off():
    import desktop_pet as dp                # a throwaway entry name; the real one is untouched
    name = "AbuKarshSelfTest"
    try:
        dp.set_autostart(True, name)
        assert dp.autostart_enabled(name)
        command = dp.autostart_command()
        assert "pythonw" in command.lower() and "abu_karsh.pyw" in command and "--startup" in command
        dp.set_autostart(False, name)
        assert not dp.autostart_enabled(name)
        dp.set_autostart(False, name)       # switching off twice is fine
    finally:
        dp.set_autostart(False, name)


def test_settings_survive_a_bad_file():
    import tempfile
    import desktop_pet as dp
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "s.json")
        assert dp.load_settings(path) == DEFAULTS
        for bad in ("not json", "[1]", '{"limit_gb": "lots", "nudge_minutes": 7}'):
            with open(path, "w") as f:
                f.write(bad)
            assert dp.load_settings(path) == DEFAULTS, bad
        dp.save_settings({**DEFAULTS, "limit_gb": 5, "sounds": False}, path)
        assert dp.load_settings(path) == {**DEFAULTS, "limit_gb": 5, "sounds": False}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
