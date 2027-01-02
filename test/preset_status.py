"""Watch real HUD updates across locks, incoming junk, pause and retry."""
from training_mode import (Rom, ROM, LAB, BTN_SEL, BTN_START, BTN_A, BTN_LEFT, BTN_DOWN, enter_picker,
                           select_lesson, wait_for_play, on_result)
from emu import KEY_START
from puzzle_mode import steer_and_drop
from fellowship import frames
from pause_commentary import nt, NT0, NT1, wait_done


def rows(r):
    return tuple(bytes(r.ram(0x06A8 + i, 9)).decode() for i in (30, 42))


def start(idx):
    r = Rom(ROM, LAB)
    enter_picker(r)
    select_lesson(r, idx)
    r.step(0, 12)
    return r


def check_pause_edges(r, screen, port):
    from training_mode import BTN_B

    # One blank frame between the first press and the first visible
    # frame. A tap on that frame used to be sampled and thrown away.
    active = r.nes.save()
    saved = r.ram(0x6000,0x1800)
    for view in (0,1,3):
        r.nes.load(active)
        if view:
            r.press(BTN_START,gap=12)
        if view == 3:
            r.press(BTN_SEL,gap=12)
        assert r.r("pc_view") == view
        state = r.nes.save()
        for action in (BTN_B, BTN_START, BTN_SEL):
            r.nes.load(state)
            r.step(BTN_SEL if view else BTN_START)
            r.step(0)
            if port == 1:
                r.step(action)
            else:
                r.step(0,btn2=action)
            r.step(0,14)
            if action == BTN_B and view != 1:
                assert r.r("mode") == 3 and r.nes[0x7811] == screen
                assert not r.r("paused") and not r.r("pc_view")
            elif action == BTN_START:
                assert r.r("mode") == 2 and not r.r("paused"), (screen,view,port)
            else:
                # B still belongs to rotation on the frozen board.
                want = 1 if action == BTN_SEL and view == 1 else 3
                assert r.r("paused") and r.r("pc_view") == want, (screen,view,action)
            assert r.ram(0x6000,0x1800) == saved
        # A second button can start during blanking and stay down
        # into the new view. Check both ports, including the case
        # where the first button is still down on the other pad.
        first = BTN_SEL if view else BTN_START
        other = BTN_START if view else BTN_SEL
        for second in (first, other, BTN_B):
            for pad in (1,2):
                r.nes.load(state)
                r.step(first)
                if pad == 1:
                    r.step(second,8)
                else:
                    r.step(first,8,second)
                r.step(0,12)
                # Holding the original key cannot retrigger. The other
                # port has its own edge even when using the same button.
                want = 3 if view == 1 else 1
                if second == other or (pad == 2 and second == first):
                    want = 0 if second == BTN_START else 4-want
                assert r.r("mode") == 2 and r.r("pc_view") == want, (
                    screen,view,second,pad,r.r("pc_view"))
                assert bool(r.r("paused")) == bool(want)
                assert r.ram(0x6000,0x1800) == saved
    r.nes.load(active)


def check_resume_input():
    from puzzle_draws import launch
    # An uninterrupted hold must not repeat. Releasing during pause
    # rearms the key even if it is down again before START resumes.
    for name, r in (("Training", start(0)), ("Puzzle", launch(1, 0))):
        for _ in range(40):
            if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                break
            r.step()
        ready = r.nes.save()
        for port in (1, 2):
            def play(keys, ticks=1):
                r.step(keys if port == 1 else 0, ticks, keys if port == 2 else 0)
            for key, field, first, again in ((BTN_A, "po", 3, 2), (BTN_LEFT, "px", 2, 1)):
                for action in ("hold", "tap", "repress"):
                    r.nes.load(ready)
                    play(key)
                    assert r.r("P1::"+field) == first
                    play(BTN_START | key)
                    play(key if action == "hold" else 0, 15)
                    play(key, 4)
                    end = 0 if action == "tap" else key
                    play(end, 2)
                    assert r.r("paused") and r.r("P1::"+field) == first
                    play(BTN_START | end)
                    play(end, 3)
                    assert not r.r("paused")
                    expected = again if action == "repress" else first
                    assert r.r("P1::"+field) == expected, (name, port, key, action)
    print("PASS Training and falling Puzzle controls rearm on either pad during pause")


def check_board_resume():
    # Vary the point in the chart's typewriter animation. A transition
    # must take one blank frame even if a pending letter just uploaded.
    r = start(56)
    r.press(BTN_START, gap=12)
    frozen = frames(r)
    for delay in range(24):
        assert r.r("pc_view") == 1 and r.r("paused")
        state = r.nes.save()
        r.step(BTN_SEL)
        r.step()
        assert r.r("pc_view") == 3 and frames(r) == frozen, delay
        r.step(0,btn2=BTN_START)
        r.step(0,5)
        assert not r.r("paused") and frames(r) > frozen, delay
        r.nes.load(state)
        r.step()


def check_exit():
    from training_mode import BTN_B
    from puzzle_draws import launch
    from pause_commentary import NT1

    regular = Rom(ROM,LAB)
    regular.start_game(0,0,27,37)
    regular.step(0,18)
    regular.press(BTN_START,gap=15)
    assert b"START:RESUME  SEL:BOARD" in nt(regular,NT1)
    regular.press(BTN_B,gap=10)
    assert regular.r("paused") and regular.r("pc_view") == 1

    for screen,r in ((1,start(21)), (4,launch(17,15,3))):
        if screen == 1:
            check_pause_edges(r, screen, 1)
            check_pause_edges(r, screen, 2)
        saved = r.ram(0x6000,0x1800)
        r.press(BTN_START,gap=12)
        if screen == 1:
            assert b"START:RESUME  SEL:BOARD" in nt(r,NT1)[832:864]
            assert b"B: LIST" in nt(r,NT1)[864:896]
            r.press(BTN_SEL,gap=12)
            frozen = frames(r)
            r.press(BTN_B,gap=8)
            assert r.r("pc_view") == 3 and frames(r) == frozen
            r.press(BTN_SEL,gap=10)
            assert r.r("pc_view") == 1
        # Hold through picker entry. The new screen must wait for
        # release before letting the same B press return to setup.
        r.step(BTN_B,26)
        assert r.r("mode") == 3 and r.nes[0x7811] == screen
        assert not any(r.r(k) for k in ("paused","pause_last","pc_view"))
        assert saved == r.ram(0x6000,0x1800)
        r.step(0,12)
        if screen == 1:
            assert r.nes[0x7812] == 21 and b"RESIDENCY" in nt(r,NT0)
            r.press(BTN_A,gap=15)
            assert b"LESSON 22" in nt(r,NT0)
        else:
            assert r.nes[0x7813] == 15 and r.nes[0x7849] == 3
            assert not r.nes[0x7839] and b"CASE FILES" in nt(r,NT0)
        r.press(BTN_A,gap=20)
        wait_for_play(r)
        before = frames(r)
        r.step(0,8)
        assert frames(r) == before+8
        if screen == 1:
            assert saved == r.ram(0x6000,0x1800)
        else:
            from puzzle_draws import check_bookmark_save
            check_bookmark_save(r,saved,r.nes[0x7815])


def check_preview():
    from emu import check_next_box
    from puzzle_draws import launch
    # Observe a real clear, including the highest cheering pose.
    r = start(0)
    poses = set()
    # The cheer lasts half of the 32-frame bob cycle. Offset the drop
    # across the cycle so a faster clear cannot hide the highest pose.
    initial = r.nes.save()
    for delay in (0,8,16,24):
        r.nes.load(initial)
        if delay:
            r.step(0,delay)
        for _ in range(180):
            poses.add(check_next_box(r))
            if r.r("P1::state") == 1 and r.r("P1::px") == 3 and not r.r("P1::throw_t"):
                r.step(BTN_LEFT)
            else:
                r.step(BTN_DOWN)
            if r.r("P1::vcount") == 1 and r.r("P1::state") == 1:
                break
        assert r.r("P1::vcount") == 1
    assert {(False,43),(False,44),(True,40),(True,41),(True,43),(True,44)} == poses, poses
    r = launch(17,15,3)
    for _ in range(36):
        check_next_box(r)
        r.step(0)


def check_play_tiles():
    # All colors and all four link directions in both tile buffers over
    # a complete wiggle cycle. Reverse the second board to catch aliasing.
    r = Rom(ROM, LAB)
    r.start_game(0,0,1,3,mode=2,speed2=0)
    r.step(0,30)
    cells = [0,1,2,3,5,6,7]+[16*link+c for link in range(1,5) for c in (1,2,3)]
    for i,c in enumerate(cells):
        r.w(0x450+i,c)
        r.w(0x550+i,cells[-1-i])
    r.step(0,2)
    phases = []
    for _ in range(40):
        r.step(0)
        first = r.ram(0x750,len(cells))
        second = r.ram(0x7D0,len(cells))
        assert second == first[::-1], (first,second)
        # The center germ identifies the animation frame independently
        # of the current NMI, which may be one ahead of the buffer.
        base = first[5]-2
        assert base in (0x94,0x60,0x64), first
        if not phases or phases[-1] != base:
            phases.append(base)
        assert first[:4] == [0x80,0x81,0x82,0x83]
        assert first[4:7] == [base+1,base+2,base+3]
        assert first[7:] == [tile+c for tile in (0x90,0x8C,0x88,0x84) for c in (1,2,3)]
    cycle = [0x94,0x60,0x94,0x64]*3
    assert len(phases) >= 5 and any(phases == cycle[i:i+len(phases)] for i in range(4)), phases


def check_chart_goals():
    from puzzle_draws import launch
    from pause_commentary import NT1

    def chart(r, drops, advice=None, setup=None):
        before = frames(r)
        r.press(BTN_START, gap=460)
        panel = nt(r, NT1)
        detail = panel[6*32+2:6*32+30].rstrip()
        assert detail.endswith(b"DROPS: " + drops), detail
        if setup:
            assert panel[13*32+2:13*32+30].rstrip() == setup, panel[13*32:14*32]
        if advice:
            assert panel[22*32+2:22*32+30].rstrip() == advice, panel[22*32:23*32]
        assert r.r("paused") and frames(r) == before
        r.press(BTN_START, gap=10)
        assert not r.r("paused")

    # Double Bridge has a tempting first-turn clear. The same rule
    # applies to case 235. Both have a quiet setup and one finishing drop.
    for r, move, trap in ((start(81), (1,3,2), (6,1)), (launch(17,13), (0,0), (7,3))):
        col = str(trap[0]+1).encode()
        if len(move) == 3:
            chart(r, b"0/2", b"RX: NO CLEARS UNTIL DROP 2", b"AVOID YELLOW IN COL " + col)
        # Actually follow the highlighted bad drop. Both cases must
        # fail immediately, before the finishing turn.
        before = r.nes.save()
        steer_and_drop(r, *trap)
        r.step(0, 24)
        assert r.nes[0x781E] == 2 and r.nes[0x7817] == 1 and r.nes[0x781C]
        r.nes.load(before)
        steer_and_drop(r, *move)
        r.step(0, 10)
        if len(move) == 3:
            chart(r, b"1/2", b"RX: CLEAR ALL GERMS NOW", b"DOUBLE: BLUE LOW IN COL 3")
            # The isolated yellow triple in column seven leaves five germs.
            # Follow the chart after resume and verify the falling red clear.
            before = r.nes.save()
            for x, orientation, germs, result in ((6, 3, 5, 2), (2, 1, 0, 1)):
                r.nes.load(before)
                steer_and_drop(r, x, orientation)
                r.step(0, 50)
                assert on_result(r) and r.nes[0x781E] == result
                assert r.r("P1::vcount") == germs

    solo = Rom(ROM, LAB)
    solo.start_game(3, 1, 31, 57)
    for i in range(11):
        steer_and_drop(solo, (i % 4)*2, 0)
        if i >= 8:
            chart(solo, str(i+1).encode())
    # Seed the last speed tier and actually lock the 490th capsule.
    solo.w(solo.L["P1::speedups"], 48)
    solo.w(0x782c, 48)
    solo.w(solo.L["P1::locked"], 9)
    chart(solo, b"489")
    steer_and_drop(solo, 3, 0)
    chart(solo, b"490")
    state = solo.nes.save()
    for tens, display in ((49,b"500"),(98,b"990"),(99,b"OVER 999")):
        solo.nes.load(state)
        solo.w(0x782c, tens)
        solo.w(solo.L["P1::locked"],9)
        steer_and_drop(solo, 0, 0)
        assert solo.r("P1::speedups")==49
        chart(solo, display)
    print("PASS solo chart drops past final speed change")


def check_coach_chart():
    from training_mode import BTN_UP
    for mirror in (False, True):
        r = Rom(ROM, LAB)
        enter_picker(r)
        r.press(BTN_DOWN, gap=10)
        r.press(BTN_A, gap=14)
        card = nt(r, NT0)
        tips = [card[y*32+3:y*32+29].rstrip() for y in (11,13,15)]
        if mirror:
            r.press(BTN_UP, gap=14)
        r.press(BTN_START, gap=12)
        wait_for_play(r)
        before = (frames(r), r.ram(0x400,128), r.ram(0x6000,0x1800))
        r.press(BTN_START, gap=8)
        if not mirror:
            # Interrupt the first tip, then resume the compressed string
            # across both nametable changes and the remaining two lines.
            for _ in range(300):
                if r.r("pc_line") == 7 and r.r("pc_state") == 6:
                    break
                r.step()
            else:
                raise AssertionError("missing first pause tip")
            r.press(BTN_SEL, gap=12)
            assert r.r("pc_view") == 3
            r.press(BTN_SEL, gap=12)
        wait_done(r)
        panel = nt(r, NT1)
        lines = [panel[y*32+2:y*32+30].rstrip() for y in range(16,20)]
        check_plan(r,[3])
        assert panel[24*32+2:24*32+30] == b"GOAL: TUCK & CLEAR THE GERM".ljust(28)
        if mirror:
            assert lines == [b"ROTATION & TUCKS", b"NO TURNS FOR RED RIGHT.",
                             b"DROP LEFT OF THE ROOF.", b"LET GO OF DOWN. TAP RIGHT."], lines
        else:
            assert lines == [b"ROTATION & TUCKS", *tips], lines
        assert before == (frames(r), r.ram(0x400,128), r.ram(0x6000,0x1800))
        r.press(BTN_START, gap=10)
        assert not r.r("paused")


def check_plan(r, queue):
    row = nt(r,NT1)[15*32+3:15*32+30]
    pairs = [bytes((0xE5+pill//3,0xE9+pill%3)) for pill in queue]
    expected = b"PLAN " + b" ".join(pairs) if pairs else b""
    assert row == expected.ljust(27), (row,expected)


def check_long_plan():
    from pulse import ROUTES
    r = start(63)
    # Final Pulse has seven playable pairs, followed by a spare preview.
    queue = [2,6,7,1,2,7,3]
    for turn,move in enumerate(ROUTES[-1]):
        before = (frames(r),r.ram(0x311,8),r.ram(0x400,128))
        r.press(BTN_START,gap=12)
        check_plan(r,queue[turn:])
        assert before == (frames(r),r.ram(0x311,8),r.ram(0x400,128))
        r.press(BTN_START,gap=8)
        steer_and_drop(r,*move)
        r.step(0,12)
    assert on_result(r) and r.nes[0x781E] == 1


def check_pending_goal():
    from training_mode import BTN_RIGHT, BTN_B
    # Double Bridge. A premature yellow clear previously advertised
    # a red follow-up on a turn that will never be playable.
    r = start(81)
    for _ in range(180):
        if r.r("P1::state") == 3:
            break
        if not r.r("P1::throw_t") and r.r("P1::po") == 0:
            r.step(BTN_B)
        else:
            r.step(BTN_RIGHT if r.r("P1::px") != 6 else BTN_DOWN)
    assert r.r("P1::state") == 3 and r.r("P1::vcount") == 5
    r.press(BTN_START,gap=8)
    wait_done(r)
    chart = nt(r,NT1)
    check_plan(r,[])
    assert b"DROP 1 STILL RESOLVING" in chart[13*32:14*32]
    assert b"RX: RESUME TO SEE RESULT" in chart[22*32:23*32]
    r.press(BTN_START,gap=135)
    assert on_result(r) and r.nes[0x781E] == 2 and r.nes[0x7817] == 1
    # Lesson 57 clears every germ in either order. Both orders earn full credit.
    for first, last, verdict in ((6,0,1),(0,6,1)):
        r = start(56)
        steer_and_drop(r, first, 0)
        r.step(0,12)
        for _ in range(240):
            if not r.r("P1::vcount"):
                break
            move = BTN_RIGHT if last else BTN_LEFT
            r.step(BTN_DOWN if r.r("P1::px") == last else move)
        assert r.r("P1::state") == 3 and not r.r("P1::vcount")
        frozen = frames(r), r.ram(0x400,128), r.ram(0x6000,0x1800)
        r.press(BTN_START,gap=8)
        wait_done(r)
        chart = nt(r,NT1)
        assert chart[5*32+2:5*32+30] == b"GERMS CLEARED - GOAL PENDING"
        expected = b"NEED  01L"
        assert chart[16*32+2:16*32+30] == b"FIND THE BEAT".ljust(19)+expected
        assert chart[24*32+2:24*32+30] == b"GOAL: GERMS + 3 LINES MIN".ljust(28)
        check_plan(r,[])
        assert b"DROP 2 STILL RESOLVING" in chart[13*32:14*32]
        assert b"RX: RESUME TO SEE RESULT" in chart[22*32:23*32]
        assert (frames(r), r.ram(0x400,128), r.ram(0x6000,0x1800)) == frozen
        r.press(BTN_START,gap=80)
        assert on_result(r) and r.nes[0x781E] == verdict
    print("PASS final clear remains pending through pause on a win and a miss")


def check_pause_strip(r, queue):
    screen = nt(r, NT0)
    pairs = [bytes((0x85+p//3, 0x89+p%3)) for p in queue]
    assert screen[140:148] == bytes((0x26,0x27,0x2a)) + b" ".join(pairs[:2]).ljust(5)
    assert screen[172:180] == b" ".join(pairs[2:]).ljust(8)
    assert screen[971:973] == bytes((0xa0,0xa0))


def check_case_pause():
    import json
    from puzzle_draws import launch
    from puzzle_mode import puzzle_records, solve_active, active_slot_base

    for seed, category, tier in [(1,0,0), (17,14,2), (2427,15,3), (1,10,0)]:
        r = launch(seed,category,tier)
        if category == 10:
            steer_and_drop(r,0,0,stop_at_lock=True)
            for _ in range(8):
                if r.r("P1::state") == 3:
                    break
                r.step()
            assert r.r("P1::state") == 3
        else:
            r.step(0,20)
        def state():
            return (frames(r), r.ram(0x400,128), r.ram(0x6000,0x1800),
                    r.ram(0x200,256), nt(r,NT1))
        frozen = state()
        live = nt(r, NT0)
        par = puzzle_records()[r.nes[0x7815]]["par"]
        queue = r.ram(0x311, par)
        assert live[140:148] == bytes((0xb0,0xb1))*4
        r.step(0 if tier else BTN_START,btn2=BTN_START if tier else 0)
        bottle = r.frame[80:208,96:160].copy()
        assert bottle.max() > 100
        for tick in range(36):
            r.step(BTN_LEFT | BTN_DOWN)
            assert not r.r("pc_view") and r.r("paused")
            assert (r.frame[80:208,96:160] == bottle).all(), (category,tick)
        assert state() == frozen and b"PAUSE" in nt(r,NT0)
        check_pause_strip(r, queue[int(category == 10):])
        r.press(BTN_START,gap=8)
        after = nt(r, NT0)
        for i in (140,172,971):
            assert after[i:i+8] == live[i:i+8]
        assert not r.r("paused") and frames(r) > frozen[0]

    r = launch(1,0)
    r.step(0,2)
    rec = puzzle_records()[0]
    with open("test/puzzle_solutions.json") as f:
        solution = json.load(f)[0]

    def finish(n, grade):
        solve_active(r,0,rec,solution)
        r.step(0,18)
        from puzzle_mode import timed_grade
        grade = timed_grade(r,grade)
        assert r.nes[0x781F] == grade, (n,r.nes[0x781F])
        assert r.nes[active_slot_base(r)+0xC0] == 0x80 | grade
        receipt = f"PAUSE {n:02} -{min(40,2*n):02} EXTRA 00 -00".encode()
        for key in (0,BTN_LEFT,BTN_DOWN):
            if key:
                r.press(key,gap=16)
            card = nt(r,NT0)
            if n:
                assert receipt in card, (n,key,card)
                if key:
                    assert receipt+b" "+b"-DCBA\xf4\xff"[grade:grade+1] in card
            else:
                assert b"PAUSE " not in card

    for n in range(1,22):
        r.press(BTN_START,hold=1,gap=1)
        assert r.r("paused")
        if n == 8:
            state = r.nes.save()
            r.press(BTN_SEL,gap=30)
            assert not r.r("paused")
            finish(0,4)
            r.nes.load(state)
        r.press(BTN_START,hold=1,gap=1)
        if n in (1,2,3,7,8,12,13,17,18,21):
            state = r.nes.save()
            finish(n,5 if n<=2 else 4 if n<=7 else 3 if n<=12 else 2 if n<=17 else 1)
            r.nes.load(state)
    print("PASS visible Puzzle pause, review deductions, saved grades and retry reset")


def check_retry_preview():
    r = start(6)
    r.step(0, 24)
    r.press(BTN_LEFT, hold=1, gap=2)
    assert r.r("P1::px") == 2 and r.frame[80:88,112:128,:3].max() > 60
    second = r.ram(0x210, 8)
    for tick in range(16):
        r.step(BTN_SEL if tick == 0 else 0)
        if r.r("P1::throw_t") == 24:
            break
        preview = r.ram(0x210, 8)
    # The first visible frame after SELECT used to show the abandoned
    # pair in the bottle and the second pair waiting in NEXT.
    assert r.r("P1::throw_t") == 24
    assert r.frame[80:88,96:160,:3].max() < 60
    assert preview == r.ram(0x200, 8) and preview != second
    entering = second.copy()
    entering[::4] = [57,57]
    assert r.ram(0x210, 8) == entering
    r.step(0,5)
    assert r.ram(0x210, 8) == second


def check_solo_space():
    # Join two runs with the bottom of an upright pair. Vary the
    # number of loose halves at the right, including a near miss.
    for variant in ("", "_pastel"):
        game = "build/medschool"+variant
        r = Rom(game+".nes", game+".labels")
        r.start_game(0,0,27,37)
        r.step(0,36)
        initial = r.nes.save()
        for length in (3,5,6,7):
            r.nes.load(initial)
            for i in range(128):
                r.w(0x400+i,7 if i == 127 else 0)
            r.w(r.L["P1::vcount"],1)
            color = r.r("P1::cur_a")
            for x in range(max(0,4-length),max(4,length)):
                if x != 3:
                    r.w(0x400+120+x,color)
            steer_and_drop(r,3,1)
            r.step(0,4)
            assert r.r("P1::lines") == (length >= 4)
            assert r.r("P1::vcount")==1 and r.ram(r.L["P1::score"],3)==[0,0,0]
            page = nt(r,NT0)
            expect = (f" {length} HALVES".encode(),b"    0 PTS") if length >= 4 else (b" "*9,)*2
            assert (page[641:650],page[705:714]) == expect, (variant,length,page[641:650])
    print("PASS solo space cleared on both palettes, short runs and zero points")


def check_solo_points():
    from pause_commentary import pause
    # Complete a single vertical line with a mixture of germs and
    # loose halves. Keep one germ elsewhere so the next pair spawns.
    for count, speed, before, gain in ((0, 0, 14, 0), (1, 0, 255, 1),
                                       (2, 1, 65535, 6), (3, 2, 99, 21),
                                       (3, 2, 0xfffffd, 2), (1, 0, 0xffffff, 0)):
        r = Rom(ROM, LAB)
        r.start_game(0, speed, 27, 37)
        r.step(0, 36)
        for i in range(128):
            r.w(0x400+i, 7 if i == 127 else 0)
        for i in range(3):
            r.w(0x400+107+8*i, r.r("P1::cur_a") + (4 if i < count else 0))
            r.w(r.L["P1::score"]+i, (before >> (8*i)) & 255)
        r.w(r.L["P1::vcount"], count+1)
        for _ in range(60):
            r.step(BTN_DOWN)
            if r.r("P1::state") == 3:
                break
        assert r.r("P1::state") == 3 and r.r("P1::vcount") == 1
        assert int.from_bytes(r.ram(r.L["P1::score"], 3), "little") == before + gain
        expected = (b" 4 HALVES", b"    0 PTS")
        if count:
            noun = "GERM" if count == 1 else "GERMS"
            expected = (f" {count} {noun}".ljust(9).encode(), f"{gain*100:5} PTS".encode())
        r.step(0, 4)
        for phase in ("clear", "resume", "throw"):
            if phase == "resume":
                pause(r)
                wait_done(r)
                pause(r)
                r.step(0, 3)
            if phase == "throw":
                for _ in range(140):
                    r.step()
                    if r.r("P1::throw_t") == 10:
                        break
                assert r.r("P1::throw_t") == 10
            page = nt(r, NT0)
            actual = page[641:650], page[705:714]
            assert actual == expected, (phase, count, before, actual, expected)
        r.step(0, 14)
        page = nt(r, NT0)
        assert page[641:650] == page[705:714] == b" "*9
    print("PASS solo germ awards, carry, saturation, pause and next throw")


def check_solo_clears():
    from emu import setup_combo
    from pause_commentary import pause
    empty = (b" "*9, b" "*9)
    for chain, finish in ((False, False), (True, False), (True, True)):
        r = Rom(ROM, LAB)
        r.start_game(3, 0, 27, 37, chars=(1, 0))
        r.step(0, 36)
        setup_combo(r, 1, 4 if chain else 2, finish=finish)
        changes = []
        tops = set()
        for tick in range(180):
            r.step(BTN_DOWN if r.r("P1::pidx") == 2 else 0)
            # NEXT occupies rows 32..39, even during the victory bounce.
            x, y = r.nes[0x243], r.nes[0x240]+1
            # A finished stage swaps the two-tile preview for a four-tile
            # destination. Both poses must clear that label and the border.
            origin = 216 if r.nes[0x210] == 255 else 208
            assert {x, r.nes[0x247]} == {origin, origin+8}, (tick,x,origin)
            assert 40 <= y <= 56, (x,y)
            tops.add(y)
            page = nt(r, NT0)
            label = page[641:650], page[705:714]
            expected_count = {b" 2 LINES ":b" 6 GERMS", b" 3 LINES ":b" 9 GERMS",
                              b" 4 LINES ":b"12 GERMS"}.get(label[1], b" "*8)
            if label[0] == b"ALL CLEAR":
                # Low speed awards 1+2+4+8+16 plus seven more at 32 each.
                # The combo retires one transfer before the result subtotal.
                gain = b"   \x3b25500" if changes[-1] == label else b" "*9
                assert finish and page[577:586] == gain, (tick,page[577:586])
            else:
                assert page[577:585] == expected_count, (tick,label,page[577:585])
            assert page[163:165] == b"03" and page[259:262] == b"LOW"
            if not changes or changes[-1] != label:
                changes.append(label)
                if label[0] == b" 2X CHAIN" and not finish:
                    pause(r)
                    r.step(0, 36)
                    assert r.r("paused")
                    pause(r)
                    r.step(0, 3)
                    assert nt(r, NT0)[641:650] == label[0]
                    assert nt(r, NT0)[577:585] == expected_count
            if r.r("P1::pidx") == 3 and r.r("P1::throw_t") == 8:
                assert label != empty
        expected = [empty, (b"  COMBO! ", b" 3 LINES " if chain else b" 2 LINES ")]
        if chain:
            expected.append((b" 2X CHAIN", b" 4 LINES "))
        expected.append((b"ALL CLEAR", KEY_START + b"NEXT") if finish else empty)
        assert changes == expected, changes
        assert r.r("P1::vcount") == int(not finish)
        if finish:
            assert len(tops) >= 8, tops
    print("PASS solo double, crossing, chain, pause, expiry and victory bounce")


def capsule_combo():
    from emu import setup_combo
    from pause_commentary import pause
    for variant in ("","_pastel"):
        game = "build/medschool"+variant
        r = Rom(game+".nes",game+".labels")
        r.start_game(3,0,27,37)
        r.step(0,36)
        setup_combo(r,1,4)
        # The two vertical lines and one horizontal share a cell.
        # A fourth line forms when the loose half falls after the cross.
        for pos in range(127):
            r.w(0x400+pos,r.nes[0x400+pos]&3)
        r.w(r.L["P1::vcount"],1)
        seen = []
        for tick in range(180):
            r.step(BTN_DOWN if r.r("P1::pidx")==2 else 0)
            panel = nt(r,NT0)
            lines = panel[705:714]
            count = panel[577:585]
            if lines in (b" 3 LINES ",b" 4 LINES "):
                expected = b"11 CELLS" if lines==b" 3 LINES " else b"15 CELLS"
                assert count==expected,(tick,lines,count)
                if count not in seen:
                    seen.append(count)
                    pause(r)
                    pause(r)
                    r.step(0,3)
                    assert nt(r,NT0)[577:585]==expected
        assert seen==[b"11 CELLS",b"15 CELLS"]
        assert nt(r,NT0)[577:585]==b" "*8
        assert r.ram(0x400,128)==[0]*127+[7]
    print("PASS capsule-only cross and cascade count unique cells through pause")


def check_combo_expiry():
    from emu import setup_combo
    for variant in ("", "_pastel"):
        for count in (0,1,6):
            game = "build/medschool"+variant
            r = Rom(game+".nes",game+".labels")
            r.start_game(3,0,27,37)
            r.step(0,36)
            setup_combo(r,1,2)
            # Keep both runs, replacing selected germs with loose halves.
            for j in range(count,6):
                cell = 0x400 + 107 + 8*(j//2) + j%2
                r.w(cell,r.nes[cell]&3)
            r.w(r.L["P1::vcount"],count+1)
            for _ in range(60):
                r.step(BTN_DOWN)
                if r.r("P1::state")==3:
                    break
            r.step(0,4)
            page = nt(r,NT0)
            assert page[577:585] == (b" 8 CELLS" if count==0 else b" 1 GERM " if count==1 else f" {count} GERMS".encode()), page[577:585]
            assert page[705:714] == b" 2 LINES "
            # Force a blocked spawn after the combo. The count must
            # give up the shared row and never overwrite the reason.
            r.w(0x403,7)
            for _ in range(120):
                r.step()
                if r.r("P1::state")==6:
                    break
            assert r.r("P1::state")==6
            r.step(0,6)
            for _ in range(15):
                r.step()
                assert nt(r,NT0)[577:586] == b" TOP OUT!"
    print("PASS combo germ counts, singular, empty clears and persistent top-out")


def main():
    capsule_combo()
    check_combo_expiry()
    check_resume_input()
    check_solo_points()
    check_solo_space()
    check_solo_clears()
    check_retry_preview()
    check_long_plan()
    check_pending_goal()
    check_case_pause()
    check_coach_chart()
    check_chart_goals()
    check_play_tiles()
    check_preview()
    check_exit()
    check_board_resume()
    for idx, label in ((16, b"EMPTY"), (24, b"1L/DROP"), (25, b"2L/DROP"), (26, b"2X/DROP"), (56, b"PULSE")):
        panel = nt(start(idx), NT0)
        assert panel[18*32+2:18*32+2+len(label)] == label, panel[18*32:19*32]

    for idx, label, move in ((24, "DROPS", (1,1)), (25, "SENDS", (0,2)),
                             (26, "RELAY", (0,0))):
        r = start(idx)
        assert rows(r) == ("LEFT    3", label+" 0/3"), rows(r)
        steer_and_drop(r, *move)
        r.step(0, 8)
        assert rows(r) == ("LEFT    2", label+" 1/3"), rows(r)
        title, rule = {24: (b"NO DEAD DROPS", b"CLEAR ON EVERY DROP"),
                       25: (b"TRIPLE OFFENSE", b"2+ LINES EACH DROP"),
                       26: (b"AFTERSHOCKS", b"2+ WAVES EACH DROP")}[idx]
        frozen = frames(r)
        r.press(BTN_START,gap=8)
        wait_done(r)
        panel = nt(r,NT1)
        assert panel[16*32+2:16*32+30] == title.ljust(19)+(label+" 1/3").encode()
        assert panel[24*32+2:24*32+30] == (b"GOAL: "+rule).ljust(28)
        assert frames(r) == frozen
        r.press(BTN_START,gap=8)
        r.press(BTN_SEL, hold=2, gap=10)
        wait_for_play(r)
        r.step(0, 8)
        assert rows(r) == ("LEFT    3", label+" 0/3"), rows(r)

    for idx, move, first, last in (
        (16,(3,2),"CELLS  11","CELLS  05"),
        (80,(0,1),"NO CLEARS","CLEAR NOW"),
    ):
        r = start(idx)
        assert rows(r) == ("LEFT    2",first)
        steer_and_drop(r,*move)
        r.step(0,10)
        assert rows(r) == ("LEFT    1",last), rows(r)
        assert nt(r,NT0)[22*32+1:22*32+10] == last.encode()
        r.press(BTN_SEL,hold=2,gap=12)
        wait_for_play(r)
        r.step(0,8)
        assert rows(r) == ("LEFT    2",first)

    # The tall opener locks high and starts popping within 100 frames.
    # Rescanning on the pop frame used to cost an extra display frame.
    r = start(79)
    assert rows(r) == ("LEFT    5","CELLS  42")
    begin = frames(r)
    phases = []
    for tick in range(1,101):
        r.step()
        cells = sum(map(bool,r.ram(0x400,128)))
        assert frames(r) == begin+tick, tick
        assert rows(r)[1] == f"CELLS  {cells:02d}", (tick,cells,rows(r))
        if not phases or cells != phases[-1]:
            phases.append(cells)
            if cells == 30:
                assert r.r("P1::state") == 3
                pop = r.nes.save()
    assert phases == [42,44,30] and r.nes[0x7817] == 1
    assert rows(r) == ("LEFT    4","CELLS  30")

    r.nes.load(pop)
    frozen = frames(r)
    r.press(BTN_START,gap=8)
    wait_done(r)
    assert nt(r,NT1)[16*32+2:16*32+30] == b"FINAL SWEEP        CELLS  30"
    assert frames(r) == frozen
    r.press(BTN_START,gap=8)
    r.press(BTN_SEL,hold=2,gap=12)
    wait_for_play(r)
    r.step(0,8)
    assert rows(r)[1] == "CELLS  42"

    # The adjacent yellow tower is outside the neck. Clearing both tall
    # stacks empties its three occupied cells while the last germ remains.
    r = start(14)
    assert nt(r,NT0)[18*32+2:18*32+10] == b"NECK 2X4"
    assert rows(r) == ("LEFT    2", "BLOCKED 3"), rows(r)
    steer_and_drop(r, 2, 2)
    r.step(0, 8)
    assert r.r("P1::score") > 0
    assert r.r("P1::vcount") == 1 and rows(r) == ("LEFT    1", "BLOCKED 0"), rows(r)
    r.press(BTN_SEL, hold=2, gap=10)
    wait_for_play(r)
    r.step(0, 8)
    assert rows(r) == ("LEFT    2", "BLOCKED 3")
    assert r.ram(r.L["P1::score"],3) == [0,0,0]

    # Subtract the actual line count from the line target.
    for x in (0, 6):
        r = start(56)
        assert rows(r) == ("LEFT    2", "NEED  03L")
        steer_and_drop(r, x, 0)
        r.step(0, 8)
        assert rows(r) == ("LEFT    1", "NEED  01L"), rows(r)

    # Follow the two waves before the result card replaces the game.
    r = start(6)
    for _ in range(60):
        if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
            break
        r.step()
    for button in (BTN_A, BTN_A, BTN_LEFT, BTN_LEFT, BTN_LEFT):
        r.press(button, hold=1, gap=1)
    changes = []
    for _ in range(320):
        if on_result(r):
            break
        line = rows(r)[1]
        if not changes or changes[-1] != line:
            changes.append(line)
        r.step(BTN_DOWN)
    assert changes == ["CHAIN 0/2", "CHAIN 1/2", "CHAIN 2/2"], changes
    assert on_result(r) and r.nes[0x781E] == 1

    # At the old byte rollover a retry incorrectly became a fresh S.
    r = start(24)
    r.w(0x781D, 255)
    r.press(BTN_SEL, hold=2, gap=10)
    wait_for_play(r)
    for move in ((1,1), (4,2), (6,1)):
        steer_and_drop(r, *move)
    r.step(0, 12)
    assert on_result(r) and r.nes[0x781F] == 4 and r.nes[0x7829] == 2

    r = start(28)
    steer_and_drop(r, 2, 0)
    r.step(0, 25)
    assert r.r("P1::state") == 4 and rows(r)[0] == "LEFT    0", rows(r)
    for _ in range(350):
        if on_result(r):
            break
        assert r.nes[0x7826] == sum(map(bool,r.ram(0x400,128)))
        r.step()
    assert r.nes[0x781E] == 1

    r = start(18)
    # Sample several tenths, including the zero clamp.
    for target in (22, 82, 144, 242):
        for _ in range(120):
            if frames(r) >= target:
                break
            assert r.r("mode") == 2, (target,frames(r))
            r.step()
        assert frames(r) >= target
        ticks = max(0, 40 - frames(r)//6)
        assert rows(r)[1] == f"TIME {ticks//10}.{ticks%10}S", (frames(r), rows(r))
        if target == 82:
            r.press(BTN_START)
            assert r.r("paused")
            frozen = frames(r)
            r.step(0, 70)
            assert frames(r) == frozen
            r.press(BTN_START)
    print("PASS live locks, retry, volley at zero, timer and pause")


if __name__ == "__main__":
    main()
