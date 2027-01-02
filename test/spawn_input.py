#!/usr/bin/env python3
"""Input is NOT accepted during the neck-entry throw (throw lock, OG behaviour), and DAS is 16f initial / 6f repeat."""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_R, BTN_L, BTN_A, BTN_B, BTN_D = 0x01, 0x02, 0x80, 0x40, 0x04

def boot():
    r = Rom(ROM, LAB)
    # 1P, level 11, medium (defaults) 
    r.start_game(11, 1, 0x12, 0x34, mode=0)
    # wait until P1 is in ST_FALL with a throw in progress or just starting
    for _ in range(200):
        if r.r("state") == 1:
            break
        r.step(0)
    return r

def wait_throw():
    r = boot()
    if r.r("throw_t") == 0:
        for _ in range(800):
            r.step(BTN_D)
            if r.r("throw_t") > 0:
                break
    assert r.r("throw_t") > 0, "never saw a throw"
    return r

def landed(r):
    for _ in range(80):
        if r.r("throw_t") == 0 and r.r("state") == 1:
            break
        r.step(0)
    assert r.r("throw_t") == 0

def test_throw_input():
    # Throw lock (Carmelo 2026-12-08, OG behaviour): nothing is accepted while the capsule is thrown
    # into the bottle; it works from the first frame after it lands.
    r = wait_throw()
    t0 = r.r("throw_t")
    for _ in range(6):
        r.step(BTN_A, 1); r.step(0, 1)
    ok_r = r.r("po") == 0 and r.r("px") == 3
    for _ in range(6):
        r.step(BTN_L)
    ok_m = r.r("px") == 3 and r.r("throw_t") > 0
    landed(r)
    r.step(0, 1)
    r.step(BTN_A, 1); r.step(0, 2)
    ok_a = r.r("po") == 3 and r.r("px") == 3 and r.r("py") == 0
    r.step(BTN_L, 1); r.step(0, 2)
    ok_l = r.r("px") == 2 and r.r("po") == 3
    print(f"throw lock: in-flight rotate ignored={ok_r} move ignored={ok_m} (throw_t {t0}); "
          f"after landing rotate ok={ok_a}; move ok={ok_l} (px {r.r('px')}, po {r.r('po')})")
    return ok_r and ok_m and ok_a and ok_l

def test_landing_edges():
    for mode in (2,3):
        r = Rom(ROM, LAB)
        r.start_game(0, 0, 27, 37, mode=mode, level2=0, speed2=0, nocopro=True)
        for _ in range(80):
            if r.r("P1::state") == 1 and r.r("P1::throw_t") == 3:
                break
            r.step()
        assert r.r("P1::throw_t") == r.r("P2::throw_t") == 3
        # A CPU may still have press history from its previous capsule.
        # Human controls must not touch either planner's timers.
        for base in (0x170,0x178):
            for k in range(5):
                r.w(base+k, 1)
        for ticks in (2,1,0):
            tick = r.r("gframe")
            r.step(BTN_L | BTN_A, btn2=BTN_R | BTN_B)
            if mode == 3 and r.r("gframe") == tick:
                # The two planners can span a display frame. The throw
                # must stay locked while the previous upload finishes.
                for port in (1,2):
                    assert r.r(f"P{port}::throw_t") == ticks+1
                    assert r.r(f"P{port}::px") == 3 and not r.r(f"P{port}::po")
                r.step(BTN_L | BTN_A, btn2=BTN_R | BTN_B)
            # In human VS the first frame must always advance the throw.
            assert r.r("gframe") == tick+1, (mode,tick,r.r("gframe"))
            for port in (1,2):
                state = [r.r(f"P{port}::{key}") for key in
                         ("throw_t","px","po","prev","btn","new","dbg_inp","pdas")]
                assert state == [ticks,3,0,0,0,0,0,0], (mode,port,state)
                history = r.ram(0x170+8*(port-1),5)
                assert history == ([1]*5 if mode == 2 else [0,255,255,255,255])
        if mode == 2:
            for frame in (1,2):
                r.step(BTN_L | BTN_A, btn2=BTN_R | BTN_B)
                for port,x,o,keys in ((1,2,3,BTN_L | BTN_A),(2,4,1,BTN_R | BTN_B)):
                    assert r.r(f"P{port}::px") == x and r.r(f"P{port}::po") == o
                    assert r.r(f"P{port}::new") == (keys if frame == 1 else 0)
    print("PASS both landing frames, held rotations and CPU press ages")

def test_cpu_ages():
    # Mixed difficulties give the two CPUs different press and release histories.
    r = Rom(ROM, LAB)
    r.start_game(11,1,17,74,mode=3,level2=11,speed2=1,nocopro=True,
                 chars=(0,1),diff=(1,2))
    masks = (0xff, BTN_L|BTN_R, BTN_A|BTN_B, BTN_D)
    presses = [[0]*4 for _ in range(2)]
    last = [None,None]
    for _ in range(720):
        tick = r.r("gframe")
        r.step()
        if tick == r.r("gframe"):
            continue
        for j, side in enumerate(("P1::","P2::")):
            if r.r(side+"state") != 1 or r.r(side+"throw_t"):
                last[j] = None
                continue
            keys = r.r(side+"dbg_inp")
            timers = r.ram(0x170+8*j,5)
            prev = last[j]
            if prev:
                rising = keys & ~prev[0]
                assert rising.bit_count() <= 1
                if rising:
                    assert prev[1]+1 >= 4+r.r(side+"k_pace")
                for i, mask in enumerate(masks):
                    if rising & mask:
                        presses[j][i] += 1
                        age = 0
                    else:
                        age = min(prev[i+1]+1,255)
                    assert timers[i+1] == age, (side,tick,i,prev,keys,timers)
            assert timers[0] == keys
            last[j] = timers
    assert all(min(counts) > 0 for counts in presses), presses
    print("PASS both CPUs age lateral, rotation and drop inputs independently", presses)


def test_das():
    r = boot()
    # wait until throw ends so we're in the bottle
    for _ in range(80):
        if r.r("throw_t") == 0 and r.r("state") == 1:
            break
        r.step(0)
    assert r.r("state") == 1 and r.r("throw_t") == 0
    # go to left wall so we have room to DAS right
    for _ in range(10):
        r.step(BTN_L)
    r.step(0, 4)
    px = [r.r("px")]
    r.step(BTN_R, 1)
    px.append(r.r("px"))  # first move on the press frame
    # hold Right, record px each frame
    for i in range(40):
        r.step(BTN_R, 1)
        px.append(r.r("px"))
    # first move should be on the press (index 1) or we already moved
    moves = [i for i in range(1, len(px)) if px[i] != px[i-1]]
    gaps = [moves[i] - moves[i-1] for i in range(1, len(moves))]
    # first gap: 16 frames of hold after the initial press-frame move
    # subsequent: 6
    ok_first = bool(moves) and moves[0] <= 1
    ok_das = len(gaps) >= 2 and gaps[0] == 16 and all(g == 6 for g in gaps[1:])
    print(f"DAS: moves at frames {moves[:8]} gaps={gaps[:6]} first_immediate={ok_first} 16/6={ok_das} "
          f"{'OK' if ok_first and ok_das else 'FAIL'}")
    if not (ok_first and ok_das):
        print(f"  px trace {px[:24]}")
    return ok_first and ok_das

def test_arcs():
    # Follow the actual sprite pairs from NEXT to the neck on both pads.
    for mode in (0, 1, 2):
        r = Rom(ROM, LAB)
        r.start_game(3, 1, 31, 57, mode=mode, level2=3, nocopro=True)
        trace = {}
        for _ in range(300):
            r.step(BTN_A | BTN_L, 1, BTN_B | BTN_R)
            t = r.r("throw_t")
            if not t:
                continue
            trace[t] = r.ram(0x200, 16)
            if not mode:
                # The next pair must be readable from the launch frame.
                # Follow it until it reaches its resting position.
                preview = r.ram(0x210,8)
                if t == 24:
                    first = preview
                y = preview[0]
                assert preview[4] == y and preview[3::4] == [192,200]
                assert preview[1::4] == first[1::4]
                assert 47 <= y <= 57
                if t <= 19:
                    assert y == 47
                if t < 24:
                    assert 0 <= prior_y-y <= 2
                prior_y = y
                left,top = trace[t][3],trace[t][0]+1
                if left+16 > 192:
                    assert top+8 < y+1, (t,top,y)
                if left+16 > 184:
                    assert top >= 40, (t,top)
            for i in range(2 if mode else 1):
                prefix = f"P{i+1}::"
                assert r.r(prefix+"px") == 3 and r.r(prefix+"po") == 0
                pair = trace[t][8*i:8*i+8]
                assert pair[0] == pair[4] and pair[7] == pair[3]+8
                if mode:
                    assert pair[3] == 56+128*i, (mode, t, pair)
            if t == 1:
                break
        assert sorted(trace) == list(range(1, 25)), (mode, sorted(trace))
        if not mode:
            xs = [trace[t][3] for t in range(1, 25)]
            assert xs == sorted(xs) and (xs[0], xs[-1]) == (120, 192)
        assert min(pair[0] for pair in trace.values()) == (53 if mode else 30)
    print("OK  All throw frames in solo, VS CPU and two-player play")


def test_bottle_sprites():
    # Distinct poses and colors make reads from the other port visible.
    r = Rom(ROM, LAB)
    r.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0, nocopro=True)
    r.step(0, 40)
    start = r.nes.save()
    for turn in range(4):
        for col in (2, 3, 4, 5):
            for row in (0, 1):
                r.nes.load(start)
                expected = []
                for side, origin in enumerate((32, 160)):
                    x, y = (col, row) if not side else (7-col, 1-row)
                    rot = (turn + side) % 4
                    left, right = (1, 3) if not side else (2, 1)
                    for field, value in (("px", x), ("py", y), ("po", rot),
                                         ("cur_a", left), ("cur_b", right), ("pcnt", 0)):
                        r.w(r.L[f"P{side+1}::{field}"], value)
                    sx, sy = origin + 8*x, 79 + 8*y
                    if rot >= 2:
                        left, right = right, left
                    if rot % 2:
                        top = sy-8
                        expected += [sy, 0x90+left, 0, sx, top, 0x8C+right, 0, sx]
                    else:
                        expected += [sy, 0x84+left, 0, sx, sy, 0x88+right, 0, sx+8]
                r.step()
                assert r.ram(0x200, 16) == expected, (turn, col, row, r.ram(0x200, 16))

    for side in (0,1):
        for mask in range(16):
            r.nes.load(start)
            for bit, cell in enumerate((3,4,11,12)):
                r.w(0x400+256*side+cell, 5 if mask & (1<<bit) else 0)
            seen = set()
            for _ in range(17):
                r.step()
                other = r.ram(0x220 + 8*(1-side), 8)
                assert other[0] == other[4] == 255
                pair = r.ram(0x220 + 8*side, 8)
                seen.add(tuple(pair[::4]))
                for j in (0,1):
                    if pair[j*4] != 255:
                        assert pair[j*4:j*4+4] == [71,0x72,0,56+128*side+8*j]
            lit = (71 if mask & 5 else 255, 71 if mask & 10 else 255)
            assert seen == {(255,255),lit}, (side,mask,seen,lit)
    print("PASS independent neck columns across all 16 masks on both bottles")

    # A simultaneous loss alternates the actual blocked pairs with !!.
    r.nes.load(start)
    for side, pill in enumerate((2, 6), 1):
        r.w(r.L[f"P{side}::state"], 6)
        r.w(r.L[f"P{side}::nxt_id"], pill)
    seen = set()
    for _ in range(33):
        r.step()
        seen.add(tuple(r.ram(0x220, 16)))
    assert seen == {
        (71,0x72,0,56,71,0x72,0,64, 71,0x72,0,184,71,0x72,0,192),
        (71,0x85,0,56,71,0x8B,0,64, 71,0x87,0,184,71,0x89,0,192),
    }, seen
    print("OK  Both shoulders, color order, independent warnings and blocked pairs")


def test_shift_turn_order():
    # x, turn, previous keys, hold age, keys, occupied (row,col),
    # expected (x, turn, hold age). All anchors start on row four.
    cases = [
        (3,0,0,0,BTN_R|BTN_A,[(3,4)],(4,0,0)),   # turn blocked after shift
        (3,0,0,0,BTN_L|BTN_B,[(3,3)],(2,1,0)),   # shift frees the turn
        (6,1,0,0,BTN_A,[(4,7)],(5,0,0)),         # kick off a stack
        (6,1,0,0,BTN_A,[(4,7),(4,5)],(6,1,0)),   # no room to kick
        (7,3,0,0,BTN_B,[],(6,0,0)),              # right wall
        (0,1,0,0,BTN_B,[(4,1)],(0,1,0)),         # no wrap past column zero
        (1,0,BTN_L,15,BTN_L,[(4,0)],(1,0,15)),   # blocked repeat stays ready
        (1,0,BTN_L,15,BTN_L,[],(0,0,10)),
        (1,0,0,0,BTN_L,[(4,0)],(1,0,0)),         # fresh press waits full delay
        (4,0,BTN_R,14,BTN_R|BTN_A,[],(4,3,15)),
        (4,0,BTN_R,15,BTN_R|BTN_A,[],(5,3,10)),
        (3,0,0,0,BTN_A|BTN_B,[],(3,3,0)),
    ]
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37,mode=2,level2=0,speed2=0,nocopro=True)
    r.step(0,40)
    start = r.nes.save()
    # Run every case on both sides against different obstructions.
    for pair in zip(cases, cases[1:]+cases[:1]):
        r.nes.load(start)
        for port, (x,turn,prev,age,_,blocked,_) in enumerate(pair,1):
            for key,value in (("px",x),("py",4),("po",turn),("pcnt",0),("prev",prev),("pdas",age)):
                r.w(r.L[f"P{port}::{key}"],value)
            for row,col in blocked:
                r.w((port+3)*256+8*row+col,5)
        r.step(pair[0][4],btn2=pair[1][4])
        for port,case in enumerate(pair,1):
            actual = tuple(r.r(f"P{port}::{key}") for key in ("px","po","pdas"))
            assert actual == case[-1], (port,case,actual)
    print("PASS independent shift, turn, wall kick and blocked repeat on both pads")


def test_simultaneous_locks():
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37,mode=2,level2=0,speed2=0,nocopro=True)
    r.step(0,40)
    start = r.nes.save()
    # Both bottles lock at once with distinct colours and speed counters.
    # Compare the entire board including the adjacent clear mask.
    cases = [(row,turn) for row in (0,1,15) for turn in range(4)]
    for i, pair in enumerate(zip(cases, cases[5:]+cases[:5])):
        r.nes.load(start)
        expected = []
        for port,(row,turn) in enumerate(pair,1):
            base = (3+port)*256
            col = 0 if port == 1 else 6+(turn&1)
            a,b = port,port+1
            locked,ups = [(9,48),(9,49),(8,7)][(i+port)%3]
            for key,value in (("px",col),("py",row),("po",turn),("pcnt",60),
                              ("locked",locked),("speedups",ups),("cur_a",a),("cur_b",b)):
                r.w(r.L[f"P{port}::{key}"],value)
            pos = 8*row+col
            for cell in range(128):
                r.w(base+cell,0)
            if row < 15:
                r.w(base+pos+8,5)
            board = r.ram(base,256)
            if turn >= 2:
                a,b = b,a
            if turn & 1:
                board[pos] = a
                if row:
                    board[pos] |= 0x10
                    board[pos-8] = b|0x20
            else:
                board[pos:pos+2] = [a|0x40,b|0x30]
            expected.append((board, (2,(locked+1)%10,min(49,ups+(locked==9)),1)))
        r.step(BTN_A|BTN_L,btn2=BTN_B|BTN_R)
        for port,(board,counters) in enumerate(expected,1):
            actual = tuple(r.r(f"P{port}::{key}") for key in ("state","locked","speedups","from_lock"))
            assert actual == counters, (port,pair,actual,counters)
            assert r.ram((3+port)*256,256) == board, (port,pair)
    print("PASS simultaneous locks, clipped halves, link order and speed ceilings")


def test_held_drop():
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37,mode=2,level2=0,speed2=0,nocopro=True)
    for _ in range(80):
        if r.r("P1::state") == 1 and r.r("P1::throw_t") == 2:
            break
        r.step()
    assert r.r("P1::throw_t") == r.r("P2::throw_t") == 2
    start = r.nes.save()
    for straight in (1,2):
        r.nes.load(start)
        # DOWN survives the throw. Face buttons don't interrupt it,
        # but combining DOWN with a shift leaves gravity on its own.
        pads = [BTN_D|BTN_L, BTN_D|BTN_L]
        pads[straight-1] = BTN_D|BTN_A
        row = counter = 0
        for tick in range(10):
            odd = r.r("gframe") & 1
            r.step(pads[0],btn2=pads[1])
            if tick >= 2:
                row += odd
                counter = 0 if odd else counter+1
            for port in (1,2):
                actual = tuple(r.r(f"P{port}::{key}") for key in ("py","pcnt","po"))
                expected = (row,counter,3 if tick>=2 else 0) if port == straight else (0,max(0,tick-1),0)
                assert actual == expected, (port,tick,actual,expected)
    print("PASS held DOWN through both throws, turn and diagonal timing")


def test_gravity_edges():
    # Two different periods on the same frame catch a shared timer,
    # swapped player state and an off-by-one at the speed-up ceiling.
    r = Rom(ROM, LAB)
    r.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0, nocopro=True)
    r.step(0,40)
    start = r.nes.save()
    rates = [(0,0,40), (1,5,15), (2,12,6), (2,48,2), (2,49,1)]
    for left,right in zip(rates, rates[1:]+rates[:1]):
        r.nes.load(start)
        for port,(speed,ups,period) in enumerate((left,right),1):
            for key,value in (("speed",speed),("speedups",ups),("py",1),("pcnt",max(0,period-2))):
                r.w(r.L[f"P{port}::{key}"],value)
        for step in (1,2):
            r.step()
            for port,(_,_,period) in enumerate((left,right),1):
                elapsed = max(0,period-2)+step
                state = tuple(r.nes[r.L[f"P{port}::{k}"]] for k in ("py","pcnt"))
                assert state == (1+elapsed//period, elapsed%period), (port,period,step,state)
    print("OK  Independent gravity boundaries through the last speed-up")


def test_speed_notice():
    from pause_commentary import nt, NT0, pause

    # HI starts at table entry 31. Steps 4 and 5 both take ten
    # frames per row. Step 49 is the final one-frame fall.
    for variant in ("", "_silent"):
        for mode, side in ((0,1), (2,1), (2,2)):
            name = "build/medschool" + variant
            r = Rom(name+".nes", name+".labels")
            r.start_game(0,2,27,37,mode=mode,level2=0,speed2=2)
            r.step(0,42)
            p = f"P{side}::"
            base = 0x300+256*side
            offset = 642 if not mode else (0xA4 if side == 1 else 0xB4)
            for i in range(128):
                r.w(base+i, 5 if i == 127 else 0)
            for k,v in (("py",15), ("pcnt",69), ("locked",9), ("vcount",1)):
                r.w(r.L[p+k],v)
            setup = r.nes.save()
            from medsim import GRAVITY_TABLE, SPEED_BASE
            for speed, ups in ((2,0),(2,4),(2,38),(2,48),(2,49),
                               (0,39),(0,44),(0,45),(0,48),
                               (1,39),(1,44),(1,45),(1,48)):
                r.nes.load(setup)
                r.w(r.L[p+"speed"],speed)
                start = SPEED_BASE[speed]
                period = 1 + GRAVITY_TABLE[start+min(49,ups+1)]
                changed = period != GRAVITY_TABLE[start+ups]+1
                fastest = period == min(GRAVITY_TABLE[start:start+50])+1
                r.w(r.L[p+"speedups"],ups)
                r.step()
                assert r.r(p+"speedups") == min(49,ups+1)
                assert bool(r.r("sfx_q2") & 1) == changed
                for _ in range(40):
                    if r.r(p+"state") == 1 and r.r(p+"throw_t") == 0:
                        break
                    r.step()
                assert r.r(p+"py") == 0
                for t in range(1,period+1):
                    r.step()
                    assert r.r(p+"py") == int(t == period), (ups,t)
                message = b"MAX PACE" if fastest else b"SPEED UP"
                expected = message if changed else b" "*8
                assert nt(r,NT0)[offset:offset+8] == expected
                if mode:
                    other = 0xB4 if side == 1 else 0xA4
                    assert nt(r,NT0)[other:other+8] == b" "*8
                if ups == 0:
                    pause(r)
                    r.step(0,72)
                    pause(r)
                    r.step(0,60-period)
                    assert nt(r,NT0)[offset:offset+8] == expected
                    r.step()
                    assert nt(r,NT0)[offset:offset+8] == b" "*8
    print("PASS speed-up cues and MAX PACE at final gravity changes, pause, cap and Silent")


def test_lock_warnings():
    from pause_commentary import pause, text, wait_done
    # At row one the upright pair can vanish, split, or block the neck.
    # The warning should never appear for just the single lock tick.
    for mode,side in ((0,0),(2,0),(2,1)):
        p = f"P{side+1}::"
        base = 0x400+256*side
        r = Rom(ROM,LAB)
        r.start_game(0,0,27,37,mode=mode,level2=0,speed2=0,nocopro=True)
        for _ in range(100):
            if r.r(p+"state")==1 and not r.r(p+"throw_t"):
                break
            r.step()
        def press(key):
            r.step(0 if side else key,btn2=key if side else 0)
        initial = r.nes.save()
        for run,top in ((2,1),(3,2),(2,2)):
            r.nes.load(initial)
            for j in range(128):
                y,x = divmod(j,8)
                cell = 5 if y<2+run else 6+y%2
                r.w(base+j,cell if x==3 and y>=2 else 0)
            for k,v in (("vcount",14),("cur_a",1),("cur_b",top)):
                r.w(r.L[p+k],v)
            press(BTN_B)
            r.step(0,9)
            ready = r.nes.save()
            seen = set()
            for delay in range(16):
                r.nes.load(ready)
                if delay:
                    r.step(0,delay)
                for _ in range(8):
                    press(BTN_D)
                    if r.r(p+"state")==2:
                        break
                assert (r.r(p+"state"),r.r(p+"py")) == (2,1)
                warn = 0x220+8*side
                assert r.nes[warn] == r.nes[warn+4] == 255, (mode,side,delay)
                if mode and not delay and top==1:
                    before = r.nes.save()
                    pause(r,p2=bool(side))
                    wait_done(r)
                    assert text(r)[12+6*side] == "CHECKING FOR CLEARS", text(r)
                    r.nes.load(before)
                press(0)
                assert r.r(p+"vcount")==14-(run if run+1+(top==1)>=4 else 0)
                assert bool(r.nes[base+3]) == (top==2)
                seen.add(r.nes[warn])
            assert seen == ({255} if top==1 else {71,255}), (mode,side,run,top,seen)
    print("PASS no false neck flash on instant clears, warnings on surviving halves")


def test_shared_taps():
    # Overlapping taps from independent controllers should each move
    # the shared pair once. On a local match only the owner's taps count.
    for mode in (0,1,2):
        r = Rom(ROM,LAB)
        r.start_game(0,0,27,37,mode=mode,level2=0,speed2=0,nocopro=True)
        r.step(0,38)
        start = r.nes.save()
        for port in (0,1):
            for button,dx,turn in ((BTN_A,0,-1),(BTN_B,0,1),(BTN_L,-1,0),(BTN_R,1,0)):
                r.nes.load(start)
                # Tap on the other port while held, swap which port
                # holds, release both, then press on both together.
                sequence = ((1,0),(1,0),(1,1),(1,1),(0,1),(1,1),(0,0),(1,1))
                shared = (1,1,2,2,2,3,3,4)
                owner = ((1,1,1,1,1,2,2,3),(0,0,1,1,1,1,1,2))
                for tick,(a,b) in enumerate(sequence):
                    if port:
                        a,b = b,a
                    r.step(a*button,btn2=b*button)
                    for i in range(2 if mode==2 else 1):
                        presses = owner[port^i][tick] if mode==2 else shared[tick]
                        side = f"P{i+1}::"
                        pose = r.r(side+"px"),r.r(side+"po")
                        expected = min(6,max(0,3+presses*dx)), (presses*turn)%4
                        assert pose == expected, (mode,port,button,tick,side,pose,expected)
    print("PASS alternating shared taps, simultaneous presses and independent 2P controls")


def main():
    test_shared_taps()
    test_lock_warnings()
    test_speed_notice()
    test_landing_edges()
    test_cpu_ages()
    test_shift_turn_order()
    test_gravity_edges()
    test_held_drop()
    test_simultaneous_locks()
    test_bottle_sprites()
    test_arcs()
    ok = test_throw_input() and test_das()
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
