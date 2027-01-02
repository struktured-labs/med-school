"""Carry one battery save across stock, pastel and silent with real clears."""
import json
import sys
from pathlib import Path

from emu import Rom, check_tutor, check_next_box
from fellowship import attempt, frames
from mmc1_sram import SLOT_A, SLOT_SIZE, read_sram, write_sram, verify_slot
from overtime import ROUTES
from puzzle_mode import (timed_grade, to_menu, puzzle_records, solve_active, BTN_A, BTN_START,
                         BTN_RIGHT, BTN_LEFT, BTN_DOWN)
from training_mode import active_slot_base, enter_picker, select_lesson

sys.path.insert(0, "tools")


def boot(variant, save):
    name = "build/medschool" + variant
    r = Rom(name+".nes", name+".labels")
    if save:
        write_sram(r, SLOT_A, save)
    return r


def committed(r):
    r.step(0,15)
    check_tutor(r,208,72,cheering=True)
    base = active_slot_base(r)
    verify_slot(r, base)
    return read_sram(r, SLOT_A, 2*SLOT_SIZE)


def check_palette_changes():
    from pause_commentary import pause

    def palette():
        return bytes(r.nes.save())[13545:13577]

    # Use Pastel so a stale pause palette cannot pass as gameplay.
    r = boot("_pastel", None)
    r.step(0, 40)
    pastel = bytes((0x25, 0x38, 0x31))
    assert palette()[1:4] == pastel
    r.press(BTN_START, gap=18)
    assert palette()[1:4] == bytes((0x31, 0x28, 0x21))
    for key in [BTN_RIGHT]*4 + [BTN_START, BTN_A]:
        r.press(key, gap=18)
    assert palette()[1:4] == bytes((0x30, 0x38, 0x2C))
    r.press(BTN_RIGHT, gap=18)
    assert palette()[1:4] == pastel
    r.press(BTN_A, gap=21)
    play = palette()
    assert play[1:4] == pastel
    pause(r)
    r.step(0, 20)
    assert palette()[1:4] == bytes((0x26, 0x28, 0x21))
    pause(r)
    r.step(0, 3)
    assert palette() == play


def check_grade_pages():
    from fellowship import old_profile
    from mmc1_sram import slot_crc_python
    from pause_commentary import nt, NT0
    from training_mode import BTN_UP, BTN_B
    from study_board import lessons

    # Use different grades next door and across the two sides. An
    # all-S save would conceal a wrong page or an off-by-one index.
    r = boot("", None)
    profile = old_profile(r)
    maps = list(lessons(Path("src/lessons.txt").read_text()))
    groups = {}
    for row in Path("src/lesson_paths.txt").read_text().splitlines():
        group = [int(n)-1 for n in row.split("#")[0].split()]
        for n in group:
            groups[n] = group
    for side in (0, 1):
        total = 0
        page = side * 0x400
        for i, (_, _, _, _, queue, _) in enumerate(maps):
            offset = (0x80 if i < 16 else 0x180 if i < 64 else 0x280) + 4*i
            grade = 3 + (i+side)%3
            total += grade-2
            profile[page+offset:page+offset+4] = bytes((1,grade,len(queue)-1,grade-2))
        profile[page+0x15:page+0x17] = bytes((85,total))
    write_sram(r, SLOT_A, profile)
    write_sram(r, SLOT_A+10, slot_crc_python(r, SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    saved = read_sram(r, SLOT_A, 2*SLOT_SIZE)
    for i in range(85):
        if i:
            r.press(BTN_DOWN, gap=10)
        r.press(BTN_A, gap=12)
        assert r.nes[0x7812] == i
        assert nt(r,NT0)[22*32+23:22*32+28] == (b"B 1/3", b"A 2/3", b"\xf4 3/3")[i%3], i
        # Both cards preview regular path grades, even when the
        # mirrored coach's personal grade above the path differs.
        strip = b"".join((b"\x82" if n == i else b" ") +
                         f"{n+1:02}{'BAS'[n%3]}".encode().replace(b"S", b"\xf4") for n in groups[i])
        assert nt(r,NT0)[23*32+3:23*32+28] == b"PATH:" + strip, i
        r.press(BTN_UP, gap=14)
        assert nt(r,NT0)[88:94] == b"MIRROR", i
        assert nt(r,NT0)[825:830] == (b"A 2/3", b"\xf4 3/3", b"B 1/3")[i%3], i
        r.press(BTN_UP,gap=14)
        assert nt(r,NT0)[88:94] == b" "*6, i
        assert nt(r,NT0)[825:830] == (b"B 1/3", b"A 2/3", b"\xf4 3/3")[i%3], i
        r.press(BTN_UP,gap=14)
        r.press(BTN_LEFT, gap=14)
        advice = nt(r,NT0)
        assert advice[22*32+23:22*32+28] == (b"A 2/3", b"\xf4 3/3", b"B 1/3")[i%3], i
        assert advice[23*32+3:23*32+28] == b"BASE:" + strip, i
        r.press(BTN_B, gap=13)
    assert read_sram(r, SLOT_A, 2*SLOT_SIZE) == saved


def main():
    check_grade_pages()
    check_palette_changes()
    stock = Path("build/medschool.nes").read_bytes()
    assert len(stock) == 16 + 16*16384 + 8192
    # The headless driver lacks mapper 100. Check its board identifier,
    # battery flag, SRAM size and the entire shared game payload instead.
    copro = Path("build/medschool_copro.nes").read_bytes()
    assert (copro[6],copro[7],copro[10]) == (0x43,0x68,0x70)
    assert copro[16:] == stock[16:]
    assert len({Path(f"build/medschool{s}.nes").read_bytes()[16:]
                for s in ("","_pastel","_silent")}) == 3

    r = boot("", None)
    enter_picker(r)
    select_lesson(r,71)
    check_next_box(r)
    attempt(r, ROUTES[-1])
    assert r.nes[0x781E] == 1
    time = frames(r)
    save = committed(r)

    r = boot("_pastel", save)
    to_menu(r)
    # Hold Fire, Hard, final case. Both selectors wrap to their last item.
    for b in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*36 + [
            BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT]:
        r.press(b, hold=2, gap=12)
    # The picker must use the same colors and pair order as live play.
    from pause_commentary import nt, NT0
    screen = nt(r,NT0)
    assert screen[0x3EA:0x3EE] == bytes((0xDA,0xFA,0xFA,0xFA))
    assert bytes(r.nes.save())[13558:13561] == bytes((0x25,0x38,0x31))
    r.press(BTN_A, hold=2, gap=12)
    check_next_box(r)
    icons = [bytes((0xE5+pid//3,0xE9+pid%3)) for pid in r.ram(0x311,4)]
    assert screen[23*32+5:23*32+24] == (b"PLAN "+b" ".join(icons)).ljust(19)
    solutions = json.loads(Path("test/puzzle_solutions.json").read_text())
    solve_active(r,251,puzzle_records()[251],solutions[251])
    save = committed(r)
    from leaderboards import check_gold
    check_gold(r, 19, 13)
    puzzle_grade = timed_grade(r)

    r = boot("_silent", save)
    enter_picker(r)
    select_lesson(r,64)
    check_next_box(r)
    attempt(r,ROUTES[0])
    assert r.nes[0x781E] == 1
    save = committed(r)

    r = boot("", save)
    enter_picker(r)
    base = active_slot_base(r)
    verify_slot(r,base)
    assert r.ram(base+0x15,2) == [2,6]
    assert r.ram(base+0x380,4) == [1,5,2,3]
    assert r.ram(base+0x39C,4) == [1,5,3,3]
    assert int.from_bytes(r.ram(base+0x30E,2),"little") == time
    assert r.nes[base+0x11] == 1 and r.nes[base+0xC0+251] == 0x80+puzzle_grade
    print("PASS cross-variant Training and Puzzle saves and copro cartridge payload")


if __name__ == "__main__":
    main()
