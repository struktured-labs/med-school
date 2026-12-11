#!/usr/bin/env python3
"""VS play (not just entry): over ~600 frames, no scanline may carry more
than 8 sprites where a portrait tile is drawn, and all 8 portrait pieces
(P1 + P2, 2x2 each) stay present every frame.
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
from PIL import Image
import numpy as np

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
OUT = "shots/vs_portrait_play"
os.makedirs(OUT, exist_ok=True)

# avatar_draw writes 4 sprites starting at OAM+64 (P1, Y slot 0) and OAM+80 (P2, Y slot 16)
P1_OAM = 64
P2_OAM = 80
OAM = 0x0200
NFRAMES = 600

# vs_portrait.py crop (idle bob may move them 1px)
AV = {"p1": (80, 54, 16, 20), "p2": (208, 54, 16, 20)}

def oam_bytes(r):
    return r.ram(OAM, 256)

def sprite(oam, i):
    y, tile, attr, x = oam[i*4:(i*4)+4]
    return y, tile, attr, x

def visible(y):
    return y < 240  # $FF hidden

def scanline_counts(oam):
    """sprites visible on each NES scanline 0..239 (sprite covers y+1 .. y+8)."""
    counts = [0] * 240
    ids = [[] for _ in range(240)]
    for i in range(64):
        y, tile, attr, x = sprite(oam, i)
        if not visible(y):
            continue
        for s in range(y + 1, y + 9):
            if 0 <= s < 240:
                counts[s] += 1
                ids[s].append(i)
    return counts, ids

def portrait_ok(oam):
    """All four P1 and four P2 avatar sprites are on-screen and form a 2x2."""
    def slot(base):
        ys, xs, tiles = [], [], []
        for i in range(4):
            y, tile, attr, x = sprite(oam, (base // 4) + i)
            if not visible(y):
                return None
            ys.append(y); xs.append(x); tiles.append(tile)
        return ys, xs, tiles
    a = slot(P1_OAM)
    b = slot(P2_OAM)
    return a is not None and b is not None, a, b

def nz(frame, box):
    x, y, w, h = box
    a = np.asarray(frame)[y:y+h, x:x+w].astype(int)
    return int(((a[..., 0] > 16) | (a[..., 1] > 16) | (a[..., 2] > 16)).sum())

def run():
    r = Rom(ROM, LAB)
    # VS vs CPU so both sides play (throws on both bottles)
    r.start_game(6, 1, 0x12, 0x34, mode=1, level2=6, speed2=1, boards=0, chars=(0, 1))
    # wait until the versus layout is up
    for _ in range(40):
        r.step(0)
        if r.r("mode") == 2 and r.r("layout") == 1:
            break
    assert r.r("mode") == 2 and r.r("layout") == 1, "not in VS play"

    overflow = []
    missing = []
    lit = {"p1": [], "p2": []}
    saved = 0
    for f in range(NFRAMES):
        r.step(0)
        oam = oam_bytes(r)
        counts, ids = scanline_counts(oam)
        ok, a, b = portrait_ok(oam)
        # scanlines occupied by any portrait sprite
        portrait_lines = set()
        for base in (P1_OAM, P2_OAM):
            for i in range(4):
                y, tile, attr, x = sprite(oam, base // 4 + i)
                if visible(y):
                    for s in range(y + 1, y + 9):
                        if 0 <= s < 240:
                            portrait_lines.add(s)
        for s in portrait_lines:
            if counts[s] > 8:
                overflow.append((f, s, counts[s], ids[s]))
        if not ok:
            missing.append(f)
        if r.frame is not None:
            for side, box in AV.items():
                lit[side].append(nz(r.frame, box))
        # keep a few evidence frames: first overflow, plus periodic
        if (overflow and saved < 8 and overflow[-1][0] == f) or f in (0, 30, 120, 300, 599):
            if r.frame is not None:
                Image.fromarray(r.frame).save(os.path.join(OUT, f"f{f:04d}.png"))
                saved += 1

    # pixel presence once both portraits have appeared (skip the pre-draw frames)
    pix_ok = True
    vis = 0
    for i in range(min(len(lit["p1"]), len(lit["p2"]))):
        if lit["p1"][i] >= 40 and lit["p2"][i] >= 40:
            vis = i
            break
    for side, series in lit.items():
        if not series or vis >= len(series):
            pix_ok = False
            print(f"{side}: portraits never appeared")
            continue
        body = series[vis:]
        ref = max(body[:20]) if len(body) >= 20 else max(body)
        drops = [vis + i for i, n in enumerate(body) if n < ref * 0.5]
        print(f"{side} pixels: vis=f{vis} ref={ref} min={min(body)} max={max(body)} drops={len(drops)}")
        if drops and ref >= 40:
            pix_ok = False
            print(f"  first drop frames: {drops[:8]}")

    print(f"frames={NFRAMES} overflow_events={len(overflow)} missing_oam={len(missing)}")
    if overflow:
        print("  first overflows:", overflow[:8])
    ok = (len(overflow) == 0 and len(missing) == 0 and pix_ok)
    print("PASS" if ok else "FAIL")
    return ok

if __name__ == "__main__":
    sys.exit(0 if run() else 1)
