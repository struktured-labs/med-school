#!/usr/bin/env python3
"""Level 20 Graduation / Honors Cutscene test (Bank 2).

  1. Real 1P stage clears on Level 19 (LOW/MED/HI) do NOT show the cutscene; Start advances to Level 20.
  2. Level 20 clears on LOW / MED / HI show the cutscene after the stage-clear banner, with the
     matching honor (CUM LAUDE / MAGNA CUM LAUDE / SUMMA CUM LAUDE) in the nametable.
  3. Full sprite cycles: sprites animate (OAM changes), NMI keeps running, no crash.
  4. Start pressed during the grace period is ignored; Start after it enters Level 21 with the score kept.
  5. Saves a 3-panel HI preview (early / mid / late) to preview PNG.
"""
import os, sys
sys.path.insert(0, "test")
from emu import Rom
from pause_commentary import nt, NT0, pause
import numpy as np
from PIL import Image

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_A, BTN_START = 0x80, 0x10
PREVIEW = os.environ.get("LV20_PREVIEW", "build/lv20_preview.png")
HONOR = {0: "CUM LAUDE", 1: "MAGNA CUM LAUDE", 2: "SUMMA CUM LAUDE"}
SPEED = {0: "LOW", 1: "MED", 2: "HI"}

def clear_stage(r):
    r.w(r.L["P1::vcount"], 0)
    r.w(r.L["P1::state"], 5)      # ST_WIN
    for _ in range(30):
        r.step(0, 1)
        if r.r("mstate") == 1:
            break
    assert r.r("mstate") == 1, "stage clear banner not reached"
    r.step(0, 20)

def score(r):
    a = r.L["P1::score"]
    return r.nes[a] + 256 * r.nes[a + 1] + 65536 * r.nes[a + 2]

def press_start_banner(r):
    r.step(0, 4)
    r.press(BTN_START, hold=2, gap=6)
    r.step(0, 10)

def in_cutscene(r):
    return r.r("mode") == 3 and r.nes[0x7840] == 1

def oam(r):
    return bytes(r.nes[0x200 + i] for i in range(256))

def check_level19(speed):
    r = Rom(ROM, LAB)
    r.start_game(19, speed, 0x12, 0x34, mode=0)
    assert r.r("P1::level") == 19
    clear_stage(r)
    press_start_banner(r)
    assert not in_cutscene(r), f"LV19 {SPEED[speed]} wrongly entered cutscene"
    assert r.r("mode") == 2 and r.r("P1::level") == 20, f"LV19 {SPEED[speed]}: mode={r.r('mode')} level={r.r('P1::level')}"
    print(f"OK  Level 19 clear ({SPEED[speed]}) -> Level 20 gameplay, no cutscene")

def run_level20(speed, preview=False):
    r = Rom(ROM, LAB)
    r.start_game(20, speed, 0x12, 0x34, mode=0)
    r.step(0, 60)
    r.w(r.L["P1::score"], 77)
    r.w(r.L["P1::score"] + 1, 1)
    sc = score(r)
    clear_stage(r)
    assert r.r("mode") == 2, "banner should still be the game screen"
    press_start_banner(r)
    assert in_cutscene(r), f"LV20 {SPEED[speed]}: cutscene not entered (mode={r.r('mode')} active={r.nes[0x7840]})"
    assert r.nes[0x7844] == speed
    print(f"OK  Level 20 clear ({SPEED[speed]}) -> graduation cutscene")
    # early Start during grace must be ignored
    r.step(0, 30)
    r.press(BTN_START, hold=2, gap=4)
    assert in_cutscene(r), "Start during grace period skipped the cutscene"
    frames, snaps, shots = [], [], {}
    nmi0 = r.r("nmi_count")
    start_tick = r.nes[0x7841]
    confetti = [(28,0), (70,40), (120,80), (170,20), (210,60)]
    if speed == 2:
        confetti += [(48,10), (96,50), (150,90), (200,130)]
    # HI combines 64-tick arcs and 152-tick rain. Cover every alignment.
    duration = 1216 if speed == 2 else 640
    for f in range(duration):
        img = r.step(0, 1)
        assert in_cutscene(r), f"cutscene left unexpectedly at frame {f}"
        snaps.append(oam(r))
        # The three colors stay in their own animation tiles as they bob.
        t = r.nes[0x7841] + 256*r.nes[0x7842]
        for i, phase in enumerate((0,3,5)):
            tile = (0x94,0x60,0x64)[(t//8+i)%3]+1+i
            y = 167 - (0,2,4,5,4,2,0,1)[(t//8+phase)%8]
            assert snaps[-1][4*i:4*i+3] == bytes([y,tile,0]), (t,i,tile,snaps[-1][4*i:4*i+3])
        for i, base in enumerate((44,100,150)):
            x = snaps[-1][4*(7+i)+3]
            assert x == 40+(base-40+t//2)%160, (t,i,x)
        # Twinkling stars change the OAM index. Identify each falling
        # single by tile range and lane, and follow it across frame 255.
        sprites = snaps[-1]
        # A ninth sprite beginning within eight rows of the first
        # loses scanlines, even when its own OAM coordinates are right.
        tops = sorted(y for y in sprites[::4] if y < 240)
        assert all(b-a >= 8 for a,b in zip(tops,tops[8:])), (speed,t,tops)
        drops = [(sprites[i+3], sprites[i]) for i in range(0, 256, 4)
                 if sprites[i] < 240 and 0x81 <= sprites[i+1] <= 0x83]
        assert len(drops) == len(confetti)
        for lane, offset in confetti:
            ys = [y for x,y in drops if lane <= x <= lane+3]
            assert ys == [96 + ((t+offset)//2)%76], (speed,t,lane,ys)
        if preview and f in (10, 80, 170):
            shots[f] = np.array(img).copy()
        assert t == start_tick+f+1, (speed,f,t)
        assert r.r("nmi_count") == (nmi0+f+1) % 256
    distinct = len(set(snaps))
    assert distinct >= 20, f"sprites barely animate: {distinct} distinct OAM states"
    moved = sum(1 for a, b in zip(snaps, snaps[1:]) if a != b)
    assert moved >= 60, f"OAM changed on only {moved} of {duration-1} frame steps"
    vis = sum(1 for i in range(0, 256, 4) if snaps[-1][i] < 0xEF)
    assert vis >= 10, f"too few visible sprites: {vis}"
    print(f"OK  {SPEED[speed]} cutscene ran {duration} frames: {distinct} distinct OAM states, {moved} animated steps, {vis} sprites visible, NMI alive")
    # Check actual nametable bytes even on emulator builds without a
    # nametable attribute. The prompt uses the separate live update path.
    screen = nt(r, NT0)
    assert screen[22*32+2:22*32+30] == bytes([0x2C])*28, "broken graduation stage floor"
    for row, col, text in ((2, 9, "CONGRATULATIONS!"), (5, 8, "LEVEL 20 CLEARED"),
                           (7, 9, "DEGREE EARNED!"), (9, 12 if speed == 0 else 9, HONOR[speed])):
        start = row*32+col
        assert screen[start:start+len(text)] == text.encode(), (speed, row, screen[row*32:row*32+32])
    assert (b"DEANS LIST!" in screen[11*32:12*32]) == (speed == 2)
    assert b"PRESS START FOR LV 21" in screen[26*32:27*32], screen[26*32:27*32]
    # Row 26 shares attributes with the line below the prompt.
    # The shared card renderer expands one byte per four-row band.
    for x in range(5, 26):
        palette = (screen[1008+x//4] >> (4+(x & 2))) & 3
        assert palette == int(10 <= x < 16), (x, palette)
    print(f"OK  {SPEED[speed]} graduation labels, {HONOR[speed]} and advance prompt")
    r.press(BTN_START, hold=2, gap=6)
    r.step(0, 20)
    assert r.r("mode") == 2 and r.nes[0x7840] == 0, f"Start did not leave cutscene: mode={r.r('mode')}"
    assert r.r("P1::level") == 21, f"expected Level 21, got {r.r('P1::level')}"
    assert score(r) == sc, f"score not preserved: {score(r)} != {sc}"
    assert r.r("mstate") == 0
    print(f"OK  Start after grace -> Level 21 gameplay, score preserved ({sc * 100} pts)")
    if preview:
        panels = [Image.fromarray(shots[k]).convert("RGB") for k in (10, 80, 170)]
        w, h = panels[0].size
        strip = Image.new("RGB", (w * 3 + 8, h), (255, 255, 255))
        for i, p in enumerate(panels):
            strip.paste(p, (i * (w + 4), 0))
        strip = strip.resize((strip.size[0] * 2, strip.size[1] * 2), Image.NEAREST)
        os.makedirs(os.path.dirname(PREVIEW) or ".", exist_ok=True)
        strip.save(PREVIEW)
        print(f"OK  preview saved to {PREVIEW}")
    return r

def check_setup(r, quit_game):
    if quit_game:
        pause(r)
        r.press(0x40, hold=1, gap=6)
        r.press(BTN_A, hold=1, gap=6)
    else:
        r.w(r.L["P1::state"], 6)
        r.step(0, 30)
        press_start_banner(r)
    r.step(0, 45)
    assert r.r("mode") == 1 and r.nes[0x300] == 20, r.nes[0x300]
    assert b"LEVEL    20" in nt(r, NT0)
    r.press(1, hold=2, gap=8)  # RIGHT from solo to VS
    r.press(BTN_START, hold=2, gap=30)
    assert r.r("mode") == 2 and r.r("game_mode") == 1
    assert r.r("P1::level") == 20
    print("OK  returned to setup and started VS within selectable levels")

def main():
    for sp in (0, 1, 2):
        check_level19(sp)
    for sp in (0, 1, 2):
        r = run_level20(sp, preview=(sp == 2))
        check_setup(r, quit_game=False)
    from leaderboards import active_slot_base, read_1p_entry
    # A also advances
    r = Rom(ROM, LAB)
    r.start_game(20, 1, 0x55, 0x66, mode=0)
    r.w(r.L["P1::score"], 20)
    clear_stage(r)
    press_start_banner(r)
    assert in_cutscene(r)
    r.step(0, 150)
    r.press(BTN_A, hold=2, gap=6)
    r.step(0, 20)
    assert r.r("mode") == 2 and r.r("P1::level") == 21, "A did not advance to Level 21"
    print("OK  A button after grace -> Level 21 gameplay")
    # Follow actual round advances after graduation. The old eight-bit
    # multiplication emptied 63 and underfilled 64 through 83.
    for level in range(21, 101):
        expected = min(level, 99)
        assert r.r("mode") == 2 and r.r("P1::level") == expected
        board = r.ram(0x400, 128)
        assert r.r("P1::vcount") == sum(cell in (5, 6, 7) for cell in board) == 84, expected
        assert not any(board[:40]), expected
        assert bytes(r.ram(0x6a8+3, 2)) == str(expected).encode()
        assert bytes(r.ram(0x6a8+14, 2)) == b"84"
        if level < 100:
            r.w(r.L["P1::score"], level)
            clear_stage(r)
            assert r.nes[active_slot_base(r)+16] == 1
            assert read_1p_entry(r, 0)[:2] == (level, level)
            assert not read_1p_entry(r, 1)[5]
            press_start_banner(r)
    print("OK  Level 21 through 99 and repeat 99 retain all 84 germs")
    check_setup(r, quit_game=True)
    print("ALL LV20 CUTSCENE CHECKS PASSED")

if __name__ == "__main__":
    main()
