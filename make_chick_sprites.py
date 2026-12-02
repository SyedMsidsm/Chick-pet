"""Procedural pixel-art chick sprite sheet generator.

Draws every frame from code (no external assets), then writes:
  output/chick_spritesheet.png      native 40x40 frames (for game engines)
  output/chick_spritesheet_4x.png   same sheet scaled 4x (nearest neighbour)
  output/chick_spritesheet.json     frame/animation metadata
  output/chick_preview.png          labelled sheet for viewing
  output/gifs/<anim>.gif            one looping preview per animation
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 40, 40          # frame size in pixels
OX, OY = 4, 8          # design coords -> frame coords offset
GROUND = 30            # foot row in design coords
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")


def rgba(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# Palette sampled from the reference photos: buttery-yellow down, creamy
# white chest/cheeks, pink-orange beak, orange legs, small dark eyes.
C = {
    "outline": rgba("6e4a1f"),
    "outline_warm": rgba("9a4618"),
    "light": rgba("fff4bc"),
    "base": rgba("fbe07c"),
    "shadow": rgba("eebc54"),
    "deep": rgba("d89b3a"),
    "cream": rgba("fff9e0"),
    "beak": rgba("f6915a"),
    "beak_dark": rgba("d8693e"),
    "mouth": rgba("9a3a2e"),
    "leg": rgba("f8a04e"),
    "leg_dark": rgba("dc7a36"),
    "eye": rgba("2a1a14"),
    "eye_hi": rgba("ffffff"),
    "blush": rgba("f8a8a0"),
    "zfill": rgba("a8d8ff"),
    "zline": rgba("3c5f8f"),
    "ball": rgba("ff8fb1"),
    "ball_dark": rgba("e0567f"),
    "ball_stripe": rgba("fff2a8"),
    "ball_line": rgba("8a2f52"),
    "spark": rgba("fff7a0"),
    "spark_line": rgba("c08a20"),
    "dust": rgba("efe6d4", 220),
    "dust_dark": rgba("d8ccb4", 220),
    "ground": rgba("5a3c1e", 60),
}


def ell(cx, cy, rx, ry):
    pts = set()
    for y in range(math.floor(cy - ry) - 1, math.ceil(cy + ry) + 2):
        for x in range(math.floor(cx - rx) - 1, math.ceil(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                pts.add((x, y))
    return pts


def line(x0, y0, x1, y1):
    pts, dx, dy = [], abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return pts
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def inb(p):
    return 0 <= p[0] + OX < W and 0 <= p[1] + OY < H


class Canvas:
    def __init__(self):
        self.px = {}

    def put(self, x, y, col, part):
        if inb((x, y)):
            self.px[(x, y)] = (col, part)

    def outline(self, parts, col_for):
        new = {}
        for (x, y), (_, part) in list(self.px.items()):
            if part not in parts:
                continue
            c = col_for(part)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n in self.px or not inb(n):
                    continue
                if n not in new or c == C["outline"]:
                    new[n] = c
        for n, c in new.items():
            self.px[n] = (c, "outline")

    def image(self):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for (x, y), (col, _) in self.px.items():
            im.putpixel((x + OX, y + OY), col)
        return im


def paint_fluff(cv, pts, cream=None):
    for (x, y) in pts:
        col = C["base"]
        if cream and (x, y) in cream:
            col = C["cream"]
        if ((x + 1, y - 2) not in pts or (x, y - 1) not in pts) and col == C["base"]:
            col = C["light"]
        if (x - 1, y + 2) not in pts:
            col = C["shadow"]
        if (x - 1, y + 1) not in pts and (x, y + 1) not in pts:
            col = C["deep"]
        cv.put(x, y, col, "fluff")


def paint_wing(cv, pts):
    for (x, y) in pts:
        edge = any((x + dx, y + dy) not in pts for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        under = (x, y + 1) not in pts or (x - 1, y) not in pts
        col = C["deep"] if (edge and under) else (C["shadow"] if edge else C["base"])
        cv.put(x, y, col, "fluff")


# ---------------------------------------------------------------- props
def stamp(cv, x, y, rows, colmap, part):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch in colmap:
                cv.put(x + i, y + j, colmap[ch], part)


def prop_z(cv, x, y, big=False):
    rows = ["####", "..#.", ".#..", "####"] if big else ["##.", ".#.", ".##"]
    stamp(cv, x, y, rows, {"#": C["zfill"]}, "z")
    cv.outline({"z"}, lambda p: C["zline"])


def prop_ball(cv, x, y, phase):
    rows = [".####.", "######", "######", "######", "######", ".####."]
    stamp(cv, x, y, rows, {"#": C["ball"]}, "ball")
    for (px, py) in ((x + 5, y + 2), (x + 5, y + 3), (x + 5, y + 4), (x + 4, y + 4),
                     (x + 4, y + 5), (x + 3, y + 5), (x + 2, y + 5)):
        cv.put(px, py, C["ball_dark"], "ball")
    cv.put(x + 1, y + 1, C["cream"], "ball")
    sx = x + 1 + (phase % 4)
    for py in (y + 2, y + 3):
        cv.put(sx, py, C["ball_stripe"], "ball")
    cv.outline({"ball"}, lambda p: C["ball_line"])


def prop_spark(cv, x, y):
    stamp(cv, x, y, [".#.", "###", ".#."], {"#": C["spark"]}, "spark")
    cv.outline({"spark"}, lambda p: C["spark_line"])


def prop_dust(cv, x, y, r=1.6):
    for (px, py) in ell(x, y, r, r * 0.8):
        if (px, py) not in cv.px:
            cv.put(px, py, C["dust"] if py < y else C["dust_dark"], "dust")


# ---------------------------------------------------------------- chick
DEFAULT = dict(
    dx=0, dy=0, bx=15.5, by=20.5, brx=8.0, bry=7.0,
    hx=18.5, hy=11.5, hr=6.2, hdx=0, hdy=0,
    eye="open", look=0, beak="closed", wing="down",
    legs=((0, 0), (0, 0)), air=False, sit=False,
    shadow=1.0, tail_dy=0, props=(), back_props=(), beak_drop=0,
)


def draw_props(cv, props):
    for pr in props:
        kind, args = pr[0], pr[1:]
        {"z": prop_z, "ball": prop_ball, "spark": prop_spark, "dust": prop_dust}[kind](cv, *args)


def chick(**pose):
    q = dict(DEFAULT)
    q.update(pose)
    dx, dy = q["dx"], q["dy"]
    bx, by, brx, bry = q["bx"] + dx, q["by"] + dy, q["brx"], q["bry"]
    hx, hy, hr = q["hx"] + dx + q["hdx"], q["hy"] + dy + q["hdy"], q["hr"]
    cv = Canvas()

    draw_props(cv, q["back_props"])

    # legs (behind body)
    bottom = by + bry
    hip_y = int(bottom) - 2
    hb, hf = int(bx - 2.5), int(bx + 1.5)
    if q["sit"]:
        for fx, col in ((hb + 1, C["leg_dark"]), (hf + 2, C["leg"])):
            for x in (fx, fx + 1, fx + 2):
                cv.put(x, GROUND, col, "leg")
    else:
        for (hip_x, col), (fdx, fdy) in zip(((hb, C["leg_dark"]), (hf, C["leg"])), q["legs"]):
            fx = hip_x + fdx
            fy = (int(bottom) + 2 if q["air"] else GROUND) + fdy
            for (x, y) in line(hip_x, hip_y, fx, fy):
                cv.put(x, y, col, "leg")
            toes = [(fx - 1, fy), (fx + 1, fy), (fx + 2, fy)]
            if q["air"]:
                toes = [(fx - 1, fy), (fx + 1, fy), (fx + 1, fy + 1)]
            for t in toes:
                cv.put(*t, col, "leg")

    # tail tuft
    ty = by - 2.5 + q["tail_dy"]
    tail = ell(bx - brx + 0.8, ty, 2.4, 1.9)
    tail.add((int(bx - brx) - 2, int(ty) - 1))
    paint_fluff(cv, tail)

    # body with creamy chest
    body = ell(bx, by, brx, bry)
    paint_fluff(cv, body, cream=ell(bx + 3.5, by + 1.0, 4.5, 5.0))

    # wing
    wings = {
        "down": (bx - 1.5, by - 0.5, 4.5, 3.2),
        "half": (bx - 3.0, by - 3.0, 4.0, 2.6),
        "up": (bx - 3.5, by - 6.0, 2.4, 4.2),
        "out": (bx - 6.5, by - 3.0, 4.5, 2.0),
        "stretch": (bx - 7.0, by + 2.5, 5.5, 1.8),
    }
    if q["wing"] in wings:
        wp = ell(*wings[q["wing"]])
        if q["wing"] == "stretch":   # feather tips
            lx = min(x for x, _ in wp)
            wp |= {(lx - 1, int(by + 3)), (lx, int(by + 4))}
        paint_wing(cv, wp)

    # head + fluff tuft on top
    head = ell(hx, hy, hr, hr - 0.4)
    top = min(y for _, y in head)
    tx = int(hx) - 1
    head |= {(tx, top - 1), (tx + 1, top - 1), (tx + 1, top - 2), (tx + 2, top - 3)}
    paint_fluff(cv, head, cream=ell(hx + 3.0, hy + 2.0, 3.2, 2.6))

    # eye
    ex, ey = int(hx) + 2, int(hy) - 1 + q["look"]
    e = q["eye"]
    E, HI = C["eye"], C["eye_hi"]
    if e == "open":
        for p in ((ex, ey), (ex, ey + 1), (ex + 1, ey + 1), (ex, ey + 2), (ex + 1, ey + 2)):
            cv.put(*p, E, "eye")
        cv.put(ex + 1, ey, HI, "eye")
    elif e == "half":
        cv.put(ex, ey + 1, C["shadow"], "eye")
        cv.put(ex + 1, ey + 1, C["shadow"], "eye")
        for p in ((ex, ey + 2), (ex + 1, ey + 2)):
            cv.put(*p, E, "eye")
    elif e == "blink":
        for p in ((ex - 1, ey + 2), (ex, ey + 2), (ex + 1, ey + 2)):
            cv.put(*p, E, "eye")
    elif e == "closed":   # content / sleeping  u-shape
        for p in ((ex - 1, ey + 1), (ex, ey + 2), (ex + 1, ey + 2), (ex + 2, ey + 1)):
            cv.put(*p, E, "eye")
    elif e == "happy":    # ^ ^
        for p in ((ex - 1, ey + 2), (ex, ey + 1), (ex + 1, ey + 1), (ex + 2, ey + 2)):
            cv.put(*p, E, "eye")
    cv.put(ex - 1, ey + 3 - (1 if e == "open" else 0) + 1, C["blush"], "eye")
    cv.put(ex, ey + 4 - (1 if e == "open" else 0), C["blush"], "eye")

    # beak
    row = int(hy) + q["look"] + q["beak_drop"]
    front = max(x for x, y in head if y == row)
    b0 = front
    for i in range(3):
        cv.put(b0 + i, row, C["beak"], "beak")
    if q["beak"] == "open":
        cv.put(b0, row + 1, C["mouth"], "beak")
        cv.put(b0 + 1, row + 1, C["mouth"], "beak")
        cv.put(b0, row + 2, C["beak_dark"], "beak")
        cv.put(b0 + 1, row + 2, C["beak_dark"], "beak")
    else:
        cv.put(b0, row + 1, C["beak_dark"], "beak")
        cv.put(b0 + 1, row + 1, C["beak_dark"], "beak")

    cv.outline({"fluff", "leg", "beak", "eye"},
               lambda p: C["outline_warm"] if p in ("leg", "beak") else C["outline"])

    draw_props(cv, q["props"])

    if q["shadow"]:
        for p in ell(bx + 0.5, GROUND + 1.0, 7.5 * q["shadow"], 1.3):
            if p not in cv.px:
                cv.put(*p, C["ground"], "shadow")
    return cv.image()


# ---------------------------------------------------------------- animations
def anim_idle():
    return [
        chick(),
        chick(by=20.3, bry=7.2),
        chick(by=20.0, bry=7.5, hdy=-1),
        chick(by=20.3, bry=7.2),
        chick(eye="half"),
        chick(eye="blink"),
    ]


def anim_walk():
    frames = []
    for i in range(6):
        t = 2 * math.pi * i / 6
        f = round(2 * math.cos(t))
        lift_f = 1 if math.sin(t) < -0.1 else 0
        lift_b = 1 if math.sin(t) > 0.1 else 0
        bob = -1 if i in (1, 4) else 0
        frames.append(chick(dy=bob, legs=((-f, -lift_b), (f, -lift_f)),
                            tail_dy=-(i % 2), hdy=(1 if i in (2, 5) else 0)))
    return frames


def anim_run():
    frames = []
    for i in range(6):
        t = 2 * math.pi * i / 6
        f = round(3 * math.cos(t))
        lift_f = 2 if math.sin(t) < -0.1 else 0
        lift_b = 2 if math.sin(t) > 0.1 else 0
        bob = -2 if i in (1, 4) else (-1 if i in (2, 5) else 0)
        props = (("dust", 3.5, 28.5, 2.4), ("dust", 0.0, 27.0, 1.5)) if i in (0, 3) else ()
        if i in (1, 4):
            props = (("dust", 1.0, 27.5, 1.6),)
        frames.append(chick(dy=bob, hdx=2, hdy=1, brx=8.3, bry=6.8,
                            legs=((-f, -lift_b), (f, -lift_f)),
                            wing=("out" if i % 2 == 0 else "up"), tail_dy=-1,
                            beak=("open" if i in (1, 4) else "closed"),
                            back_props=props))
    return frames


SIT = dict(dy=3, brx=8.6, sit=True, shadow=1.1)


def anim_sit():
    return [
        chick(),
        chick(dy=1, brx=8.2),
        chick(dy=2, brx=8.4, hdy=0),
        chick(**SIT),
        chick(**{**SIT, "brx": 8.8, "bry": 7.3, "by": 20.3}),
        chick(**{**SIT, "eye": "blink"}),
    ]


def anim_sleep():
    frames = []
    for i in range(6):
        breathe = i % 2
        props = [("z", 24 + (i % 2), 9 - i)]
        if i >= 2:
            props.append(("z", 28, 4 - (i - 2), True))
        frames.append(chick(**{**SIT, "hdy": 3 - breathe, "hdx": -1, "eye": "closed",
                               "bry": 7.0 + 0.4 * breathe, "by": 20.5 - 0.3 * breathe,
                               "brx": 8.6 + 0.3 * breathe, "props": tuple(props)}))
    return frames


def anim_jump():
    return [
        chick(dy=2, brx=9.0, bry=6.0, hdy=1),
        chick(dy=-3, brx=7.4, bry=7.6, hdy=-1, wing="up", air=True, shadow=0.8),
        chick(dy=-7, wing="out", air=True, shadow=0.6, eye="happy"),
        chick(dy=-9, wing="up", air=True, shadow=0.5, eye="happy", beak="open"),
        chick(dy=-7, wing="out", air=True, shadow=0.6, eye="happy"),
        chick(dy=-3, wing="up", air=True, legs=((0, 1), (0, 1)), shadow=0.8),
        chick(dy=2, brx=9.2, bry=6.0, hdy=1, wing="out"),
        chick(),
    ]


def anim_play():
    base = dict(dx=-2, hdx=1, hdy=1, look=1)
    ball = [21, 21, 22, 24, 26, 25, 23, 22]
    poses = [
        {},
        {"legs": ((0, 0), (2, -2)), "bx": 15.0},
        {"legs": ((0, 0), (4, -1)), "eye": "happy", "wing": "half"},
        {"eye": "happy", "wing": "up", "dy": -1, "hdy": 0, "look": 0, "spark": True},
        {"look": 0, "hdy": 0, "hdx": 2},
        {"hdx": 2},
        {"legs": ((0, 0), (2, -2)), "bx": 15.0},
        {"legs": ((0, 0), (3, -1)), "eye": "happy", "wing": "half"},
    ]
    frames = []
    for i, p in enumerate(poses):
        p = {**base, **p}
        spark = p.pop("spark", False)
        props = (("spark", 25, 15),) if spark else ()
        frames.append(chick(**p, back_props=(("ball", ball[i], GROUND - 5, i),), props=props))
    return frames


def anim_eat():
    """Pecking at food on the ground in front of him (frame 7 is chewing)."""
    peck = dict(hdx=5, hdy=12, beak_drop=5, by=21.5, bry=6.6, tail_dy=-2, look=0)
    lift = dict(hdx=4, hdy=8, beak_drop=3, by=21, tail_dy=-1, look=0)
    return [
        chick(look=1, hdx=1, hdy=1),
        chick(hdx=3, hdy=5, beak_drop=1, by=21, tail_dy=-1),
        chick(**peck), chick(**lift), chick(**peck), chick(**lift), chick(**peck),
        chick(hdx=2, hdy=2, eye="happy"),
    ]


def anim_peep():
    """Begging: peeping with the beak open, a little bounce between calls."""
    return [
        chick(beak="open", hdy=-1, wing="half"),
        chick(dy=-1, beak="closed", hdy=-1),
        chick(beak="open", hdy=-1, wing="up", dy=-1),
        chick(beak="closed"),
    ]


# ---------------------------------------------------------------- crow
# Drawn larger than life by the app. Facing right; talons end on design row 24.
CROW = {
    "body": rgba("34344a"), "light": rgba("55557a"), "dark": rgba("1e1e2c"),
    "edge": rgba("8f8fb4"),                 # pale rim so he shows up on dark screens
    "beak": rgba("8a8794"), "beak_dark": rgba("54515e"),
    "eye": rgba("ffd23c"), "pupil": rgba("b01818"),
    "leg": rgba("b9a98a"), "feather": rgba("45455f"),
}


def poly(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    inside = set()
    for y in range(min(ys), max(ys) + 1):
        for x in range(min(xs), max(xs) + 1):
            hit, j = False, len(points) - 1
            for i in range(len(points)):
                (xi, yi), (xj, yj) = points[i], points[j]
                if (yi > y + 0.5) != (yj > y + 0.5) and                         x + 0.5 < (xj - xi) * (y + 0.5 - yi) / (yj - yi) + xi:
                    hit = not hit
                j = i
            if hit:
                inside.add((x, y))
    return inside


def paint(cv, pts, base, light, dark):
    for (x, y) in pts:
        col = base
        if (x, y - 1) not in pts:
            col = light
        elif (x, y + 1) not in pts:
            col = dark
        cv.put(x, y, col, "crow")


def crow(wing="up", bob=0, hurt=False, feathers=()):
    cv = Canvas()
    y = bob
    # tail
    paint(cv, poly([(1, 12 + y), (10, 11 + y), (11, 17 + y), (0, 19 + y), (3, 16 + y)]),
          CROW["dark"], CROW["body"], CROW["dark"])
    far = {"up": [(14, 12), (9, -2), (15, 1), (21, 11)],
           "mid": [(13, 12), (2, 7), (9, 6), (21, 11)],
           "down": [(13, 14), (8, 25), (14, 22), (20, 15)]}[wing]
    paint(cv, poly([(a + 2, b + y - 1) for a, b in far]), CROW["dark"], CROW["body"], CROW["dark"])
    # talons
    for hip in (14, 19):
        for p in line(hip, 18 + y, hip + 1, 23 + y):
            cv.put(*p, CROW["leg"], "crow")
        for p in ((hip - 1, 24 + y), (hip + 1, 24 + y), (hip + 3, 24 + y), (hip + 2, 23 + y)):
            cv.put(*p, CROW["leg"], "crow")
    paint(cv, ell(16, 15 + y, 8.5, 5.0), CROW["body"], CROW["light"], CROW["dark"])
    paint(cv, ell(23.5, 10.5 + y, 5.0, 4.6), CROW["body"], CROW["light"], CROW["dark"])
    # hooked beak
    paint(cv, poly([(27, 9 + y), (33, 11 + y), (34, 14 + y), (32, 13 + y), (27, 13 + y)]),
          CROW["beak"], CROW["beak"], CROW["beak_dark"])
    if hurt:
        for p in ((23, 8), (25, 10), (24, 9), (25, 8), (23, 10)):
            cv.put(p[0], p[1] + y, CROW["eye"], "crow")
    else:
        for p in ((24, 8), (25, 8), (24, 9), (25, 9)):
            cv.put(p[0], p[1] + y, CROW["eye"], "crow")
        cv.put(25, 9 + y, CROW["pupil"], "crow")
        for p in ((22, 6), (23, 7), (24, 7), (25, 7), (26, 7)):     # angry brow
            cv.put(p[0], p[1] + y, CROW["dark"], "crow")
    near = [(a, b + y) for a, b in far]
    paint(cv, poly(near), CROW["feather"], CROW["light"], CROW["dark"])
    for fx, fy in feathers:
        for p in ((fx, fy), (fx + 1, fy), (fx + 1, fy + 1), (fx + 2, fy + 1)):
            cv.put(*p, CROW["feather"], "crow")
    cv.outline({"crow"}, lambda part: CROW["edge"])
    return cv.image()


def anim_crow():
    return [crow("up", 1), crow("mid", 0), crow("down", -1), crow("mid", 0)]


def anim_crow_hit():
    return [crow("up", 0, True, ((1, 2), (29, 1), (5, 24), (30, 21))),
            crow("down", 1, True, ((0, 0), (32, -2), (2, 27), (33, 24)))]


def anim_fly():
    flap = [("up", 0), ("half", -1), ("out", 0), ("half", 1)]
    return [chick(dy=-3 + bob, wing=wing, air=True, legs=((0, 0), (0, 0)),
                  tail_dy=-bob, shadow=0) for wing, bob in flap]


def anim_stretch():
    tall = dict(by=19.8, bry=7.6)
    return [
        chick(),
        chick(**tall, hdy=-2),
        chick(**tall, hdy=-3, beak="open", eye="closed", wing="up"),
        chick(by=19.6, bry=7.8, hdy=-3, beak="open", eye="closed", wing="up"),
        chick(eye="closed"),
        chick(hdx=1, hdy=1, eye="happy", wing="stretch", legs=((-4, -1), (0, 0))),
        chick(hdx=1, hdy=1, eye="happy", wing="stretch", legs=((-6, -2), (0, 0))),
        chick(eye="blink"),
    ]


ANIMS = [
    ("idle", anim_idle, 6, {}),
    ("walk", anim_walk, 10, {}),
    ("run", anim_run, 14, {}),
    ("sit", anim_sit, 6, {"intro_frames": 3, "note": "frames 0-2 sit down once, then loop 3-5"}),
    ("sleep", anim_sleep, 4, {}),
    ("jump", anim_jump, 10, {"loop": False}),
    ("play", anim_play, 8, {"note": "kicks and chases a little ball with its feet"}),
    ("stretch", anim_stretch, 6, {"loop": False}),
    ("fly", anim_fly, 12, {}),
    ("eat", anim_eat, 7, {}),
    ("peep", anim_peep, 6, {}),
    ("crow", anim_crow, 10, {}),
    ("crow_hit", anim_crow_hit, 8, {}),
]


def main():
    os.makedirs(os.path.join(OUT, "gifs"), exist_ok=True)
    rendered = [(name, fn(), fps, extra) for name, fn, fps, extra in ANIMS]
    cols = max(len(f) for _, f, _, _ in rendered)

    sheet = Image.new("RGBA", (cols * W, len(rendered) * H), (0, 0, 0, 0))
    meta = {"image": "chick_spritesheet.png", "frame_width": W, "frame_height": H,
            "facing": "right (mirror horizontally for left)", "animations": {}}
    for r, (name, frames, fps, extra) in enumerate(rendered):
        for c, fr in enumerate(frames):
            sheet.paste(fr, (c * W, r * H))
        meta["animations"][name] = {"row": r, "frames": len(frames), "fps": fps,
                                    "loop": extra.get("loop", True),
                                    **{k: v for k, v in extra.items() if k != "loop"},
                                    "rects": [[c * W, r * H, W, H] for c in range(len(frames))]}
    sheet.save(os.path.join(OUT, "chick_spritesheet.png"))
    sheet.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(
        os.path.join(OUT, "chick_spritesheet_4x.png"))
    with open(os.path.join(OUT, "chick_spritesheet.json"), "w") as fh:
        json.dump(meta, fh, indent=2)

    # labelled preview
    S, label_w = 4, 120
    bg = (250, 244, 232, 255)
    prev = Image.new("RGBA", (label_w + cols * W * S, len(rendered) * H * S), bg)
    d = ImageDraw.Draw(prev)
    font = ImageFont.load_default(size=20)
    for r, (name, frames, fps, _) in enumerate(rendered):
        y0 = r * H * S
        if r % 2:
            d.rectangle([0, y0, prev.width, y0 + H * S], fill=(243, 234, 216, 255))
        d.text((12, y0 + H * S // 2 - 12), name, fill=(110, 74, 31, 255), font=font)
        for c, fr in enumerate(frames):
            big = fr.resize((W * S, H * S), Image.NEAREST)
            prev.alpha_composite(big, (label_w + c * W * S, y0))
    prev.save(os.path.join(OUT, "chick_preview.png"))

    # gifs
    for name, frames, fps, _ in rendered:
        imgs = []
        for fr in frames:
            canvas = Image.new("RGBA", (W, H), bg)
            canvas.alpha_composite(fr)
            imgs.append(canvas.resize((W * 6, H * 6), Image.NEAREST).convert("RGB"))
        imgs[0].save(os.path.join(OUT, "gifs", f"{name}.gif"), save_all=True,
                     append_images=imgs[1:], duration=int(1000 / fps), loop=0)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
