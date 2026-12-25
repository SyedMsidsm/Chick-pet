"""How Abu Karsh moves: every animation as a list of (pose, milliseconds).

Cats walk back foot first, then the front foot on the same side, then the other side. They gallop by
folding and unfolding the spine. Anything loose (tail, ears, head) follows a beat behind the body.
"""
import math

from cat_art import DEFAULT, SIT

TAU = math.tau


# ---------------------------------------------------------------- helpers
def ease(t):
    return t * t * (3 - 2 * t)


def out(t):
    return 1 - (1 - t) ** 3


def into(t):
    return t ** 2.4


def spring(t):
    """Arrives fast, goes a little past, settles."""
    return 1 - math.exp(-5.2 * t) * math.cos(6.6 * t) if t < 1 else 1.0


def lerp(a, b, t):
    if isinstance(a, tuple) and a and isinstance(a[0], (int, float)):
        return tuple(x + (y - x) * t for x, y in zip(a, b))
    if isinstance(a, (int, float)) and not isinstance(a, bool):
        return a + (b - a) * t
    return a if t < 0.5 else b


def full(p):
    q = dict(DEFAULT)
    q.update(p)
    return q


def mix(a, b, t):
    a, b = full(a), full(b)
    return {k: lerp(a[k], b[k], t) for k in a}


def tween(a, b, n, how=ease):
    """n poses going from a to b, b included."""
    return [mix(a, b, how((i + 1) / n)) for i in range(n)]


def timed(poses, ms):
    ms = ms if isinstance(ms, (list, tuple)) else [ms] * len(poses)
    return list(zip(poses, ms))


def plus(p, **kw):
    return dict(p, **kw)


def foot(p, ahead, behind, stance, high):
    """One paw through one stride: planted and sliding back, then lifted and carried forward."""
    p %= 1
    if p < stance:
        s = p / stance
        return ahead + (behind - ahead) * s, 0.0, 0.5 * max(0.0, (s - 0.78) / 0.22)
    s = (p - stance) / (1 - stance)
    return behind + (ahead - behind) * ease(s), high * math.sin(math.pi * s) ** 0.8, 0.95 * (1 - s) ** 1.1


# ---------------------------------------------------------------- key poses
LIE = dict(hip=(-9.0, -9.6), chest=(5.0, -11.4), head=(12.0, -24.5), heel=1.0, nf=(15.0, 0, 0), ff=(18.5, 0, 0),
           nb=(-1.0, 0, 0), fb=(3.0, 0, 0), tail=(196.0, -40.0, 0, 0))
LOAF = dict(hip=(-8.0, -9.6), chest=(4.0, -10.4), head=(9.0, -21.0), heel=1.0, tuck=True, fat=1.2, tail=(226.0, 150.0, 0, 0), tail_len=25.0,
            nb=(-1.0, 0, 0), fb=(3.0, 0, 0), nf=(9.0, 0, 0), ff=(13.0, 0, 0))
CROUCH = dict(hip=(-11.0, -12.5), chest=(6.5, -10.5), head=(16.5, -18.5), nf=(13.0, 0, 0), ff=(17.0, 0, 0), nb=(-11.0, 0, 0), fb=(-6.0, 0, 0),
              heel=0.35, tail=(188.0, -30.0, 0, 0), ears=(-0.6, -0.6), eye="wide", mouth="flat")
ARCH = dict(hip=(-13.0, -21.5), chest=(7.0, -19.0), arch=11.5, head=(18.0, -22.5), nf=(8.5, 0, 0), ff=(13.0, 0, 0), nb=(-13.5, 0, 0), fb=(-8.0, 0, 0),
            tail=(116.0, -20.0, 0, 0), tail_len=28.0, puff=1.0, spikes=1.0, ears=(0.85, 0.85), eye="slit", mouth="hiss", tilt=-3.0, droop=-1.0)


# ---------------------------------------------------------------- getting about
def stride(p, hip, chest, reach, stance, high, offsets, spread=0.0):
    """All four paws at moment p of a stride. offsets: near back, near front, far back, far front."""
    nb, nf, fb, ff = offsets
    bx, fx = hip[0] - 2.6, chest[0] + 0.4

    def at(base, off):
        x, lift, pitch = foot(p + off, reach, -reach, stance, high)
        return base + x, lift, pitch
    return dict(nb=at(bx, nb), nf=at(fx, nf), fb=at(bx + 3.6, fb), ff=at(fx + 3.4, ff))


WALK_ORDER = (0.0, -0.25, -0.5, -0.75)          # back, front on the same side, other back, other front
STRIDE = {"walk": 13.2 / 0.62, "trot": 15.6 / 0.46, "run": 19.0 / 0.30, "prowl": 10.4 / 0.68}   # ground covered per cycle, so paws never slide


def walk(n=16, ms=50):
    fr = []
    for i in range(n):
        p = i / n
        bob = math.cos(2 * TAU * p)
        hip = (-11.0, -18.4 + 0.55 * bob)
        chest = (8.0, -19.4 - 0.55 * bob)
        fr.append(plus(stride(p, hip, chest, 6.6, 0.62, 3.8, WALK_ORDER), hip=hip, chest=chest, arch=0.4 * math.sin(2 * TAU * p),
                       head=(17.0 + 0.4 * math.sin(2 * TAU * p), -32.0 - 0.7 * math.cos(2 * TAU * (p - 0.12))),
                       tail=(124.0 + 5 * math.sin(TAU * p), -58.0, 26.0, TAU * p)))
    return timed(fr, ms)


def trot(n=12, ms=44):
    fr = []
    for i in range(n):
        p = i / n
        bob = math.cos(2 * TAU * (p - 0.06))
        hip, chest = (-11.0, -18.6 + 0.9 * bob), (8.5, -19.8 + 0.9 * math.cos(2 * TAU * (p - 0.12)))
        fr.append(plus(stride(p, hip, chest, 7.8, 0.46, 5.0, (0.0, -0.5, -0.5, 0.0)), hip=hip, chest=chest,
                       head=(18.5, -31.6 + 0.8 * math.cos(2 * TAU * (p - 0.2))), ears=(0.1, 0.1),
                       tail=(142.0 + 5 * math.sin(TAU * p), -62.0, 24.0, TAU * p)))
    return timed(fr, ms)


def run(n=12, ms=35):
    fr = []
    for i in range(n):
        p = i / n
        openness = math.cos(TAU * (p - 0.45))                              # 1 fully stretched, -1 folded up
        rise = math.cos(2 * TAU * (p - 0.45))                              # up in both flying moments
        tip = math.cos(TAU * (p - 0.38))                                   # chest up as the back legs push
        half = 10.0 + 2.6 * openness
        hip = (-1.5 - half, -17.0 - 1.4 * rise + 1.9 * tip)
        chest = (-1.5 + half, -18.0 - 1.4 * rise - 1.9 * tip)

        def paw(base, off, ahead, behind, high):
            x, lift, pitch = foot(p - off, ahead, behind, 0.30, high)
            return base + x, lift + (1.6 if lift > 0.3 else 0.0), pitch
        fr.append(dict(hip=hip, chest=chest, arch=1.4 - 3.8 * openness, head=(chest[0] + 10.5, -28.0 - 1.0 * rise - 0.6 * tip), ears=(0.35, 0.35),
                       nb=paw(-12.5, 0.00, 9.0, -10.0, 5.5), fb=paw(-9.0, 0.10, 9.0, -10.0, 5.5),
                       nf=paw(9.0, 0.50, 9.8, -9.2, 6.0), ff=paw(12.0, 0.60, 9.8, -9.2, 6.0),
                       tail=(166.0 + 8 * math.sin(TAU * (p - 0.2)), -34.0, 30.0, TAU * p), tail_len=31.0, mouth="smile"))
    return timed(fr, ms)


def prowl(n=16, ms=80):
    fr = []
    for i in range(n):
        p = i / n
        bob = math.sin(TAU * p)
        hip, chest = (-11.5, -13.6 + 0.5 * bob), (8.0, -12.8 - 0.5 * bob)
        fr.append(plus(stride(p, hip, chest, 5.2, 0.68, 2.8, WALK_ORDER), hip=hip, chest=chest, head=(19.0, -20.0), eye="wide", ears=(-0.5, -0.5), mouth="flat",
                       tail=(186.0, -18.0, 30.0, TAU * 2 * p), heel=0.25))
    return timed(fr, ms)


def step_off():
    return timed(tween({}, walk()[0][0], 3), 45)


def step_stop():
    return timed(tween(walk()[0][0], {}, 3), 50)


def skid():
    """Too fast to just stop: front paws out, weight back, then up."""
    brake = dict(hip=(-13.0, -12.5), chest=(4.0, -18.0), head=(13.5, -30.0), tilt=-5.0, nf=(15.0, 0, 0), ff=(19.0, 0, 0), nb=(-10.0, 0, 0), fb=(-5.0, 0, 0), heel=0.5,
                 tail=(150.0, -30.0, 0, 0), ears=(-0.3, -0.3), eye="wide", mouth="flat")
    return timed([mix(run()[0][0], brake, 0.6), brake, plus(brake, hip=(-12.5, -12.0), tail=(120.0, -40.0, 0, 0)), plus(brake, hip=(-12.5, -12.3), tail=(108.0, -60.0, 0, 0))] + tween(brake, {}, 4, spring),
                 [40, 60, 70, 60, 50, 50, 55, 60])


# Turning round: head first, then the body. The app plays turn_out, flips him, then plays turn_in.
MIDTURN = dict(hip=(-4.0, -18.0), chest=(2.5, -20.0), head=(1.5, -32.0), nf=(0.5, 0, 0), ff=(5.0, 0, 0), nb=(-6.0, 0, 0), fb=(-1.5, 0, 0), tail=(104.0, -30.0, 0, 0), arch=1.0)


def turn_out():
    look = dict(head=(9.5, -32.5), chest=(6.0, -19.5), nf=(6.0, 1.5, 0.3), tail=(140.0, -90.0, 0, 0))
    return timed([mix({}, look, 0.6), look, mix(look, MIDTURN, 0.55), MIDTURN], [40, 45, 45, 45])


def turn_in():
    lead = dict(hip=(-6.5, -18.2), chest=(5.0, -19.8), head=(11.0, -32.0), nf=(5.0, 1.5, 0.2), ff=(9.5, 0, 0), nb=(-9.0, 0, 0), fb=(-4.0, 0.8, 0), tail=(96.0, 10.0, 0, 0))
    return timed([MIDTURN, lead, mix(lead, {}, 0.6), {}], [40, 50, 50, 60])


# ---------------------------------------------------------------- resting
def idle(n=20, ms=130):
    fr = []
    for i in range(n):
        p = i / n
        br = math.sin(2 * TAU * p)
        eye = "blink" if i in (13,) else "half" if i in (12, 14) else "open"
        ear = (0.55 if i == 5 else 0.25 if i in (4, 6) else 0.0, 0.0)
        fr.append(dict(hip=(-11.0, -18.5 - 0.25 * br), chest=(8.0, -19.5 - 0.45 * br), head=(17.0, -32.0 - (1 if math.sin(2 * TAU * (p - 0.06)) > 0.25 else 0)),
                       eye=eye, ears=ear, tail=(126.0 + 6 * math.sin(TAU * p), -78.0 + 16 * math.sin(TAU * p), 20.0, TAU * p)))
    return timed(fr, ms)


def sit(n=24, ms=135):
    fr = []
    for i in range(n):
        p = i / n
        br = math.sin(2 * TAU * p)
        eye = "blink" if i == 9 else "half" if i in (8, 10) else "open"
        ear = (0.0, 0.6 if i == 18 else 0.3 if i in (17, 19) else 0.0)
        fr.append(plus(SIT, chest=(2.0, -19.0 - 0.4 * br), head=(7.0, -33.0 - (1 if math.sin(2 * TAU * (p - 0.06)) > 0.25 else 0)), eye=eye, ears=ear,
                       tail=(200.0 + 4 * math.sin(TAU * p), -200.0 + 26 * math.sin(TAU * p), 26.0, TAU * p)))
    return timed(fr, ms)


def sit_down():
    return timed(tween({"tail": (126.0, -78.0, 0, 0)}, plus(SIT, head=(7.0, -32.0)), 6) + [SIT], [55, 55, 55, 55, 60, 70, 80])


def get_up():
    return timed(tween(SIT, plus({}, tail=(126.0, -78.0, 0, 0)), 6), 58)


def loaf(n=16, ms=170):
    fr = []
    for i in range(n):
        p = i / n
        br = math.sin(TAU * p)
        fr.append(plus(LOAF, chest=(4.0, -10.4 - 0.4 * br), hip=(-8.0, -9.6 - 0.3 * br), head=(9.0, -21.0 - (1 if br > 0.3 else 0)),
                       eye="sleep" if 5 <= i <= 8 else "half", tail=(226.0, 150.0 + 8 * math.sin(TAU * p), 6.0, TAU * p)))
    return timed(fr, ms)


def lie_down():
    return timed(tween(SIT, LIE, 5) + tween(LIE, LOAF, 3), 70)


def curl_up():
    """From the loaf: eyes close, head sinks, and he folds round into a ball."""
    low = plus(LOAF, head=(9.0, -15.5), eye="sleep", mouth="flat", tilt=6.0)
    return timed(tween(plus(LOAF, eye="half"), low, 5) + [dict(curl=True, breath=b, eye="sleep", mouth="flat", tilt=10.0, ears=(0.12, 0.12)) for b in (-1.0, -0.4, 0.0)], [120, 120, 110, 100, 160, 90, 120, 140])


def uncurl():
    low = plus(LOAF, head=(9.0, -15.5), eye="half", mouth="flat", tilt=6.0)
    return timed([dict(curl=True, breath=0.5, eye="blink", mouth="flat", tilt=6.0), dict(curl=True, breath=0.8, eye="half", mouth="flat", tilt=0.0)] + tween(low, plus(LOAF, eye="half"), 3) + tween(plus(LOAF, eye="half"), SIT, 4),
                 [160, 260, 80, 80, 90, 60, 60, 60, 60])


def sleep(n=20, ms=150):
    fr = []
    for i in range(n):
        p = i / n
        z = []
        for k, name in ((0.0, "z_s"), (0.5, "z")):
            t = (p + k) % 1
            if t < 0.8:
                z.append((name if t > 0.3 else "z_s", 20 + 7 * t + 2.0 * math.sin(TAU * t), -32 - 24 * t))
        fr.append(dict(curl=True, breath=math.sin(TAU * p), eye="sleep", mouth="flat", tilt=10.0, ears=(0.12, 0.12), props=tuple(z)))
    return timed(fr, ms)


# ---------------------------------------------------------------- jumping
def crouch_jump():
    low = plus(CROUCH, hip=(-10.0, -11.0), chest=(6.0, -12.0), head=(15.5, -22.0), nf=(9.0, 0, 0), ff=(13.0, 0, 0), nb=(-9.0, 0, 0), fb=(-4.5, 0, 0))
    return timed(tween({}, low, 3, out) + [plus(low, dy=0.6)], [45, 45, 50, 70])


def rise():
    a = dict(hip=(-9.0, -15.0), chest=(7.0, -24.0), head=(15.0, -37.0), nf=(17.0, 21.0, 0.4), ff=(20.0, 24.0, 0.3), nb=(-17.0, 1.0, 1.0), fb=(-13.0, 2.5, 1.0),
             tail=(205.0, -20.0, 0, 0), ears=(0.4, 0.4), eye="wide", mouth="flat", arch=-1.0)
    b = plus(a, nf=(15.0, 19.0, 0.8), ff=(18.5, 21.0, 0.7), nb=(-16.0, 4.0, 1.0), fb=(-12.0, 5.5, 1.0), tail=(212.0, -34.0, 0, 0))
    return timed([a, b], 70)


def apex():
    a = dict(hip=(-9.5, -20.0), chest=(7.5, -23.5), arch=2.6, head=(16.0, -35.0), nf=(14.0, 13.0, 1.0), ff=(17.5, 14.5, 1.0), nb=(-6.0, 8.0, 1.0), fb=(-2.0, 9.0, 1.0),
             tail=(168.0, -50.0, 0, 0), ears=(0.1, 0.1), eye="wide", mouth="flat")
    return timed([a, plus(a, tail=(152.0, -62.0, 0, 0))], 80)


def fall():
    a = dict(hip=(-9.0, -26.0), chest=(7.5, -20.5), head=(17.0, -30.0), nf=(13.0, 2.5, 0.2), ff=(17.0, 4.0, 0.2), nb=(-13.0, 13.0, 1.0), fb=(-9.0, 14.0, 1.0),
             tail=(118.0, -30.0, 18.0, 0.0), ears=(-0.4, -0.4), eye="wide", mouth="small", arch=-0.6)
    return timed([a, plus(a, tail=(108.0, -30.0, 18.0, 2.4), nf=(13.5, 2.0, 0.1))], 70)


def land():
    hit = dict(hip=(-9.0, -21.0), chest=(7.0, -12.0), head=(17.0, -21.0), nf=(12.0, 0, 0), ff=(16.0, 0, 0), nb=(-12.0, 5.0, 0.9), fb=(-8.0, 6.0, 0.9), tail=(112.0, -40.0, 0, 0), eye="half", mouth="flat")
    low = dict(hip=(-10.5, -12.0), chest=(6.5, -12.5), head=(16.0, -22.0), nf=(10.5, 0, 0), ff=(14.5, 0, 0), nb=(-11.0, 0, 0), fb=(-6.0, 0, 0), heel=0.3, tail=(150.0, -70.0, 0, 0), eye="half", mouth="flat")
    return timed([hit, low] + tween(low, {}, 4, spring), [45, 75, 50, 50, 55, 60])


def wiggle(n=8, ms=55):
    fr = []
    for i in range(n):
        p = i / n
        w = math.sin(TAU * p)
        fr.append(plus(CROUCH, hip=(-11.0 + 1.5 * w, -14.0 - 0.7 * math.cos(2 * TAU * p)), chest=(6.5, -9.8), head=(16.5, -17.5),
                       tail=(172.0 + 6 * w, -26.0, 44.0, TAU * p)))
    return timed(fr, ms)


def pounce():
    launch = dict(hip=(-12.0, -14.0), chest=(7.0, -20.0), head=(17.0, -30.0), nf=(18.0, 10.0, 0.0), ff=(21.0, 12.0, 0.0), nb=(-19.0, 0.0, 0.9), fb=(-15.0, 0.5, 0.9), tail=(176.0, -10.0, 0, 0), eye="wide", ears=(0.2, 0.2), mouth="small", arch=-1.4)
    air = dict(hip=(-13.0, -23.0), chest=(7.0, -23.0), head=(18.0, -31.5), nf=(20.0, 12.0, 0.0), ff=(22.5, 13.5, 0.0), nb=(-20.0, 14.0, 1.0), fb=(-16.0, 15.5, 1.0), tail=(160.0, -24.0, 12.0, 0.6), eye="wide", ears=(0.25, 0.25), mouth="small", arch=-1.0)
    dive = plus(air, hip=(-12.0, -27.0), chest=(7.0, -20.5), head=(18.5, -28.0), nf=(19.5, 4.0, 0.3), ff=(22.5, 5.0, 0.3), nb=(-17.0, 19.0, 1.0), fb=(-13.0, 20.0, 1.0), tail=(128.0, -24.0, 12.0, 2.0))
    pin = dict(hip=(-9.5, -18.5), chest=(7.0, -10.5), head=(17.0, -18.5), nf=(18.0, 0, 0), ff=(21.0, 0, 0), nb=(-12.0, 0, 0), fb=(-7.0, 0, 0), tail=(120.0, -50.0, 0, 0), eye="wide", ears=(-0.4, -0.4), mouth="smile")
    end = tween(dive, pin, 2, out)
    return timed([launch, mix(launch, air, 0.6), air, mix(air, dive, 0.6), dive] + end + [pin], [45, 50, 70, 55, 50, 45, 50, 220])


# ---------------------------------------------------------------- being a cat
def stretch():
    down = dict(hip=(-10.0, -19.5), chest=(11.0, -9.0), arch=-2.0, head=(20.5, -20.0), nf=(24.0, 0, 0), ff=(28.0, 0, 0), nb=(-13.0, 0, 0), fb=(-8.0, 0, 0),
                tail=(112.0, -96.0, 0, 0), eye="happy", mouth="yawn", ears=(0.45, 0.45), tilt=-6.0)
    fr = tween({}, plus(down, mouth="flat", eye="half"), 6)
    ms = [60] * 6
    for i in range(8):                                                    # the long, trembling hold
        fr.append(plus(down, dx=0.35 * (-1) ** i, tail=(112.0, -96.0 - 5 * math.sin(i), 0, 0)))
        ms.append(110)
    fr += tween(plus(down, mouth="flat", eye="half"), {}, 6)
    return timed(fr, ms + [58] * 6)


def wash():
    up = plus(SIT, paw_up=True, nf=(13.5, 21.5, 0.2), head=(7.5, -31.5), eye="happy", tilt=5.0, ears=(0.1, 0.1))
    fr, ms = tween(SIT, plus(up, mouth="flat"), 4), [60] * 4
    for _ in range(3):                                                    # lick, lick, lick
        fr += [plus(up, mouth="lick", head=(7.5, -30.5)), plus(up, mouth="lick", head=(7.5, -31.5), nf=(13.0, 22.6, 0.2)), plus(up, mouth="flat", head=(7.5, -32.0))]
        ms += [90, 80, 90]
    rub = [(17.0, 24.0), (18.6, 30.0), (18.0, 36.0), (17.4, 31.0), (15.6, 25.5)]
    for _ in range(2):                                                    # then over the ear and down his cheek
        for k, (x, y) in enumerate(rub):
            fr.append(plus(up, mouth="flat", nf=(x, y, 0.2), tilt=8.0 + (6.0 if k in (1, 2, 3) else 0), head=(7.5, -31.0 + (1 if k == 2 else 0)), ears=(0.1, 0.7 if k in (2, 3) else 0.2)))
            ms.append(85)
    fr += tween(plus(up, mouth="flat"), SIT, 4)
    return timed(fr, ms + [60] * 4)


def petted(n=16, ms=95):
    fr = []
    for i in range(n):
        p = i / n
        lean = math.sin(TAU * p)
        hearts = []
        for k, name in ((0.0, "heart"), (0.5, "heart_s")):
            t = (p + k) % 1
            if t < 0.75:
                hearts.append((name, 24 + 4 * k + 2.5 * math.sin(TAU * t), -46 - 22 * t))
        fr.append(plus(SIT, head=(7.0 + 1.2 * lean, -33.0 - (1 if i % 8 in (2, 3, 4) else 0)), chest=(2.0 + 0.4 * lean, -19.3), tilt=7.0 * lean, eye="happy", blush=True, ears=(0.15, 0.15),
                       tail=(150.0 + 6 * lean, -110.0, 20.0, TAU * p), dx=0.25 * (-1) ** i, props=tuple(hearts)))
    return timed(fr, ms)


def yawn():
    """Timed to yawn.wav: widest from 0.35 to 1.1 seconds."""
    big = plus(SIT, head=(6.0, -34.0), tilt=-9.0, eye="happy", mouth="yawn", ears=(0.5, 0.5))
    fr = tween(SIT, plus(big, mouth="small", eye="half"), 4) + [big, big, plus(big, head=(6.0, -35.0)), plus(big, head=(6.0, -35.0)), big] + tween(plus(big, mouth="lick"), SIT, 4)
    return timed(fr, [80, 80, 90, 90, 140, 150, 160, 160, 140, 90, 90, 80, 80])


def eat(pile="pile3", n=12, ms=80):
    """Head down, a mouthful, head up, chew. The pile is a separate picture in the app, so it can shrink as space comes back."""
    top = {"pile3": 12, "pile2": 8, "pile1": 5}.get(pile, 0)
    fr = []
    for i in range(n):
        p = i / n
        down = [2, 5, 6, 6, 4, 1, 0, 1, 0, 1, 0, 0][i]
        chewing = i >= 6
        bits = []
        for k in range(4):                                                # crumbs fly when he bites
            t = (i - 2 - k * 0.6) / 6
            if 0 < t < 1:
                bits.append(("crumb", 27 + (k - 1.2) * 7 * t, -8 - top * 0.6 - 26 * t * (1 - t) - (k % 2) * 4 + 6 * t))
        q = plus(CROUCH, hip=(-13.0, -15.5), chest=(3.0, -13.5 + down * 0.15), head=(12.5 + down * 0.35, -23.5 + down), nf=(6.0, 0, 0), ff=(10.0, 0, 0), nb=(-13.0, 0, 0), fb=(-8.0, 0, 0),
                 eye="happy" if chewing else "open", mouth=("chew" if i % 2 else "smile") if chewing else ("meow" if i < 3 else "chew"), ears=(0.0, 0.0), tilt=0.0 if chewing else 8.0,
                 tail=(140.0, -70.0, 22.0, TAU * p))
        q["props"] = (((pile, 22, -top),) if top else ()) + tuple(bits)
        fr.append(q)
    return timed(fr, ms)


# ---------------------------------------------------------------- telling you things
def angry():
    """Junk alarm, timed to angry.wav: a low growl, then he blows up into an arch and yowls, then hisses (from 1.42 s)."""
    growl = dict(hip=(-10.0, -16.0), chest=(7.0, -14.5), head=(15.5, -23.0), ears=(0.7, 0.7), eye="slit", mouth="flat", tail=(176.0, -20.0, 40.0, 0.0), puff=0.4, spikes=0.4, droop=-1.0)
    fr, ms = tween({}, growl, 3, out), [45] * 3
    for i in range(2):
        fr.append(plus(growl, dx=0.5 * (-1) ** i, tail=(176.0, -20.0, 46.0, i * 1.6)))
        ms.append(60)
    yowl = plus(ARCH, mouth="yowl", head=(17.5, -25.0), tilt=-12.0)
    fr += tween(growl, yowl, 3, spring)
    ms += [40, 40, 45]
    for i in range(16):                                                   # the yowl, shaking all over
        fr.append(plus(yowl, dx=0.6 * (-1) ** i, tail=(116.0, -20.0, 16.0, i * 1.3), props=(("anger", 27, -54 - (i // 3) % 2),)))
        ms.append(65)
    for i in range(16):                                                   # and the hiss, leaning in
        lean = out(min(1, i / 3))
        fr.append(plus(ARCH, dx=1.6 * lean + 0.5 * (-1) ** i, head=(18.0 + 1.5 * lean, -21.5), tail=(122.0, -26.0, 24.0, i * 1.1), props=(("anger", 28, -50 - (i // 3) % 2),)))
        ms.append(65)
    fr += tween(ARCH, GRUMPY, 5)
    return timed(fr, ms + [55] * 5)


GRUMPY = plus(SIT, head=(7.0, -31.5), eye="slit", mouth="flat", ears=(0.55, 0.55), tail=(196.0, -60.0, 0, 0), droop=-0.5)


def grumpy(n=16, ms=75):
    """Waiting for your answer, not pleased: glaring, tail thumping."""
    fr = []
    for i in range(n):
        p = i / n
        lash = math.sin(TAU * p)
        fr.append(plus(GRUMPY, tail=(190.0 + 14 * lash, -60.0 + 46 * math.sin(TAU * (p - 0.15)), 30.0, TAU * p), chest=(2.0, -19.0 - 0.4 * math.sin(2 * TAU * p)),
                       props=(("anger", 17, -58 - (i // 4) % 2),) if i % 16 < 10 else ()))
    return timed(fr, ms)


def nudge():
    """The half-hour reminder, timed to soft.wav: looks up at you, one soft little meow, then two gentle pats."""
    up = plus(SIT, eye="wide", head=(8.0, -33.0), tilt=7.0, ears=(-0.4, -0.4), tail=(170.0, -150.0, 20.0, 0.0))
    fr, ms = tween(SIT, up, 4), [55] * 4
    for i in range(6):
        fr.append(plus(up, mouth="meow" if i in (1, 2, 3) else "small", head=(8.0, -34.0 if i in (1, 2, 3) else -33.0), tail=(170.0, -150.0, 24.0, i * 0.6)))
        ms.append([75, 115, 120, 120, 110, 120][i])
    lift, tap = plus(up, nf=(17.0, 15.0, 0.0), ), plus(up, nf=(20.0, 10.5, 0.2), head=(9.0, -33.0))
    for _ in range(2):
        fr += [mix(up, lift, 0.5), lift, tap, tap, lift]
        ms += [60, 80, 60, 80, 70]
    fr += [mix(lift, up, 0.6), up, plus(up, eye="happy"), plus(up, eye="happy")] + tween(up, SIT, 3)
    return timed(fr, ms + [70, 200, 160, 160, 60, 60, 60])


def hello(n=15, ms=80):
    """A chirp, timed to hello.wav: tail straight up, happy little treading paws."""
    fr = []
    for i in range(n):
        p = min(1, i / 11)
        w = 2 * TAU * p
        fr.append(dict(head=(17.0, -33.0 - (1 if 3 <= i <= 6 else 0)), eye="happy" if i < 12 else "open", mouth="meow" if 3 <= i <= 6 else "smile", blush=i < 12,
                       tail=(94.0, -8.0 + 10 * math.sin(w), 10.0, 2 * w), hip=(-11.0, -18.5 - 0.5 * math.sin(w)), chest=(8.0, -20.0 - 0.5 * math.sin(w)),
                       nf=(7.0, 2.5 * max(0, math.sin(w)), 0.4 * max(0, math.sin(w))), ff=(12.5, 2.5 * max(0, -math.sin(w)), 0.4 * max(0, -math.sin(w)))))
    return timed(fr, ms)


def tired(n=14, ms=120):
    fr = []
    for i in range(n):
        p = i / n
        pant = math.sin(3 * TAU * p)
        t = p
        fr.append(dict(hip=(-10.0, -8.6 - 0.4 * pant), chest=(5.0, -8.8 - 0.6 * pant), head=(16.0, -12.5 - (1 if pant > 0 else 0)), heel=1.0, nf=(19.0, 0, 0), ff=(23.0, 0, 0), nb=(-3.0, 0, 0), fb=(1.0, 0, 0),
                       tail=(186.0, 14.0, 8.0, TAU * p), ears=(0.55, 0.55), eye="half", mouth="lick", droop=1.5, props=(("drop", 29, -30 + 13 * into(t)),)))
    return timed(fr, ms)


def held(n=12, ms=90):
    fr = []
    for i in range(n):
        p = i / n
        sw = math.sin(TAU * p)
        sl = math.sin(TAU * (p - 0.12))
        fr.append(dict(floor=99, hip=(-3.0 - 1.6 * sl, -24.0), chest=(2.0 - 0.6 * sw, -40.0), head=(8.0, -53.0), arch=1.0, ears=(0.35, 0.35), eye="wide", mouth="flat",
                       nf=(9.0 - 1.2 * sl, 24.0, 0.8), ff=(13.0 - 1.2 * sl, 26.0, 0.8), nb=(3.0 - 3.0 * sl, 6.0, 0.9), fb=(8.0 - 3.0 * sl, 8.5, 0.9), tail=(252.0 - 10 * sl, 60.0, 16.0, TAU * p), tail_len=26.0))
    return timed(fr, ms)


# name: (frames, loops?)
MOVES = {
    "idle": (idle(), True), "step_off": (step_off(), False), "walk": (walk(), True), "step_stop": (step_stop(), False), "trot": (trot(), True), "run": (run(), True),
    "skid": (skid(), False), "prowl": (prowl(), True), "turn_out": (turn_out(), False), "turn_in": (turn_in(), False),
    "sit_down": (sit_down(), False), "sit": (sit(), True), "get_up": (get_up(), False),
    "lie_down": (lie_down(), False), "loaf": (loaf(), True), "curl_up": (curl_up(), False), "sleep": (sleep(), True), "uncurl": (uncurl(), False),
    "crouch_jump": (crouch_jump(), False), "rise": (rise(), True), "apex": (apex(), True), "fall": (fall(), True), "land": (land(), False),
    "wiggle": (wiggle(), True), "pounce": (pounce(), False),
    "stretch": (stretch(), False), "wash": (wash(), False), "yawn": (yawn(), False), "petted": (petted(), True),
    "eat": (eat(), True), "eat_2": (eat("pile2"), True), "eat_1": (eat("pile1"), True), "eat_0": (eat(None), True),
    "angry": (angry(), False), "grumpy": (grumpy(), True), "nudge": (nudge(), False), "hello": (hello(), False), "tired": (tired(), True), "held": (held(), True),
}
GAZE_MOVES = ("idle", "sit", "walk", "trot", "step_off", "step_stop")     # here his eyes can follow the mouse
