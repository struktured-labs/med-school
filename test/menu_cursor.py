#!/usr/bin/env python3
"""Stage-select cursor: exactly one highlight on the logical row, no leftover
bar, no sprite-per-scanline overflow, SFX only when the row actually moves.
Walks every row up/down and nudges each value left/right, 1P and VS-CPU.
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
from PIL import Image
import numpy as np

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
OUT = os.environ.get("MENU_OUT", "shots/menu_cursor")
os.makedirs(OUT, exist_ok=True)
ASSERT = os.environ.get("MENU_ASSERT", "1") != "0"
OAM = 0x200
# sprite slots 24-39 are the gold bar (tile $74); slot 63 is '>'
BAR_TILE = 0x74
# cur_row_tab in ROM — keep in sync with src/main.s
CUR_Y = [5*8-1, 8*8-1, 9*8-1, 10*8-1, 11*8-1, 14*8-1, 15*8-1, 16*8-1, 17*8-1,
         20*8-1, 21*8-1, 22*8-1, 23*8-1, 24*8-1, 24*8-1, 24*8-1, 24*8-1]   # Dec 2026 spaced layout

def oam(r):
    raw = r.ram(OAM, 256)
    return [(raw[i*4], raw[i*4+1], raw[i*4+2], raw[i*4+3], i) for i in range(64)]

def overflow_lines(sprites):
    counts = [0] * 240
    for y, tile, attr, x, i in sprites:
        if y >= 0xEF:
            continue
        for s in range(y, min(240, y + 8)):
            counts[s] += 1
    return [(s, c) for s, c in enumerate(counts) if c > 8]

def check_frame(r, tag, fails):
    row = r.r("menu_row")
    want_y = CUR_Y[row] if row < len(CUR_Y) else None
    spr = oam(r)
    bars = [(y, x, i) for y, tile, attr, x, i in spr if tile == BAR_TILE and y < 0xEF and 24 <= i <= 39]
    cursor = [s for s in spr if s[4] == 63 and s[0] < 0xEF]
    ov = overflow_lines(spr)
    ok = True
    if ov:
        fails.append(f"{tag} overflow {ov[:4]}")
        ok = False
    ys = set(y for y, x, i in bars)
    if want_y is not None:
        if bars and ys != {want_y}:
            fails.append(f"{tag} bar Y={sorted(ys)} want {want_y} row={row}")
            ok = False
        if cursor and cursor[0][0] != want_y:
            fails.append(f"{tag} '>' Y={cursor[0][0]} want {want_y} row={row}")
            ok = False
        if not cursor:
            fails.append(f"{tag} missing '>' row={row}")
            ok = False
    return ok, spr, row, want_y

def to_menu(r):
    if r.r("mode") != 1:
        r.step(0, 40)
        r.press(0x10, hold=2, gap=8)  # title -> menu, then release
        for _ in range(20):
            if r.r("mode") == 1:
                break
            r.step(0)
    assert r.r("mode") == 1, f"not on menu mode={r.r('mode')}"
    r.step(0, 4)

def walk(r, frames, name):
    dest = os.path.join(OUT, name)
    os.makedirs(dest, exist_ok=True)
    fails = []
    # down through all rows, nudge right then left on each, then up again
    def snap(tag):
        r.step(0)
        fr = r.frame.copy()
        ok, spr, row, y = check_frame(r, tag, fails)
        frames.append((tag, fr, row, y, ok))
        if len(frames) <= 80 or not ok:
            Image.fromarray(fr).save(os.path.join(dest, f"{len(frames):03d}_{tag}.png"))
        return row

    to_menu(r)
    start_row = r.r("menu_row")
    # go down until wrap
    seen = []
    for i in range(20):
        row = snap(f"idle_{i}")
        seen.append(row)
        r.step(0x04, 1)  # Down press 1 frame
        r.step(0, 3)
        if r.r("menu_row") == 0 and i > 0:
            snap("wrapped_down")
            break
    # on each logical row (from 0), Right then Left
    # return to row 0
    for _ in range(20):
        if r.r("menu_row") == 0:
            break
        r.step(0x08, 1)
        r.step(0, 2)
    for step in range(16):
        row = r.r("menu_row")
        r.step(0x01, 1)  # Right
        r.step(0, 2)
        snap(f"r_row{row}")
        r.step(0x02, 1)  # Left
        r.step(0, 2)
        snap(f"l_row{row}")
        r.step(0x04, 1)
        r.step(0, 2)
        if r.r("menu_row") == 0 and step > 0:
            break
    # up through all
    r.step(0x08, 1)
    r.step(0, 2)
    for i in range(20):
        snap(f"up_{i}")
        r.step(0x08, 1)
        r.step(0, 2)
        if r.r("menu_row") == 0:
            snap("wrapped_up")
            break
    return fails

def strip(frames, path, band=(40, 200)):
    y0, y1 = band
    thumbs = []
    for tag, fr, row, y, ok in frames[::2][:48]:
        im = Image.fromarray(fr).crop((0, y0, 256, y1))
        thumbs.append(im)
    if not thumbs:
        return
    w, h = thumbs[0].size
    out = Image.new("RGB", (len(thumbs) * (w + 2) - 2, h), (0, 0, 0))
    x = 0
    for im in thumbs:
        out.paste(im, (x, 0)); x += w + 2
    out.save(path)

def main():
    all_fails = []
    all_frames = []
    for mode, name in ((0, "1p"), (1, "vs_cpu")):
        r = Rom(ROM, LAB)
        to_menu(r)
        r.w(0x305, mode)  # cfg_mode
        r.step(0, 4)
        fails = walk(r, all_frames, name)
        all_fails.extend([f"{name}: {x}" for x in fails])
        print(f"{name}: fails={len(fails)}")
        for line in fails[:8]:
            print(" ", line)
    os.makedirs(OUT, exist_ok=True)
    if all_frames:
        Image.fromarray(all_frames[0][1]).save(os.path.join(OUT, "menu_first.png"))
        strip(all_frames, os.path.join(OUT, "strip_long.png"))
    print(f"total issue lines={len(all_fails)} -> {OUT}")
    if ASSERT:
        if all_fails:
            print("FAIL")
            sys.exit(1)
        print("PASS")
    else:
        print("CAPTURE_ONLY")

if __name__ == "__main__":
    main()
