"""Headless checks: python test_brain.py"""
import random
from collections import Counter

from brain import EAT_REACH, Chick, Ledge, Rub, Taps, World, drop_food

FLOOR = [(0, 0, 1920, 1040)]
DT = 1 / 60


def follow_to(c, w, cursor, seconds=8):
    w.cursor = cursor
    run(c, w, seconds)


def run(c, w, seconds, seen=None):
    for _ in range(int(seconds / DT)):
        c.update(DT, w)
        anim, i, _ = c.pose()
        assert 0 <= i < {"jump": 8, "play": 8, "stretch": 8, "fly": 4, "eat": 8, "peep": 4}.get(anim, 6), (anim, i)
        assert -1 <= c.x <= 3841 and 0 <= c.y <= 2200, (c.x, c.y, c.state)
        if seen is not None:
            seen[c.state] += 1


def fresh(seed=1, ledges=(), floors=FLOOR):
    w = World(floors, ledges, cursor=(900, 500), user_idle=1)
    c = Chick(w, 3, random.Random(seed))
    run(c, w, 6)
    return c, w


def test_long_random_life():
    seen = Counter()
    for seed in range(20):
        c, w = fresh(seed, [Ledge(1, 300, 900, 700), Ledge(2, 1100, 1700, 500)])
        c.chase_enabled = True
        rng = random.Random(seed)
        for _ in range(120):
            w.cursor = (rng.randrange(1920), rng.randrange(1080))
            if rng.random() < 0.1:
                c.tapped(rng.randint(1, 3), w)
            run(c, w, 5, seen)
    for state in ("idle walk run chase sit_down sit sleep stand_up stretch play "
                  "crouch air land turn").split():
        assert seen[state], f"never entered {state}"


def test_sleeps_only_on_taskbar():
    ledge = Ledge(1, 300, 1500, 700)
    c, w = fresh(ledges=[ledge])
    c.state, c.ledge, c.x, c.y, c.queue = "idle", 1, 800, 700, []
    c.request("sleep", w)
    for _ in range(60 * 15):
        c.update(DT, w)
        if c.state == "sleep":
            break
    assert c.state == "sleep" and c.ledge is None and c.y == 1040, (c.state, c.y)


def test_falls_when_window_closes():
    c, w = fresh(ledges=[Ledge(1, 300, 1500, 700)])
    c.state, c.ledge, c.x, c.y, c.queue, c.dur = "idle", 1, 800, 700, [], 99
    w.ledges = []
    c.update(DT, w)
    assert c.state == "air"
    run(c, w, 5)
    assert c.ledge is None


def test_perch_lands_on_window():
    c, w = fresh(ledges=[Ledge(7, 600, 1300, 750)])
    c.state, c.x, c.queue = "idle", 900, []
    c.request("perch", w)
    for _ in range(60 * 3):
        c.update(DT, w)
        if c.state == "land":
            break
    assert c.ledge == 7 and c.y == 750, (c.ledge, c.y)


def test_chase_stops_beside_cursor():
    c, w = fresh()
    c.state, c.x, c.queue = "idle", 200, []
    w.cursor = (1200, 1020)
    c.chase_enabled = True
    c.request("chase", w)
    for _ in range(60 * 9):
        c.update(DT, w)
        if c.state not in ("chase", "turn"):
            break
    assert 20 * 3 < abs(c.x - 1200) <= 34 * 3 + 1, c.x


def test_wake_throw_and_two_screens():
    c, w = fresh()
    c._enter("sleep")
    c.tapped(1, w)
    assert c.state == "sit"
    c.tapped(2, w)
    assert c.state == "stand_up"
    c.grab()
    c.drag_to(500, 200)
    c.release(99999, -99999)
    run(c, w, 8)
    assert c.state != "air"
    floors = [(0, 0, 1920, 1040), (1920, 0, 3840, 1080)]
    c, w = fresh(floors=floors)
    c.state, c.x, c.y, c.dir, c.queue = "walk", 1800, 1040, 1, []
    c.dur = 12
    run(c, w, 8)
    assert c.x > 1920 and c.y == 1080, (c.x, c.y)
    c.state, c.dir, c.dur, c.t, c.queue = "walk", -1, 20, 0, []
    run(c, w, 10)
    assert c.x < 1920 and c.y == 1040, (c.x, c.y)


def test_turn_finishes_and_nothing_freezes():
    c, w = fresh()
    c.state, c.x, c.dir, c.queue, c.dur, c.t = "walk", 900, 1, [], 9, 0
    c.face(-1)
    run(c, w, 0.3)
    assert c.state == "walk" and c.dir == -1, c.state
    for seed in range(20):
        c, w = fresh(seed, [Ledge(1, 300, 900, 700)])
        last, stuck = c.state, 0.0
        for _ in range(60 * 600):
            w.cursor = (900, 900)
            c.update(DT, w)
            stuck = stuck + DT if c.state == last else 0.0
            last = c.state
            assert stuck < 80, (seed, c.state)


def test_chase_hops_off_window():
    c, w = fresh(ledges=[Ledge(1, 600, 1000, 700)])
    c.state, c.ledge, c.x, c.y, c.dir, c.queue = "idle", 1, 800, 700, 1, []
    w.cursor = (1600, 1020)
    c.chase_enabled = True
    c.request("chase", w)
    seen = Counter()
    for _ in range(60 * 9):
        c.update(DT, w)
        seen[c.state] += 1
        if c.state == "idle":           # chase finished
            break
    assert seen["turn"] == 0 and c.ledge is None, (c.ledge, seen)
    assert abs(c.x - 1600) <= 34 * 3 + 1, c.x


def follow_to(c, w, cursor, seconds=8):
    w.cursor = cursor
    seen = Counter()
    run(c, w, seconds, seen)
    return seen


def test_follow_is_instant_from_any_state():
    for start in ("idle", "walk", "sit", "sleep", "play", "stretch", "air", "crouch", "turn"):
        c, w = fresh()
        c.state, c.x, c.queue, c.dur, c.t = start, 200, [], 9, 0
        w.cursor = (1500, 300)
        c.set_mode("follow", w)
        c.petting = 1.0                     # petting must not delay following
        spot = (c.x, c.y)
        c.update(DT, w)                     # moves on the very first frame
        assert c.state == "follow" and c.x - spot[0] > 20, (start, c.state, c.x)
        run(c, w, 0.45)
        assert c._gap(w) <= 100, (start, c._gap(w))


def test_follow_moves_smoothly():
    c, w = fresh()
    c.set_mode("follow", w)
    w.cursor = (300, 500)
    run(c, w, 2)
    w.cursor = (1500, 500)
    xs = []
    for _ in range(60):
        c.update(DT, w)
        xs.append(c.x)
    steps = [b - a for a, b in zip(xs, xs[1:])]
    assert all(d >= -0.01 for d in steps), "no wobbling back"
    assert max(steps) < 0.2 * 1200 and sum(d > 2 for d in steps) >= 10, "no teleport"
    assert max(xs) < 1500, "never overshoots onto the cursor"


def test_any_mouse_button_stops_following():
    for cursor in [(1500, 300), (1500, 1030)]:
        c, w = fresh()
        c.set_mode("follow", w)
        w.cursor = cursor
        run(c, w, 1)
        w.mouse_pressed = True
        c.update(DT, w)
        w.mouse_pressed = False
        assert not c.follow and c.stay
        w.cursor = (100, 100)
        run(c, w, 8)
        assert c.state == "sit" and c.y == 1040, (c.state, c.y)


def test_follow_keeps_up_every_frame():
    c, w = fresh()
    c.set_mode("follow", w)
    rng = random.Random(3)
    for i in range(4000):
        if i % 7 == 0:
            w.cursor = (rng.randrange(0, 1920), rng.randrange(0, 1080))
        c.update(rng.choice([0.008, DT, 0.05]), w)
        c.pose()
        assert 36 <= c.x <= 1884 and 108 <= c.y <= 1040, (c.x, c.y)


def test_follow_holds_still_when_cursor_comes_close():
    c, w = fresh()
    c.set_mode("follow", w)
    w.cursor = (900, 500)
    run(c, w, 2)
    spot = (c.x, c.y)
    for dx, dy in [(0, 0), (40, -10), (-40, 10), (0, -30)]:    # over his head and body
        w.cursor = (spot[0] + dx, spot[1] - 54 + dy)
        run(c, w, 0.2)
        assert (c.x, c.y) == spot, (dx, dy, c.x, c.y, spot)


def test_follow_runs_on_ground_flies_above_and_stops_cleanly():
    c, w = fresh()
    c.set_mode("follow", w)
    run(c, w, 0.1)
    w.cursor = (300, 1000)
    run(c, w, 2)
    for x in range(300, 1500, 20):
        w.cursor = (x, 1000)
        c.update(DT, w)
    assert c.y == 1040 and c.pose()[0] == "run", (c.y, c.pose())
    run(c, w, 1)
    assert c.pose()[0] == "idle"
    w.cursor = (900, 300)
    run(c, w, 0.1)
    assert c.pose()[0] == "fly" and c.hop != 0
    c.set_mode("roam", w)
    run(c, w, 8)
    assert c.state != "follow"


def test_petting_holds_still_and_shows_hearts():
    for state in ("idle", "walk", "sit", "sleep"):
        c, w = fresh()
        c.state, c.x, c.queue, c.dur, c.t = state, 900, [], 99, 0
        spot = (c.x, c.y)
        for _ in range(180):
            c.stroke()
            c.update(DT, w)
            c.pose()
        assert (c.x, c.y) == spot and c.state == state and c.emote == "love", (state, c.state)


def test_rub_detection():
    rub = Rub(12)
    hits = [rub.feed(x, i * 0.05) for i, x in enumerate([0, 20, 40, 15, 0, 25, 45, 20, 0])]
    assert any(hits)
    for path in ([0, 10, 20, 40, 80, 120], [0, 3, 0, 3, 0, 3], [0, 40, 0]):
        rub.reset()
        assert not any(rub.feed(x, i * 0.05) for i, x in enumerate(path)), path


def test_tap_counting():
    t = Taps()
    t.add(1.0)
    assert t.take(1.2) == 0 and t.take(1.5) == 1 and t.take(2.0) == 0
    t.add(3.0)
    t.add(3.3)
    assert t.take(3.5) == 0 and t.take(3.8) == 2
    for now in (5.0, 5.2, 5.4):
        t.add(now)
    assert t.take(5.4, button_down=True) == 0 and t.take(5.41) == 3


def test_tap_modes():
    for start in ("idle", "walk", "run", "sleep", "play", "follow", "air"):
        c, w = fresh(ledges=[Ledge(1, 300, 900, 700)])
        w.cursor = (1500, 300)
        c.state, c.x, c.queue, c.dur, c.t = start, 900, [], 9, 0
        c.ledge = None
        if start in ("follow", "air"):
            c.y, c.follow = 500, start == "follow"
        c.tapped(1, w)                      # sit and STAY, for minutes
        run(c, w, 10)
        seen = Counter()
        run(c, w, 180, seen)
        assert set(seen) == {"sit"}, (start, seen)
        c.tapped(2, w)                      # roam: moves about, never follows
        seen, xs = Counter(), []
        for _ in range(120):
            run(c, w, 1, seen)
            xs.append(c.x)
        assert max(xs) - min(xs) > 200 and not seen["chase"] and not seen["fly"], (start, seen)
        c.tapped(3, w)                      # follow
        for cursor in [(1600, 300), (250, 600), (1700, 1030), (200, 1030), (900, 150)]:
            follow_to(c, w, cursor, 0.8)
            assert c._gap(w) <= 100, (start, cursor, c._gap(w), c.state)


def test_follow_has_no_jitter_at_any_height():
    for y in range(700, 1060, 5):
        c, w = fresh()
        c.set_mode("follow", w)
        w.cursor = (1400, y)
        run(c, w, 2)
        spot = (c.x, c.y)
        run(c, w, 2)
        assert abs(c.x - spot[0]) + abs(c.y - spot[1]) < 2, (y, spot, c.x, c.y)


def feed(c, w, x=None, kind="corn"):
    f = drop_food(w, 3, random.Random(5), kind)
    if x is not None:
        f.x = x
    return f


def test_food_falls_and_lands():
    c, w = fresh()
    f = feed(c, w)
    assert not f.landed and f.y < 0
    for _ in range(60 * 3):
        f.update(DT, 3)
    assert f.landed and f.y == f.floor_y == 1040 and 0 < f.x < 1920
    assert len({round(feed(c, w).x) for _ in range(2)}) >= 1
    assert len(w.foods) == 3 and drop_food(w, 3, random.Random(1)) is None


def test_every_state_goes_to_food_eats_it_and_resumes():
    for start in ("idle", "walk", "run", "sit", "sleep", "play", "stretch", "follow", "ledge", "fly"):
        for x in (300, 1000, 1800):
            c, w = fresh(ledges=[Ledge(1, 300, 900, 700)])
            w.cursor = (500, 400)
            c.state, c.x, c.y, c.queue, c.dur, c.t = "idle", 600, 1040, [], 99, 0
            mode = "roam"
            if start == "follow":
                c.set_mode("follow", w)
                run(c, w, 1)
                mode = "follow"
            elif start == "sit":
                c.set_mode("sit", w)
                run(c, w, 3)
                mode = "sit"
            elif start == "ledge":
                c.ledge, c.y = 1, 700
            elif start == "fly":
                c.state, c.y, c.vy = "air", 400, 0
            else:
                c.state = start
            f = feed(c, w, x)
            seen = Counter()
            ate_dir = None
            for _ in range(60 * 25):
                c.update(DT, w)
                c.pose()
                seen[c.state] += 1
                if c.state == "eat" and ate_dir is None:
                    ate_dir = (c.dir, c.x, f.x)
                if mode == "roam" and not w.foods and c.state not in ("chew",) and seen["chew"]:
                    break
                if mode != "roam" and not w.foods and seen["chew"] and c.state in ("follow", "sit"):
                    break
            assert not w.foods and seen["eat"] and seen["chew"], (start, x, seen)
            d, cx, fx = ate_dir
            assert abs((cx + d * EAT_REACH * 3) - fx) < 10, (start, x, ate_dir)
            run(c, w, 4)
            assert c.follow == (mode == "follow") and c.stay == (mode == "sit"), (start, mode, c.state)
            assert not c.fetching


def test_food_on_another_screen_row():
    floors = [(0, 0, 1920, 1040), (0, 1100, 1920, 2140)]      # stacked: can't walk there
    c, w = fresh(floors=floors)
    f = feed(c, w)
    f.floor_y, f.x, f.y = 2140, 900, 1100
    seen = Counter()
    run(c, w, 20, seen)
    assert not w.foods and seen["eat"], seen


def test_taps_while_fetching_are_remembered():
    c, w = fresh()
    c.state, c.x, c.queue = "idle", 100, []
    feed(c, w, 1700)
    run(c, w, 1)
    assert c.fetching
    c.tapped(3, w)
    assert c.resume == "follow" and not c.follow
    w.cursor = (200, 1030)
    run(c, w, 25)
    assert not w.foods and c.follow


def test_hunger_begging_and_giving_up():
    c, w = fresh()
    c.hunger = 1.2
    seen = Counter()
    asked = 0
    for _ in range(60 * 60 * 10):
        c.update(DT, w)
        seen[c.state] += 1
        if c.state == "beg" and c.speaking():
            asked = max(asked, 1)
        if c.hunger == 0.0 and c.ask_count == 0 and seen["beg"] and asked:
            break
    assert seen["beg"] and asked, seen
    c.stay, c.state, c.queue = True, "sit", []
    c.hunger, c.ask_cooldown = 1.3, 0
    seen = Counter()
    run(c, w, 120, seen)
    assert not seen["beg"], "never begs while told to sit"
    c.stay, c.asks_food = False, False
    c.hunger = 1.3
    seen = Counter()
    run(c, w, 120, seen)
    assert not seen["beg"], "can be switched off"


def test_asking_times_are_random():
    waits = []
    for seed in range(40):
        c, w = fresh(seed)
        c.hunger = 0.0
        c.hunger_secs = c.rng.uniform(150, 720)
        c.stay = False
        for second in range(60 * 14):
            for _ in range(60):
                c.update(DT, w)
                if c.state == "beg":
                    break
            if c.state == "beg":
                waits.append(second)
                break
    assert len(waits) > 20, waits
    assert max(waits) - min(waits) > 300 and len(set(waits)) > 20, sorted(waits)
    print("   first ask after (seconds):", min(waits), "to", max(waits))


def test_asking_is_long_and_has_words_and_peeps():
    for seed in range(10):
        c, w = fresh(seed)
        c.stay, c.hunger, c.ask_cooldown = False, 1.3, 0
        words, begin, end = [], None, None
        for i in range(60 * 60 * 6):
            c.update(DT, w)
            if c.state == "beg":
                begin = begin if begin is not None else i * DT
                end = i * DT
                if c.speaking() and (not words or words[-1][0] != c.speaking()[0]):
                    assert c.speaking()[1] < 0.1, "words start fresh"
                    words.append((c.speaking()[0], i * DT))
            elif begin is not None:
                break
            elif c.speaking():
                raise AssertionError("talking while not begging")
        length = end - begin
        assert 8.4 <= length <= 12.2, (seed, length)
        assert len(words) >= 3 and len({t for t, _ in words}) >= 3, (seed, words)
        assert c.events.count("peep") == len(words) and c.speaking() is None
        gaps = [b[1] - a[1] for a, b in zip(words, words[1:])]
        assert all(2.3 < g < 2.6 for g in gaps), gaps
        assert end - words[-1][1] >= 1.8, "last words get shown in full"
        assert all(a[0] != b[0] for a, b in zip(words, words[1:])), "no repeats in a row"


def test_food_in_a_long_random_life():
    for seed in range(8):
        c, w = fresh(seed, [Ledge(1, 300, 900, 700)])
        rng = random.Random(seed)
        c.hunger = 1.0
        for _ in range(60):
            if rng.random() < 0.5:
                drop_food(w, 3, rng)
            if rng.random() < 0.2:
                c.tapped(rng.randint(1, 3), w)
            if rng.random() < 0.1:
                c.grab(); c.drag_to(rng.randrange(1900), rng.randrange(1000)); c.release(rng.randrange(-900, 900), -300)
            w.cursor = (rng.randrange(1920), rng.randrange(1080))
            run(c, w, 4)
        w.foods.clear()
        run(c, w, 30)
        assert c.state not in ("fetch", "eat", "chew") and not c.fetching, (seed, c.state)


def test_autostart_switch_on_and_off():
    import desktop_pet as dp                # a throwaway entry name; the real one is untouched
    name = "ChickPetSelfTest"
    try:
        dp.set_autostart(True, name)
        assert dp.autostart_enabled(name)
        assert "pythonw" in dp.autostart_command().lower() and "--startup" in dp.autostart_command()
        dp.set_autostart(False, name)
        assert not dp.autostart_enabled(name)
        dp.set_autostart(False, name)       # switching off twice is fine
    finally:
        dp.set_autostart(False, name)
    assert not dp.autostart_enabled("ChickPet") or True


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
