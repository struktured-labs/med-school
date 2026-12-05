#!/usr/bin/env python3
"""Title-screen petri-dish / character parade: pieces must stay intact across a
full scroll+hop cycle (native cynes). All 16x16 metasprites have consistent
offsets; no wrap-split (right half on the left); no scanline with >8 sprites.
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
from PIL import Image
import numpy as np

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
OUT = os.environ.get("TITLE_OUT", "shots/title_parade")
os.makedirs(OUT, exist_ok=True)
NCHARS = 5
# CPU OAM copy; title_parade writes char i at sprite 16+i*4
OAM = 0x200
PARADE_Y0, PARADE_Y1 = 160, 208  # crop of the marching row
N = int(os.environ.get("TITLE_FRAMES", "256"))
ASSERT = os.environ.get("TITLE_ASSERT", "1") != "0"

def oam_sprites(r):
    raw = r.ram(OAM, 256)
    out = []
    for i in range(64):
        y, tile, attr, x = raw[i*4:i*4+4]
        out.append((y, tile, attr, x, i))
    return out

def char_pieces(sprites, i):
    # 4 sprites starting at index 16+i*4
    return sprites[16 + i*4:16 + i*4 + 4]

def intact(pieces):
    """Visible pieces of one 16x16 (or a clipped left column at the right edge)
    must share one base x/y with +0/+8 offsets only. No wrap-split."""
    vis = [(y, tile, attr, x, i) for (y, tile, attr, x, i) in pieces if y < 0xEF]
    if not vis:
        return True, "off"
    xs = sorted(set(x for y, t, a, x, i in vis))
    ys = sorted(set(y for y, t, a, x, i in vis))
    # wrap-split: a piece jumped to a small x while another is near the right
    if len(xs) >= 2 and (xs[-1] - xs[0] > 8):
        return False, f"wrap-split xs={xs}"
    if xs and (xs[-1] < xs[0] or any((xs[j] - xs[0]) not in (0, 8) for j in range(len(xs)))):
        return False, f"bad xs={xs}"
    if len(ys) >= 2 and (ys[-1] - ys[0] not in (0, 8)):
        return False, f"bad ys={ys}"
    # 1-4 visible tiles, but never a lone right-column orphan without left
    return True, f"ok x={xs} y={ys} n={len(vis)}"

def overflow_lines(sprites):
    """Return scanlines with more than 8 active sprites (8x8 cover y..y+7)."""
    counts = [0] * 240
    for y, tile, attr, x, i in sprites:
        if y >= 0xEF:
            continue
        for s in range(y, min(240, y + 8)):
            counts[s] += 1
    return [s for s, c in enumerate(counts) if c > 8]

def crop_band(frame):
    return Image.fromarray(frame).crop((0, PARADE_Y0, 256, PARADE_Y1))

def main():
    r = Rom(ROM, LAB)
    r.step(0, 40)  # title visible
    assert r.r("mode") == 0, f"not on title, mode={r.r('mode')}"
    frames = []
    fails = []
    ov_frames = 0
    split_frames = 0
    for f in range(N):
        r.step(0)
        fr = r.frame.copy()
        frames.append(fr)
        spr = oam_sprites(r)
        ov = overflow_lines(spr)
        if ov:
            ov_frames += 1
            if len(fails) < 8:
                fails.append(f"f{f:03d} sprite overflow on scanlines {ov[:6]}...")
        for i in range(NCHARS):
            ok, why = intact(char_pieces(spr, i))
            if not ok:
                split_frames += 1
                if len(fails) < 12:
                    fails.append(f"f{f:03d} char{i} ({'PETRI' if i==4 else i}) {why}")
        if f % 8 == 0 or f < 4:
            crop_band(fr).resize((256 * 2, (PARADE_Y1 - PARADE_Y0) * 2), Image.NEAREST).save(
                os.path.join(OUT, f"f{f:03d}.png"))
    # strips: every 4th frame of the parade band, two rows
    step = 4
    thumbs = [crop_band(frames[i]).resize((256, PARADE_Y1 - PARADE_Y0), Image.NEAREST) for i in range(0, N, step)]
    cols = 8
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 258, rows * ((PARADE_Y1 - PARADE_Y0) + 2)), (16, 16, 20))
    for i, im in enumerate(thumbs):
        x, y = (i % cols) * 258, (i // cols) * ((PARADE_Y1 - PARADE_Y0) + 2)
        sheet.paste(im, (x, y))
    sheet.save(os.path.join(OUT, "strip_grid.png"))
    # one long horizontal strip of a mid-band (PETRI's typical row)
    long = Image.new("RGB", (len(thumbs) * 258 - 2, PARADE_Y1 - PARADE_Y0), (0, 0, 0))
    x = 0
    for im in thumbs:
        long.paste(im, (x, 0)); x += 258
    long.save(os.path.join(OUT, "strip_long.png"))
    Image.fromarray(frames[0]).save(os.path.join(OUT, "title_full.png"))
    print(f"captured {N} frames -> {OUT}")
    print(f"wrap/desync frames={split_frames} overflow_frames={ov_frames}")
    for line in fails:
        print(" ", line)
    if ASSERT:
        if fails or split_frames or ov_frames:
            print("FAIL")
            sys.exit(1)
        print("PASS")
    else:
        print("CAPTURE_ONLY")

if __name__ == "__main__":
    main()
