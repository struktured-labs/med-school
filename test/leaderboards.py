#!/usr/bin/env python3
"""Automated emulator test for Unified Scoring, Grading, SRAM Leaderboards,
RECORDS screen rendering, AND 6-panel Phase 1 Showcase PNG capture!
"""
import os, sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import KEY_START, Rom, setup_combo
from mmc1_sram import verify_slot
import numpy as np
from PIL import Image, ImageDraw

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_A, BTN_B, BTN_SEL, BTN_START = 0x80, 0x40, 0x20, 0x10
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 0x08, 0x04, 0x02, 0x01

def to_menu(r):
    r.step(0, 40)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=10)
    assert r.r("mode") == 1
    r.step(0, 4)

def active_slot_base(r):
    return 0x6C00 if r.nes[0x7801] == 1 else 0x6000

def wait_for_record(r):
    # A frame can end during the SRAM copy or CRC. Round-over begins
    # after the commit. Check both the slot switch and its generation.
    original = active_slot_base(r)
    generation, _ = verify_slot(r, original)
    for _ in range(20):
        r.step(0)
        if r.r("mstate"):
            current = active_slot_base(r)
            assert current != original
            verify_slot(r, current, generation + 1)
            return
    raise AssertionError("score did not commit before round-over timeout")


def read_1p_entry(r, slot_idx):
    base = active_slot_base(r) + 0x20 + slot_idx * 8
    sc = r.nes[base] | (r.nes[base+1] << 8) | (r.nes[base+2] << 16)
    return (sc, r.nes[base+3], r.nes[base+4], r.nes[base+5], r.nes[base+6], r.nes[base+7])

def check_frame_alignment(img, label):
    """The RECORDS frame must be one straight rectangle.

    Two defects broke it before:
    * the right-hand corner tiles (UI_TR/UI_BR) and divider tees (UI_MR) drew
      their vertical stroke 2 px right of the side bars (UI_V), so the right
      border jogged outward at the top, bottom and every divider;
    * "  STARS: xx/15" put the last digit on column 30, overwriting the right
      border tile.
    Every scanline of the frame must therefore share the same outer left and
    right edge, both side strokes must be unbroken, and nothing may be drawn
    outside the right border.
    """
    lit = np.asarray(img.convert("RGB")).astype(int).sum(axis=2) > 40
    rows = [y for y in range(lit.shape[0]) if lit[y, 10] or lit[y, 11]]
    assert rows, f"{label}: left frame border not found"
    top, bot = rows[0], rows[-1]
    frame = range(top, bot + 1)
    left_gaps = [y for y in frame if not (lit[y, 10] or lit[y, 11])]
    assert not left_gaps, f"{label}: left border broken at scanlines {left_gaps[:8]}"
    left = {int(np.where(lit[y])[0].min()) for y in frame}
    right = {int(np.where(lit[y])[0].max()) for y in frame}
    assert left == {10}, f"{label}: left border edge wanders across x={sorted(left)}"
    assert right == {243}, (
        f"{label}: right border misaligned: outer edge varies across x={sorted(right)} "
        "(corners/dividers jog, or text spills past the border)")
    right_gaps = [y for y in frame if not (lit[y, 242] or lit[y, 243])]
    assert not right_gaps, f"{label}: right border broken/overwritten at scanlines {right_gaps[:8]}"
    outside = [y for y in frame if lit[y, 244:].any()]
    assert not outside, f"{label}: pixels drawn outside the right border at scanlines {outside[:8]}"
    print(f"OK  {label}: frame borders aligned and unbroken (x=10..243, rows {top}..{bot})")


def check_gold(r, x, y):
    # Check the rendered stroke, including the palette selected by the
    # surrounding attribute block. A normal S or a keycap has different ink.
    assert tuple(r.frame[y*8, x*8+3, :3]) == (204, 210, 120), (x, y)
    assert not r.frame[y*8, x*8, :3].any()


def check_grade_pages(scores):
    from mmc1_sram import SLOT_A, SLOT_SIZE, write_sram, slot_crc_python
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    profile = bytearray(SLOT_SIZE)
    profile[:16] = b"MSAV\x01\x00\x07\x00\xf0\x0b\x00\x00OK!\x00"
    # Check every decimal column and the carries between score bytes.
    large = {0xffffff: "1677721K", 1234567: " 123456K", 1000000: " 100000K",
             9999999: " 999999K", 10000000: "1000000K"}
    for i, units in enumerate(scores):
        off = 0x20 + 8*i
        profile[off:off+8] = units.to_bytes(3,"little") + bytes((20-i,i%3,5-i%5,i%5,1))
    expected = []
    for page in (0, 0x400):
        grades = bytearray()
        for start, count in ((0x80, 16), (0x1C0, 48), (0x380, 21)):
            for i in range(count):
                grade = (len(grades) + page // 256) % 6
                offset = page + start + 4*i
                profile[offset:offset+4] = bytes([1, grade, 2, 1]) if grade else bytes(4)
                grades.append(b"-DCBA\xf4"[grade])
        expected.append(grades)
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2, "little"))
    to_menu(r)
    for _ in range(6):
        r.press(BTN_RIGHT, gap=10)
    r.press(BTN_START, gap=16)
    for grades in expected:
        screen = nt(r, NT0)
        if scores:
            check_gold(r, 24, 5)
        for i, tile in enumerate(grades):
            if tile == 0xf4:
                check_gold(r, 9+2*(i%8), 13+i//8)
        assert screen[4*32+3:4*32+17] == b"1P HIGH SCORES"
        for i in range(6):
            row = (5+i)*32
            fields = "-------- --- --  -"
            if i < len(scores):
                units = scores[i]
                label = large.get(units, f"{units*100:08}")
                speed = ("LO","MD","HI")[i%3]
                grade = "SABCD"[i%5]
                fields = f"{label} L{20-i:02} {speed}  {grade}"
            assert screen[row+3:row+25] == f"{i+1}.  {fields}".encode().replace(b"S", b"\xf4"), screen[row:row+32]
        assert screen[11*32+2:11*32+29] == b","*27
        for i in range(0, 85, 8):
            row = (13 + i//8)*32
            assert screen[row+3:row+9] == f"{i+1:02}-{min(85,i+8):02} ".encode()
            group = grades[i:i+8]
            assert screen[row+9:row+9+2*len(group):2] == group, (i, screen[row:row+32])
        r.press(BTN_SEL, gap=18)
    # Exercise the live HUD on the same boundaries, including zero.
    r = Rom(ROM, LAB)
    r.start_game(1,0,37,41)
    for units in (*scores, 9999999, 10000000, 256, 255, 1, 0):
        for i, part in enumerate(units.to_bytes(3,"little")):
            r.w(r.L["P1::score"]+i, part)
        r.step(0,5)
        assert nt(r,NT0)[0x1C1:0x1C9] == large.get(units, f"{units*100:08}").encode(), units
    print("OK  Live scores and all 85 grade positions on both Records pages")


def check_score_cap():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37)
    r.step(0,36)
    setup_combo(r,1,2)
    state = r.nes.save()
    for start in (999940, 0xffffff - 64, 0xffffff - 62, 0xffffff):
        r.nes.load(state)
        addr = r.L["P1::score"]
        for i, part in enumerate(start.to_bytes(3,"little")):
            r.w(addr+i, part)
        r.step(BTN_DOWN,90)
        assert r.r("P1::vcount") == 1
        # Six germs at LOW earn 1+2+4+8+16+32 hundreds.
        total = min(0xffffff, start+63)
        assert bytes(r.ram(addr,3)) == total.to_bytes(3,"little")
        assert nt(r,NT0)[0x1C1:0x1C9] == f"{total//10:7}K".encode()
        r.w(r.L["P1::state"],6)
        wait_for_record(r)
        assert bytes(r.ram(active_slot_base(r)+0x20,3)) == total.to_bytes(3,"little")
    print("OK  Real double clears across display and storage boundaries")

def check_stage_gain():
    from pause_commentary import nt, NT0
    # Carry a real checkpoint across a stage transition. The next
    # scoring drop borrows through both bytes, or hits the score cap.
    r = Rom(ROM,LAB)
    r.start_game(1,0,27,37)
    r.step(0,42)
    state = r.nes.save()
    for prior in (0xfe,0xfffe,999994,0xffffff-3,0xffffff):
        r.nes.load(state)
        addr = r.L["P1::score"]
        for i, part in enumerate(prior.to_bytes(3,"little")):
            r.w(addr+i, part)
        r.w(r.L["P1::state"],5)
        wait_for_record(r)
        r.step(0,12)
        r.press(BTN_START,gap=42)
        assert r.r("P1::level")==2
        assert nt(r,NT0)[577:586] == b" "*9
        setup_combo(r,1,2)
        combo = r.nes.save()
        r.w(r.L["P1::vcount"],6)
        r.w(0x47f,0)
        r.step(BTN_DOWN,220)
        gain = min(63,0xffffff-prior)
        assert int.from_bytes(r.ram(addr,3),"little") == prior+gain
        page = nt(r, NT0)
        expected = f"{gain*100:+9d}".encode().replace(b"+", b"\x3b")
        assert page[577:586] == expected, (prior, page[577:586])
        assert page[641:650] == b"ALL CLEAR" and page[705:714] == KEY_START+b"NEXT"

        # Keep a germ and block the next spawn after the same scoring lock.
        r.nes.load(combo)
        for _ in range(60):
            r.step(BTN_DOWN)
            if r.r("P1::state") == 3:
                break
        assert r.r("P1::state") == 3
        r.w(0x403, 7)
        r.step(0,180)
        assert r.r("P1::state") == 6
        page = nt(r, NT0)
        assert page[481:490] == expected, (prior, page[481:490])
        assert page[577:586] == b" TOP OUT!"
        assert page[609:618] == b"DROPS   1"
        assert page[641:650] == b"GAME OVER" and page[705:714] == KEY_START+b"MENU"
        assert read_1p_entry(r,0)[0] == prior+gain
    print("PASS clear and top-out subtotal across carries, K display and score cap")


def check_live_drops():
    from pause_commentary import nt, NT0, pause
    for suffix in ("","_pastel"):
        path = "build/medschool"+suffix
        r = Rom(path+".nes",path+".labels")
        r.start_game(1,0,27,37)
        r.step(0,42)
        assert nt(r,NT0)[823:829] == b"SCHOOL"
        seed = r.nes.save()
        for prior in (0,9,99,489,998,999):
            r.nes.load(seed)
            r.w(0x782c,prior//10)
            r.w(r.L["P1::locked"],prior%10)
            if prior == 99:
                setup_combo(r,1,2)
            for _ in range(350):
                if r.r("P1::throw_t")==3:
                    break
                r.step(BTN_DOWN)
            assert r.r("P1::throw_t")==3
            if prior == 99:
                pause(r)
                pause(r)
                assert r.r("P1::throw_t")==3
            r.step(0,7)
            page = nt(r,NT0)
            mark = f" {prior+1:3d}  ".encode() if prior<999 else b" 999\x3b "
            assert page[790:798]==b"mDROPS n" and page[822:830]==b"m"+mark+b"n", (prior,page[822:830])
            assert page[449:457]==(b"00006300" if prior==99 else b"00000000")
            # The score transfer must be back on its own row after the
            # throw. Check again after the next lock and a top-out.
            r.w(r.L["P1::score"],67)
            r.step(0,3)
            page = nt(r,NT0)
            assert page[449:457]==b"00006700" and page[822:830]==b"m"+mark+b"n"
            r.w(0x403,7)
            r.step(BTN_DOWN,130)
            page = nt(r,NT0)
            assert page[790:798]==b"m TIME n" and page[641:650]==b"GAME OVER"
            assert page[609:618]==(f"DROPS {prior+2:3d}".encode() if prior<998 else b"999\x3bDROPS")
    print("PASS live solo drop count through pause, a scoring throw and top-out")


def check_stage_drops():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    r.start_game(1,0,27,37)
    r.step(0,42)
    setup_combo(r,1,2)
    r.w(0x47f,1)
    r.w(r.L["P1::vcount"],6)
    state = r.nes.save()
    for prior in (0,8,9,98,99,488,489,499,500,998,999,1279,1289):
        r.nes.load(state)
        tens, units = divmod(prior,10)
        r.w(r.L["P1::speedups"],min(tens,49))
        r.w(0x782c,tens)
        r.w(r.L["P1::locked"],units)
        r.step(BTN_DOWN,220)
        assert r.r("P1::state") == 5
        page = nt(r,NT0)
        expected = f"DROPS {prior+1:3d}".encode() if prior < 999 else b"999\x3bDROPS"
        assert r.r("P1::speedups")==min(49,(prior+1)//10)
        assert page[609:618] == expected, (prior,page[609:618])
        assert page[641:650] == b"  CLEAR! " and page[705:714] == KEY_START+b"NEXT"
        r.press(BTN_START,gap=45)
        assert r.r("P1::level") == 2
        assert not r.r("P1::locked") and not r.r("P1::speedups") and not r.nes[0x782c]
        assert b"DROPS" not in nt(r, NT0)
    print("PASS solo stage drops through 999+, final lock and next stage reset")


def check_solo_destination():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    r.start_game(1,0,27,37)
    r.step(0,42)
    def preview():
        return r.nes[0x210], r.nes[0x214]
    assert max(preview()) < 70
    base = r.nes.save()
    for level, dest in ((1,b"LV02"), (19,b"LV20"), (20,b"GRAD"),
                        (21,b"LV22"), (98,b"LV99"), (99,b"LV99"), (None,b"MENU")):
        r.nes.load(base)
        if level is None:
            r.w(0x403,7)
            r.w(r.L["P1::state"],0)
        else:
            r.w(r.L["P1::level"],level)
            setup_combo(r,1,4,finish=True)
        for _ in range(400):
            r.step(BTN_DOWN)
            if r.r("P1::state") in (5,6):
                break
        assert r.r("P1::state")== (6 if level is None else 5)
        # Saving can span frames before the first result upload.
        for _ in range(40):
            if r.r("mstate") and r.r("mtimer"):
                break
            r.step(0)
        assert r.r("mtimer")==1
        assert preview()==(255,255)
        r.step(0,30)
        page = nt(r,NT0)
        assert page[214:222] == b"m"+dest+b"  n", (level, page[214:222])
        assert preview()==(255,255)
        r.press(BTN_START,gap=48)
        if level is None:
            assert r.r("mode")==1
        elif level==20:
            assert r.nes[0x7840]==1
        else:
            assert r.r("P1::level")==int(dest[-2:])
            assert nt(r,NT0)[215:219]==b"    "
            assert max(preview()) < 70
    print("PASS solo NEXT retires both halves and predicts each START destination")


def check_stage_clock():
    from pause_commentary import nt, NT0, pause
    def elapsed(r):
        return r.r("gframe") + 256*r.r("gframe",1) + 65536*r.nes[0x782d]
    for suffix in ("","_pastel"):
        path = "build/medschool"+suffix
        r = Rom(path+".nes",path+".labels")
        r.start_game(1,0,27,37)
        r.step(0,42)
        before = elapsed(r)
        pause(r)
        r.step(0,160)
        pause(r)
        assert elapsed(r)==before
        play = r.nes.save()
        for end in (59,60,3599,3600,65536,359999,360000,7*65536):
            r.nes.load(play)
            r.w(r.L["gframe"],(end-1)&255)
            r.w(r.L["gframe"]+1,((end-1)>>8)&255)
            r.w(0x782d,(end-1)>>16)
            r.w(0x403,7)
            r.w(r.L["P1::state"],0)
            r.step(0,30)
            page = nt(r,NT0)
            assert page[641:650]==b"GAME OVER"
            assert page[790:798]==b"m TIME n"
            stamp = b"99:59\x3b" if end>=360000 else f"{end//3600:02}:{end//60%60:02} ".encode()
            assert page[822:830]==b"m"+stamp+b"n", (end,page[822:830])
            assert r.nes[0x782d]==min(6,end>>16)
        r.nes.load(play)
        setup_combo(r,1,4,finish=True)
        r.w(r.L["gframe"],240)
        r.w(r.L["gframe"]+1,255)
        r.step(BTN_DOWN,460)
        end = elapsed(r)
        assert 65536 <= end < 65800
        check = f"{end//3600:02}:{end//60%60:02}".encode()
        for delay in (0,280):
            if delay:
                r.step(0,delay)
            page = nt(r,NT0)
            assert page[823:828] == check and elapsed(r)==end
            assert page[449:457] == b"00025500" and page[673:682] == b" 2X CHAIN"
            assert page[641:650]==b"ALL CLEAR"
        r.press(BTN_START,gap=45)
        assert r.r("P1::level")==2 and elapsed(r)<60
        assert nt(r,NT0)[823:829] == b"SCHOOL"
    print("PASS solo stage clock, pause, cascade, cap, score and next deal")


def check_peak_chain():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    r.start_game(1,0,27,37)
    r.step(0,42)
    original = r.nes.save()
    for lines, times in ((3,1), (4,1), (4,2)):
        r.nes.load(original)
        setup_combo(r,1,lines,finish=times==1)
        if times==2:
            for _ in range(480):
                r.step(BTN_DOWN)
                if r.r('P1::throw_t') and r.r('P1::locked'):
                    break
            assert r.r('P1::vcount') == 1
            while r.r('P1::throw_t'):
                r.step()
            # A single line on the next drop finishes the stage.
            for i in range(128):
                r.w(0x400+i,0)
            for row in (13,14,15):
                r.w(0x403+8*row,4+r.r('P1::cur_a'))
            r.w(r.L['P1::vcount'],3)
        for _ in range(460):
            r.step(BTN_DOWN)
            if r.r("P1::state") == 5:
                break
        assert r.r("P1::state") == 5
        outcome = b"ALL CLEAR" if times==1 else b"  CLEAR! "
        # Saving precedes the result. Inspect every transfer from
        # the first visible outcome, including the combo eraser.
        for _ in range(80):
            r.step()
            if nt(r,NT0)[641:650] == outcome:
                break
        for tick in range(12):
            page = nt(r,NT0)
            assert page[641:650] == outcome, (tick,page[641:650])
            assert page[705:714] == KEY_START+b"NEXT"
            if tick >= 6:
                assert page[673:682] == (b" 2X CHAIN" if lines==4 else b" "*9)
            r.step()
        for wait in (0,460):
            if wait:
                r.step(0,wait)
            page = nt(r,NT0)
            assert page[673:682] == (b" 2X CHAIN" if lines==4 else b" "*9), page[673:682]
            assert page[609:618] == f"DROPS {times:3}".encode()
            assert page[641:650] == (b"ALL CLEAR" if times==1 else b"  CLEAR! ")
            assert page[705:714] == KEY_START+b"NEXT"
        r.press(BTN_START,gap=45)
        assert r.r("P1::level")==2 and not r.nes[0x782e]
        assert b"CHAIN" not in nt(r,NT0)
    print("PASS peak solo cascade, crossing, later single and reset")


def check_empty_bottle():
    from pause_commentary import nt, NT0
    r = Rom(ROM, LAB)
    r.start_game(1,0,27,37)
    r.step(0,42)
    setup_combo(r,1,2,finish=True)
    state = r.nes.save()
    for debris in (None,0,127):
        r.nes.load(state)
        if debris is not None:
            r.w(0x400+debris, 1)
        r.step(BTN_DOWN,460)
        assert r.r("P1::state") == 5 and not r.r("P1::vcount")
        assert sum(bool(v) for v in r.ram(0x400,128)) == int(debris is not None)
        page = nt(r,NT0)
        label = b"ALL CLEAR" if debris is None else b"  CLEAR! "
        assert page[641:650] == label, (debris,page[641:650])
        assert page[705:714] == KEY_START+b"NEXT"
        assert page[449:457] == b"00006300" and page[513:522] == b" GRADE A "
        assert page[545:554] == b" RANK  1 "
        assert read_1p_entry(r,0)[0] == 63
        r.step(0,260)
        assert nt(r,NT0)[641:650] == label
        r.press(BTN_START, gap=45)
        assert r.r("P1::level") == 2 and b"ALL CLEAR" not in nt(r,NT0)
    print("PASS empty bottle, single leftover, score, rank and next deal")


def check_full_board():
    # Exercise both byte carries, a tied score, last place, and a miss
    # on either side of counter saturation. Give every old row its own avatar/level.
    scores = [65536, 65535, 256, 255, 100, 20]
    check_insertions(scores, ((65537,1),(65536,2),(257,3),(101,4),(21,255),(20,254),(19,255)))
    # All six display as 100000K. Rank by the exact hundreds, even
    # when the visible score cannot distinguish a tie from a win.
    check_insertions([1000008,1000006,1000005,1000004,1000002,1000001],
                     ((1000009,1),(1000007,2),(1000005,3),(1000000,255)))


def check_result(r, grade, rank, cleared=False, best=False, target=None, gain=None):
    from pause_commentary import nt, NT0
    saved = r.ram(0x6000,0x1800)
    r.step(0, 8)
    page = nt(r,NT0)
    assert page[417:425] == (b"NEW BEST" if best else b" SCORE  "), page[417:425]
    if target is not None:
        assert page[513:522] == b" BEST    " and page[545:554] == target + b" "
    else:
        assert page[513:522] == f" GRADE {grade} ".encode().replace(b"S", b"\x2b")
        assert page[545:554] == f" RANK  {rank} ".encode()
    assert page[577:586] == (f"{gain:+9d}".encode().replace(b"+",b"\x3b") if cleared else b" TOP OUT!"), page[577:586]
    if grade == "S":
        check_gold(r, 8, 16)
    assert page[641:650] == (b"  CLEAR! " if cleared else b"GAME OVER")
    assert page[705:714] == KEY_START + (b"NEXT" if cleared else b"MENU")
    assert r.ram(0x6000,0x1800) == saved


def check_live_best():
    # Six germs score 63 hundreds. Cross both byte carries and
    # beat a rounded K display by just one hundred.
    from pause_commentary import pause, nt, NT0
    from mmc1_sram import SLOT_A, SLOT_SIZE, write_sram, slot_crc_python
    for target in (256, 65536, 1000001):
        r = Rom(ROM, LAB)
        profile = bytearray(SLOT_SIZE)
        profile[:16] = b"MSAV\x01\x00\x07\x00\xf0\x0b\x00\x00OK!\x00"
        profile[0x20:0x28] = target.to_bytes(3,'little') + bytes((1,0,5,0,1))
        write_sram(r,SLOT_A,profile)
        write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
        r.start_game(0,0,27,37)
        r.step(0,36)
        setup_combo(r,1,2)
        state = r.nes.save()
        saved = r.ram(SLOT_A,2*SLOT_SIZE)
        best = nt(r,NT0)[513:554]
        for delta in (-1,0,1):
            r.nes.load(state)
            total = target+delta
            for i,v in enumerate((total-63).to_bytes(3,'little')):
                r.w(r.L['P1::score']+i,v)
            for _ in range(60):
                r.step(BTN_DOWN)
                if r.r('P1::state') == 3:
                    break
            assert r.r('P1::state') == 3 and r.r('P1::vcount') == 1
            r.step(0,6)
            for phase in ('clear','resume','throw'):
                if phase == 'resume':
                    pause(r)
                    r.step(0,20)
                    pause(r)
                    r.step(0,4)
                if phase == 'throw':
                    r.step(0,30)
                    assert r.r('P1::throw_t')
                page = nt(r,NT0)
                assert page[417:425] == (b'NEW BEST' if delta>0 else b' SCORE  '), (target,delta,phase,page[417:425])
                value = f"{total//10:7}K" if total>=1000000 else f"{total*100:08}"
                assert page[449:457] == value.encode()
                assert page[513:554] == best
                assert r.ram(SLOT_A,2*SLOT_SIZE) == saved
        if target == 256:
            # The first nine germs tie the leader. Three more clear
            # only after the loose half falls onto a different stack.
            r.nes.load(state)
            setup_combo(r,1,4,finish=True)
            r.w(r.L['P1::score'],target-159)
            flashes = []
            for _ in range(200):
                r.step(BTN_DOWN)
                if r.r('P1::state') == 3 and r.r('P1::timer') == 9:
                    page = nt(r,NT0)
                    flashes.append((page[417:425],page[449:457]))
                    assert r.ram(SLOT_A,2*SLOT_SIZE) == saved
                if r.r('mstate'):
                    break
            assert flashes == [(b' SCORE  ',b'00025600'),(b'NEW BEST',b'00035200')], flashes
            assert read_1p_entry(r,0)[0] == 352
            r.press(BTN_START,gap=36)
            page = nt(r,NT0)
            assert page[417:425] == b' SCORE  ' and page[545:553] == b'00035200'
    print("PASS live solo best, ties, precision, pause and deferred save")


def check_result_grades():
    from pause_commentary import nt, NT0, pause
    r = Rom(ROM, LAB)
    r.start_game(1,0,27,37)
    r.step(0,32)
    page = nt(r,NT0)
    assert page[513:522] == page[545:554] == b" "*9
    state = r.nes.save()
    for score,grade in ((1,"D"), (5,"C"), (20,"B"), (50,"A"), (100,"S")):
        r.nes.load(state)
        r.w(r.L["P1::score"],score)
        r.w(r.L["P1::state"],5)
        wait_for_record(r)
        check_result(r,grade,1,cleared=True,gain=score*100)
    r.press(BTN_START, gap=36)
    assert r.r("P1::level") == 2
    page = nt(r,NT0)
    assert page[513:522] == b" BEST    " and page[545:554] == b"00010000 "
    pause(r)
    r.step(0, 30)
    pause(r)
    r.step(0, 8)
    assert nt(r,NT0)[513:554] == page[513:554]
    # Beat the previous level by one hundred. Check both the label
    # and the digits after the one-frame HUD transfer, then start fresh.
    r.w(r.L["P1::score"],101)
    r.w(r.L["P1::state"],5)
    wait_for_record(r)
    check_result(r,"S",1,cleared=True,best=True,gain=100)
    assert nt(r,NT0)[449:457] == b"00010100"
    r.press(BTN_START, gap=36)
    assert r.r("P1::level") == 3 and nt(r,NT0)[417:425] == b" SCORE  "
    # A zero-point result must not inherit the previous rank.
    r.w(r.L["P1::score"],0)
    before = r.ram(0x6000,0x1800)
    r.w(r.L["P1::state"],6)
    check_result(r,None,None,target=b"00010100")
    assert r.ram(0x6000,0x1800) == before


def check_insertions(scores, cases):
    from mmc1_sram import SLOT_A, SLOT_SIZE, write_sram, slot_crc_python
    from pause_commentary import nt, NT0
    entries = [score.to_bytes(3,"little") + bytes((i+5,1,5,i%5,1))
               for i,score in enumerate(scores)]
    for score,games in cases:
        r = Rom(ROM, LAB)
        profile = bytearray(SLOT_SIZE)
        profile[:16] = b"MSAV\x01\x00\x07\x00\xf0\x0b\x00\x00OK!\x00"
        profile[0x10] = games
        profile[0x20:0x50] = b"".join(entries)
        profile[0x50:0x58] = b"reserved"
        write_sram(r,SLOT_A,profile)
        write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
        r.start_game(1,0,0x56,0x78,mode=0)
        r.step(0, 5)
        target = (f"{scores[0]//10:7}K" if scores[0] >= 1000000 else f"{scores[0]*100:08}")
        assert nt(r, NT0)[545:553] == target.encode()
        before = r.ram(SLOT_A,2*SLOT_SIZE)
        for i,v in enumerate(score.to_bytes(3,"little")):
            r.w(r.L["P1::score"]+i,v)
        new = score.to_bytes(3,"little") + bytes((1,0,5 if score>=100 else 3,r.r("P1::avatar"),1))
        expected = sorted(entries+[new], key=lambda row: -int.from_bytes(row[:3],"little"))[:6]
        r.w(r.L["P1::state"],6)
        if games == 255 and expected == entries:
            r.step(0,20)
            assert r.r("mstate") and before == r.ram(SLOT_A,2*SLOT_SIZE)
        else:
            wait_for_record(r)
        base = active_slot_base(r)
        assert r.nes[base+0x10] == min(games+1,255)
        assert bytes(r.ram(base+0x20,48)) == b"".join(expected), score
        assert bytes(r.ram(base+0x50,8)) == b"reserved"
        rank = expected.index(new)+1 if new in expected else "-"
        check_result(r, "S" if score>=100 else "B" if score>=20 else "C", rank, best=score > scores[0])


def check_puzzle_counters():
    from catalog import TOTAL
    from pause_commentary import nt, NT0
    # Variable-width totals share a row. At full width the last digit
    # sits directly beside the border, on both screens.
    for page,rows in ((5,(20,21)), (6,(24,25))):
        for totals in ((99,9,100,0), (100,99,199,2), (252,200,255,5)):
            r = Rom(ROM, LAB)
            to_menu(r)
            base = active_slot_base(r)
            for i,value in enumerate(totals):
                r.w(base+0x11+i,value)
            # Straddle the extra digit on the two Training profiles.
            # Switching back must also erase the old final digit.
            for offset, cleared, stars in ((0,33,99),(0x400,34,100)):
                r.w(base+offset+0x15,cleared)
                r.w(base+offset+0x16,stars)
            extra = 72 if totals[0] == 252 else 0
            r.w(base+0x1d,extra)
            saved = r.ram(0x6000,0x1800)
            for key in [BTN_RIGHT]*page+[BTN_START]:
                r.press(key,gap=16)
            solved,streak,best,daily = totals
            lines = (f"SOLVED {solved+extra:02}/{TOTAL} STREAK {streak:02}",
                     f"BEST: {best:02}    DAILY: {daily}/5")
            screen = nt(r,NT0)
            for row,line in zip(rows,lines):
                actual = screen[row*32:row*32+32]
                assert actual == f" ' {line:<27}' ".encode(), (page,row,actual)
            if page == 6:
                for caption in (b"CLEAR: 33/85 STARS: 99/255 ",
                                b"MIRROR 34/85 STARS: 100/255"):
                    panel = nt(r,NT0)
                    assert panel[12*32+3:12*32+30] == caption, panel[384:416]
                    r.press(BTN_SEL,gap=18)
                assert nt(r,NT0) == screen
            assert r.ram(0x6000,0x1800) == saved


def check_vs_cpu_wins():
    """Only a human winning the decisive round against the CPU earns a win."""
    from pause_commentary import nt, NT0
    from mmc1_sram import read_sram, write_sram, slot_crc_python, SLOT_A, SLOT_SIZE

    def game(mode, wins=0):
        r = Rom(ROM, LAB)
        r.start_game(3, 0, 34, 37, mode=mode, level2=3, nocopro=True)
        r.step(0, 32)
        if wins:
            base = active_slot_base(r)
            r.w(base+0x17, wins)
            write_sram(r, base+10, slot_crc_python(r, base).to_bytes(2, "little"))
        return r

    r = game(1)
    original = read_sram(r, SLOT_A, SLOT_SIZE*2)
    # Use a real double clear on each board. Leave the computer running.
    for point in (1, 2, 3):
        for _ in range(80):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step()
        setup_combo(r, 1, 2, finish=True)
        for _ in range(180):
            r.step(BTN_DOWN)
            if r.r("mstate"):
                break
        r.step(0, 18)
        assert r.r("P1::wins") == point and not r.r("P1::vcount")
        assert r.r("mstate") == (2 if point == 3 else 1)
        page = nt(r, NT0)
        if point == 3:
            assert page[397:403] == b"VS CPU" and page[430:434] == b"WINS"
            assert page[462:466] == b" 01 " and page[987:989] == b"\x55\x55"
            assert page[875:885] == KEY_START+b":MENU"
        elif point == 2:
            assert page[398:402] == b" 1P " and page[429:434] == b"MATCH"
            assert page[461:466] == b"POINT" and page[987:989] == b"\x55\x55"
        else:
            assert page[398:402] == b" 1P " and page[430:434] == b"WINS"
            assert page[461:466] == b"ROUND" and page[987:989] == b"\x55\x55"
        if point < 3:
            assert read_sram(r, SLOT_A, SLOT_SIZE*2) == original
            r.press(BTN_START, gap=32)
    base = active_slot_base(r)
    verify_slot(r, base)
    assert r.nes[base+0x17] == 1, ("missing win", r.nes[base+0x17])
    expected = bytearray(original[16:SLOT_SIZE])
    expected[7] = 1
    assert read_sram(r, base+16, SLOT_SIZE-16) == expected
    image = read_sram(r, SLOT_A, SLOT_SIZE*2)
    r.step(0, 260)
    r.press(BTN_START, gap=40)
    assert r.r("mode") == 1 and read_sram(r, SLOT_A, SLOT_SIZE*2) == image
    boot = Rom(ROM, LAB)
    write_sram(boot, SLOT_A, image)
    to_menu(boot)
    for key in [BTN_RIGHT]*6+[BTN_START]:
        boot.press(key, gap=15)
    for _ in range(2):
        assert b"VS CPU WINS: 01" in nt(boot, NT0)
        boot.press(BTN_SEL, gap=18)
    for mode, side, prior in ((1,2,0),(2,1,0),(3,1,0),(1,1,9),(1,1,99),(1,1,254),(1,1,255)):
        r = game(mode, prior)
        before = read_sram(r, SLOT_A, SLOT_SIZE*2)
        r.w(r.L[f"P{side}::wins"], 2)
        r.w(r.L[f"P{3-side}::state"], 6)
        r.step(0, 20)
        assert r.r("mstate") == 2 and r.r("round_winner") == side-1
        base = active_slot_base(r)
        verify_slot(r, base)
        page = nt(r, NT0)
        if mode == side == 1:
            total = min(prior+1,255)
            assert r.nes[base+0x17] == total
            assert page[462:466] == f"{total:02d}".rjust(3).encode()+b" "
            assert page[987:989] == b"\x55\x55"
        else:
            assert page[398:402] == (b"CPU " if mode==1 else f" {side}P ".encode())
            assert page[430:434] == b"WINS" and page[461:466] == b"MATCH"
            assert page[987:989] == b"\x55\x55"
        if prior == 255 or mode != 1 or side != 1:
            assert read_sram(r, SLOT_A, SLOT_SIZE*2) == before
    r = game(1)
    before = read_sram(r, SLOT_A, SLOT_SIZE*2)
    r.w(0x7800, 0)
    r.w(r.L["P1::wins"], 2)
    r.w(r.L["P2::state"], 6)
    r.step(0, 20)
    page = nt(r, NT0)
    assert page[430:434] == b" NO " and page[462:466] == b"SAVE"
    assert read_sram(r,SLOT_A,SLOT_SIZE*2) == before
    print("PASS VS CPU match counter, other modes, cold boot and saturation")


def main():
    check_vs_cpu_wins()
    check_puzzle_counters()
    check_live_best()
    check_result_grades()
    check_full_board()
    check_grade_pages((999999, 65536, 65535, 256, 1))
    check_grade_pages((0xffffff, 1234567, 1000000, 999999, 65536, 65535))
    check_score_cap()
    check_stage_gain()
    check_stage_drops()
    check_live_drops()
    check_empty_bottle()
    check_peak_chain()
    check_solo_destination()
    check_stage_clock()
    # 0. Cold boot with empty SRAM: RECORDS frame alignment
    r = Rom(ROM, LAB)
    to_menu(r)
    for _ in range(6):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 6, f"expected ESCR_RECORDS, mode={r.r('mode')} scr={r.nes[0x7811]}"
    r.step(0, 4)
    check_frame_alignment(Image.fromarray(r.frame.copy()), "RECORDS (cold boot, empty SRAM)")

    r = Rom(ROM, LAB)
    # 1. Play 1P with a scored stage clear (score=125 -> 12,500 pts -> Grade S) and top-out (score=35 -> 3,500 pts -> Grade B)
    r.start_game(3, 1, 0x12, 0x34, mode=0)
    # Inject a realistic 1P score (125 = 12,500 pts) and finish stage (ST_WIN) to exercise exp_record_1p_score
    r.w(r.L["P1::score"], 125)
    r.w(r.L["P1::vcount"], 0)
    r.w(r.L["P1::state"], 5)  # ST_WIN
    wait_for_record(r)
    e0 = read_1p_entry(r, 0)
    assert e0[5] == 1 and e0[0] == 125 and e0[3] == 5, f"expected 1P #1 (125, Grade S=5), got {e0}"
    print(f"OK  1P High Score #1 saved to SRAM: {e0[0]*100} pts, LV{e0[1]:02d}, Grade S ({e0[3]})")

    # Record a second lower score (35 -> 3,500 pts -> Grade B=3) and verify sorted order!
    r.nes.reset()
    r.start_game(1, 0, 0x56, 0x78, mode=0)
    r.w(r.L["P1::score"], 35)
    r.w(r.L["P1::state"], 6)  # ST_LOSE
    wait_for_record(r)
    e0 = read_1p_entry(r, 0)
    e1 = read_1p_entry(r, 1)
    assert e0[0] == 125 and e0[3] == 5, f"top score corrupted: {e0}"
    assert e1[0] == 35 and e1[3] == 3, f"second score wrong: {e1}"
    print(f"OK  Sorted 1P leaderboard verified: #1={e0[0]*100} (S), #2={e1[0]*100} (B)")

    # Reset and verify persistence across reset!
    r.nes.reset()
    to_menu(r)
    assert read_1p_entry(r, 0)[0] == 125 and read_1p_entry(r, 1)[0] == 35
    print("OK  Leaderboard persisted across hard reset")

    # Capture 6-panel showcase PNG!
    # Panel 1: Updated Menu showing MODE = TRAINING
    for _ in range(4):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    r.step(0, 4)
    p1_menu = Image.fromarray(r.frame.copy())

    # Panel 2: Training Mode Coach Card (Lesson 1)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)  # Picker
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)      # Coach Card
    r.step(0, 4)
    p2_coach = Image.fromarray(r.frame.copy())

    # Panel 3: Training Mode Active Drill (Lesson 1)
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    r.step(0, 35)
    p3_trn_play = Image.fromarray(r.frame.copy())

    # Return to menu via reset (keeps SRAM!) -> Puzzle Selector -> Active Puzzle
    r.nes.reset()
    to_menu(r)
    for _ in range(5):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    r.step(0, 4)
    p4_puz_pick = Image.fromarray(r.frame.copy())

    # Panel 5: Active Puzzle (Cat 2 Chain Setup)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)
    r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=4)
    r.step(0, 6); r.press(BTN_A, hold=2, gap=8)
    r.step(0, 35)
    p5_puz_play = Image.fromarray(r.frame.copy())

    # Panel 6: RECORDS / Leaderboards screen
    r.nes.reset()
    to_menu(r)
    for _ in range(6):
        r.step(0, 6); r.press(BTN_RIGHT, hold=1, gap=3)
    r.step(0, 6); r.press(BTN_START, hold=2, gap=8)
    assert r.r("mode") == 3 and r.nes[0x7811] == 6, f"expected ESCR_RECORDS, mode={r.r('mode')} scr={r.nes[0x7811]}"
    r.step(0, 4)
    p6_records = Image.fromarray(r.frame.copy())
    print("OK  RECORDS screen rendered cleanly (ESCR_RECORDS)")
    check_frame_alignment(p6_records, "RECORDS (populated SRAM)")

    # Assemble 3x2 showcase grid (796 x 516) with clean dark border + labels
    os.makedirs("shots/expansion", exist_ok=True)
    panels = [
        ("1. MENU (NEW MODES)", p1_menu),
        ("2. TRAINING COACH CARD", p2_coach),
        ("3. TRAINING DRILL", p3_trn_play),
        ("4. PUZZLE SELECTOR", p4_puz_pick),
        ("5. PUZZLE ACTIVE (CHAIN)", p5_puz_play),
        ("6. RECORDS & LEADERBOARDS", p6_records),
    ]
    W, H, PAD, HDR = 256, 240, 8, 16
    out = Image.new("RGB", (3 * W + 4 * PAD, 2 * (H + HDR) + 3 * PAD), (16, 18, 24))
    draw = ImageDraw.Draw(out)
    for i, (label, im) in enumerate(panels):
        col, row = i % 3, i // 3
        x = PAD + col * (W + PAD)
        y = PAD + row * (H + HDR + PAD)
        draw.text((x + 4, y + 2), label, fill=(240, 220, 120))
        out.paste(im, (x, y + HDR))
    out.save("shots/expansion/phase1_showcase.png")
    print("OK  Saved shots/expansion/phase1_showcase.png")
    print("PASS test/leaderboards.py")

if __name__ == "__main__":
    main()
