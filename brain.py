"""The chick's behaviour and physics. No GUI or Windows code in here.

Coordinates are screen pixels. (x, y) is the point between the chick's feet.
"""
import math
import random
from collections import namedtuple

# A window's top edge the chick can stand on.
Ledge = namedtuple("Ledge", "id x0 x1 y")


FOOD_KINDS = ("seeds", "corn", "worm")
ASK_PHRASES = ("Peep peep! Feed me!", "I'm hungry!", "Food? Please?", "Got any seeds?",
               "Snack time?", "Tummy rumbles...", "Peep! Peep! Peep!", "Feed meee!",
               "Is it dinner yet?", "Something yummy?")
PEEP_EVERY, PEEP_SHOWN = 2.4, 2.2      # seconds between calls, and how long each is shown
BITES = 6
EAT_REACH = 15              # sprite pixels from the middle of his body to the beak tip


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


CROW_HITS = 3
CROW_GAP = (300, 1200)      # seconds of you being around between visits (5 to 20 minutes)
CROW_GRIP = 29              # sprite pixels from the crow's talons down to the carried chick's feet


class Crow:
    """Swoops in, circles, dives, grabs the chick and flies off, unless hit three times.

    (x, y) is the point at its talons.
    """

    def __init__(self, world, chick, rng):
        s = chick.s
        area = world.floor_at(chick.x, chick.y)
        side = rng.choice((-1, 1))
        self.x = area[0] - 30 * s if side < 0 else area[2] + 30 * s
        self.y = area[1] + 70 * s
        self.vx = self.vy = 0.0
        self.dir = -side
        self.state, self.t = "arrive", 0.0
        self.resume = "arrive"              # what to carry on with after being hit
        self.hits, self.clock, self.hit_at = 0, 0.0, -9.0
        self.grabbed_at = None              # where the chick was when it was snatched

    @property
    def carrying(self):
        return self.state == "carry" or (self.state == "hit" and self.resume == "carry")

    def hit(self, world, chick):
        """You clicked it. True if the blow landed."""
        if self.state in ("flee", "gone") or self.clock - self.hit_at < 0.3:
            return False
        self.hit_at = self.clock
        self.hits += 1
        chick.events.append("caw")
        away = -self.dir
        if self.hits >= CROW_HITS:
            if self.carrying:
                chick.dropped()
            self.state, self.t = "flee", 0.0
            self.vx, self.vy = away * 260.0 * chick.s, -230.0 * chick.s
        else:
            if self.state != "hit":
                self.resume = "dive" if self.state == "arrive" else self.state
            self.state, self.t = "hit", 0.0
            self.vx, self.vy = away * 90.0 * chick.s, -45.0 * chick.s
        return True

    def _go(self, tx, ty, speed, dt):
        """Steer toward a point, easing in, never faster than `speed`."""
        want_x, want_y = (tx - self.x) * 2.5, (ty - self.y) * 2.5
        size = math.hypot(want_x, want_y)
        if size > speed:
            want_x, want_y = want_x * speed / size, want_y * speed / size
        ease = min(1.0, 4 * dt)
        self.vx += (want_x - self.vx) * ease
        self.vy += (want_y - self.vy) * ease
        self.x += self.vx * dt
        self.y += self.vy * dt
        if abs(self.vx) > 8:
            self.dir = 1 if self.vx > 0 else -1

    def update(self, dt, world, chick):
        s = chick.s
        self.t += dt
        self.clock += dt
        area = world.floor_at(chick.x, chick.y)
        if self.state == "arrive":          # circle above him: your warning
            sway = math.sin(self.t * 2.6)
            self._go(chick.x + sway * 60 * s, max(chick.y - 95 * s, area[1] + 30 * s), 190 * s, dt)
            if self.t > 3.5:
                self.state, self.t = "dive", 0.0
        elif self.state == "dive":
            tx, ty = chick.x, chick.y - CROW_GRIP * s
            self._go(tx, ty, (70 + min(self.t, 2.0) * 45) * s, dt)
            if chick.state != "held" and math.hypot(tx - self.x, ty - self.y) < 7 * s:
                self.state, self.t = "carry", 0.0
                self.grabbed_at = (chick.x, chick.y)
                self.exit_dir = 1 if self.x < (area[0] + area[2]) / 2 else -1
                chick.snatched()
                chick.events.append("caw")
        elif self.state == "carry":         # heavy load: climbs slowly toward the top
            self._go(self.x + self.exit_dir * 60 * s, area[1] - 90 * s, 52 * s, dt)
            self.x = max(area[0] + 25 * s, min(area[2] - 25 * s, self.x))
            if self.y < area[1] - 25 * s:
                self.state = "gone"
        elif self.state == "hit":           # reels back, then comes again
            slow = math.exp(-3.5 * dt)
            self.vx, self.vy = self.vx * slow, self.vy * slow
            self.x = max(area[0] + 25 * s, min(area[2] - 25 * s, self.x + self.vx * dt))
            self.y = max(area[1] + 5 * s, min(area[3] - CROW_GRIP * s, self.y + self.vy * dt))
            if self.t > 0.75:
                self.state, self.t = self.resume, 0.0
        elif self.state == "flee":
            self.x += self.vx * dt
            self.y += self.vy * dt
            if abs(self.vx) > 8:
                self.dir = 1 if self.vx > 0 else -1
            if self.y < area[1] - 60 * s or not area[0] - 60 * s < self.x < area[2] + 60 * s:
                self.state = "gone"
        if self.carrying:
            chick.x, chick.y = self.x, self.y + CROW_GRIP * s
            chick.dir = self.dir

    def frame(self):
        """(animation name, frame index) for drawing."""
        if self.state == "hit" or (self.state == "flee" and self.t < 0.6):
            return "crow_hit", int(self.clock * 8) % 2
        rate = 14 if self.carrying or self.state == "flee" else 9
        return "crow", int(self.clock * rate) % 4


def drop_food(world, scale, rng, kind=None):
    """Let a treat fall from a random spot along the top of a random screen."""
    if sum(f.bites > 0 for f in world.foods) >= 3:
        return None
    area = rng.choice(world.floors)
    x = rng.uniform(area[0] + 40 * scale, area[2] - 40 * scale)
    food = Food(x, area[1] - 10 * scale, area[3], kind or rng.choice(FOOD_KINDS))
    world.foods.append(food)
    return food


class World:
    def __init__(self, floors, ledges=(), cursor=(0, 0), user_idle=0.0, mouse_down=False):
        self.mouse_pressed = False      # any mouse button went down just now
        self.foods = []
        self.floors = list(floors)      # work areas: (left, top, right, bottom)
        self.ledges = list(ledges)
        self.cursor = cursor
        self.user_idle = user_idle      # seconds since last keyboard/mouse input
        self.mouse_down = mouse_down

    def floor_at(self, x, y):
        """Work area for column x (the nearest one if x is off every screen)."""
        def dist(f):
            dx = max(f[0] - x, 0, x - f[2])
            dy = max(f[1] - y, 0, y - f[3])
            return (dx, dy)
        return min(self.floors, key=dist)

    def has_floor(self, x):
        return any(f[0] <= x <= f[2] for f in self.floors)


FPS = {"eat": 7, "peep": 6, "fly": 12, "idle": 5, "walk": 10, "run": 14, "sit": 6, "sleep": 2.5, "play": 8, "stretch": 6}
# idle sheet frames: 0-3 breathing, 4-5 blink
BREATH = (0, 0, 1, 1, 2, 2, 3, 3)
# Following: the farthest the cursor can get from the middle of his body, in sprite
# pixels. Inside this distance he holds still, so he can still be tapped and petted.
FOLLOW_REACH = 30
# How eagerly he springs after the cursor (higher is snappier, lower is floatier).
FOLLOW_SPRING = 15.0
CROUCH_TIME, LAND_TIME, TURN_TIME = 0.14, 0.2, 0.16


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


class Chick:
    def __init__(self, world, scale=3, rng=None):
        self.s = scale
        self.rng = rng or random.Random()
        f = world.floors[0]
        self.x = self.rng.uniform(f[0] + 60 * scale, max(f[0] + 61 * scale, f[2] - 60 * scale))
        self.y = f[1] + 60 * scale      # drops in from the top
        self.vx = self.vy = 0.0
        self.dir = 1
        self.ledge = None               # id of the window it stands on, None = taskbar
        self.state, self.t, self.dur = "air", 0.0, 0.0
        self.queue = []                 # states to run after the current one
        self.emote, self.emote_t = None, 0.0
        self.energy = 1.0
        self.chase_enabled = False      # random mouse chasing while roaming
        self.stay = False               # told to sit and stay
        self.follow = False             # stick with the mouse, flying if needed
        self.petting = 0.0              # seconds of happy face left
        self.moving = 0.0               # while following: recently moved
        self.on_ground = False
        self.hunger = self.rng.uniform(0.0, 0.5)   # 1.0 = time to ask for food
        self.hunger_secs = self.rng.uniform(150, 720)   # how long until he next asks
        self.asks_food = True
        self.ask_count, self.ask_cooldown = 0, 0.0
        self.fetching, self.resume = False, "roam"
        self.eat_frame = -1
        self.events = []                # things the screen should react to, e.g. "peep"
        self.said_at, self.said = -99.0, ""
        self.peep_at = 0.0
        self.crows = False              # the app switches visits on
        self.crow = None
        self.crow_wait = self.rng.uniform(240, 900)
        self.after_crow = "roam"
        self.grabbed_at = None          # where he was when the crow snatched him
        self.hop = 0.0                  # drawing offset: wingbeats and scurrying hops
        self.stride = self.flap = 0.0   # leg and wing animation positions
        self.landed = self.turned = 0.0  # short squash timers
        self.touched = False            # mouse button is held on him
        self.calm = False
        self.clock = 0.0
        self.chase_cooldown = 15.0
        self.blink_at = 2.0
        self.jump_v = (0.0, 0.0)
        self.ignore = None               # ledge being hopped off

    # ------------------------------------------------------------ helpers
    @property
    def gravity(self):
        return 650.0 * self.s

    @property
    def resting(self):
        return self.state in ("sit_down", "sit", "sleep")

    def say(self, emote, seconds=1.4):
        self.emote, self.emote_t = emote, seconds

    def _enter(self, state, dur=None):
        self.state, self.t = state, 0.0
        defaults = {
            "idle": (1.5, 4.5), "walk": (2.5, 7), "run": (1.2, 3), "sit": (4, 10),
            "sleep": (25, 70), "play": (3.5, 7), "chase": (5, 10), "beg": (8.5, 11.5),
            "chew": (0.9, 0.9),
        }
        fixed = {"stretch": 8 / FPS["stretch"], "sit_down": 3 / FPS["sit"],
                 "stand_up": 3 / FPS["sit"], "crouch": CROUCH_TIME,
                 "land": LAND_TIME, "turn": TURN_TIME}
        if dur is not None:
            self.dur = dur
        elif state in fixed:
            self.dur = fixed[state]
        else:
            self.dur = self.rng.uniform(*defaults.get(state, (999, 999)))
        if state == "sleep":
            self.say("zzz", 0)
        if state == "beg":
            self.peep_at = 0.0
        if state not in ("air", "held"):
            self.vx = self.vy = 0.0

    def face(self, direction):
        """Turn around with a short squash instead of snapping."""
        if direction != self.dir:
            self.dir = direction
            self.queue.insert(0, (self.state, self.dur))
            self._enter("turn")
            return True
        return False

    def _next(self, world):
        if self.queue:
            state, dur = self.queue.pop(0)
            self._enter(state, dur)
        else:
            self._decide(world)

    # ------------------------------------------------------------ requests
    def request(self, action, world):
        """Start an action, going through any in-between poses it needs."""
        if self.crow or self.state == "taken":
            return
        if self.state in ("follow", "fetch", "eat"):
            if self.follow:
                return
            self.state, self.t = "air", 0.0
        if self.state in ("held", "air", "crouch"):
            return
        was_resting = self.resting
        self.queue = []
        steps = []
        if was_resting and action not in ("sit", "sleep"):
            steps.append(("stand_up", None))
        if action == "sleep":
            if self.ledge is not None:      # always nap on the taskbar
                self.queue = [("sleep_after_drop", None)]
                self._drop()
                return
            if not was_resting:
                steps.append(("sit_down", None))
            steps += [("sit", 2.0), ("sleep", None)]
        elif action == "sit":
            if not was_resting:
                steps.append(("sit_down", None))
            steps.append(("sit", None))
        elif action == "jump":
            self.jump_v = (self.dir * 25 * self.s, -230 * self.s)
            steps.append(("crouch", None))
        elif action == "perch":
            if not self._plan_perch(world):
                steps.append(("walk", None))
            else:
                steps.append(("crouch", None))
        else:
            steps.append((action, None))
        self.queue = steps
        self._next(world)

    def _drop(self):
        """Hop off a window ledge, falling past it."""
        self.ignore = self.ledge
        self.jump_v = (self.dir * 45 * self.s, -110 * self.s)
        self._enter("crouch")

    def _aim(self, tx, ty):
        """Launch velocity that lands the feet on (tx, ty)."""
        rise = max(self.y - ty, 0) + 25 * self.s
        up = math.sqrt(2 * rise / self.gravity)
        down = math.sqrt(2 * max(ty - (self.y - rise), 1) / self.gravity)
        return ((tx - self.x) / (up + down), -self.gravity * up)

    def _plan_perch(self, world):
        reach_x, reach_y = 260 * self.s, 230 * self.s
        margin = 14 * self.s
        options = []
        for l in world.ledges:
            if l.id == self.ledge or l.x1 - l.x0 < 3 * margin:
                continue
            tx = min(max(self.x + self.rng.uniform(-40, 40) * self.s, l.x0 + margin), l.x1 - margin)
            if abs(tx - self.x) <= reach_x and -reach_y < l.y - self.y < reach_y:
                options.append((tx, l.y))
        if not options:
            return False
        tx, ty = self.rng.choice(options)
        self.dir = 1 if tx >= self.x else -1
        self.jump_v = self._aim(tx, ty)
        return True

    def _decide(self, world):
        if self.state == "chew":
            return self._resume(world)
        if self.state == "beg":
            self.ask_count += 1
            self.ask_cooldown = 50.0
            if self.ask_count >= 4:         # nobody's coming: give up for a while
                self.ask_count = 0
                self._reset_hunger()
        if self.stay:
            if self.state in ("sit", "sit_down"):
                return self._enter("sit")
            return self.request("sit", world)
        if self.state == "sit":
            if self.ledge is None and (self.energy < 0.6 or self.rng.random() < 0.35):
                return self._enter("sleep")
            return self.request(self.rng.choice(["idle", "stretch", "walk"]), world)
        if self.state == "sleep":
            self.energy = 1.0
            self.queue = [("stretch", None), ("idle", None)]
            return self._enter("stand_up")
        if self.state in ("sit_down",):
            return self._enter("sit")
        if (self.hunger >= 1.0 and self.asks_food and self.ask_cooldown <= 0
                and not self.calm and world.user_idle < 120 and not world.foods):
            return self._enter("beg")
        if self.energy < 0.2 or (world.user_idle > 180 and self.rng.random() < 0.6):
            return self.request("sleep", world)
        if self.calm:
            weights = {"idle": 35, "sit": 40, "sleep": 15, "stretch": 5, "walk": 5}
        else:
            weights = {"idle": 24, "walk": 32, "run": 9, "jump": 7, "sit": 9,
                       "stretch": 6, "play": 8, "perch": 9 if world.ledges else 0,
                       "chase": 7 if self._can_chase(world) else 0}
            if self.energy < 0.5:
                weights.update(sit=22, sleep=12, run=3)
        if self.state in weights and self.state != "walk":
            weights[self.state] *= 0.25
        action = self.rng.choices(list(weights), weights=list(weights.values()))[0]
        if action in ("walk", "run") and self.rng.random() < 0.4:
            self.request(action, world)
            self.face(-self.dir)
            return
        self.request(action, world)

    def _can_chase(self, world):
        return (self.chase_enabled and self.chase_cooldown <= 0 and world.user_idle < 5
                and abs(world.cursor[0] - self.x) < 500 * self.s)

    # ------------------------------------------------------------ input
    def tapped(self, taps, world):
        """One tap: sit and stay. Two: roam freely. Three: follow the mouse."""
        if self.crow or self.state == "taken":
            return                      # no time for tricks
        mode = {1: "sit", 2: "roam", 3: "follow"}[taps]
        if self.fetching:               # he's busy with food; do it afterwards
            self.resume = mode
            return
        self.set_mode(mode, world)

    def set_mode(self, mode, world):
        if self.crow or self.state == "taken":
            self.after_crow = mode      # if he survives, that's what he does next
            return
        self.stay = mode == "sit"
        self.set_follow(mode == "follow")
        if mode == "follow":
            return
        if mode == "roam":
            self.say("note")
        if self.state in ("air", "crouch", "land", "held"):
            # finish the jump or fall first
            self.queue = [("sit_down", None), ("sit", None)] if self.stay else []
        elif self.stay:
            if self.state in ("sit", "sit_down"):
                return
            if self.state == "sleep":
                self.queue = []
                self._enter("sit")
            else:
                self.request("sit", world)
        else:
            self.request("walk", world)

    def stroke(self):
        """His head is being rubbed: hold still, look happy, show hearts."""
        if self.crow or self.state in ("held", "air", "taken"):
            return
        self.petting = 1.1
        self.say("love", 1.4)

    def set_follow(self, on):
        self.follow = on
        if on:
            self.say("heart")
        elif self.state == "follow":
            self.state, self.t = "air", 0.0
            self.vx = self.vy = 0.0

    def grab(self):
        if self.state in ("carried", "taken"):
            return
        self.queue = []
        self.ledge = None
        self._enter("held")
        self.say("surprise", 0.8)

    def drag_to(self, x, y):
        if self.state in ("carried", "taken"):
            return
        self.x, self.y = x, y

    def release(self, vx, vy):
        if self.state in ("carried", "taken"):
            return
        cap = 600 * self.s
        self.vx = max(-cap, min(cap, vx))
        self.vy = max(-cap, min(cap, vy))
        if abs(self.vx) > 20:
            self.dir = 1 if self.vx > 0 else -1
        self.state, self.t = "air", 0.0

    # ------------------------------------------------------------ update
    def update(self, dt, world):
        self.clock += dt
        self.t += dt
        self.chase_cooldown -= dt
        self.emote_t = max(0.0, self.emote_t - dt)
        if self.state == "sleep":
            self.energy = min(1.0, self.energy + dt / 40)
        else:
            drain = {"run": 1 / 90, "chase": 1 / 90, "play": 1 / 150}.get(self.state, 1 / 400)
            self.energy = max(0.0, self.energy - dt * drain)

        if self.state == "held":
            return
        self.petting = max(0.0, self.petting - dt)
        self.ask_cooldown -= dt
        if self.state not in ("sleep", "held") and not self.fetching:
            self.hunger = min(1.5, self.hunger + dt / self.hunger_secs)
        for f in world.foods:
            f.update(dt, self.s)
        world.foods[:] = [f for f in world.foods if f.bites > 0 and f.age < 150]
        self.moving = max(0.0, self.moving - dt)
        if self.state == "taken":
            return
        if self._crow_update(dt, world):
            return
        self.landed = max(0.0, self.landed - dt)
        self.turned = max(0.0, self.turned - dt)
        self.hop = 0.0
        if self._food_update(dt, world):
            return
        if self.follow and world.mouse_pressed:
            self.set_mode("sit", world)     # any mouse button calls him off
        if self.follow:
            if self.state != "follow":      # drop whatever he was doing, right now
                self.queue, self.ledge, self.ignore = [], None, None
                self.vx = self.vy = 0.0
                self.state, self.t = "follow", 0.0
                self.on_ground = self.y >= world.floor_at(self.x, self.y)[3] - 1
            if not self.touched:
                self._track(dt, world)
            else:
                self.vx = self.vy = 0.0
            return
        if (self.petting or self.touched) and self.state not in ("air", "crouch", "land"):
            self.t -= dt                    # stay put until the petting stops
            self._supported(world)
            return
        if self.state == "beg":
            if self.t >= self.peep_at and self.t + PEEP_SHOWN <= self.dur + 0.3:   # room to say it all
                self.peep_at = self.t + PEEP_EVERY
                self._ask_aloud()
            self.hop = -abs(math.sin(self.t * 6.5)) * 1.6 * self.s
        if self.state == "air":
            return self._fly(dt, world)
        if not self._supported(world):
            self.ledge = None
            self.queue = [q for q in self.queue if q[0] == "sleep_after_drop"]
            self.state, self.t = "air", 0.0
            self.vx, self.vy = 0.0, 0.0
            self.say("surprise", 0.7)
            return

        before = self.state
        if self.state in ("walk", "run"):
            self._step(dt, world, (24 if self.state == "walk" else 75) * self.s)
        elif self.state == "chase":
            self._chase(dt, world)

        if self.state != before:        # just turned, hopped or fell
            return
        if self.t >= self.dur:
            if self.state == "crouch":
                self.state, self.t = "air", 0.0
                self.vx, self.vy = self.jump_v
                self.ledge = None
                return
            self._next(world)

    def _supported(self, world):
        if self.ledge is None:
            floor_y = world.floor_at(self.x, self.y)[3]
            if floor_y > self.y + 2:
                return False
            self.y = floor_y                # taskbar moved up
            return True
        for l in world.ledges:
            if l.id == self.ledge and l.x0 <= self.x <= l.x1 and abs(l.y - self.y) <= 3 * self.s:
                self.y = l.y
                return True
        return False

    def _step(self, dt, world, speed):
        nx = self.x + self.dir * speed * dt
        half = 14 * self.s
        probe = nx + self.dir * half
        if self.ledge is None:
            if not world.has_floor(probe):
                self.face(-self.dir)
                return
            f = world.floor_at(probe, self.y)
            if f[3] < self.y - 2:           # next screen's floor is higher: hop up
                self.jump_v = self._aim(probe + self.dir * half, f[3])
                self.queue.insert(0, (self.state, None))
                self._enter("crouch")
                return
        else:
            l = next((l for l in world.ledges if l.id == self.ledge), None)
            if l and not (l.x0 + half / 2 <= nx <= l.x1 - half / 2):
                if self.state == "chase":           # follow the cursor down
                    self.queue = [("chase", self.dur)]
                    self._drop()
                elif self.rng.random() < 0.35:
                    self.queue = []
                    self._drop()
                else:
                    self.face(-self.dir)
                return
        self.x = nx

    def _chase(self, dt, world):
        cx, cy = world.cursor
        dx = cx - self.x
        near = 34 * self.s                  # stop beside the cursor, never under it
        if not self.chase_enabled or world.mouse_down:
            self.chase_cooldown = 20
            return self._enter("idle")
        want = 1 if dx > 0 else -1
        if abs(dx) > 8 * self.s and want != self.dir:
            self.face(want)
            return
        if abs(dx) > near:
            self._step(dt, world, 68 * self.s)
        else:
            above = self.y - cy
            if 30 * self.s < above < 200 * self.s:
                self.jump_v = (0.0, -math.sqrt(2 * self.gravity * min(above, 90 * self.s)))
                self.say("note", 0.8)
                self.chase_cooldown = 30
                self.queue = [("idle", 2.0)]
                self._enter("crouch")
            else:
                self.say("heart")
                self.chase_cooldown = 30
                self.queue = []
                self._enter("idle", 2.5)
            return
        if self.t >= self.dur:
            self.chase_cooldown = 30

    # ------------------------------------------------------------ crow
    def call_crow(self, world):
        """A crow arrives now. He drops everything and cowers."""
        if self.crow or self.state in ("taken", "held"):
            return
        if self.fetching:
            self.after_crow = self.resume
        else:
            self.after_crow = "follow" if self.follow else ("sit" if self.stay else "roam")
        self.follow = self.stay = self.fetching = self.touched = False
        self.queue, self.petting = [], 0.0
        self.crow = Crow(world, self, self.rng)
        if self.state not in ("air", "crouch"):
            self.state, self.t = "scared", 0.0
        self.events.append("caw")
        self.say("surprise", 2.0)

    def cancel_crow(self, world):
        """Visit called off (something covered the screen). He's safe."""
        if not self.crow or self.state == "taken":
            return
        if self.crow.carrying:
            self.dropped()
        self._crow_over(world)

    def snatched(self):
        self.grabbed_at = (self.x, self.y)
        self.state, self.t = "carried", 0.0
        self.ledge, self.queue = None, []
        self.say("surprise", 2.0)

    def dropped(self):
        self.state, self.t = "air", 0.0
        self.vx = self.vy = 0.0
        self.ledge, self.ignore, self.queue = None, None, []

    def rescue(self):
        """Called back after being taken (or on a fresh start): the crow is forgotten."""
        self.crow = None
        self.crow_wait = self.rng.uniform(*CROW_GAP)
        self.follow = self.stay = self.fetching = False
        self.energy, self.queue = 1.0, []
        self.state, self.t = "air", 0.0

    def _crow_over(self, world):
        self.crow = None
        self.crow_wait = self.rng.uniform(*CROW_GAP)
        if self.state == "scared":
            self.state, self.t = "idle", 0.0
        self.set_mode(self.after_crow, world)
        self.say("heart", 2.0)

    def _crow_update(self, dt, world):
        """True while a crow is deciding what happens to him."""
        if self.crow is None:
            if (self.crows and not self.calm and self.state != "held"
                    and world.user_idle < 45):      # only when you're there to defend him
                self.crow_wait -= dt
                if self.crow_wait <= 0:
                    self.call_crow(world)
                    return self.crow is not None
            return False
        self.t += dt
        world.foods.clear()
        self.hop = 0.0
        crow = self.crow
        crow.update(dt, world, self)
        if crow.state == "gone":
            if crow.carrying or self.state == "carried":
                self.state, self.crow = "taken", None
                self.events.append("taken")
            else:
                self._crow_over(world)
            return True
        if self.state in ("carried", "held"):
            return True
        if self.state == "air":
            self._fly(dt, world)
            return True
        if self.state != "scared":          # landed, or was just put down
            self.state, self.t, self.queue = "scared", 0.0, []
        if not self._supported(world):
            self.ledge, self.state = None, "air"
            self.vx = self.vy = 0.0
            return True
        if abs(crow.x - self.x) > 6 * self.s:
            self.dir = 1 if crow.x > self.x else -1
        self.hop = -abs(math.sin(self.t * 23)) * 0.8 * self.s      # trembling
        if self.emote_t <= 0 and int(self.t * 2) % 3 == 0:
            self.say("surprise", 0.6)
        return True

    # ------------------------------------------------------------ food
    def _nearest_food(self, world):
        foods = [f for f in world.foods if f.bites > 0]
        return min(foods, key=lambda f: abs(f.x - self.x), default=None)

    def _food_update(self, dt, world):
        """True when food is handling this frame."""
        food = self._nearest_food(world)
        busy = self.state in ("held", "air", "crouch", "land", "fetch", "eat", "chew")
        if self.fetching and not busy and self.state not in ("stand_up", "turn"):
            self.fetching = False           # someone redirected him; reconsider below
        if food and not self.fetching and self.state not in ("held", "air", "crouch", "land", "chew"):
            self._start_fetch()
        if self.state == "chew":
            return False
        if self.state in ("fetch", "eat"):
            if food is None:
                self._finish_food(world)
                return True
            if not self.touched:
                self._go_eat(dt, world, food)
            return True
        return False

    def _start_fetch(self):
        self.resume = "follow" if self.follow else ("sit" if self.stay else "roam")
        self.fetching, self.follow, self.stay = True, False, False
        self.say("surprise", 0.9)
        self.hunger = max(0.0, self.hunger - 0.2)
        was_resting = self.resting
        self.queue = [("fetch", None)]
        if self.ledge is not None:
            self._drop()                    # hop off the window first
        elif was_resting:
            self._enter("stand_up")
        else:
            self.queue = []
            self._enter("fetch")
        self.on_ground = self.ledge is None and self.state != "air"

    def _finish_food(self, world):
        """Nothing left to eat: swallow, look pleased, then go back to what he was doing."""
        if self.state == "eat":
            self.fetching = False
            self.say("heart", 1.6)
            self._reset_hunger()
            self.ask_count, self.ask_cooldown = 0, 20.0
            self._enter("chew")
        else:
            self._resume(world)

    def _ask_aloud(self):
        options = [p for p in ASK_PHRASES if p != self.said]
        self.said, self.said_at = self.rng.choice(options), self.clock
        self.events.append("peep")

    def speaking(self):
        """(words, seconds since he started saying them) while he is calling out, else None."""
        age = self.clock - self.said_at
        if self.state == "beg" and age < PEEP_SHOWN:
            return self.said, age
        return None

    def _reset_hunger(self):
        """Fed (or given up): the next ask comes after a new random wait of 2.5 to 12 minutes."""
        self.hunger = 0.0
        self.hunger_secs = self.rng.uniform(150, 720)

    def _resume(self, world):
        self.fetching = False
        mode = self.resume
        self.state, self.t = "idle", 0.0
        self.set_mode(mode, world)

    def _go_eat(self, dt, world, food):
        s = self.s
        want = 1 if food.x >= self.x else -1
        stand_x = food.x - want * EAT_REACH * s
        area = world.floor_at(food.x, food.floor_y)
        same_row = abs(self.y - food.floor_y) < 2 and area[0] <= self.x <= area[2]
        dx = stand_x - self.x
        if self.state == "eat":
            if self.dir != want:
                self.state, self.t = "fetch", 0.0
            else:
                self._peck(food)
                return
        if same_row and self.ledge is None:
            self.on_ground = True
            if abs(dx) > 2.5 * s:
                speed = min(115 * s, 40 * s + abs(dx) * 3)
                step = min(abs(dx), speed * dt)
                self.x += (1 if dx > 0 else -1) * step
                self.moving = 0.08
                if (1 if dx > 0 else -1) != self.dir:
                    return self.face(1 if dx > 0 else -1) and None
                self._travel_fx(step, step / dt if dt else 0.0, dt)
                return
            if self.dir != want:
                self.face(want)
                return
            if food.landed:
                self.state, self.t, self.eat_frame = "eat", 0.0, -1
                self._peck(food)
            return
        # different level or screen: fly there
        x, self.vx = self._spring(self.x, self.vx, stand_x, dt)
        y, self.vy = self._spring(self.y, self.vy, food.floor_y, dt)
        self.x, step = x, math.hypot(x - self.x, y - self.y)
        prev = self.y
        self.y = min(y, food.floor_y)
        self.on_ground = food.floor_y - self.y < 2 * s and abs(self.x - stand_x) < 6 * s
        if self.on_ground:
            self.y, self.vy = food.floor_y, 0.0
        self.moving = 0.08 if step / dt > 12 * s else self.moving
        if abs(food.x - self.x) > 8 * s:
            self.dir = 1 if food.x > self.x else -1
        speed = step / dt if dt else 0.0
        self._travel_fx(step, speed, dt)

    def _peck(self, food):
        """Eat one bite each time his head hits the ground."""
        frame = int(self.t * FPS["eat"]) % 8
        if frame in (2, 4, 6) and frame != self.eat_frame and food.landed:
            food.bites -= 1
        self.eat_frame = frame

    def _travel_fx(self, step, speed, dt):
        s = self.s
        if self.on_ground:              # legs keep pace with the ground covered
            if self.moving:
                self.stride += max(min(step / (7 * s), 22 * dt), 8 * dt)
                self.hop = -abs(math.sin(self.stride * math.pi / 3)) * 2.5 * s
        else:                           # flaps harder when hurrying
            self.flap += dt * min(11 + speed / (70 * s), 22)
            self.hop = math.sin(self.flap * math.pi / 2) * 1.8 * s

    def _gap(self, world):
        """Distance from the middle of his body to the cursor."""
        return math.hypot(world.cursor[0] - self.x, world.cursor[1] - (self.y - 18 * self.s))

    def _track(self, dt, world):
        """Chase the cursor like a keen chick: off at once, with momentum, then settle."""
        s = self.s
        cx, cy = world.cursor
        reach = FOLLOW_REACH * s
        area = world.floor_at(cx, cy)
        floor = area[3]
        low = abs(cy - (floor - 18 * s)) <= reach * 0.85    # reachable on foot

        # Where he'd like to be: just beside the cursor, on whichever side he's on.
        side = 1 if cx >= self.x else -1
        tx = cx - side * 26 * s
        ty = floor if low else min(max(cy + 18 * s, area[1] + 36 * s), floor)
        tx = max(area[0] + 12 * s, min(area[2] - 12 * s, tx))

        close = self._gap(world) <= reach and (self.on_ground or not low)
        if close:                       # near enough: brake softly and let him be touched
            brake = math.exp(-22 * dt)
            self.vx *= brake
            self.vy *= brake
            if math.hypot(self.vx, self.vy) < 12 * s:
                self.vx = self.vy = 0.0
            x, y = self.x + self.vx * dt, self.y + self.vy * dt
        else:                           # critically damped spring: quick, no wobble
            x, self.vx = self._spring(self.x, self.vx, tx, dt)
            y, self.vy = self._spring(self.y, self.vy, ty, dt)
        x = max(area[0] + 12 * s, min(area[2] - 12 * s, x))
        y = min(max(y, area[1] + 36 * s), floor)

        was_on_ground = self.on_ground
        self.on_ground = ty >= floor and floor - y < 2 * s
        if self.on_ground:
            y, self.vy = floor, 0.0
            if not was_on_ground:
                self.landed = 0.12

        step = math.hypot(x - self.x, y - self.y)
        speed = step / dt if dt else 0.0
        if speed > 12 * s:
            self.moving = 0.08
        heading = self.vx if abs(self.vx) > 40 * s else (0 if self.moving else cx - x)
        if abs(heading) > 8 * s and (1 if heading > 0 else -1) != self.dir:
            self.dir = 1 if heading > 0 else -1
            self.turned = 0.07
        self.x, self.y = x, y

        self._travel_fx(step, speed, dt)

    @staticmethod
    def _spring(pos, vel, target, dt):
        w = FOLLOW_SPRING
        off = pos - target
        push = (vel + w * off) * dt
        decay = math.exp(-w * dt)
        return target + (off + push) * decay, (vel - w * push) * decay

    def _fly(self, dt, world):
        prev_y = self.y
        self.vy += self.gravity * dt
        if self.vy > 150 * self.s:          # flapping slows the fall
            self.vy = 150 * self.s
        self.vx *= max(0.0, 1 - 0.5 * dt)
        self.x += self.vx * dt
        self.y += self.vy * dt

        lo = min(f[0] for f in world.floors) + 12 * self.s
        hi = max(f[2] for f in world.floors) - 12 * self.s
        if not lo <= self.x <= hi:
            self.x = max(lo, min(hi, self.x))
            self.vx = -self.vx * 0.5
            self.dir = -self.dir
        floor = world.floor_at(self.x, self.y)
        ceiling = floor[1] + 36 * self.s
        if self.y < ceiling:
            self.y, self.vy = ceiling, max(self.vy, 0.0)

        if self.vy < 0:
            return
        for l in sorted(world.ledges, key=lambda l: l.y):
            if l.id != self.ignore and l.x0 <= self.x <= l.x1 and prev_y <= l.y <= self.y:
                return self._land(l.y, l.id)
        if self.y >= floor[3]:
            self._land(floor[3], None)

    def _land(self, y, ledge):
        self.y, self.ledge, self.ignore = y, ledge, None
        pending = self.queue
        self._enter("land")
        if pending and pending[0][0] == "sleep_after_drop":
            if ledge is None:
                pending = [("sit_down", None), ("sit", 2.0), ("sleep", None)]
            else:                           # landed on another window: drop again
                self.queue = pending
                return self._drop()
        self.queue = pending

    # ------------------------------------------------------------ drawing
    def pose(self):
        """(animation name, frame index, squash width 0..1)."""
        s, t = self.state, self.t
        if s == "carried":
            return "jump", (1, 2, 5, 4)[int(self.clock * 14 + t * 14) % 4], 1.0
        if s in ("scared", "taken"):
            return "idle", 0, 0.9 if int(t * 16) % 2 else 1.0
        if s == "beg":
            return "peep", int(t * FPS["peep"]) % 4, 1.0
        if s == "eat":
            return "eat", int(t * FPS["eat"]) % 8, 1.0
        if s == "chew":
            return "eat", 7, 1.0
        if s == "fetch":
            if not self.on_ground:
                return "fly", int(self.flap) % 4, 1.0
            if self.moving:
                return "run", int(self.stride) % 6, 0.7 if self.turned else 1.0
            return "eat", 0, 1.0            # waiting for it to land, watching
        if s == "follow":
            width = 0.7 if self.turned else 1.0
            if not self.on_ground:
                return "fly", int(self.flap) % 4, width
            if self.landed:
                return "jump", 6, 1.0
            if self.moving:
                return "run", int(self.stride) % 6, width
            if self.petting:
                return "stretch", 4, 1.0
            beat = self.clock % 3.5         # standing: breathe and blink
            return "idle", 5 if beat > 3.35 else BREATH[int(self.clock * FPS["idle"]) % 8], 1.0
        if self.petting and s not in ("air", "held", "crouch", "land"):
            if s == "sleep":
                return "sleep", int(self.clock * FPS["sleep"]) % 6, 1.0
            if self.resting:
                return "sit", 5, 1.0        # eyes closed
            return "stretch", 4, 1.0        # standing, eyes closed
        if s in ("walk", "run", "play", "sleep"):
            return s, int(t * FPS[s]) % (6 if s != "play" else 8), 1.0
        if s == "chase":
            return "run", int(t * FPS["run"]) % 6, 1.0
        if s == "stretch":
            return s, min(7, int(t * FPS[s])), 1.0
        if s == "sit_down":
            return "sit", min(2, int(t * FPS["sit"])), 1.0
        if s == "stand_up":
            return "sit", max(0, 2 - int(t * FPS["sit"])), 1.0
        if s == "sit":
            beat = t % 4.0
            return "sit", 5 if beat > 3.8 else (4 if int(t * 1.5) % 2 else 3), 1.0
        if s == "crouch":
            return "jump", 0, 1.0
        if s == "land":
            return "jump", 6 if t < LAND_TIME * 0.65 else 7, 1.0
        if s == "air":
            if self.vy < -140 * self.s:
                return "jump", 1, 1.0
            if self.vy < 60 * self.s:
                return "jump", 3 if abs(self.vy) < 40 * self.s else 2, 1.0
            return "jump", (4, 5)[int(t * 10) % 2], 1.0
        if s == "held":
            return "jump", (1, 2, 5, 4)[int(t * 9) % 4], 1.0
        if s == "turn":
            return "idle", 0, 0.55 if abs(t / TURN_TIME - 0.5) < 0.3 else 0.8
        # idle, with irregular blinking
        if self.clock >= self.blink_at:
            if self.clock - self.blink_at > 0.22:
                self.blink_at = self.clock + self.rng.uniform(1.5, 4.5)
            else:
                return "idle", 5 if 0.06 < self.clock - self.blink_at < 0.16 else 4, 1.0
        return "idle", BREATH[int(t * FPS["idle"]) % len(BREATH)], 1.0
