"""Controller-only skill path selection, recovery, advancement and exit."""
from training_mode import (Rom, ROM, LAB, BTN_DOWN, BTN_UP, BTN_A, BTN_B, BTN_SEL,
                           BTN_RIGHT, BTN_LEFT, BTN_START, active_slot_base,
                           enter_picker, wait_for_play)
from fellowship import attempt
from pause_commentary import nt, NT0


def tap(r,btn):
    r.press(btn,hold=2,gap=12)
    return nt(r,NT0)


def check_fast_open():
    # A single-frame tap immediately after moving must open the new
    # lesson. Compare each partial redraw to B returning from the card.
    r = Rom(ROM,LAB)
    enter_picker(r)
    r.step(0,12)
    saved = r.ram(0x6000,0x1800)
    for first in (0,16,24,32,40,48,56,64,72,80):
        if first:
            tap(r,BTN_SEL)
        assert r.nes[0x7812] == first
        state = r.nes.save()
        for port,search in ((1,False),(2,False),(1,True),(2,True)):
            r.nes.load(state)
            if search:
                # No lower grades on this profile. A failed search must
                # not swallow either of the next two controller edges.
                r.step(BTN_LEFT if port == 1 else 0,btn2=BTN_LEFT if port == 2 else 0)
            r.step(BTN_DOWN if port == 1 else 0,btn2=BTN_DOWN if port == 2 else 0)
            r.step(BTN_A if port == 1 else 0,btn2=BTN_START if port == 2 else 0)
            r.step(0,10)
            assert r.ram(0x7811,2) == [2,first+1], (first,port,search)
        tap(r,BTN_B)
        r.press(BTN_UP,hold=1,gap=3)
        updated = nt(r,NT0)
        assert r.ram(0x7811,2) == [1,first]
        tap(r,BTN_A)
        assert tap(r,BTN_B) == updated, first
    assert r.ram(0x6000,0x1800) == saved


def check_redraw_taps():
    # Test the three page sizes in both directions, with one-frame
    # edges spanning the blank interval and the new page's first frame.
    r = Rom(ROM, LAB)
    enter_picker(r)
    r.step(0,12)
    saved = r.ram(0x6000,0x1800)
    # Start, input, new selection, repeat destination, previous page.
    for first, key, dest, target, previous in (
        (0, BTN_SEL, 16, 24, 0), (16, BTN_UP, 15, 14, 80),
        (15, BTN_DOWN, 16, 17, 0), (16, BTN_UP|BTN_SEL, 0, 80, 80),
        (0, BTN_UP, 84, 83, 72), (84, BTN_DOWN, 0, 1, 80),
    ):
        assert r.ram(0x7811,2) == [1,first]
        r.step(key)
        # A release inside the redraw separates two taps. A fresh
        # UP+SELECT must step back from the new list, even inside
        # the window for staggered chords on the previous list.
        during = r.nes.save()
        for follow, expected in ((key,target),(BTN_UP|BTN_SEL,previous)):
            for delay, hold, port in ((1,1,1),(2,8,1),(1,1,2)):
                r.nes.load(during)
                r.step(0,delay)
                r.step(follow if port == 1 else 0,hold,follow if port == 2 else 0)
                r.step(0,16)
                assert r.ram(0x7811,2) == [1,expected], (first,follow,delay,hold,port)
        r.nes.load(during)
        for delay in range(4):
            state = r.nes.save()
            for one,two in ((BTN_A,0),(0,BTN_START),(BTN_A,BTN_B)):
                r.nes.load(state)
                r.step(one,btn2=two)
                r.step(0,14)
                if two == BTN_B:
                    assert r.r("mode") == 1, (first,delay)
                else:
                    assert r.ram(0x7811,2) == [2,dest], (first,delay,one,two)
                    assert f"LESSON {dest+1:02} - COACH CARD".encode() in nt(r,NT0)
            r.nes.load(state)
            r.step()
        r.step(0,10)
        assert r.ram(0x7811,2) == [1,dest]
    # A held confirm opens exactly one screen.
    r.step(BTN_SEL)
    r.step(BTN_A,30)
    assert r.ram(0x7811,2) == [2,16] and r.r("mode") == 3
    assert r.ram(0x6000,0x1800) == saved


def check_scrolling():
    r = Rom(ROM, LAB)
    enter_picker(r)
    r.step(0,8)
    saved = r.ram(0x6000,0x1800)

    def hold(btn, frames, port=1):
        changes = []
        last = r.nes[0x7812]
        for tick in range(frames):
            if port == 1:
                r.step(btn)
            else:
                r.step(0,btn2=btn)
            now = r.nes[0x7812]
            if now != last:
                assert now == (last + (1 if btn == BTN_DOWN else -1)) % 85
                changes.append(tick)
                last = now
        return changes

    assert len(hold(BTN_DOWN,18)) == 1
    r.step(0,8)
    down = hold(BTN_DOWN,184)
    # A held direction repeats every eight frames after the initial delay.
    # Only full page transitions can interrupt that cadence.
    assert down[:15] == [0, *range(18, 123, 8)], down
    assert len(down) == 22, down
    assert all(b-a == 8 for a,b in zip(down[15:],down[16:])), down
    assert all(7 <= b-a <= 14 for a,b in zip(down[1:],down[2:])), down
    assert b"FELLOWSHIP" in nt(r,NT0)
    up = hold(BTN_UP,40)
    assert 2 <= len(up) <= 4 and up[1]-up[0] >= 18, up
    r.step(0,12)
    assert len(hold(BTN_UP,18,2)) == 1
    r.step(0,12)
    hold(BTN_DOWN,36)
    r.step(BTN_DOWN|BTN_SEL,6)
    page = r.nes[0x7812]
    assert page in (16,24)
    r.step(BTN_DOWN,60)
    assert r.nes[0x7812] == page, "held direction leaked across SELECT"
    r.step(0,12)
    assert len(hold(BTN_DOWN,6)) == 1
    assert r.ram(0x6000,0x1800) == saved


def check_page_steps():
    r = Rom(ROM, LAB)
    enter_picker(r)
    r.step(0,12)
    saved = r.ram(0x6000,0x1800)
    starts = [0,16,24,32,40,48,56,64,72,80]

    def check(page,offset=0):
        screen = nt(r,NT0)
        assert r.nes[0x7812] == starts[page]+offset, (page,r.nes[0x7812])
        assert screen[771:798] == f"{page+1:02}/10    UP+SEL: PREV      ".encode()
        assert screen[(6+offset)*32+3] == 0x82

    # Confirmation during a blank page must bind to that selection.
    # A later direction on either pad cannot retarget it. A direction
    # before or alongside confirmation still edits the new page.
    initial = r.nes.save()
    for confirm, port in ((BTN_A,1),(BTN_START,2)):
        for first, second, target in (
                (confirm,BTN_DOWN,16), (confirm,BTN_UP,16), (confirm,BTN_SEL,16),
                (BTN_DOWN,confirm,17), (BTN_DOWN|confirm,0,17),
                (BTN_DOWN|confirm,BTN_UP,17), (BTN_UP|confirm,BTN_SEL,15),
                (confirm,BTN_B,None)):
            r.nes.load(initial)
            r.step(BTN_SEL)
            r.step(first if port == 1 else 0,btn2=first if port == 2 else 0)
            r.step(second if port == 2 else 0,btn2=second if port == 1 else 0)
            r.step(0,16)
            if target is None:
                assert r.r("mode") == 1
            else:
                assert r.ram(0x7811,2) == [2,target], (port,first,second,target)
                assert f"LESSON {target+1:02} - COACH CARD".encode() in nt(r,NT0)
            assert r.ram(0x6000,0x1800) == saved
    r.nes.load(initial)
    check(0)
    # At the first row UP alone already crosses a page boundary.
    # SELECT alone starts the next list. Either order must end on
    # the previous list, even if the first press started a redraw.
    for page in (0,1,2):
        if page:
            tap(r,BTN_SEL)
        state = r.nes.save()
        for first in (BTN_UP,BTN_SEL):
            for stagger in (1,7):
                r.nes.load(state)
                r.step(first,stagger)
                r.step(BTN_UP|BTN_SEL,42)
                check((page-1)%10)
        r.nes.load(state)
    tap(r,BTN_UP|BTN_SEL)
    tap(r,BTN_UP|BTN_SEL)
    check(0)
    for page in reversed(range(10)):
        tap(r,BTN_UP|BTN_SEL)
        check(page)
    for page in range(1,10):
        tap(r,BTN_SEL)
        check(page)
    # Jump from inside a list, then keep holding both buttons. A
    # stale auto-repeat must not move off the selected page.
    tap(r,BTN_DOWN)
    check(9,1)
    r.step(BTN_UP|BTN_SEL,50)
    check(8)
    r.step(0,10)
    tap(r,BTN_SEL)
    tap(r,BTN_SEL)
    check(0)
    assert b"NO OTHER GRADES" in tap(r,BTN_LEFT)
    tap(r,BTN_DOWN)
    check(0,1)
    assert r.ram(0x6000,0x1800) == saved


def check_mirror_list():
    from fellowship import old_profile
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    r = Rom(ROM,LAB)
    profile = old_profile(r)
    # Base has 16 S grades. Mirror has one S and one A on the last page.
    profile[0x415:0x417] = bytes([2,5])
    profile[0x480:0x484] = bytes([1,5,2,3])
    profile[0x7D0:0x7D4] = bytes([1,4,2,2])
    profile[0x680:0x682] = (123).to_bytes(2,"little")
    profile[0x728:0x72A] = (245).to_bytes(2,"little")
    write_sram(r,SLOT_A,profile)
    write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    regular = tap(r,0)
    initial = r.nes.save()
    saved = r.ram(0x6000,0x1800)
    assert b"STARS 48/48" in regular and b"R+SEL:FLIP" in regular
    # Either first key alone would advance a whole page on this save.
    for first,second in ((BTN_SEL,BTN_RIGHT),(BTN_RIGHT,BTN_SEL)):
        for delay in (0,1,4):
            r.nes.load(initial)
            if delay:
                r.step(first,delay)
            r.step(first,12,btn2=second)
            r.step(0,16)
            screen = nt(r,NT0)
            assert r.ram(0x7811,2) == [1,0], (first,delay)
            assert b"MIRROR RESIDENCY" in screen and b"STARS 03/48" in screen
            assert b"BEST 02.05S" in screen and screen[6*32+26:6*32+29] == b"(\xf4)"
    assert b"BEST" not in tap(r,BTN_RIGHT)
    assert r.nes[0x7812] == 1
    last = tap(r,BTN_LEFT)
    assert r.nes[0x7812] == 84 and b"STARS 02/15" in last and b"BEST 04.08S" in last
    assert last[10*32+26:10*32+29] == b"(A)"
    assert b"LESSON 85  MIRROR" in tap(r,BTN_A)
    assert tap(r,BTN_B) == last
    tap(r,BTN_SEL)
    assert b"LESSON 01  MIRROR" in tap(r,BTN_A)
    tap(r,BTN_A)
    wait_for_play(r)
    r.step(0,10)
    assert b"MIRROR" in nt(r,NT0)
    tap(r,BTN_START)
    assert b"MIRROR RESIDENCY" in tap(r,BTN_B)
    tap(r,BTN_A)
    # The BASE path still uses regular cards. B returns to Mirror.
    path = tap(r,BTN_SEL)
    assert b"COACH CARD" in path[64:96] and r.nes[0x7820] == 1, (path[64:96],r.nes[0x7820])
    assert b"MIRROR RESIDENCY" in tap(r,BTN_B)
    assert tap(r,BTN_RIGHT|BTN_SEL) == regular
    r.step(BTN_RIGHT|BTN_SEL,btn2=BTN_A)
    r.step(0,16)
    assert b"LESSON 01  MIRROR" in nt(r,NT0)
    tap(r,BTN_B)
    tap(r,BTN_B)
    r.step(0,16)
    assert r.r("mode") == 1
    r.press(BTN_START,gap=24)
    assert nt(r,NT0) == regular
    assert r.ram(0x6000,0x1800) == saved
    print("PASS Mirror list grades, times, jumps, coach and pause return")


def check_page_stars():
    from fellowship import old_profile
    from mmc1_sram import SLOT_A, write_sram, slot_crc_python
    r = Rom(ROM,LAB)
    profile = old_profile(r)
    # The ends of the first, extended and last grade tables. Give
    # several pages different totals so a stale header cannot pass.
    for offset,stars in ((0x1C0,2),(0x1DC,3),(0x1FC,3),(0x200,2),
                         (0x27C,2),(0x380,3),(0x3C0,2),(0x3D0,2)):
        profile[offset:offset+4] = bytes((1,stars+2,2,stars))
    profile[0x15:0x17] = bytes((24,67))
    write_sram(r,SLOT_A,profile)
    write_sram(r,SLOT_A+10,slot_crc_python(r,SLOT_A).to_bytes(2,"little"))
    enter_picker(r)
    saved = r.ram(0x6000,0x1800)
    for page,stars in enumerate((48,5,3,2,0,0,2,3,0,4)):
        screen = tap(r,BTN_SEL if page else 0)
        limit = 48 if not page else 15 if page == 9 else 24
        assert screen[177:188] == f"STARS {stars:02}/{limit:02}".encode(), page
        if not page:
            for y in range(6,22):
                for x in (3,12,26):
                    attr = screen[960+(y//4)*8+x//4]
                    assert not ((attr >> ((y & 2)*2+(x & 2))) & 3), (x,y)
    assert r.ram(0x6000,0x1800) == saved


def main():
    check_fast_open()
    check_page_stars()
    check_mirror_list()
    check_page_steps()
    check_redraw_taps()
    check_scrolling()
    # Browse from Rotation & Tucks to a different list page, wrap,
    # then leave on lesson 13 and start it without entering a path.
    r = Rom(ROM,LAB)
    enter_picker(r)
    tap(r,BTN_DOWN)
    card = tap(r,BTN_A)
    for n in (13,20,21,53,2):
        assert f"DOWN: {n:02} ".encode() in card
        card = tap(r,BTN_DOWN)
        assert r.nes[0x7812] == n-1 and not r.nes[0x7820]
    tap(r,BTN_DOWN)
    tap(r,BTN_B)
    assert r.ram(0x7811,2) == [1,12]
    tap(r,BTN_A)
    tap(r,BTN_START)
    wait_for_play(r)
    assert r.nes[0x7812] == 12 and not r.nes[0x7820]
    r = Rom(ROM,LAB)
    enter_picker(r)
    saved = r.ram(0x6000,0x1800)
    # Jump from the end of Finals to the start, study and exit. The
    # ordinary coach must no longer advance along this path.
    tap(r,BTN_UP)
    assert b"SEL: 5 DRILLS" in tap(r,BTN_A)
    tap(r,BTN_UP)
    mirrored = tap(r,BTN_LEFT)
    assert b"SEL:BASE PATH" in mirrored and b"PLAY START:PAUSE SEL:RETRY" in mirrored
    card = tap(r,BTN_SEL)
    assert b"PATH 1/5" in card and b"LEVEL FIRST" in card
    assert b"COACH CARD" in card and b"BASE:" not in card
    tap(r,BTN_UP)
    in_path = tap(r,BTN_LEFT)
    assert b"BASE:" in in_path and b"PATH 1/5" in in_path and b"SEL:BASE PATH" not in in_path
    assert tap(r,BTN_SEL) == in_path
    tap(r,BTN_UP)
    assert tap(r,BTN_LEFT) == card
    assert card[8*32+3:8*32+29] == b"NEXT: 82 DOUBLE BRIDGE".ljust(26)
    assert tap(r,BTN_DOWN) == card
    tap(r,BTN_RIGHT)
    assert tap(r,BTN_LEFT) == card
    tap(r,BTN_B)
    assert r.nes[0x7820] == 0
    assert b"SEL: 5 DRILLS" in tap(r,BTN_A)
    tap(r,BTN_B)
    assert saved == r.ram(0x6000,0x1800)

    # Lesson 53 belongs with the opening tuck, not the other
    # Endurance drills. The next card after a clear should be 13.
    for _ in range(6):
        tap(r,BTN_SEL)
    for _ in range(4):
        tap(r,BTN_DOWN)
    assert b"HIDDEN WINGS" in tap(r,BTN_A)
    card = tap(r,BTN_SEL)
    assert b"ROTATION & TUCKS" in card
    assert b"NEXT: 13 UNDER THE LIP" in card
    # The right ASCII code used to display a frame rule. Verify the
    # visible letter in the title and the goal, independent of palette.
    r.step(0,2)
    for label in (b"ROTATION & TUCKS", b"TUCK & CLEAR THE GERM"):
        row, col = divmod(card.index(label) + label.index(b"&"), 32)
        glyph = r.frame[row*8:row*8+8,col*8:col*8+8]
        ink = (glyph != glyph[0,0]).any(axis=2)
        assert ink.sum(axis=1).tolist() == [2,2,2,2,3,2,3,0], label
    tap(r,BTN_A)
    wait_for_play(r)
    attempt(r,[(3,2,4)])
    r.step(0,14)
    assert r.nes[0x781E] == 1
    assert b"NEXT: 13 UNDER THE LIP" in nt(r,NT0)
    card = tap(r,BTN_A)
    assert b"PATH 2/5\x8220" in card and b"UNDER THE LIP" in card
    tap(r,BTN_B)

    # Start Foundations from lesson 6, fail a middle drill, retry
    # exactly that one and finish. Every grade stays with its lesson.
    for _ in range(7):
        tap(r,BTN_UP)
    assert b"JUNK CAPSULE PARK" in tap(r,BTN_A)
    card = tap(r,BTN_SEL)
    moves = [[(2,0),(7,1)],[(2,0),(2,2)],[(3,2)],[(6,1)],[(0,0),(0,0)]]
    for step,(idx,route) in enumerate(zip([0,2,3,4,5],moves),1):
        assert r.ram(0x7811,2) == [2,idx]
        assert f"PATH {step}/5".encode() in card
        # The row reflects the latest committed grades, including the retry.
        columns = [f"{num:02}{grade if n < step else '-'}".encode().replace(b"S", b"\xf4")
                   for n,(num,grade) in enumerate(zip((1,3,4,5,6),"SSASS"),1)]
        expected = b"PATH:" + b"".join((b"\x82" if n == step else b" ") + label
                                       for n,label in enumerate(columns,1))
        assert card[23*32+3:23*32+28] == expected, (step, card[23*32:24*32])
        next_name = (b"NEXT: 03 COLOR PAIRS", b"NEXT: 04 HORIZONTAL CLEAR",
                     b"NEXT: 05 VERTICAL DRILL", b"NEXT: 06 JUNK CAPSULE PARK", b"")[step-1]
        assert card[8*32+3:8*32+29] == next_name.ljust(26)
        if step < 5:
            dest = [3,4,5,6][step-1]
            assert f"PATH {step}/5".encode()+bytes([0x82])+f"{dest:02}".encode() in card
        else:
            assert b"PATH 5/5 " in card
        tap(r,BTN_START)
        wait_for_play(r)
        label = f"{idx+1:02} {step}/5".encode()
        assert nt(r,NT0)[163:169] == label, (idx, nt(r,NT0)[160:171])
        if idx == 3:
            attempt(r,[(3,1)])
            r.step(0,14)
            assert r.nes[0x781E] == 2 and r.nes[0x7820] == step
            saved = r.ram(0x6000,0x1800)
            assert b"NEXT:" not in nt(r,NT0)
            tips = tap(r,BTN_LEFT)
            assert tips[11*32:16*32] == card[11*32:16*32]
            assert b"LEFT: SCORE  RIGHT: BOARD" in tips
            assert r.ram(0x6000,0x1800) == saved
            tap(r,BTN_SEL)
            wait_for_play(r)
            assert nt(r,NT0)[163:169] == label
        attempt(r,route)
        r.step(0,14)
        assert r.nes[0x781E] == 1 and r.nes[0x7820] == step
        assert nt(r,NT0)[24*32+3:24*32+29] == next_name.ljust(26)
        if step == 5:
            assert b"A/START: END PATH" in nt(r,NT0)
        key = b"A:LIST" if step == 5 else b"A:NEXT"
        assert key in tap(r,BTN_RIGHT)[26*32:27*32]
        card = tap(r,BTN_A)
    assert r.ram(0x7811,2) == [1,5] and r.nes[0x7820] == 0
    assert card[177:188] == b"STARS 17/48"
    r.nes.reset()
    r.step(0,40)
    base = active_slot_base(r)
    assert r.ram(base+0x15,2) == [6,17]
    assert r.ram(base+0x80,24)[1::4] == [5,5,5,4,5,5]
    print("PASS Finals, Tucks, Foundations, retry, exit and six saved grades")


if __name__ == "__main__":
    main()
