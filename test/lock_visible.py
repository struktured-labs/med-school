"""Render regression (Dec 2026, item 7): the capsule is always on screen.

 1. Slides: hold LEFT to the wall, then RIGHT to the other wall (1P, VS P1, VS P2). Every frame
    shows exactly the capsule's 2 cells outside the board RAM (viruses/locked cells masked out),
    its column is the RAM column of the previous frame (constant 1-frame display delay), and it
    never moves backwards or skips a frame.
 2. Locks: the falling capsule is sprites, the locked one is BG tiles uploaded half (1P) / quarter
    (VS) per frame. In the frames after a lock the capsule must not vanish (the sprite pair is held
    until the BG has caught up).

  .venv/bin/python test/lock_visible.py [rom labels]
"""
import sys; sys.path[:0] = ["test", "ref"]
from emu import Rom
ROMF = sys.argv[1] if len(sys.argv) > 1 else "build/medschool.nes"
LABF = sys.argv[2] if len(sys.argv) > 2 else ROMF.replace(".nes", ".labels")
LAYOUTS = (("1P", 0, 12, "P1::", 0x400), ("VS_P1", 2, 4, "P1::", 0x400), ("VS_P2", 2, 20, "P2::", 0x500))
checks = []
def check(name, ok, info=""):
    checks.append(bool(ok)); print(("PASS" if ok else "FAIL") + "  " + name + " " + info)

def extra_cells(r, fr, bx, bbase):
    board = r.ram(bbase, 128); out = []
    for rr in range(16):
        for c in range(8):
            if board[rr * 8 + c]: continue
            if fr[(10 + rr) * 8 + 2:(10 + rr) * 8 + 6, (bx + c) * 8 + 2:(bx + c) * 8 + 6].max() > 60: out.append((rr, c))
    return out

def start(mode, pfx):
    r = Rom(ROMF, LABF); r.start_game(0, 1, 0x12, 0x34, mode=mode, level2=0, speed2=1, nocopro=True)
    for _ in range(400):
        r.step(0)
        if r.r(pfx + "state") == 1 and r.r(pfx + "throw_t") == 0: break
    return r

def step(r, pfx, b):
    return r.step(b) if pfx == "P1::" else r.step(0, btn2=b)

# Clear one half only. The other half must visibly split off even
# when the PPU has not reached its row yet. A vertical at row 8
# straddles two uploads. Test horizontal pairs on the floor too.
for name, mode, bx, pfx, bbase in LAYOUTS[1:]:
    r = start(mode, pfx)
    initial = r.nes.save()
    for turn in (0, 0x80, 0x40):
        phases = set()
        gaps = []
        for delay in range(4):
            r.nes.load(initial)
            step(r, pfx, turn)
            row = 8 if turn else 15
            r.w(r.L[pfx+"py"], row)
            color = r.r(pfx+("cur_b" if r.r(pfx+"po") >= 2 else "cur_a"))
            for i in range(128):
                r.w(bbase+i, 0)
            for col in range(3):
                r.w(bbase+8*row+col, 4+color)
            if turn:
                for y in range(9, 16):
                    r.w(bbase+8*y+3, 5+y%3)
            r.w(bbase+127, 7)
            r.step(0, 6+delay)
            phases.add(r.r("nmi_count") % 4)
            r.w(r.L[pfx+"pcnt"], 69)
            r.step()
            assert r.r(pfx+"state") == 2
            cells = ((3, row), (3, row-1) if turn else (4, row))
            slot = 0x208 if pfx == "P2::" else 0x200
            linked = r.ram(slot,8)
            for tick in range(7):
                frame = r.step()
                assert r.r(pfx+"state") == 3
                if tick < 2:
                    # OAM is queued for the next upload. Keep the
                    # linked pair until this side gets its turn.
                    if tick == 0 and r.r("nmi_count") % 2 != (pfx == "P2::"):
                        assert r.ram(slot,8) == linked
                    else:
                        col, y = cells[1]
                        assert r.nes[slot+1] == 0x98+color
                        assert r.nes[slot+5] == 0x80+r.nes[bbase+8*y+col]
                for half, (col, y) in enumerate(cells):
                    x0, y0 = (bx+col)*8, (10+y)*8
                    if frame[y0:y0+8, x0:x0+8, :3].max() < 60:
                        gaps.append((delay, tick, half))
            assert not r.nes[bbase+8*row+3]
            col, y = cells[1]
            assert r.nes[bbase+8*y+col] in (1, 2, 3)
        check(f"{name} one-half clear turn {turn}", len(phases) == 4 and not gaps, str(gaps))

# A blocked spawn or a junk delivery can occur on the third frame
# of a VS lock, before that bottle's top rows have reached the PPU.
# Sample actual pixels through every phase of the four-frame upload.
for name, mode, bx, pfx, bbase in LAYOUTS[1:]:
    r = start(mode, pfx)
    for row in range(1, 16):
        r.w(bbase+row*8+3, 5+row%3)
    r.step(0, 6)
    initial = r.nes.save()
    side = int(pfx == "P2::")
    for delivery in (False, True):
        for turn in (0, 0x80, 0x40):
            phases = set()
            dark = []
            for delay in range(4):
                r.nes.load(initial)
                if delivery:
                    r.w(0x390+side, 1)
                    r.w(0x392+4*side, 0)
                    r.w(0x39a+4*side, 1)
                step(r, pfx, turn)
                if delay:
                    r.step(0, delay)
                phases.add(r.r("nmi_count") % 4)
                r.w(r.L[pfx+"pcnt"], 69)
                r.step()
                assert r.r(pfx+"state") == 2
                for tick in range(7):
                    frame = r.step()
                    for col in ((3,) if turn else (3, 4)):
                        x = (bx+col)*8
                        if frame[82:86, x+2:x+6, :3].max() < 60:
                            dark.append((delay, tick, col))
                assert r.r(pfx+"state") == (4 if delivery else 6)
            check(f"{name} final lock through {'junk' if delivery else 'top-out'} turn {turn}",
                  len(phases) == 4 and not dark, str(dark))

# The warning flashes behind transparent pixels in the upper half
# unless the occupied column yields to the capsule. The free column
# must keep flashing. Compare the rendered half across both phases.
for name, mode, bx, pfx, bbase in LAYOUTS:
    r = start(mode, pfx)
    initial = r.nes.save()
    warn = 0x228 if pfx == "P2::" else 0x220
    # Offset the throw by half a blink cycle to exercise every
    # overlapping frame with the red marks lit at least once.
    for delay in (0, 8):
        r.nes.load(initial)
        if delay:
            r.step(0,delay)
        r.w(bbase+11,6)
        r.w(bbase+12,6)
        r.w(r.L[pfx+"throw_t"],24)
        pair = 0x208 if pfx == "P2::" else 0x200
        seen = set()
        for _ in range(24):
            step(r,pfx,0)
            y = r.nes[pair]
            marks = (r.nes[warn], r.nes[warn+4])
            if 64 <= y <= 78:
                assert marks == (255,255), (name,y,marks)
            elif y < 64:
                seen.add(marks)
        assert (71,71) in seen
    for col in (3, 4):
        r.nes.load(initial)
        r.w(bbase+11, 6)
        r.w(bbase+12, 6)
        if col == 4:
            step(r, pfx, 1)
        step(r, pfx, 0x80)
        phases = {}
        for _ in range(17):
            blink = r.nes[warn+4*(4-col)] == 71
            x = (bx+col)*8
            pixels = step(r, pfx, 0)[72:80,x:x+8]
            phases[blink] = pixels.tobytes()
        assert len(phases) == 2 and phases[True] == phases[False], (name,col)
        assert r.r(pfx+"py") == 0 and pixels.max() > 60

# Lock upright against a stack at the ceiling. The live upper half
# belongs in the neck only until the lock clips it. During the split
# upload the retained sprite must agree with the single in board RAM.
for name, mode, bx, pfx, bbase in LAYOUTS:
    r = start(mode, pfx)
    slot = 0x208 if pfx == "P2::" else 0x200
    initial = r.nes.save()
    for button in (0x80, 0x40):
        for col in (3, 4):
            r.nes.load(initial)
            for row in range(1, 16):
                r.w(bbase+row*8+col, 5+row%3)
            if col == 4:
                step(r, pfx, 1)
            step(r, pfx, button)
            live = r.ram(slot, 8)
            assert live[4] == 71 and live[7] == (bx+col)*8
            for _ in range(2):
                step(r, pfx, 4)
                if r.r(pfx+"state") != 1:
                    break
            assert r.r(pfx+"state") == 2
            cell = r.nes[bbase+col]
            assert cell == live[1] & 3 and cell != 0
            held = r.ram(slot, 8)
            check(f"{name} clipped lock column {col} turn {button}",
                  held[:4] == [79, 0x80+cell, 0, (bx+col)*8] and held[4] == 255,
                  str(held))

for name, mode, bx, pfx, bbase in LAYOUTS:
    r = start(mode, pfx)
    prev_px = r.r(pfx + "px"); bad_cnt = bad_lag = back = skipped = n = 0
    for direction, btn, frames in (("L", 0x02, 36), ("R", 0x01, 48)):
        last_col = None
        for _ in range(frames):
            fr = step(r, pfx, btn)
            if r.r(pfx + "state") != 1 or r.r(pfx + "throw_t"): break
            ex = extra_cells(r, fr, bx, bbase); n += 1
            if len(ex) != 2: bad_cnt += 1
            else:
                col = min(c for _, c in ex); po = r.r(pfx + "po")
                # sprite is built from the logic of the previous frame (1-frame display delay)
                if col != prev_px: bad_lag += 1
                if last_col is not None and ((direction == "L" and col > last_col) or (direction == "R" and col < last_col)): back += 1
                if last_col is not None and abs(col - last_col) > 1: skipped += 1
                last_col = col
            prev_px = r.r(pfx + "px")
    check(f"{name} slide: capsule drawn on {n}/{n} frames (2 cells, viruses masked)", bad_cnt == 0 and n > 40, f"bad={bad_cnt}")
    check(f"{name} slide: screen column == RAM column one frame earlier", bad_lag == 0, f"bad={bad_lag}")
    check(f"{name} slide: monotonic, no skipped columns", back == 0 and skipped == 0, f"back={back} skipped={skipped}")

for name, mode, bx, pfx, bbase in LAYOUTS:
    r = start(mode, pfx)  # raw lit cells (BG + sprite) around each lock
    prev = None; raw = []; locks = 0; f = 0
    def lit(fr):
        c = 0
        for rr in range(16):
            for cc in range(8):
                if fr[(10 + rr) * 8 + 2:(10 + rr) * 8 + 6, (bx + cc) * 8 + 2:(bx + cc) * 8 + 6].max() > 60: c += 1
        return c
    while locks < 16 and f < 30000 and r.r("mstate") == 0:
        f += 1; st = r.r(pfx + "state"); k = locks % 6
        btn = ([0x02, 0x01, 0x00, 0x02, 0x01, 0x00][k]) | 0x04
        if st != 1 or r.r(pfx + "throw_t"): btn = 0
        fr = step(r, pfx, btn); st2 = r.r(pfx + "state")
        raw.append((st2, lit(fr), prev == 1 and st2 != 1))
        if prev == 1 and st2 != 1: locks += 1
        prev = st2
    gaps = 0; tot = 0
    for i, (s, n, lk) in enumerate(raw):
        if lk and i > 1 and i + 5 < len(raw):
            tot += 1; base = raw[i - 1][1]
            if any(raw[i + j][1] < base and raw[i + j][0] in (0, 2) for j in range(5)): gaps += 1
    check(f"{name}: capsule never vanishes after a lock ({tot} locks)", tot >= 3 and gaps == 0, f"locks with a gap={gaps}")

def lock_clear(r,players,delay):
    """Lock one matching half above a stack that crosses the center."""
    for side in range(players):
        player = f"P{side+1}::"
        for j in range(128):
            y,x = divmod(j,8)
            cell = 0
            if x == 3 and y >= 6:
                cell = 5+side if y <= 8 else 5+2*(y%2)
            r.w(0x400+side*256+j,cell)
        for key,value in (("cur_a",side+1),("cur_b",3),("py",5),
                          ("pcnt",0),("vcount",10)):
            r.w(r.L[player+key],value)
    r.step(0,6+delay)
    for side in range(players):
        r.w(r.L[f"P{side+1}::pcnt"],69)
    r.step()


def check_clear_together():
    from pause_commentary import nt, NT0
    # Lock a flat pair atop three matching germs in rows 6..8.
    # The visible run must flash and disappear as one unit, even
    # when the other player finishes a different clear on that tick.
    for mode,columns in ((0,(12,)), (2,(4,20))):
        r = start(mode,"P1::")
        initial = r.nes.save()
        for delay in range(2*len(columns)):
            r.nes.load(initial)
            lock_clear(r,len(columns),delay)
            pixels = [[] for _ in columns]
            flashes = [[] for _ in columns]
            for tick in range(23):
                r.step()
                page = nt(r,NT0)
                for side,bx in enumerate(columns):
                    tiles = [page[(10+y)*32+bx+3] for y in range(5,9)]
                    # The locking half is briefly a sprite. Compare
                    # actual pixels too so it cannot flash a tick early.
                    x = (bx+3)*8
                    pixels[side].append(r.frame[120:128,x:x+8].tobytes())
                    flash = 0x99+side
                    if flash in tiles:
                        assert tiles == [flash]*4, (side,delay,tick,tiles)
                        flashes[side].append(tick)
                    elif flashes[side]:
                        assert tiles == [0x80]*4, (side,delay,tick,tiles)
                    assert r.r(f"P{side+1}::vcount") == 7
            for frames in pixels:
                assert frames.count(frames[8]) == 16, (mode,delay)
            for ticks in flashes:
                assert len(ticks) == 16 and ticks[-1]-ticks[0] == 15, (mode,delay,ticks)
    print("PASS all four cells flash together for 16 ticks on both boards")


check_clear_together()


def check_dense_triples():
    # One red pair fills the middle of a row and both columns below.
    # Lock on both sides, sweeping the upload and audio phases. Counting
    # logical ticks catches a late frame even if all three lines score.
    r = start(2,"P1::")
    players = ("P1::","P2::")
    for side,player in enumerate(players):
        for i in range(128):
            y,x = divmod(i,8)
            cell = 0
            if y >= 4:
                cell = 2+(x//3+y//3)%2
                if y >= 6:
                    cell += 4
                if x in (3,4):
                    if y <= 6:
                        cell = 0
                    elif y <= 9:
                        cell = 5
                elif y == 6:
                    cell = 5
            r.w(0x400+256*side+i,cell)
        for key,value in (("cur_a",1),("cur_b",1),("py",6),
                          ("pcnt",0),("vcount",78)):
            r.w(r.L[player+key],value)
    initial = r.nes.save()
    for delay in range(16):
        r.nes.load(initial)
        r.step(0,5+delay)
        for player in players:
            r.w(r.L[player+"pcnt"],69)
        for tick in range(7):
            before = r.r("ticks")
            r.step()
            assert r.r("ticks") == (before+1)%256, (delay,tick)
        for side,player in enumerate(players):
            assert r.r(player+"state") == 3 and r.r(player+"lines") == 3
            assert r.r(player+"vcount") == 66
            assert int.from_bytes(r.ram(r.L[player+"score"],3),"little") == 510
            board = r.ram(0x400+256*side,128)
            assert not any(board[48:56])
            assert all(not board[8*y+x] for y in (7,8,9) for x in (3,4))
    print("PASS simultaneous dense triples keep pace and score twelve germs once")


check_dense_triples()


def check_paired_cascades():
    # Complete a horizontal line across six supported triples.
    # Linked pairs and singles fall one row and clear six columns
    # at once. The full stacks stress both scans on the same tick.
    r = Rom(ROMF,LABF)
    r.start_game(0,2,27,37,mode=2,level2=0,speed2=2,nocopro=True)
    r.step(0,36)
    players = ("P1::","P2::")
    for side,p in enumerate(players):
        for i in range(128):
            y,x = divmod(i,8)
            cell = 0
            if y>=13:
                cell = 5+x%2
            elif x not in (3,4) and y>=2:
                if y==12:
                    cell = 7
                else:
                    cell = 1+x%2 if y>=9 else 1+(x+y+1)%2
                    if x in (0,1,6,7):
                        cell |= 0x30 if x%2 else 0x40
            r.w(0x400+side*256+i,cell)
        for name,value in (("cur_a",3),("cur_b",3),("vcount",30),("py",12),("pcnt",0)):
            r.w(r.L[p+name],value)
    ready = r.nes.save()
    for delay in range(10):
        r.nes.load(ready)
        if delay:
            r.step(0,delay)
        for p in players:
            r.w(r.L[p+"pcnt"],69)
        for tick in range(74):
            before = r.r("ticks")
            r.step()
            assert r.r("ticks")== (before+1)%256, ("paired cascade",delay,tick)
            for base in (0x480,0x580):
                if tick in (6,60):
                    assert sum(bool(v) for v in r.ram(base,128)) == (8 if tick==6 else 36)
                if tick in (25,73):
                    assert not any(r.ram(base,128)), ("stale flash",base,tick)
            if tick in (6,60):
                for p in players:
                    count = 6 if tick==6 else 24
                    assert r.r(p+"lines")== (1 if tick==6 else 7)
                    assert r.r(p+"chain_v")==count and r.r(p+"vcount")==30-count
                    points = sum(3 * min(32,1<<i) for i in range(count))
                    assert int.from_bytes(r.ram(r.L[p+"score"],3),"little")==points
    print("PASS paired seven-line cascades keep pace across both waves")


def check_wave_scores():
    # Replay a clear at each point on the doubling curve, with
    # independent carries on the two sides and a near-cap score.
    r = start(2,"P1::")
    ready = r.nes.save()
    for prior in (0,1,2,3,4,5,6,20):
        for removed in (0,1,2,4,5,6,7,8,13,16,21):
            for speed in range(3):
                r.nes.load(ready)
                cases = (("P1::",speed,0xfffb),("P2::",2-speed,0xfffff3))
                for side,(p,rate,initial) in enumerate(cases):
                    for i in range(128):
                        cell = 0 if i<104 else 1+i//8%2 + 4*(i>=128-removed)
                        r.w(0x400+256*side+i,cell)
                    for j in range(3):
                        r.w(r.L[p+"score"]+j,(initial>>(8*j))&255)
                    for name,value in (("state",2),("chain_v",prior),("vcount",removed),("speed",rate)):
                        r.w(r.L[p+name],value)
                r.step()
                for p,rate,initial in cases:
                    expected = initial
                    for i in range(prior,prior+removed):
                        expected = min(0xffffff,expected+(rate+1)*min(32,1<<i))
                    score = int.from_bytes(r.ram(r.L[p+"score"],3),"little")
                    assert score==expected, (p,prior,removed,rate,score,expected)
                    assert r.r(p+"vcount")==0 and r.r(p+"chain_v")==prior+removed
    print("PASS 528 wave awards including carries, saturation and capsule-only runs")


check_paired_cascades()
check_wave_scores()


def check_horizontal_flash():
    # The locking half should start and finish flashing with the
    # other three cells, even when all four occupy one upload half.
    for mode,columns in ((0,(12,)), (2,(4,20))):
        r = start(mode,"P1::")
        initial = r.nes.save()
        for delay in range(2*len(columns)):
            for row in (6,15):
                r.nes.load(initial)
                for side in range(len(columns)):
                    base = 0x400+side*256
                    player = f"P{side+1}::"
                    for j in range(128):
                        y,x = divmod(j,8)
                        cell = 5+side if y == row and x < 3 else 0
                        if (y > row and x == 3) or j == 127:
                            cell = 7 if y%2 else 6
                        r.w(base+j,cell)
                    for key,value in (("cur_a",1+side),("cur_b",3),("py",row),
                                      ("pcnt",0),("vcount",4+15-row)):
                        r.w(r.L[player+key],value)
                r.step(0,6+delay)
                for side in range(len(columns)):
                    r.w(r.L[f"P{side+1}::pcnt"],69)
                samples = [[] for _ in columns]
                y = (10+row)*8
                for tick in range(26):
                    r.step()
                    for side,bx in enumerate(columns):
                        samples[side].append([r.frame[y:y+8,x*8:x*8+8].tobytes()
                                              for x in range(bx,bx+4)])
                for side,frames in enumerate(samples):
                    active = []
                    for tick,tiles in enumerate(frames):
                        if any(a == b for a,b in zip(tiles,frames[10])):
                            assert tiles == frames[10], (mode,side,delay,row,tick)
                            active.append(tick)
                    assert len(active) == 16 and active[-1]-active[0] == 15, active
    print("PASS horizontal clear pixels change together on both halves")


check_horizontal_flash()


def check_frozen_flash():
    from pause_commentary import nt, NT0, pause
    for mode,columns in ((0,(120,)), (2,(56,184))):
        r = start(mode,"P1::")
        initial = r.nes.save()
        for delay in range(2*len(columns)):
            r.nes.load(initial)
            lock_clear(r,len(columns),delay)
            r.step()  # first frame in the clear state

            def display():
                page = nt(r,NT0)
                def digits(y,x,n):
                    start = 32*y+x
                    return page[start:start+n]
                counts = ([digits(3,x,2) for x in (10,26)] if mode else
                          [digits(11,3,2),digits(14,1,7)])
                return counts,[r.frame[120:152,x:x+8].tobytes() for x in columns]

            at_clear = r.nes.save()
            r.step(0,6)
            expected = display()
            assert expected[0][0] == b"07"
            r.nes.load(at_clear)
            pause(r)
            r.step(0,24)
            r.step(0x20)
            r.step(0,8)
            assert r.r("pc_view") == 3
            assert display() == expected, (mode,delay,"frozen",display()[0])
            pause(r)
            for tick in range(4):
                r.step()
                assert display() == expected, (mode,delay,"resume",tick)
    print("PASS both whole flashes in frozen board view and on resume")


check_frozen_flash()


def check_falling_rows():
    from pause_commentary import nt, NT0, pause
    # A moving piece must be drawn once, including when it crosses
    # rows 7/8. Cover staggered drops in both bottles, including
    # an uninterrupted staircase from row 7 to the floor.
    for mode,columns in ((0,(12,)), (2,(4,20))):
        r = start(mode,"P1::")
        initial = r.nes.save()
        for case in range(10):
            for delay in range(2*len(columns)):
                r.nes.load(initial)
                groups = []
                for side,bx in enumerate(columns):
                    base = 0x400+256*side
                    player = f"P{side+1}::"
                    board = [0]*128
                    board[0] = 5
                    if case <= 8:
                        pieces = [[(7+x,x,1+x%3)] for x in range(8)
                                  if case == 8 or x != (case+3*side)%8]
                    else:
                        pieces = [[(7,0,0x41),(7,1,0x32)], [(7,2,2)],
                                  [(7,4,0x22),(8,4,0x13)],
                                  [(6,6,0x21),(7,6,0x12)]]
                    for piece in pieces:
                        before = {}
                        for y,x,cell in piece:
                            board[y*8+x] = cell
                            addr = (10+y)*32+bx+x
                            tile = (0x80,0x90,0x8C,0x88,0x84)[cell>>4] + (cell&3)
                            before[addr] = tile
                        after = {addr+32:tile for addr,tile in before.items()}
                        groups.append((before,after))
                    for j,cell in enumerate(board):
                        r.w(base+j,cell)
                    for field,value in (("state",4),("timer",0),("vcount",1)):
                        r.w(r.L[player+field],value)
                r.step(0,6+delay)
                for side in range(len(columns)):
                    r.w(r.L[f"P{side+1}::timer"],15)
                for tick in range(7):
                    if case == 9 and tick == 1:
                        pause(r)
                        r.step(0,24)
                        pause(r)
                    r.step()
                    page = nt(r,NT0)
                    for before,after in groups:
                        visible = {a:page[a] for a in before.keys()|after.keys() if page[a] != 0x80}
                        allowed = (before,) if tick == 0 else (after,) if tick == 6 else (before,after)
                        assert visible in allowed, (mode,case,delay,tick,allowed,visible)
    print("PASS falling halves and linked pairs across the middle of each bottle")


def check_fall_at_result():
    from pause_commentary import nt, NT0
    from emu import KEY_START
    # A one-shot trophy update and a footer two ticks later can
    # both coincide with this side's pending gravity upload.
    r = start(2,"P1::")
    snap = r.nes.save()
    for side in range(2):
        player, winner = f"P{1+side}::", f"P{2-side}::"
        addr = 17*32+7+16*side
        for prior in (0,2):
            cup = (prior*2+1)*32+14+2*(1-side)
            footer = KEY_START + (b":MENU" if prior else b":NEXT")
            for offset in range(8):
                received, delay = divmod(offset, 4)
                r.nes.load(snap)
                r.w(0x782a+side,received)
                for i in range(128):
                    r.w(0x400+256*side+i,3 if i == 59 else 5 if i == 127 else 0)
                r.w(r.L[player+"state"],4)
                r.w(r.L[player+"timer"],0)
                r.w(r.L[winner+"wins"],prior)
                r.step(0,8+delay)
                r.w(r.L[player+"timer"],15)
                r.w(r.L[winner+"state"],5)
                for tick in range(9):
                    r.step()
                    page = nt(r,NT0)
                    pair = (page[addr],page[addr+32])
                    assert pair in ((0x83,0x80),(0x80,0x83)), (side,prior,delay,tick,pair)
                    if tick >= 2:
                        assert page[cup] == 0xB4
                    if tick >= 3:
                        assert page[27*32+11:27*32+21] == footer
                    if tick >= 5:
                        assert pair == (0x80,0x83), (side,prior,delay,received,tick,pair)
    print("PASS trophies, advancing prompts and a simultaneous falling half")


check_fall_at_result()

check_falling_rows()

# Exercise every address in both tile buffers, including the four
# animation phases, all link directions, and the three flash colors.
def check_tile_conversion():
    r = start(2, "P1::")
    bases = {0:0x80, 1:0x90, 2:0x8C, 3:0x88, 4:0x84}
    cells = [0,5,6,7] + [16*k+c for k in bases for c in (1,2,3)]
    for tick in range(32):
        expected = []
        phase = ((r.r("nmi_count")+1) >> 3) & 3
        germ = (0x94,0x60,0x94,0x64)[phase]
        for side in range(2):
            base = 0x400 + side*256
            p = f"P{side+1}::"
            flash = bool((tick+side) % 2)
            r.w(r.L[p+"state"], 3 if flash else 1)
            r.w(r.L[p+"timer"], 10)
            r.w(r.L[p+"pcnt"], 0)
            for i in range(128):
                cell = cells[(i+tick+side*7) % len(cells)]
                mask = (i + tick//2 + side) % 4
                r.w(base+i, cell)
                r.w(base+128+i, mask)
                tile = (germ if cell & 4 else bases[cell>>4]) + (cell & 3)
                expected.append(0x98+mask if flash and mask else tile)
        r.step()
        assert list(r.ram(0x700, 256)) == expected, (tick,phase)
    print("PASS tile conversion for all rows, links, germ phases and clear masks")


check_tile_conversion()

# ST_CHECK and ST_SPAWN only cover two of the three frames the VS
# upload can take. Check the exact locked cells through the next throw.
def check_throw_handoff(stop):
    from pause_commentary import pause
    r = start(2, "P1::")
    state = r.nes.save()
    phases = set()
    for delay in range(4):
        for row in (7, 15):
            r.nes.load(state)
            r.step(0, delay+1)
            for side in (1,2):
                p = f"P{side}::"
                base = 0x300+256*side
                for i in range(128):
                    r.w(base+i, 5 if i == 120 else 0)
                if row == 7:
                    r.w(base+8*8+3, 6)
                r.w(r.L[p+"vcount"], 1 + (row == 7))
                r.w(r.L[p+"py"], row)
                r.w(r.L[p+"pcnt"], 0)
            r.step(0, 6)
            phase = r.r("nmi_count") % 4
            phases.add(phase)
            for side in (1,2):
                r.w(r.L[f"P{side}::pcnt"], 69)
            for tick in range(7):
                if tick == stop:
                    pause(r, p2=bool(delay % 2))
                    r.step(0,6)
                    assert r.r("paused")
                    pause(r, p2=bool(delay % 2))
                fr = r.step()
                for side, left in ((1,7),(2,23)):
                    p = f"P{side}::"
                    if tick == 0:
                        assert r.r(p+"state") == 2
                    if tick == 2:
                        assert r.r(p+"throw_t") == 24
                    for col in (left,left+1):
                        y, x = (10+row)*8, col*8
                        assert fr[y+2:y+6,x+2:x+6].max() > 60, (side,phase,row,col,tick)
    assert phases == set(range(4))
    print("PASS both locked pairs visible through next VS throw on every upload phase")


for stop in (None, 1, 2, 3):
    check_throw_handoff(stop)

# Distinct tiles at every source address catch crossed players, swapped
# halves and off-by-one loads. Check all rows after each individual NMI.
for mode, columns in ((0, (12,)), (2, (4, 20))):
    r = start(mode, "P1::")
    r.step(0, 12)
    def read_boards():
        nt = bytes(r.nes.save())[9186:10146]
        return bytearray(nt[row * 32 + col + dx]
                         for col in columns for row in range(10, 26) for dx in range(8))

    expected = read_boards()
    for tick in range(4 * len(columns)):
        phase = r.r("nmi_count") % (2 * len(columns))
        start_cell = 128 * (phase % len(columns)) + 64 * (phase // len(columns))
        tiles = bytes((i + tick * 17) % 256 for i in range(len(expected)))
        for i, tile in enumerate(tiles):
            r.w(0x700 + i, tile)
        section = slice(start_cell, start_cell + 64)
        expected[section] = tiles[section]
        r.step()
        check(f"{len(columns)}P board upload frame {tick} phase {phase}", read_boards() == expected)

# A VS round can end while the other capsule is falling or still
# on its throw arc. Watch through the first throw of the next round.
for side in (1, 2):
    for flying in (False, True):
        r = Rom(ROMF, LABF)
        r.start_game(0, 0, 27, 37, mode=2, level2=0)
        r.step(0, 14 if flying else 50)
        player = f"P{side}::"
        assert bool(r.r(player+"throw_t")) == flying and r.r(player+"state") == 1
        r.w(r.L[f"P{3-side}::state"], 5)  # opposite bottle just cleared
        r.step(0, 16)
        assert r.r("mstate") == 1
        bx = 4 if side == 1 else 20
        base = 0x400 if side == 1 else 0x500
        preview = 0x210 + 8*(side-1)
        for tick in range(24):
            r.step(16 if tick == 0 else 0)
            if r.r("round_no") == 2 and r.r(player+"state") == 1:
                break
            before = r.ram(preview, 8)
        assert r.r("round_no") == 2 and r.r(player+"throw_t") == 24
        # First visible throw starts exactly at the old NEXT position.
        thrown = r.ram(0x200+8*(side-1), 8)
        assert thrown[0] == 55 and thrown[3] == 8*(bx+3)
        check(f"VS P{side} previous throw={flying} opens with correct NEXT", before == thrown,
              f"{before} -> {thrown}")
        check(f"VS P{side} previous throw={flying} no ghost at spawn",
              not extra_cells(r, r.frame, bx, base))

ok = all(checks)
print("%d/%d lock/slide render checks passed" % (sum(checks), len(checks)) if ok else "LOCK/SLIDE RENDER CHECKS FAILED")
sys.exit(0 if ok else 1)
