"""How Abu Karsh behaves, and when he speaks up. No GUI or Windows code in here.

Coordinates are screen pixels; (x, y) is the point between his paws. Every behaviour is a generator
that is sent the milliseconds since the last frame, as in output/preview.html.
"""
import math
import random
from collections import namedtuple

# A window's top edge he can stand on.
Ledge = namedtuple("Ledge", "id x0 x1 y")

GB = 1024 ** 3
TREATS = ("fish", "biscuit")
BITES = 3
REACH = 27                  # art pixels from the middle of his body to a treat under his nose
MARGIN = 62                 # art pixels he keeps from a screen edge
LEDGE_MARGIN = 22           # and from the end of a window top
AWAY = 180                  # seconds without keyboard or mouse before he lies down
BACK = 5                    # and you are back when you touched one this recently
ASK_WAIT = 120              # seconds a question stays above him
EATING = 1920               # milliseconds of munching: two mouthfuls
BED_EVERY = (20 * 60, 40 * 60)      # seconds between his naps in the bed
BED_SLEEP = (3 * 60, 8 * 60)        # and how long one lasts
FOCUS_MINUTES = 25
MEMORY_FULL = "Phew. Memory is almost full."
MEMORY_QUIET = 60 * 60      # seconds he says no more about memory after asking
NUDGES = ("Time for some water?", "Short break? Rest your eyes.")
DEFAULTS = {"sounds": True, "autostart": True, "limit_gb": 3, "nudge_minutes": 30, "alarm_day": "", "bed": True}


class Food:
    """A treat that drops from the top of the screen onto the taskbar line."""

    def __init__(self, x, top, floor_y, kind):
        self.x, self.y, self.floor_y, self.kind = x, top, floor_y, kind
        self.vy, self.landed, self.bounced = 0.0, False, False
        self.bites, self.age = BITES, 0.0

    def update(self, dt, scale):
        self.age += dt
        if self.landed:
            return
        self.vy += 1500.0 * scale * dt
        self.y += self.vy * dt
        if self.y >= self.floor_y:
            self.y = self.floor_y
            if not self.bounced and self.vy > 250 * scale:
                self.vy, self.bounced = -self.vy * 0.28, True
            else:
                self.vy, self.landed = 0.0, True


def drop_food(world, scale, rng, kind=None, area=None):
    """Let a treat fall from a random spot along the top of a screen."""
    if sum(f.bites > 0 for f in world.foods) >= 3:
        return None
    area = area or rng.choice(world.floors)
    x = rng.uniform(area[0] + 80 * scale, area[2] - 80 * scale)
    food = Food(x, area[1] - 10 * scale, area[3], kind or rng.choice(TREATS))
    world.foods.append(food)
    return food


class World:
    def __init__(self, floors, ledges=(), cursor=(0, 0), user_idle=0.0):
        self.floors = list(floors)      # work areas: (left, top, right, bottom)
        self.ledges = list(ledges)
        self.cursor = cursor
        self.user_idle = user_idle      # seconds since last keyboard/mouse input
        self.mouse_pressed = False      # any mouse button went down just now
        self.foods = []
        self.bed = None                 # x of his bed's middle, on the first screen
        self.busy = False               # the processor is working hard
        self.memory_full = False

    def floor_at(self, x, y):
        """Work area for column x (the nearest one if x is off every screen)."""
        def dist(f):
            return max(f[0] - x, 0, x - f[2]), max(f[1] - y, 0, y - f[3])
        return min(self.floors, key=dist)


class Rub:
    """Spots back-and-forth stroking from a stream of mouse x positions."""

    def __init__(self, min_stroke):
        self.min_stroke = min_stroke
        self.reset()

    def reset(self):
        self.extreme, self.way, self.flips = None, 0, []

    def feed(self, x, now):
        """True each time a stroke turns back, once it has done so at least twice."""
        if self.extreme is None:
            self.extreme = x
            return False
        move = x - self.extreme
        if self.way and move * self.way > 0:
            self.extreme = x                # still going the same way
            return False
        if abs(move) < self.min_stroke:
            return False
        turned = self.way != 0
        self.way = 1 if move > 0 else -1
        self.extreme = x
        if not turned:
            return False
        self.flips = [t for t in self.flips if now - t < 1.2] + [now]
        return len(self.flips) >= 2


class Taps:
    """Groups quick clicks into single, double and triple taps."""

    WINDOW = 0.45               # longest pause between taps of one group

    def __init__(self):
        self.count, self.last = 0, 0.0

    def add(self, now):
        self.count += 1
        self.last = now

    def take(self, now, button_down=False):
        """The number of taps (1-3) once the group is finished, otherwise 0."""
        if not self.count or button_down:
            return 0
        if self.count < 3 and now - self.last < self.WINDOW:
            return 0
        n, self.count = min(3, self.count), 0
        return n


class Care:
    """What to tell you, and when. The time is passed in, so tests use a fake clock."""

    def __init__(self, settings, now):
        self.settings = settings
        self.count = 0
        self.focus_until = None
        self.memory_at = 0.0
        self.restart(now)

    def restart(self, now):
        self.nudge_at = now + self.settings["nudge_minutes"] * 60

    def focus(self, now, on):
        self.focus_until = now + FOCUS_MINUTES * 60 if on else None

    def quiet(self, covered):
        """No sounds, nudges or alarms: they wait."""
        return covered or self.focus_until is not None

    def due(self, now, today, away, covered, junk, memory=False):
        """(what, detail) if something should be said right now, else None."""
        every = self.settings["nudge_minutes"] * 60
        if self.focus_until is not None:
            if now < self.focus_until or away or covered:
                return None
            self.focus_until = None
            return "focus_done", "Well done! You focused for %d minutes." % FOCUS_MINUTES
        if covered:
            return None
        if away:                                    # nudges you miss are skipped
            if every and now >= self.nudge_at:
                self.nudge_at = now + every
            return None
        if junk > self.settings["limit_gb"] * GB and self.settings["alarm_day"] != today:
            self.settings["alarm_day"] = today
            return "junk", junk
        if memory and now >= self.memory_at:
            self.memory_at = now + MEMORY_QUIET
            return "memory", None
        if every and now >= self.nudge_at:
            self.nudge_at = now + every
            text = NUDGES[self.count % len(NUDGES)]
            self.count += 1
            return "nudge", text
        return None


class Cat:
    def __init__(self, world, moves, scale=2, rng=None, eyes=()):
        self.world, self.s = world, scale
        self.rng = rng or random.Random()
        self.moves = {name: (m["loop"], m["frames"], m.get("stride"),
                             sum(ms for _, ms in m["frames"])) for name, m in moves.items()}
        self.eyes = {int(n) for n in eyes}
        f = world.floors[0]
        self.x = self.rng.uniform(f[0] + 2 * MARGIN * scale, f[2] - 2 * MARGIN * scale)
        self.y = f[1] + 100 * scale         # drops in from the top
        self.dir = 1
        self.frame = self.at("idle", 0)
        self.ledge = None                   # id of the window he stands on, None = taskbar
        self.base = "stand"                 # stand, sit, loaf or sleep
        self.mode = "roam"                  # roam, sit (and stay) or follow
        self.focus = False
        self.touched = False                # a mouse button is held on him
        self.air = False                    # mid jump, fall or in your hand
        self.bubble = None                  # (words, ()), gone when the behaviour ends
        self.question = None                # (words, buttons): stays until answered
        self.unasked, self.question_left = None, 0.0
        self.topic = None                   # what the last question was about
        self.in_bed = False
        self.bed_next = self.rng.uniform(*BED_EVERY)
        self.events = []                    # ("sound", name), ("loop", name) or ("hush",)
        self.clock, self.petting = 0.0, 0.0
        self.doing, self.job = "", None
        self.do("greet", self.greet())

    # ------------------------------------------------------------ running a behaviour
    def do(self, name, job):
        self._put_question()                # interrupted before he asked: ask now
        self.doing, self.job = name, job
        self.bubble, self.air, self.in_bed = None, False, False
        self.events.append(("hush",))
        self._send(None)

    def _send(self, ms):
        try:
            self.job.send(ms)
        except StopIteration:
            self.job = None

    def _carry_on(self):
        """Back to whatever he is meant to be doing."""
        if self.focus:
            self.do("focus", self.rest())
        elif self.mode == "sit":
            self.do("sit", self.sit_still())
        elif self.mode == "follow":
            self.do("follow", self.chase())
        elif self._bed_here() and self.clock >= self.bed_next:
            self.do("bed", self.bedtime())
        else:
            self.do("roam", self.roam())

    def _bed_here(self):
        """True when his bed is on the screen he is on: he can't walk to another one."""
        return self.world.bed is not None and self.world.floor_at(self.x, self.y) == self.world.floors[0]

    def update(self, dt, world):
        self.world = world
        self.clock += dt
        for f in world.foods:
            f.update(dt, self.s)
        world.foods[:] = [f for f in world.foods if f.bites > 0 and f.age < 150]
        if self.question:
            self.question_left -= dt
            if self.question_left <= 0:
                self.question = None
        if self.doing == "held":
            return self._send(dt * 1000)
        if self.mode == "follow" and world.mouse_pressed and not self.touched:
            if self.doing == "follow":      # any mouse button calls him off
                self.set_mode("sit")
            else:                           # busy, maybe with your click on a button
                self.mode = "sit"
        if not self.air:
            idle = self.doing in ("roam", "sit", "follow", "focus")
            if not self._supported():
                self.do("fall", self.fall())
            elif world.foods and (idle or self.doing in ("nap", "bed")):
                self.do("fetch", self.fetch())
            elif self.touched and self.doing != "petted":
                return                      # holds still under your finger
            elif idle and not self.focus and world.user_idle > AWAY:
                self.do("nap", self.nap())
        if self.job is None:
            self._carry_on()
        else:
            self._send(dt * 1000)

    def free(self):
        """True when he can be interrupted to tell you something."""
        return (not self.air and not self.touched and not self.question
                and self.doing in ("roam", "sit", "follow", "focus", "bed"))    # a reminder wakes him

    # ------------------------------------------------------------ pieces of behaviour
    def at(self, move, ms):
        loop, frames, _, total = self.moves[move]
        ms = ms % total if loop else min(ms, total - 0.01)
        for cell, length in frames:
            ms -= length
            if ms < 0:
                return cell
        return frames[-1][0]

    def play(self, move, ms=None, each=None):
        ms = self.moves[move][3] if ms is None else ms
        t = 0.0
        self.frame = self.at(move, 0)
        while t < ms:
            t += yield
            self.frame = self.at(move, t)
            if each:
                each(min(1.0, t / ms), t)

    def hold(self, move, going):
        """Play a move for as long as going(milliseconds so far) is true."""
        t = 0.0
        self.frame = self.at(move, 0)
        while going(t):
            t += yield
            self.frame = self.at(move, t)

    def sit(self):
        if self.base == "sleep":
            self.base = "sit"
            yield from self.play("uncurl")
        if self.base == "loaf":
            self.base = "sit"
            yield from self.play("get_up", 1)
        if self.base == "stand":
            self.base = "sit"
            yield from self.play("sit_down")

    def stand(self):
        if self.base == "sleep":
            self.base = "sit"
            yield from self.play("uncurl")
        if self.base in ("loaf", "sit"):
            self.base = "stand"
            yield from self.play("get_up")

    def loaf_down(self):
        if self.base != "loaf":
            yield from self.sit()
            self.base = "loaf"
            yield from self.play("lie_down")

    def turn(self):
        yield from self.play("turn_out")
        self.dir = -self.dir
        yield from self.play("turn_in")

    def face(self, way):
        yield from self.stand()
        if way != self.dir:
            yield from self.turn()

    def _ledge(self):
        return next((l for l in self.world.ledges if l.id == self.ledge), None)

    def bounds(self):
        ledge = self._ledge() if self.ledge is not None else None
        if ledge:
            return ledge.x0 + LEDGE_MARGIN * self.s, ledge.x1 - LEDGE_MARGIN * self.s
        f = self.world.floor_at(self.x, self.y)
        return f[0] + MARGIN * self.s, f[2] - MARGIN * self.s

    def clamp(self, x):
        lo, hi = self.bounds()
        return max(lo, min(hi, x))

    def _supported(self):
        if self.ledge is None:
            floor = self.world.floor_at(self.x, self.y)[3]
            if floor > self.y + 2:
                return False
            self.y = floor                  # the taskbar moved up
            return True
        l = self._ledge()
        if l and l.x0 <= self.x <= l.x1 and abs(l.y - self.y) <= 6 * self.s:
            self.y = l.y
            return True
        return False

    def travel(self, gait, target):
        """Move toward target() in the direction he faces. The distance covered picks the
        frame, so his paws never slide."""
        _, frames, stride, total = self.moves[gait]
        stride *= self.s
        speed = stride / total
        done = t = 0.0
        while True:
            dt = yield
            t += dt
            left = (target() - self.x) * self.dir
            if left <= 0.5:
                return
            warm = min(1.0, 0.35 + t / 380) if gait == "run" else 1.0
            pace = 1.5 if self.world.busy else 1.0
            step = min(left, speed * warm * pace * min(60.0, dt))
            self.x += self.dir * step
            done += step
            self.frame = frames[int(done / stride * len(frames)) % len(frames)][0]

    def go(self, gait, tx):
        yield from self.stand()
        tx = self.clamp(tx)
        yield from self.face((tx > self.x) - (tx < self.x) or self.dir)
        d = self.dir
        stride = self.moves[gait][2] * self.s
        end = self.clamp(self.x + d * max(1, round(abs(tx - self.x) / stride)) * stride)
        if gait == "walk":
            yield from self.play("step_off")
        yield from self.travel(gait, lambda: end)
        if gait == "run":
            x1 = self.x

            def slide(_, ms):
                k = 1 - (1 - min(1.0, ms / 230)) ** 2
                self.x = self.clamp(x1 + d * self.s * 17 * k)
            yield from self.play("skid", each=slide)
        elif gait == "walk":
            yield from self.play("step_stop")

    def leap(self, tx, ty, ledge, high=27):
        """Jump from where he is to (tx, ty)."""
        yield from self.play("crouch_jump")
        self.air = True
        x0, y0 = self.x, self.y
        up = high * self.s + abs(ty - y0) / 2
        long = 520 + abs(ty - y0) * 0.5
        t = 0.0
        while t < long:
            p = t / long
            self.x = x0 + (tx - x0) * p
            self.y = y0 + (ty - y0) * p - 4 * up * p * (1 - p)
            rising = (4 * up * (1 - 2 * p) - (ty - y0)) / (4 * up)
            self.frame = self.at("rise" if rising > 0.38 else "apex" if rising > -0.3 else "fall", t % 140)
            t += yield
        self.x, self.y, self.ledge = tx, ty, ledge
        self.air = False
        yield from self.play("land")

    def hop(self, dist=44, high=27):
        yield from self.stand()
        lo, hi = self.bounds()
        if not lo <= self.x + self.dir * dist * self.s <= hi:
            yield from self.turn()
        yield from self.leap(self.clamp(self.x + self.dir * dist * self.s), self.y, self.ledge, high)

    def perch(self):
        """Jump up onto a window top within reach."""
        s = self.s
        options = [l for l in self.world.ledges
                   if l.id != self.ledge and l.x1 - l.x0 >= 3 * LEDGE_MARGIN * s
                   and l.x0 - 400 * s < self.x < l.x1 + 400 * s and abs(l.y - self.y) < 330 * s]
        if not options:
            return (yield from self.go("walk", self.rng.uniform(*self.bounds())))
        l = self.rng.choice(options)
        lo, hi = l.x0 + LEDGE_MARGIN * s, l.x1 - LEDGE_MARGIN * s
        tx = max(lo, min(hi, self.x + self.rng.uniform(-60, 60) * s))
        if abs(tx - self.x) > 150 * s:          # get closer first
            yield from self.go("trot", tx - (100 * s if tx > self.x else -100 * s))
        yield from self.face(1 if tx >= self.x else -1)
        l = next((n for n in self.world.ledges if n.id == l.id), None)
        if l and l.x0 <= tx <= l.x1:
            yield from self.leap(tx, l.y, l.id, 40)

    def jump_down(self):
        yield from self.stand()
        if self.ledge is None:
            return
        floor = self.world.floor_at(self.x, self.y)
        tx = max(floor[0] + MARGIN * self.s, min(floor[2] - MARGIN * self.s, self.x + self.dir * 60 * self.s))
        yield from self.leap(tx, floor[3], None, 12)

    def pounce(self, mx):
        """Creep up, wiggle, spring."""
        s = self.s
        d = 1 if mx >= self.x else -1
        if abs(mx - self.x) > 75 * s:
            yield from self.go("prowl", mx - d * 56 * s)
        yield from self.face(1 if mx >= self.x else -1)
        d = self.dir
        yield from self.play("wiggle", self.moves["wiggle"][3] * 3)
        x0, y0 = self.x, self.y
        reach = max(8.0, min(42.0, abs(mx - x0) / s - 14))
        self.air = True

        def spring(_, ms):
            q = max(0.0, min(1.0, (ms - 30) / 300))
            self.x = self.clamp(x0 + d * s * reach * q)
            self.y = y0 - s * 9 * math.sin(math.pi * q)
        yield from self.play("pounce", each=spring)
        self.y, self.air = y0, False
        yield from self.play("idle", 900)

    # ------------------------------------------------------------ whole behaviours
    def greet(self):
        yield from self.fall()
        self.events.append(("sound", "hello"))
        yield from self.play("hello")

    def roam(self):
        r = self.rng.random()
        lo, hi = self.bounds()
        if self.ledge is not None and r < 0.2:
            yield from self.jump_down()
        elif r < 0.36:
            yield from self.go("walk", self.rng.uniform(lo, hi))
        elif r < 0.46:
            yield from self.go("trot", self.rng.uniform(lo, hi))
        elif r < 0.54:
            far = hi - 40 * self.s if self.x < (lo + hi) / 2 else lo + 40 * self.s
            yield from self.go("run" if self.ledge is None else "walk", far)
        elif r < 0.60:
            yield from self.hop()
        elif r < 0.68:
            yield from self.perch()
        elif r < 0.80:
            yield from self.sit()
            yield from self.play("sit", self.rng.uniform(3000, 6500))
            if self.rng.random() < 0.5:
                yield from self.play("wash")
        elif r < 0.86:
            yield from self.stand()
            yield from self.play("stretch")
        elif r < 0.93:
            yield from self.loaf_down()
            yield from self.play("loaf", 5000)
        else:
            yield from self.stand()
            yield from self.play("idle", 2600)
        if self.base == "stand":
            yield from self.play("idle", self.rng.uniform(500, 2300))

    def sit_still(self):
        yield from self.sit()
        yield from self.hold("sit", lambda t: True)

    def rest(self):
        yield from self.loaf_down()
        yield from self.hold("loaf", lambda t: True)

    def chase(self):
        """Follow your mouse. He can't fly: out of reach, he watches it or jumps at it."""
        s = self.s
        still, pounced = 0.0, False
        while True:
            mx, my = self.world.cursor
            lo, hi = self.bounds()
            if self.ledge is not None and not lo - 60 * s <= mx <= hi + 60 * s:
                yield from self.jump_down()
                continue
            way = 1 if mx >= self.x else -1
            goal = lambda: self.clamp(self.world.cursor[0] - way * 45 * s)
            # worth walking: it is away from him and there is somewhere to go (not another screen)
            walkable = lambda x: (abs(x - self.x) > 90 * s
                                  and abs(self.clamp(x - way * 45 * s) - self.x) > 8 * s)
            if walkable(mx):
                far = abs(goal() - self.x)
                gait = "run" if far > 500 else "trot" if far > 200 else "walk"
                yield from self.face(way)

                def target():               # stop short if he should be going faster
                    left = abs(goal() - self.x)
                    faster = (gait == "walk" and left > 300) or (gait == "trot" and left > 650)
                    return self.x if faster else goal()
                yield from self.travel(gait, target)
                still, pounced = 0.0, False
                continue
            if way != self.dir and abs(mx - self.x) > 16 * s:
                yield from self.face(way)
            yield from self.sit()
            t, spot = 0.0, self.world.cursor
            while True:                     # sit and watch it
                dt = yield
                t += dt
                still += dt
                self.frame = self.at("sit", t)
                cx, cy = self.world.cursor
                if math.hypot(cx - spot[0], cy - spot[1]) > 12:
                    spot, still, pounced = (cx, cy), 0.0, False
                if walkable(cx) or (cx - self.x) * self.dir < -16 * s:
                    break
                high = (self.y - cy) / s
                if still > 2400 and not pounced:
                    pounced = True
                    if high > 100 or abs(cx - self.x) > 90 * s:     # out of reach: jump at it
                        yield from self.stand()
                        yield from self.leap(self.clamp(self.x + self.dir * 10 * s), self.y,
                                             self.ledge, max(30, min(high - 40, 90)))
                    else:
                        yield from self.pounce(cx)
                    break

    def curl_up(self):
        yield from self.loaf_down()
        self.base = "sleep"
        yield from self.play("curl_up")

    def to_bed(self):
        """Walk to the bed, hop in and curl up."""
        yield from self.stand()
        yield from self.jump_down()
        spot = self.world.bed
        if abs(spot - self.x) > 4:
            yield from self.face(1 if spot > self.x else -1)
            yield from self.travel("trot" if abs(spot - self.x) > 500 else "walk", lambda: spot)
        yield from self.face(1)             # his Z's are letters, so never mirrored
        yield from self.leap(spot, self.y, None, 14)
        self.in_bed = True
        yield from self.curl_up()

    def flop(self):
        """You dropped him over his bed: he lands in it with a soft thump and curls up."""
        spot = self.world.bed
        yield from self.drop(spot)
        if self.ledge is None:              # no window top caught him
            self.events.append(("sound", "flump"))
            self.x, self.in_bed = spot, True
        yield from self.play("land")
        if self.in_bed:
            yield from self.face(1)
            yield from self.curl_up()

    def bedtime(self, dropped=False):
        length = self.rng.uniform(*BED_SLEEP)
        self.bed_next = self.clock + length + self.rng.uniform(*BED_EVERY)   # also if you wake him
        yield from (self.flop() if dropped else self.to_bed())
        if not self.in_bed:
            return
        until = self.clock + length
        yield from self.hold("sleep", lambda t: self.clock < until or self.world.user_idle > AWAY)
        yield from self.stretch_out()

    def stretch_out(self):
        """Awake. Out of the bed first: in the corner the screen edge would cut him off."""
        yield from self.stand()
        if self.in_bed:
            self.in_bed = False
            yield from self.hop(60)
        yield from self.play("stretch")

    def nap(self):
        """You have gone: he sleeps, in his bed if he can, and wakes when you are back."""
        away = lambda t: self.world.user_idle >= BACK
        if self.mode != "sit" and self._bed_here():     # told to stay, he stays
            yield from self.to_bed()
        else:
            yield from self.loaf_down()
            yield from self.hold("loaf", lambda t: t < 60000 and away(t))
            if away(0):
                yield from self.curl_up()
        if self.base == "sleep":
            yield from self.hold("sleep", away)
            self.base = "sit"
            yield from self.play("uncurl")
            self.events.append(("sound", "yawn"))
            yield from self.play("yawn")
        yield from self.stretch_out()

    def fetch(self):
        """A treat: go and eat it."""
        s = self.s
        yield from self.stand()
        yield from self.jump_down()
        foods = [f for f in self.world.foods if f.bites > 0]
        if not foods:
            return
        food = min(foods, key=lambda f: abs(f.x - self.x))
        way = 1 if food.x >= self.x else -1
        spot = food.x - way * REACH * s
        if abs(spot - self.x) > 4:
            yield from self.face(1 if spot > self.x else -1)
            yield from self.travel("run" if abs(spot - self.x) > 350 else "trot", lambda: spot)
        yield from self.face(way)
        yield from self.hold("idle", lambda t: not food.landed)
        self.events.append(("loop", "munch"))
        while food.bites > 0:
            yield from self.play("eat_0")
            food.bites -= 1
        self.events.append(("hush",))
        yield from self.play("idle", 900)

    def petted(self):
        yield from self.sit()
        self.events.append(("loop", "purr"))
        t = 0.0
        while self.petting > 0:
            dt = yield
            t += dt
            self.petting -= dt
            self.frame = self.at("petted", t)
        self.events.append(("hush",))
        yield from self.play("sit", 600)

    def drop(self, to=None):
        """Fall to whatever is below, drifting to x = to on the way."""
        self.air, self.base, self.ledge = True, "stand", None
        y0, t = self.y, 0.0
        while True:
            self.frame = self.at("fall", t % 140)
            dt = yield
            t += dt
            if to is not None:
                self.x += (to - self.x) * min(1.0, dt / 80)
            y = y0 + (0.0011 * t * t / 2 + 0.02 * t) * self.s
            under = [l for l in self.world.ledges if l.x0 <= self.x <= l.x1 and self.y < l.y <= y]
            floor = self.world.floor_at(self.x, self.y)[3]
            if under:
                top = min(under, key=lambda l: l.y)
                self.y, self.ledge = top.y, top.id
                break
            if y >= floor:
                self.y = floor
                break
            self.y = y
        self.air = False

    def fall(self):
        """Drop to whatever is below and land on his feet."""
        yield from self.drop()
        yield from self.play("land")
        yield from self.play("idle", 700)

    def held(self):
        self.air, self.base, self.ledge = True, "stand", None
        yield from self.hold("held", lambda t: True)

    def _nudging(self, words):
        yield from self.sit()
        self.events.append(("sound", "soft"))

        def speak(_, ms):
            if ms > 420:
                self.bubble = (words, ())
        yield from self.play("nudge", each=speak)
        yield from self.play("sit", 4000)
        self.bubble = None

    def _cheering(self, words):
        yield from self.stand()
        self.events.append(("sound", "hello"))
        self.bubble = (words, ())
        yield from self.play("hello")
        yield from self.play("idle", 3500)
        self.bubble = None

    def _put_question(self):
        if self.unasked:
            self.question, self.unasked = self.unasked, None
            self.question_left = ASK_WAIT

    def _answer(self, action):
        """What a button does: the question goes, then the action."""
        def press():
            self.question = None
            action()
            if self.doing == "ask":         # the action gave him nothing else to do
                self.do("answered", self.play("sit", 1500))
        return press

    def _asking(self, words, buttons, mood):
        self.unasked = (words, tuple((label, self._answer(action)) for label, action in buttons)
                        + (("Not now", self.not_now),))
        yield from self.stand()
        if mood == "angry":
            self.events.append(("sound", "angry"))
            yield from self.play("angry")
            self.base = "sit"
        elif mood == "tired":
            self._put_question()            # readable while he puffs
            yield from self.play("tired", 5200)
            yield from self.sit()
        else:
            yield from self.sit()
        self._put_question()
        yield from self.hold("grumpy" if mood == "angry" else "sit", lambda t: self.question)

    def _eating(self):
        """Two quick mouthfuls, about 2 seconds. The cleaning carries on behind him."""
        yield from self.stand()
        area = self.world.floor_at(self.x, self.y)
        if not area[0] <= self.x + 45 * self.s * self.dir <= area[2]:
            yield from self.turn()
        self.events.append(("loop", "munch"))
        stages = ("eat", "eat_2", "eat_1", "eat_0")     # the pile shrinks to nothing
        t = 0.0
        while t < EATING:
            self.frame = self.at(stages[int(t * len(stages) // EATING)], t)
            t += yield
        self.events.append(("hush",))

    # ------------------------------------------------------------ asked of him
    def nudge(self, words):
        self.do("nudge", self._nudging(words))

    def cheer(self, words):
        self.do("cheer", self._cheering(words))

    def offer(self, words, buttons, mood=None, topic=None):
        """A question with these (label, action) buttons, and Not now."""
        self.topic = topic
        self.do("ask", self._asking(words, buttons, mood))

    def ask(self, words, on_yes, angry=False):
        self.offer(words, [("Yes, eat it", on_yes)], "angry" if angry else None)

    def asking(self, topic):
        return self.topic == topic and bool(self.question or self.unasked)

    def not_now(self):
        self._answer(lambda: None)()

    def eat_junk(self):
        self.question = self.unasked = None
        self.do("eat", self._eating())

    def set_focus(self, on):
        self.focus = on
        if not self.air:
            self._carry_on()

    def set_mode(self, mode):
        self.mode = mode
        if self.air:
            return                          # he does it once he has landed
        if mode == "roam":
            self.do("roam", self.go("walk", self.rng.uniform(*self.bounds())))
        elif mode == "sit":
            self.do("sit", self.sit_still())
        else:
            self.do("follow", self.chase())

    def tapped(self, taps):
        """One tap: sit and stay. Two: roam. Three: follow the mouse."""
        self.set_mode({1: "sit", 2: "roam", 3: "follow"}[taps])

    def stroke(self):
        """He is being rubbed. He purrs until two seconds after the last touch."""
        if self.air or self.doing in ("fetch", "eat", "ask"):
            return
        self.petting = 2000.0
        if self.doing != "petted":
            self.do("petted", self.petted())

    def grab(self):
        if self.doing != "held":
            self.do("held", self.held())

    def drag_to(self, x, y):
        self.x, self.y = x, y

    def release(self):
        area = self.world.floor_at(self.x, self.y)
        self.x = max(area[0] + 30 * self.s, min(area[2] - 30 * self.s, self.x))
        if self._bed_here() and abs(self.x - self.world.bed) <= 30 * self.s:
            self.do("bed", self.bedtime(dropped=True))
        else:
            self.do("fall", self.fall())

    def gaze(self):
        """(left/right, up/down) for his eyes to look at the mouse, or None."""
        if self.frame not in self.eyes:
            return None
        cx, cy = self.world.cursor
        mx = (cx - self.x) / self.s * self.dir - 13     # in his own facing
        my = (self.y - cy) / self.s - 32                # up is positive
        if not 9 < math.hypot(mx, my) < 420:
            return None
        return (mx > 12) - (mx < -12), (my < -12) - (my > 16)
