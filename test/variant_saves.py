"""Carry one battery save across stock, pastel and silent with real clears."""
import json
import sys
from pathlib import Path

from emu import Rom, check_tutor
from fellowship import attempt, frames
from mmc1_sram import SLOT_A, SLOT_SIZE, read_sram, write_sram, verify_slot
from overtime import ROUTES
from puzzle_mode import (to_menu, puzzle_records, solve_active, BTN_A, BTN_START,
                         BTN_RIGHT, BTN_LEFT, BTN_DOWN)
from training_mode import active_slot_base, enter_picker, select_lesson

sys.path.insert(0, "tools")


def boot(variant, save):
    name = "build/medschool" + variant
    r = Rom(name+".nes", name+".labels")
    if save:
        write_sram(r, SLOT_A, save)
    return r


def check_next_box(r):
    top = r.nes[0x240] + 1
    assert top in (32,33)
    check_tutor(r,205,top,first_sprite=16)


def committed(r):
    r.step(0,15)
    check_tutor(r,208,72,cheering=True)
    base = active_slot_base(r)
    verify_slot(r, base)
    return read_sram(r, SLOT_A, 2*SLOT_SIZE)


def main():
    stock = Path("build/medschool.nes").read_bytes()
    assert len(stock) == 16 + 65536 + 8192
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
    for b in [BTN_RIGHT]*5 + [BTN_START] + [BTN_LEFT]*3 + [
            BTN_DOWN,BTN_LEFT,BTN_DOWN,BTN_LEFT,BTN_A]:
        r.press(b, hold=2, gap=12)
    check_next_box(r)
    solutions = json.loads(Path("test/puzzle_solutions.json").read_text())
    solve_active(r,251,puzzle_records()[251],solutions[251])
    save = committed(r)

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
    assert r.nes[base+0x11] == 1 and r.nes[base+0xC0+251] == 0x85
    print("PASS cross-variant Training and Puzzle saves and copro cartridge payload")


if __name__ == "__main__":
    main()
