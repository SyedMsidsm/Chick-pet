"""Draws every frame of Abu Karsh into one picture, output/abu_karsh.png, and writes how to play it to output/abu_karsh.json.

Run it again after changing cat_art.py or cat_moves.py. Needs numpy and Pillow; the pet itself does not need numpy.
"""
import json
import os

import numpy as np
from PIL import Image

import cat_art as art
from cat_moves import GAZE_MOVES, MOVES, STRIDE

COLS = 24
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def main():
    cells, seen, moves, eyes = [], {}, {}, {}
    for name, (frames, loops) in MOVES.items():
        play = []
        for pose, ms in frames:
            px = art.build(**pose).px
            key = px.tobytes()
            if key not in seen:
                seen[key] = len(cells)
                cells.append(px)
            n = seen[key]
            spots = art.eye_spots(pose) if name in GAZE_MOVES else None
            if spots:
                eyes[n] = spots
            play.append([n, ms])
        moves[name] = {"loop": loops, "frames": play}
        if name in STRIDE:
            moves[name]["stride"] = round(STRIDE[name], 3)

    # one more cell: his open eye looking in nine directions, and the junk pile on its own
    extra = art.Canvas(floor=99)
    for ly in (-1, 0, 1):
        for lx in (-1, 0, 1):
            extra.stamp((lx + 1) * 8 - art.CX, (ly + 1) * 8 - art.GROUND, art.gaze(lx, ly), art.EYE_KEY)
    cells.append(extra.px)
    gaze_cell, treats = len(cells) - 1, {}
    for name in ("fish", "biscuit"):
        cell = art.Canvas(floor=99)
        art.prop(cell, name, -6, -10)
        treats[name] = len(cells)
        cells.append(cell.px)
    bed = {"whole": len(cells), "front": len(cells) + 1, "lift": art.BED_LIFT}
    cells.extend(canvas.px for canvas in art.bed())

    rows = -(-len(cells) // COLS)
    sheet = np.full((rows * art.H, COLS * art.W), len(art.NAMES), np.uint8)              # last colour = see-through
    for i, px in enumerate(cells):
        y, x = i // COLS * art.H, i % COLS * art.W
        sheet[y:y + art.H, x:x + art.W] = np.where(px >= 0, px, len(art.NAMES))
    im = Image.fromarray(sheet, "P")
    im.putpalette(art.RGB.tobytes() + bytes(3))
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, "abu_karsh.png"), transparency=len(art.NAMES), optimize=True)
    info = {"image": "abu_karsh.png", "width": art.W, "height": art.H, "columns": COLS, "centre": art.CX, "ground": art.GROUND, "facing": "right",
            "gaze": {"cell": gaze_cell, "step": 8, "width": 6, "height": 7}, "treats": treats, "bed": bed, "eyes": eyes, "moves": moves}
    with open(os.path.join(OUT, "abu_karsh.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, separators=(",", ":"))
    print(f"{len(moves)} moves, {sum(len(m['frames']) for m in moves.values())} frames, {len(cells)} different pictures, sheet {im.size[0]}x{im.size[1]}")


if __name__ == "__main__":
    main()
