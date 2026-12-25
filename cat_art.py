"""Draws Abu Karsh: one posed picture of him, pixel by pixel, from code.

A pose is a dictionary (see DEFAULT). His body is a small skeleton: a spine, a head, four legs that
bend at real joints, and a tail that is a chain. make_cat_sprites.py turns poses into animations.

Units are art pixels. x = 0 is under the middle of his body, y = 0 is the ground, up is negative.
He is always drawn facing right; the app mirrors him to face left.
"""
import math

import numpy as np
from PIL import Image

W, H = 112, 88              # size of one frame
CX, GROUND = 54, 82         # where x = 0 and y = 0 are inside the frame

_yy, _xx = np.mgrid[0:H, 0:W]
PX, PY = _xx + 0.5 - CX, _yy + 0.5 - GROUND      # the centre of every pixel, in art units

# ---------------------------------------------------------------- colours
# Deep orange, taken from his photos and pushed warmer. Shadows lean red, highlights lean yellow.
PALETTE = {
    "line": "43190e", "line_lit": "7a3013",                               # outline, and where light hits it
    "o_hi": "ffb567", "o_lt": "fb933a", "o_mid": "ec7220", "o_sh": "cf5815", "o_dk": "a94110", "o_dp": "82300e",
    "w_hi": "fffdf6", "w_mid": "fbeedd", "w_sh": "e8cfb8", "w_dk": "c59f86",
    "pink": "f28f86", "pink_dk": "d4635f", "ear": "f3a48e", "ear_dk": "cf6f5a",
    "eye": "1d0f12", "iris": "e08a1c", "iris_lt": "ffc64a", "glint": "ffffff",
    "mouth": "7d2226", "tongue": "f58c8c", "fang": "ffffff",
    "whisker": "fff3e0",
    "red": "e5323b", "red_dk": "9c1626", "blue": "8fd0ff", "blue_dk": "3b77b5",
    "heart": "ff6f91", "heart_dk": "c23562", "paper": "f4f6fb", "paper_dk": "b9c3d6", "paper_ln": "5b6785",
    "gold": "ffd75e", "gold_dk": "c98a1c",
    # his bed
    "tan": "d9a066", "wood": "b0713a", "wood_dk": "7d4a24",
}
NAMES = list(PALETTE)
IDX = {n: i for i, n in enumerate(NAMES)}
RGB = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in PALETTE.values()], np.uint8)
ORANGE = [IDX[n] for n in ("o_hi", "o_lt", "o_mid", "o_sh", "o_dk", "o_dp")]
WHITE = [IDX[n] for n in ("w_hi", "w_hi", "w_mid", "w_sh", "w_dk", "w_dk")]
ORANGE_A, WHITE_A = np.array(ORANGE), np.array(WHITE)

LIGHT = np.array([-0.18, -0.80, 0.57])           # from above, a touch from behind, so mirroring looks right


# ---------------------------------------------------------------- shapes
class Shape:
    """Pixels inside a shape, plus which way the surface faces there and how far along it they are."""

    def __init__(self, mask, nx, ny, u, length=1.0):
        self.mask, self.nx, self.ny, self.u, self.length = mask, nx, ny, u, length

    def lit(self):
        nz = np.sqrt(np.clip(1 - self.nx ** 2 - self.ny ** 2, 0, 1))
        return self.nx * LIGHT[0] + self.ny * LIGHT[1] + nz * LIGHT[2]


def chain(points):
    """A soft tube through (x, y, radius) points."""
    pts = [tuple(map(float, p)) for p in points]
    lengths = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(lengths) or 1.0
    best = np.full((H, W), -1e9)
    nx, ny, u = np.zeros((H, W)), np.zeros((H, W)), np.zeros((H, W))
    run = 0.0
    for i, ((ax, ay, ar), (bx, by, br), ln) in enumerate(zip(pts, pts[1:], lengths)):
        dx, dy = bx - ax, by - ay
        free = ((PX - ax) * dx + (PY - ay) * dy) / (ln * ln or 1.0)
        t = np.clip(free, 0, 1)
        past = np.clip(free, None if i == 0 else 0, None if i == len(lengths) - 1 else 1)
        r = ar + (br - ar) * t
        ox, oy = PX - (ax + dx * t), PY - (ay + dy * t)
        depth = r - np.hypot(ox, oy)
        better = depth > best
        best = np.where(better, depth, best)
        nx, ny = np.where(better, ox / r, nx), np.where(better, oy / r, ny)
        u = np.where(better, (run + past * ln) / total, u)
        run += ln
    return Shape(best >= 0, nx, ny, u, total)


def ellipse(cx, cy, rx, ry, turn=0.0):
    c, s = math.cos(turn), math.sin(turn)
    a, b = (PX - cx) * c + (PY - cy) * s, -(PX - cx) * s + (PY - cy) * c
    qx, qy = a / rx, b / ry
    return Shape(qx * qx + qy * qy <= 1, qx * c - qy * s, qx * s + qy * c, (qx + 1) / 2)


def polygon(points):
    """Filled polygon, as a mask."""
    inside = np.zeros((H, W), bool)
    n = len(points)
    for i in range(n):
        (x0, y0), (x1, y1) = points[i], points[(i + 1) % n]
        if y0 == y1:
            continue
        cross = (y0 > PY) != (y1 > PY)
        inside ^= cross & (PX < (x1 - x0) * (PY - y0) / (y1 - y0) + x0)
    return inside


def smooth(points, steps=6):
    """Catmull-Rom curve through (x, y, r) points, so the spine never has a corner."""
    p = [points[0], *points, points[-1]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * p[i][j] + (p[i + 1][j] - p[i - 1][j]) * t
                                    + (2 * p[i - 1][j] - 5 * p[i][j] + 4 * p[i + 1][j] - p[i + 2][j]) * t * t
                                    + (3 * p[i][j] - p[i - 1][j] - 3 * p[i + 1][j] + p[i + 2][j]) * t ** 3)
                             for j in range(3)))
    out.append(tuple(points[-1]))
    return out


def joint(ax, ay, bx, by, l1, l2, bend):
    """Where the knee or elbow goes, for two bones reaching from a to b."""
    dx, dy = bx - ax, by - ay
    d = min(max(math.hypot(dx, dy), abs(l1 - l2) + 0.01), l1 + l2 - 0.01)
    a = math.acos(max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
    ang = math.atan2(dy, dx) + bend * a
    return ax + l1 * math.cos(ang), ay + l1 * math.sin(ang)


def shift(m, dx, dy):
    out = np.zeros_like(m)
    out[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] = \
        m[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
    return out


def near(m):
    """The mask's four direct neighbours."""
    return shift(m, 1, 0) | shift(m, -1, 0) | shift(m, 0, 1) | shift(m, 0, -1)


def tidy(m):
    """Take off single stray pixels and fill single holes, so edges read as drawn, not computed."""
    n = sum(shift(m, *d).astype(int) for d in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    return (m & (n >= 2)) | (~m & (n >= 4))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, floor=0.0):
        self.floor = floor
        self.px = np.full((H, W), -1, np.int16)

    def fur(self, shape, white=None, stripe=None, dim=0, rim=None, mask=None, clean=True):
        """Paint fur. white / stripe are masks; dim darkens (far legs); rim says where to draw an inner line."""
        m = (shape.mask if mask is None else mask) & (PY < self.floor)
        m = tidy(m) if clean else m
        lit = shape.lit()
        step = np.select([lit > 0.93, lit > 0.60, lit > 0.12, lit > -0.28], [0, 1, 2, 3], 4) + dim
        if stripe is not None:
            step = np.where(stripe, np.maximum(step + 2, 4), step)
        tone = ORANGE_A[np.clip(step, 0, 5)]
        if white is not None:
            wstep = np.select([lit > 0.25, lit > -0.25, lit > -0.55], [1, 2, 3], 4) + dim
            tone = np.where(white, WHITE_A[np.clip(wstep, 0, 5)], tone)
        if rim is not None:
            edge = near(m) & ~m & (self.px >= 0) & rim
            self.px[edge] = np.where(np.isin(self.px[edge], WHITE), IDX["w_dk"], IDX["o_dp"])
        self.px[m] = tone[m]
        return m

    def dot(self, x, y, name):
        c, r = int(math.floor(x)) + CX, int(math.floor(y)) + GROUND
        if 0 <= c < W and 0 <= r < H:
            self.px[r, c] = IDX[name]

    def stamp(self, x, y, rows, key):
        """Pixel-exact little picture; x, y is its top left."""
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in key:
                    self.dot(x + i, y + j, key[ch])

    def line(self, x0, y0, x1, y1, name, over=None):
        n = max(int(max(abs(x1 - x0), abs(y1 - y0))), 1)
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            c, r = int(math.floor(x)) + CX, int(math.floor(y)) + GROUND
            if 0 <= c < W and 0 <= r < H and (over is None or self.px[r, c] in over):
                self.px[r, c] = IDX[name]

    def outline(self):
        """One-pixel outline round everything, lighter where the light lands."""
        full = self.px >= 0
        ring = near(full) & ~full
        lit = ring & shift(full, 0, -1) & ~shift(full, 0, 1)      # something below it, nothing above
        self.px[ring] = IDX["line"]
        self.px[lit] = IDX["line_lit"]

    def image(self):
        out = np.zeros((H, W, 4), np.uint8)
        full = self.px >= 0
        out[full, :3] = RGB[self.px[full]]
        out[full, 3] = 255
        return Image.fromarray(out)


# ---------------------------------------------------------------- the pose
DEFAULT = dict(
    dx=0.0, dy=0.0,                       # moves the whole body, feet stay
    hip=(-11.0, -18.5), chest=(8.0, -19.5), arch=0.0, belly=0.0, fat=0.0,
    head=(17.0, -32.0), tilt=0.0, neck=0.0,
    # paws: near front, far front, near back, far back: (x, height off the ground, foot pitch 0 flat .. 1 toe down)
    nf=(7.0, 0.0, 0.0), ff=(12.5, 0.0, 0.0), nb=(-14.0, 0.0, 0.0), fb=(-7.5, 0.0, 0.0),
    heel=0.0,                             # 0 standing on toes, 1 sitting with the whole back foot down
    tail=(150.0, -95.0, 0.0, 0.0), tail_len=30.0, puff=0.0,
    eye="open", look=(0, 0), mouth="smile", ears=(0.0, 0.0), blush=False,
    props=(), spikes=0.0, droop=0.0, floor=0.0, tuck=False, paw_up=False, curl=False, breath=0.0,
)


def reach(ax, ay, bx, by, l1, l2):
    """Bones that grow a little rather than come off when he stretches right out."""
    d = math.hypot(bx - ax, by - ay)
    k = max(1.0, d / (l1 + l2) * 1.01)
    return l1 * k, l2 * k


def leg_front(cv, chest, paw, dim, rim_y):
    px, lift, pitch = paw
    sx, sy = chest[0] + 0.3, chest[1] + 3.5
    ax, ay = px - 0.4 - 1.6 * pitch, -lift - 3.0 - 0.8 * pitch            # wrist
    l1, l2 = reach(sx, sy, ax, ay, 6.2, 6.4)
    ex, ey = joint(sx, sy, ax, ay, l1, l2, 1)                             # the elbow points back
    arm = chain(smooth([(sx, sy, 4.8), (ex, ey, 3.4), (ax, ay, 2.5), (px + 0.1, -lift - 2.0, 2.4)], 4))
    px_u = 1 / arm.length
    sock = arm.u > 1 - 4.6 * px_u + 0.9 * px_u * np.sign(np.sin(PX * 2.1))
    band = np.zeros((H, W), bool)
    for k in (7.4, 10.6):
        band |= (np.abs((1 - arm.u) * arm.length - k) < 0.75) & (arm.nx < 0.5)
    cv.fur(arm, white=sock, stripe=band & ~sock, dim=dim, rim=PY > rim_y)
    paw_shape(cv, px, lift, pitch, dim)


def paw_shape(cv, px, lift, pitch, dim):
    foot = ellipse(px + 0.8, -lift - 1.9, 3.5, 2.1, 0.55 * pitch)
    cv.fur(foot, white=foot.mask, dim=dim)
    if pitch < 0.5:
        for k in (1.4, 3.1):                                              # toes
            cv.dot(px + k, -lift - 1.5, "w_dk")


def leg_back(cv, hip, paw, heel, dim, rim_y):
    px, lift, pitch = paw
    hx, hy = px - 2.4 - 4.6 * heel - 1.8 * pitch, -lift - 5.8 + 3.6 * heel - 0.8 * pitch   # hock
    sx, sy = hip[0] + 0.5, hip[1] + 2.5
    l1, l2 = reach(sx, sy, hx, hy, 7.2, 7.0)
    kx, ky = joint(sx, sy, hx, hy, l1, l2, -1)                            # the knee points forward
    fat = 7.0 + 1.4 * heel
    leg = chain(smooth([(sx, sy, fat), (kx, ky, 4.7 + 2.4 * heel), (hx, hy, 2.5), (px - 0.4, -lift - 2.0, 2.3)], 4))
    px_u = 1 / leg.length
    sock = leg.u > 1 - (2.2 + 1.8 * heel) * px_u + 0.9 * px_u * np.sign(np.sin(PX * 2.1))
    band = np.zeros((H, W), bool)
    for k, w, far in ((7.6, 0.8, 0.30), (11.0, 0.95, 0.10), (14.6, 1.05, -0.05), (18.4, 1.05, -0.20)):   # each band thins out toward the front
        at = np.abs((1 - leg.u) * leg.length - k + 1.4 * leg.nx)
        band |= at < w * np.clip((far + 0.45 - leg.nx) / 0.8, 0, 1)
    cv.fur(leg, white=sock, stripe=band & ~sock, dim=dim, rim=(PY > rim_y) | ((heel > 0.5) & (PX > hip[0] + 3) & (PY > hip[1] - 5)))
    paw_shape(cv, px, lift, pitch, dim)


def tail_points(root, tail, length, puff):
    base, curl, wave, phase = tail
    x, y = root
    n = 20
    pts = []
    for i in range(n + 1):
        s = i / n
        r = (2.7 + 1.6 * math.sin(math.pi * min(1, s * 1.12) ** 0.8) * 0.9 + puff * 2.9 * math.sin(math.pi * (0.12 + 0.8 * s)))
        pts.append((x, y, max(1.7, r)))
        a = math.radians(base + curl * s ** 1.25 + wave * s * math.sin(phase - 3.0 * s))
        x += math.cos(a) * length / n
        y -= math.sin(a) * length / n
    return pts


def draw_tail(cv, q, hip):
    pts = tail_points((hip[0] - 5.5, hip[1] - 3.0), q["tail"], q["tail_len"], q["puff"])
    t = chain(pts)
    mask = t.mask
    if q["puff"] > 0.3:                                                   # bottle-brush fur
        for i in range(2, len(pts) - 1):
            (x0, y0, r), (x1, y1, _) = pts[i], pts[i + 1]
            a = math.atan2(y1 - y0, x1 - x0)
            for side in (-1, 1):
                nx, ny = math.cos(a + side * 1.9), math.sin(a + side * 1.9)
                if (i + (side > 0)) % 2:
                    tip = (x0 + nx * (r + 2.6 * q["puff"]) + math.cos(a) * 1.6, y0 + ny * (r + 2.6 * q["puff"]) + math.sin(a) * 1.6)
                    mask = mask | polygon([(x0 + math.cos(a) * 1.7 + nx * r * 0.6, y0 + math.sin(a) * 1.7 + ny * r * 0.6), tip,
                                           (x0 - math.cos(a) * 1.7 + nx * r * 0.6, y0 - math.sin(a) * 1.7 + ny * r * 0.6)])
    white = t.u > 0.80
    ring = np.zeros((H, W), bool)
    for k in (0.16, 0.33, 0.50, 0.67):
        ring |= np.abs(t.u - k) < 0.042
    cv.fur(t, white=white, stripe=ring, mask=mask)


def draw_body(cv, q, hip, chest, head):
    mx, my = (hip[0] + chest[0]) / 2, (hip[1] + chest[1]) / 2
    fat = q["fat"]
    neck = (chest[0] * 0.42 + head[0] * 0.58 - 1.0, chest[1] * 0.42 + head[1] * 0.58 + 1.0, 8.2)
    spine = smooth([(hip[0], hip[1], 8.3 + fat), (mx, my - q["arch"] + 0.3 + q["belly"], 7.9 + fat + q["belly"] * 0.6),
                    (chest[0], chest[1], 8.5 + fat * 0.5), neck], 6)
    body = chain(spine)
    zig = 0.10 * np.sign(np.sin(PX * 1.7))
    under = body.ny > 0.66 + zig                                          # white belly
    front = (body.u > 0.58) & (body.nx * 0.95 + body.ny * 0.5 > 0.42 + zig)   # white chest
    bands = np.zeros((H, W), bool)
    along = body.u * body.length
    back = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(spine[:12], spine[1:13]))   # hip to chest
    gap = (back + 2.0) / 4
    for i in range(5):                                                    # bold stripes, each tapering to a point
        k = -1.0 + gap * i + (body.ny + 1) * 1.5
        w = min(1.3, gap * 0.27) * (1.0 if i % 2 else 1.12)
        bands |= (np.abs(along - k) < w * (1 - 0.62 * (body.ny + 1))) & (body.ny < 0.35)
    mask = body.mask
    cx, cy, cr = chest[0], chest[1], 8.5
    toward = math.atan2(neck[1] - cy, neck[0] - cx)
    for off, size in ((0.80, 3.0), (1.30, 3.2), (1.85, 2.4)):                          # chest fluff
        a = toward + off
        bx, by = cx + math.cos(a) * (cr - 1), cy + math.sin(a) * (cr - 1)
        tip = (bx + math.cos(a + 0.55) * (size + 1), by + math.sin(a + 0.55) * (size + 1))
        side = (math.cos(a + math.pi / 2) * 2.4, math.sin(a + math.pi / 2) * 2.4)
        tuft = polygon([(bx - side[0], by - side[1]), tip, (bx + side[0], by + side[1])])
        mask, front = mask | tuft, front | tuft
    if q["spikes"] > 0:                                                   # hair standing up along his back
        for i in range(1, len(spine) - 6, 2):
            (x0, y0, r), (x1, y1, _) = spine[i], spine[i + 1]
            a, k = math.atan2(y1 - y0, x1 - x0), q["spikes"]
            ux, uy, nx, ny = math.cos(a), math.sin(a), math.sin(a), -math.cos(a)      # along his back, and out from it
            mask = mask | polygon([(x0 - ux * 2.3 + nx * (r - 1.2), y0 - uy * 2.3 + ny * (r - 1.2)), (x0 - ux * 2.0 + nx * (r + 3.6 * k), y0 - uy * 2.0 + ny * (r + 3.6 * k)),
                                   (x0 + ux * 2.0 + nx * (r - 1.2), y0 + uy * 2.0 + ny * (r - 1.2))])
    cv.fur(body, white=under | front, stripe=bands & ~under & ~front, mask=mask)


# ---------------------------------------------------------------- head
EYES = {      # K line, P pupil, A copper, L light copper, G glint, D closed-lid line
    "open": [".KKKK.", "KGGPPK", "KGGPPK", "KPPPPK", "KAPPAK", "KLAALK", ".KKKK."],
    "wide": [".KKKK.", "KGGPPK", "KGGPPK", "KPPPPK", "KPPPGK", "KAPPAK", "KLLLLK", ".KKKK."],
    "half": ["......", "......", "..OOOO", "OOKKKK", "KAPPAK", "KLPPLK", ".KKKK."],
    "blink": ["......", "......", "......", "......", "DDDDDD", "......", "......"],
    "happy": ["......", "......", "..DD..", ".D..D.", "D....D", "......", "......"],
    "sleep": ["......", "......", "......", "D....D", ".D..D.", "..DD..", "......"],
    "slit": ["KK....", "KKKK..", "KLLKKK", "KLPPLK", "KAPPAK", ".KAAK.", "..KK.."],
}


def gaze(lx, ly):
    """His open eye looking somewhere: lx -1 back .. 1 ahead, ly -1 up .. 1 down."""
    if (lx, ly) == (0, 0):
        return EYES["open"]
    cols = {-1: (0, 1, 2), 0: (0, 1, 2, 3), 1: (1, 2, 3)}[lx]
    rows = {-1: (0, 1, 2), 0: (0, 1, 2, 3), 1: (1, 2, 3, 4)}[ly]
    out = [".KKKK."]
    for r in range(5):
        line = ""
        for c in range(4):
            if r in rows and c in cols:
                line += "G" if r in rows[:2] and c in cols[:2 if ly > -1 else 1] else "P"
            else:
                line += "A" if r < 2 or (r == 3 and c in (0, 3)) else "L"
        out.append("K" + line + "K")
    return out + [".KKKK."]


EYE_KEY = {"K": "line", "P": "eye", "A": "iris", "L": "iris_lt", "G": "glint", "D": "line", "O": "o_dp"}


def draw_ear(cv, at, side, fold, tilt):
    """side -1 is the ear nearer his back, 1 the ear nearer his nose. fold: 0 up, 1 flat back, -1 pricked."""
    bx, by = (-7.0, -6.4) if side < 0 else (7.4, -6.4)
    lean = math.radians((116 if side < 0 else 66) + (58 if side < 0 else -60) * max(fold, 0) + (-9 if side < 0 else 7) * min(fold, 0) * -1)
    size, wide = 9.8 - 1.6 * max(0, fold), 4.7 - 0.7 * max(0, fold)
    ux, uy, vx, vy = math.cos(lean), -math.sin(lean), math.sin(lean), math.cos(lean)

    def pt(along, across):
        return at(bx + ux * along + vx * across, by + uy * along + vy * across)

    mask = polygon([pt(-3.5, -wide), pt(0, -wide), pt(size * 0.60, -wide * 0.55), pt(size + 1.2, 0),
                    pt(size * 0.60, wide * 0.55), pt(0, wide), pt(-3.5, wide)])
    flat = Shape(mask, np.zeros((H, W)), np.full((H, W), -0.35), np.zeros((H, W)))
    cv.fur(flat, dim=0 if side < 0 else 1, rim=np.ones((H, W), bool), clean=False)
    inner = polygon([pt(-1, -wide * 0.50), pt(size * 0.72, 0), pt(-1, wide * 0.50)]) & mask
    cv.px[inner] = IDX["ear"]
    shade = polygon([pt(-1, -wide * 0.50), pt(size * 0.72, 0), pt(-1, -wide * 0.05)]) & mask
    cv.px[shade] = IDX["ear_dk"]


# His head from the front, turned a little toward where he is going. Clockwise from the top; the spikes are cheek fluff.
HEAD = [(-4.0, -9.6), (2.0, -10.2), (7.0, -9.2), (10.6, -6.4), (12.4, -2.6), (12.8, 0.8), (14.6, 3.4), (12.6, 3.9),
        (13.4, 6.4), (11.2, 6.3), (9.4, 8.4), (6.0, 9.9), (2.2, 10.3), (-2.4, 9.9), (-7.4, 8.8), (-10.2, 7.0), (-13.2, 7.4),
        (-12.6, 4.6), (-15.2, 4.4), (-13.2, 1.2), (-12.8, -2.0), (-11.4, -5.6), (-8.4, -8.4)]


def draw_head(cv, q, head):
    hx, hy = round(head[0]), round(head[1])                               # whole pixels: a face must not shimmer
    t = math.radians(q["tilt"])
    c, s = math.cos(t), math.sin(t)

    def at(x, y):
        return hx + x * c - y * s, hy + x * s + y * c

    draw_ear(cv, at, -1, q["ears"][0], t)
    draw_ear(cv, at, 1, q["ears"][1], t)
    m = polygon([at(*p) for p in HEAD])
    whole = ellipse(*at(0, 0.4), 14.6, 11.6, t)
    lx, ly = (PX - hx) * c + (PY - hy) * s, -(PX - hx) * s + (PY - hy) * c          # head coordinates
    muzzle = (((lx + 0.4) / 4.6) ** 2 + ((ly - 5.2) / 3.5) ** 2 <= 1) | (((lx - 5.8) / 4.4) ** 2 + ((ly - 5.2) / 3.5) ** 2 <= 1) \
        | (((lx - 2.7) / 5.2) ** 2 + ((ly - 7.6) / 3.2) ** 2 <= 1)
    marks = np.zeros((H, W), bool)
    for x0, x1, y0, y1, w in ((2.7, 2.7, -11, -5.4, 1.0), (-2.6, -1.4, -11, -4.8, 1.0), (7.8, 6.6, -11, -4.8, 1.0)):   # the M on his forehead
        f = np.clip((ly - y0) / (y1 - y0), 0, 1)
        marks |= (np.abs(lx - (x0 + (x1 - x0) * f)) < w * (1.15 - 0.55 * f)) & (ly < y1)
    for x in (-lx - 0.6, lx - 0.2):                                      # cheek stripes
        marks |= (x > 8.6) & (np.abs(ly - (1.4 + (x - 8.6) * 0.30)) < 0.70)
        marks |= (x > 9.2) & (np.abs(ly - (4.6 + (x - 9.2) * 0.30)) < 0.70)
    cv.fur(whole, white=muzzle, stripe=marks & ~muzzle, mask=m, rim=np.ones((H, W), bool))
    face(cv, q, at)


def face(cv, q, at):
    kind = q["eye"]
    lx, ly = q["look"]
    rows_l = rows_r = gaze(lx, ly) if kind == "open" else EYES[kind]
    mirror = kind in ("slit", "half")
    x, y = at(-3.8, 0.4)
    cv.stamp(round(x) - len(rows_l[0]) // 2, round(y) - 4, rows_l, EYE_KEY)
    x, y = at(9.0, 0.4)
    rr = [r[::-1] for r in rows_r] if mirror else rows_r
    cv.stamp(round(x) - len(rr[0]) // 2, round(y) - 4, rr, EYE_KEY)

    x, y = at(2.7, 3.2)
    nx, ny = math.floor(x), round(y)
    cv.stamp(nx - 1, ny - 1, ["PPP", ".Q."], {"P": "pink", "Q": "pink_dk"})
    m = q["mouth"]
    if m == "smile":
        cv.stamp(nx - 2, ny + 1, ["..K..", "K.K.K", ".K.K."], {"K": "o_dp"})
    elif m == "flat":
        cv.stamp(nx - 2, ny + 1, ["..K..", ".KKK."], {"K": "o_dp"})
    elif m == "small":
        cv.stamp(nx - 1, ny + 1, ["KKK", "KTK", ".K."], {"K": "mouth", "T": "tongue"})
    elif m == "meow":
        cv.stamp(nx - 2, ny + 1, [".KKK.", "KMMMK", "KMTMK", ".TTT.", "..K.."], {"K": "line", "M": "mouth", "T": "tongue"})
    elif m == "yawn":
        cv.stamp(nx - 3, ny + 1, [".KKKKK.", "KFMMMFK", "KMMMMMK", "KMTTTMK", "KTTTTTK", ".KTTTK.", "..KKK.."],
                 {"K": "line", "M": "mouth", "T": "tongue", "F": "fang"})
    elif m == "hiss":
        cv.stamp(nx - 4, ny + 1, [".KKKKKKK.", "KFFMMMFFK", "KFMMMMMFK", "KMMTTTMMK", ".KFTTTFK.", "..KKKKK.."],
                 {"K": "line", "M": "mouth", "T": "tongue", "F": "fang"})
    elif m == "yowl":
        cv.stamp(nx - 4, ny + 1, [".KKKKKKK.", "KFFMMMFFK", "KFMMMMMFK", "KMMMMMMMK", "KMMTTTMMK", "KFTTTTTFK", ".KTTTTTK.", "..KKKKK.."],
                 {"K": "line", "M": "mouth", "T": "tongue", "F": "fang"})
    elif m == "chew":
        cv.stamp(nx - 2, ny + 1, ["..K..", ".KKK.", "..W.."], {"K": "o_dp", "W": "w_sh"})
    elif m == "lick":
        cv.stamp(nx - 1, ny + 1, ["KKK", "TTT", "TTT", ".T."], {"K": "o_dp", "T": "tongue"})
    if q["blush"]:
        for bx in (-7.5, 10.5):
            x, y = at(bx, 4.4)
            cv.stamp(round(x) - 1, round(y), ["PP"], {"P": "pink"})


def eye_spots(pose):
    """Where his two open eyes sit in the finished frame, so the app can point them at the mouse. None if they are not open."""
    q = dict(DEFAULT)
    q.update(pose)
    if q["eye"] != "open" or q["curl"]:
        return None
    hx, hy, t = round(q["head"][0] + q["dx"]), round(q["head"][1] + q["dy"]), math.radians(q["tilt"])
    out = []
    for x, y in ((-3.8, 0.4), (9.0, 0.4)):
        out += [round(hx + x * math.cos(t) - y * math.sin(t)) - 3 + CX, round(hy + x * math.sin(t) + y * math.cos(t)) - 4 + GROUND]
    return out


# ---------------------------------------------------------------- put him together
def draw(**pose):
    """One finished picture of him."""
    return build(**pose).image()


def build(**pose):
    q = dict(DEFAULT)
    q.update(pose)
    if q["curl"]:
        return build_curl(q)
    dx, dy = q["dx"], q["dy"]
    hip = (q["hip"][0] + dx, q["hip"][1] + dy)
    chest = (q["chest"][0] + dx, q["chest"][1] + dy)
    head = (q["head"][0] + dx, q["head"][1] + dy)
    cv = Canvas(q["floor"])
    draw_tail(cv, q, hip)
    if not q["tuck"]:
        leg_back(cv, (hip[0] + 3.0, hip[1]), q["fb"], q["heel"], 1, 99)
        leg_front(cv, (chest[0] + 2.5, chest[1]), q["ff"], 1, 99)
    draw_body(cv, q, hip, chest, head)
    if q["tuck"]:                                                         # loaf: legs folded away, just the toes showing
        for x, dim in ((chest[0] + 8.5, 1), (chest[0] + 4.5, 0)):
            paw_shape(cv, x, 0, 0, dim)
    else:
        leg_back(cv, hip, q["nb"], q["heel"], 0, hip[1] + 1.0)
        if not q["paw_up"]:
            leg_front(cv, chest, q["nf"], 0, chest[1] + 4.0)
    draw_head(cv, q, head)
    if q["paw_up"]:                                                       # a raised paw goes in front of his face
        leg_front(cv, chest, q["nf"], 0, -99)
    cv.outline()
    whiskers(cv, q, head)
    for name, x, y in q["props"]:
        prop(cv, name, x, y)
    return cv


def whiskers(cv, q, head):
    hx, hy, t = round(head[0]), round(head[1]), math.radians(q["tilt"])
    c, s = math.cos(t), math.sin(t)
    for x0, y0, x1, y1 in ((-7.5, 4.6, -16.5, 3.2), (-7.5, 6.8, -15.5, 8.0), (12.0, 4.6, 16.8, 3.4), (12.0, 6.8, 15.8, 7.8)):
        y1 += q["droop"]
        cv.line(hx + x0 * c - y0 * s, hy + x0 * s + y0 * c, hx + x1 * c - y1 * s, hy + x1 * s + y1 * c, "whisker")


def build_curl(q):
    """Asleep in a ball: back over the top, chin on his paws, tail wrapped round to his nose."""
    cv = Canvas()
    b = q["breath"]
    body = ellipse(-1.5, -10.4 - b * 0.5, 19.0 + b * 0.35, 11.2 + b * 0.6)
    ang = np.arctan2(-(PY + 8.0), PX + 1.5)                               # stripes fan out over his back
    bands = np.zeros((H, W), bool)
    for k in (1.02, 1.40, 1.78, 2.16, 2.54):
        bands |= (np.abs(ang - k) < 0.075) & (body.nx ** 2 + body.ny ** 2 > 0.40)
    cv.fur(body, stripe=bands)
    haunch = ellipse(-9.0, -8.2 - b * 0.4, 9.6, 8.6 + b * 0.4)
    arc = (np.abs(haunch.nx ** 2 + haunch.ny ** 2 - 0.45) < 0.10) & (haunch.nx < -0.1) & (haunch.ny < 0.35)
    cv.fur(haunch, stripe=arc, rim=(PX > -9) & (PY < -4))
    paw_shape(cv, 15.5, 0.3, 0, 1)
    paw_shape(cv, 11.0, 0, 0, 0)
    q = dict(q, eye=q["eye"] if q["eye"] != "open" else "sleep")
    draw_head(cv, q, (8.0, -14.0 - round(b * 0.8)))
    pts = smooth([(-18.5, -7.4, 3.0), (-15.0, -3.6, 3.3), (-8.0, -2.8, 3.4), (-1.0, -2.6, 3.2), (5.0, -2.4, 2.6)], 5)
    t = chain(pts)
    ring = np.zeros((H, W), bool)
    for k in (0.14, 0.31, 0.48, 0.65):
        ring |= np.abs(t.u - k) < 0.042
    cv.fur(t, white=t.u > 0.79, stripe=ring, rim=np.ones((H, W), bool))
    cv.outline()
    for name, x, y in q["props"]:
        prop(cv, name, x, y)
    return cv


# ---------------------------------------------------------------- little things around him
PROPS = {
    "heart": ([".HH.HH.", "HPPHPPH", "HPGPPPH", ".HPPPH.", "..HPH..", "...H..."], {"H": "heart_dk", "P": "heart", "G": "glint"}, None),
    "heart_s": (["H.H", "HHH", ".H."], {"H": "heart"}, "heart_dk"),
    "z": (["GGGGGGG", "....GG.", "...GG..", "..GG...", ".GG....", "GGGGGGG"], {"G": "glint"}, "blue_dk"),
    "z_s": (["GGGGG", "...G.", "..G..", ".G...", "GGGGG"], {"G": "glint"}, "blue_dk"),
    "anger": (["...R...R...", "...RR.RR...", "...RR.RR...", "RRRRR.RRRRR", ".RRR...RRR.", "...........", ".RRR...RRR.", "RRRRR.RRRRR", "...RR.RR...", "...RR.RR...", "...R...R..."],
              {"R": "red"}, None),
    "drop": ([".B.", ".B.", "BGB", "BBB", ".B."], {"B": "blue", "G": "glint"}, "blue_dk"),
    "pile3": (["......LLLLLL..........", "......LPPPPLL.........", "..YYYYLPDDPLPL........", ".YFFFFLPPPPLLLLLLLL...", ".YFFFFLPDDDDPLPPPPLL..", ".YFFFFLPPPPPPLPDDPLPL.",
               ".YFFYYYYYYYYYLPPPPLLL.", ".YFYGGGGGGGGGYPDDDDPL.", ".YYGGGGGGGGGGYPPPPPPL.", "LLYGGGGGGGGGGYPDDDDPLL", "LPYGGGGGGGGGYPPPPPPPLL", "LLYYYYYYYYYYYLLLLLLLLL"],
              {"L": "paper_ln", "P": "paper", "D": "paper_dk", "Y": "gold_dk", "F": "gold", "G": "gold"}, None),
    "pile2": (["....LLLLLL........", "....LPPPPLL.......", ".YYYYPDDPLPL......", "YFFFYYYYYYYYLLLL..", "YFFYGGGGGGGYPPPLL.", "YFYGGGGGGGGYPDDPPL", "YYGGGGGGGGYPPPPPPL", "YYYYYYYYYYYLLLLLLL"],
              {"L": "paper_ln", "P": "paper", "D": "paper_dk", "Y": "gold_dk", "F": "gold", "G": "gold"}, None),
    "pile1": (["...LLLLL....", ".LLPPPPLLL..", "LPDDPPPDDPL.", "LPPPDDDPPPPL", "LLLLLLLLLLLL"], {"L": "paper_ln", "P": "paper", "D": "paper_dk"}, None),
    "crumb": (["PP", "PP"], {"P": "paper"}, "paper_ln"),
    "star": ([".Y.", "YYY", ".Y."], {"Y": "gold"}, "gold_dk"),
    "puff": ([".PP.", "PPPP", ".PP."], {"P": "w_mid"}, "w_dk"),
    "lines": (["R..", ".R.", "..."], {"R": "o_dk"}, None),
    # treats that drop from the top of the screen
    "fish": (["...BBBB.....", ".BBBBBBB...B", "BEBBBBBBB.BB", "BBBBBBBBBBBB", "BWWWWWWBB.BB", ".WWWWWWW...B", "...WWWW....."],
             {"B": "blue", "E": "eye", "W": "paper"}, "line"),
    "biscuit": (["..YYYYY..", ".YFFFFFY.", "YFDFFFDFY", "YFFFFFFFY", "YFFFDFFFY", ".YDFFFDY.", "..YYYYY.."],
                {"Y": "gold_dk", "F": "gold", "D": "o_dk"}, "line"),
}


def prop(cv, name, x, y):
    rows, key, edge = PROPS[name]
    x, y = round(x), round(y)
    if edge:
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in key:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        cv.dot(x + i + dx, y + j + dy, edge)
    cv.stamp(x, y, rows, key)


STAND = {}
SIT = dict(hip=(-8.0, -10.5), chest=(2.0, -19.0), head=(7.0, -33.0), heel=1.0,
           nf=(6.5, 0, 0), ff=(11.0, 0, 0), nb=(-0.5, 0, 0), fb=(3.5, 0, 0), tail=(200.0, -200.0, 0, 0))



# ---------------------------------------------------------------- his bed
BED_LIFT = 5                # how high the cushion holds him, in art pixels


def _stuffed(cv, shape, tones, weave=False):
    """A soft padded shape: three tones by the light, a dark line where it overlaps what is behind."""
    m = tidy(shape.mask & (PY < cv.floor))
    lit = shape.lit()
    tone = np.select([lit > 0.80, lit > 0.25], [IDX[tones[0]], IDX[tones[1]]], IDX[tones[2]])
    if weave:                                             # woven willow: little alternating strands
        strand = (_xx // 3 + _yy // 2) % 2 == 0
        tone = np.where(strand & (lit > 0.0), IDX[tones[0]], np.where(strand, IDX[tones[1]], tone))
    cv.px[near(m) & ~m & (cv.px >= 0)] = IDX["line"]
    cv.px[m] = tone[m]


def bed():
    """A wicker basket: (the whole bed, only its front edge). Its middle is x = 0 and it stands on y = 0,
    like him, so the app can lay the front edge over him."""
    willow, linen = ("tan", "wood", "wood_dk"), ("w_hi", "w_mid", "w_sh")
    front = Canvas(floor=1)
    _stuffed(front, chain([(-29, -8, 4.6), (-23, -4.6, 4.8), (-10, -3.8, 4.6), (10, -3.8, 4.6), (23, -4.6, 4.8), (29, -8, 4.6)]),
             willow, True)
    front.outline()
    whole = Canvas(floor=1)
    _stuffed(whole, chain([(-29, -8, 4.4), (-24, -14, 5.0), (-10, -17, 5.0), (10, -17, 5.0), (24, -14, 5.0), (29, -8, 4.4)]),
             willow, True)
    _stuffed(whole, ellipse(0, -8, 27, 8), linen)
    whole.outline()
    whole.px = np.where(front.px >= 0, front.px, whole.px)
    return whole, front
