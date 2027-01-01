"""Built-in (no-copro) CPU: CPU vs CPU and VS CPU run on the 6502; check it plays, clears
viruses on both sides and finishes each seeded round."""
import sys, json, random
sys.path.insert(0, "tools"); sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
ROM, LAB = "build/medschool.nes", "build/medschool.labels"


def check_landings(r, board, side, base=0x130):
    from gen_puzzles import reachable_locks, is_grounded, can_place
    # Compare the complete set of legal landings against the puzzle
    # solver's controller search, including pockets beyond blockers.
    actual = set()
    for i,mask in enumerate(r.ram(base,64)):
        y,turn = divmod(i,4)
        for x in range(8):
            if mask & (1 << x):
                assert can_place(board,x,y,turn), (side,x,y,turn)
                if is_grounded(board,x,y,turn):
                    actual.add((x,y,turn))
    expected = set(reachable_locks(board))
    assert actual == expected, (side,actual ^ expected)


def check_overhangs():
    # Ask for row 15 so the CPU must compute every row, including
    # inaccessible pockets. Compare with the puzzle solver's BFS.
    rng = random.Random(176)
    for side, p in enumerate(("P1::","P2::")):
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=3)
        r.w(r.L[("P2::cpu","P1::cpu")[side]], 0)
        for _ in range(60):
            if r.nes[0x57f0+side]:
                break
            r.step()
        assert r.nes[0x57f0+side]
        initial = r.nes.save()
        for sample in range(32):
            r.nes.load(initial)
            board = [5 if rng.randrange(10) < 1+sample%5 else 0 for _ in range(128)]
            board[3:5] = [0,0]
            for j,cell in enumerate(board):
                r.w(0x400+256*side+j,cell)
            for j,value in enumerate((1,2,2,1,15)):
                r.w(0x5484+512*side+j,value)
            for field,value in (("k_tuck",1),("pflags",0),("react_t",0)):
                r.w(r.L[p+field],value)
            for _ in range(5):
                r.step()
                if r.r(p+"ai_have") == 2:
                    break
            assert r.r(p+"ai_have") == 2 and r.r(p+"ai_ty") == 15
            check_landings(r, board, side)
        # The same mailbox without a tuck must stop at the first
        # blocked cell under either half, or at the floor.
        heights = [1, 16, 13, 6, 11, 4, 9, 16]
        if side:
            heights.reverse()
        for orientation, turn in enumerate((3, 1, 0, 2)):
            width = 1 if turn & 1 else 2
            for col in range(9-width):
                r.nes.load(initial)
                for j in range(128):
                    r.w(0x400+256*side+j, 5 if j//8 >= heights[j%8] else 0)
                for j,value in enumerate((1,col,orientation,255,255)):
                    r.w(0x5484+512*side+j,value)
                r.w(r.L[p+"pflags"],0)
                r.w(r.L[p+"react_t"],0)
                r.step()
                assert r.r(p+"ai_have") == 2
                assert r.r(p+"ai_ty") == min(heights[col:col+width])-1, (side,col,turn)
    print("PASS grounded CPU poses agree with BFS across 64 overhang boards")


def check_row_masks():
    # Both planners write the same scratch page. Isolate one CPU at a
    # time so the opponent cannot replace its masks before we read them.
    for side in (0,1):
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
        p = ("P1::","P2::")[side]
        r.w(r.L[("P2::cpu","P1::cpu")[side]],0)
        # Block the shoulder so the CPU needs the full route search.
        # Keep the spawn open, both edge blockers and the floor channel.
        occupied = [0x83,0x42,0x03,0x60,0,0x05,0x41,0x84,0xC2,
                    0x13,0x45,0xC3,0x27,0xF1,0x55,0xF7]
        if side:
            occupied = [int(f"{v:08b}"[::-1],2) for v in occupied]
        board = [5+(x+y)%3 if row & (1<<x) else 0
                 for y,row in enumerate(occupied) for x in range(8)]
        for j,cell in enumerate(board):
            r.w(0x400+side*256+j,cell)
        for _ in range(90):
            r.step(0)
            if r.r(p+"ai_have") == 2:
                break
        assert r.r(p+"ai_have") == 2 and r.r(p+"py") == 0
        assert r.r(p+"ai_ty") == 15  # the channel reaches the floor
        for y in range(16):
            def empty(x,row):
                return x < 8 and (row < 0 or not board[8*row+x])
            for addr,dx,dy in ((0x100,0,0),(0x110,1,0),(0x120,0,-1)):
                expected = sum(1 << x for x in range(8)
                               if empty(x,y) and empty(x+dx,y+dy))
                assert r.nes[addr+y] == expected, (side,y,addr,expected,r.nes[addr+y])
        check_landings(r, board, side)
    print("PASS all row masks and grounded landings on both boards")


def plan_pair(r, a, b, germs, *, neutral=False, reaction=0, uninterrupted=False):
    sides = ("P1::","P2::")
    for _ in range(80):
        r.step(0)
        if all(r.r(p+"state") == 1 for p in sides):
            break
    for p in sides:
        if neutral:
            for key in ("k_wr","k_wm","k_wg","k_wc","k_tp","k_nz"):
                r.w(r.L[p+key],0)
        for key, value in (("vcount",germs),("cur_a",a),("cur_b",b),("pflags",3),("react_t",reaction)):
            r.w(r.L[p+key],value)
    for tick in range(80):
        before = r.r("ticks")
        r.step(0)
        if uninterrupted:
            assert r.r("ticks") == (before+1)%256, ("simultaneous planning",tick)
        if all(r.r(p+"ai_have") == 2 for p in sides):
            if uninterrupted:
                assert tick+1 == reaction+9, ("handoff",tick+1)
            break


def check_double_choice():
    # An upright or flat double can take two germs at the left wall.
    # Both it and a six-germ attack reach the score cap. A tie used
    # to favor the first candidate, regardless of the extra germs.
    for decoy in ((120,121),(112,120)):
        r = Rom(ROM,LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
        for i in range(2):
            for j in range(128):
                tower = j//8 >= 13 and j%8 in (5+i,6+i)
                r.w(0x400+256*i+j, 6 if tower or j in decoy else 0)
        plan_pair(r,2,2,8)
        for i, side in enumerate(("P1::","P2::")):
            assert r.r(side+"ai_have") == 2 and r.r(side+"ai_ok")
            assert r.r(side+"ai_fin") == 5+i and not r.r(side+"ai_o") & 1
            assert r.nes[0x3AD+10*i] == 255 and r.nes[0x3B0+10*i] == 6
        r.step(0,110)
        for i, side in enumerate(("P1::","P2::")):
            assert r.r(side+"vcount") == 2
            assert [r.nes[0x400+256*i+j] for j in decoy] == [6,6]


def check_double_scores():
    # Score two germs in the shared line, then add a junk-only line
    # through the partner. Its perpendicular clear must still count.
    for vertical in (False, True):
        for cross in (False, True):
            r = Rom(ROM, LAB)
            r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
            board = [0]*128
            if vertical:
                board[112] = board[120] = 6
                if cross:
                    board[97:100] = [2]*3
                    for y in range(13,16):
                        board[8*y+1:8*y+4] = [5,7,5]
            else:
                start = 96 if cross else 120
                board[start:start+2] = [6]*2
                if cross:
                    for y in range(13,16):
                        board[8*y:8*y+4] = [5,7,0,2]
            for i in range(2):
                for j,v in enumerate(board):
                    r.w(0x400+256*i+(j^(7*i)),v)
            plan_pair(r,2,2,sum(v>=5 for v in board),neutral=True)
            # Preserve the per-half heuristic for non-tied placements.
            # The shared line counts once for the actual germ total.
            # Matched neighbors add four, mismatches subtract one.
            neighbors = (3 if cross else 0) if vertical else 4
            expected = 20 + 2*(2*48 + 12) + 12*cross + neighbors
            for i, side in enumerate(("P1::","P2::")):
                assert r.r(side+"ai_have") == 2
                assert r.nes[0x3AD+10*i] == expected, (vertical,cross,i)
                assert r.nes[0x3B0+10*i] == 2
    print("PASS shared double runs, both partner crossings and six-germ attacks")


def check_sealed_targets():
    # Six tempting germs behind a full-height wall, three on the
    # spawn side. Open a passage under the roof for just one CPU.
    # Swap sides to expose any reuse of the opponent's route masks.
    for open_side in (0,1):
        r = Rom(ROM,LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
        for side in (0,1):
            for j in range(128):
                y,x = divmod(j,8)
                cell = 6 if y >= 13 and x in (0,1,5) else 0
                if x == 2 and (side != open_side or not 1 <= y <= 5):
                    cell = 1+2*(y%2)
                r.w(0x400+side*256+(j^(7*side)),cell)
        plan_pair(r,2,2,9,reaction=2)
        players = ("P1::","P2::")
        for side,p in enumerate(players):
            assert r.r(p+"ai_ok"), (side,open_side,r.r(p+"ai_fin"))
        r.step(0,210)
        for side,p in enumerate(players):
            # Require the visible clear as well as a valid plan.
            remaining = {5} if side == open_side else {0,1}
            assert r.r(p+"vcount") == 3*len(remaining)
            for y in range(13,16):
                for col in (0,1,5):
                    cell = r.nes[0x400+side*256+8*y+(col^(7*side))]
                    assert bool(cell & 4) == (col in remaining), (side,col,y)


def check_roof_timing():
    # Both CPUs can finish a search on the same frame. Make the
    # two boards different, with a ceiling block and an open neck.
    from gen_puzzles import reachable_locks
    r = Rom(ROM,LAB)
    r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
    sides = ("P1::", "P2::")
    for _ in range(50):
        if all(r.r(p+"throw_t") == 24 for p in sides):
            break
        r.step()
    start = r.nes.save()
    rng = random.Random(620)
    for sample in range(48):
        r.nes.load(start)
        boards = []
        for side,p in enumerate(sides):
            board = [5+rng.randrange(3) if rng.randrange(12)<1+(sample+side)%6 else 0
                     for _ in range(128)]
            board[3:5] = [0,0]
            board[rng.choice((1,2,5,6))] = 6
            boards.append(board)
            for j,cell in enumerate(board):
                r.w(0x400+256*side+j,cell)
            r.w(r.L[p+"pflags"],3)
            r.w(r.L[p+"react_t"],2)
        # Two reaction ticks, eight evaluation ticks and one route.
        for tick in range(11):
            before = r.r("ticks")
            r.step()
            assert r.r("ticks") != before, (sample,tick)
        for p,board in zip(sides,boards):
            assert r.r(p+"ai_have") == 2 and r.r(p+"ai_ok"), (sample,p)
            goal = tuple(r.r(p+k) for k in ("ai_fin","ai_ty","ai_o"))
            assert goal in reachable_locks(board), (sample,p,goal)
    print("PASS 96 obstructed CPU landings with no missed planning ticks")

    # A one-tick offset puts both roof searches on the same frame.
    # The wall opens at row seven. Later pockets require carrying
    # the right reachable poses across the shared scratch handoff.
    rows = [4]*3 + [6]*4 + [2,10,11,25,31,63,185,187,252]
    for delay in (4,12,15):
        r.nes.load(start)
        boards = []
        for side,p in enumerate(sides):
            board = [5+(x+y)%3 if row & (1<<x) else 0
                     for y,row in enumerate(rows) for x in range(8)]
            if side:
                board = [board[i^7] for i in range(128)]
            boards.append(board)
            for j,cell in enumerate(board):
                r.w(0x400+side*256+j,cell)
            r.w(r.L[p+"throw_t"],24-side)
            r.w(r.L[p+"pflags"],3)
            r.w(r.L[p+"react_t"],delay)
        for tick in range(delay+9):
            before = r.r("ticks")
            r.step()
            assert r.r("ticks") == (before+1)%256, (delay,tick)
        for side,(p,board) in enumerate(zip(sides,boards)):
            assert r.r(p+"ai_have") == 2 and r.r(p+"ai_ok")
            goal = tuple(r.r(p+k) for k in ("ai_fin","ai_ty","ai_o"))
            assert goal in reachable_locks(board), (delay,p,goal)
            check_landings(r,board,p,0x480+256*side)
    print("PASS overlapping CPU throws and both private route tables")


def check_planned_locks(r,expected,case):
    players = ("P1::","P2::")
    targets = {p:tuple(r.r(p+k) for k in ("ai_fin","ai_ty","ai_o")) for p in players}
    locks = {}
    for _ in range(150):
        r.step()
        for p in players:
            if p not in locks and r.r(p+"state") == 2:
                locks[p] = tuple(r.r(p+k) for k in ("px","py","po"))
        if len(locks) == 2:
            break
    assert locks == targets, (case,locks,targets)
    for _ in range(8):
        r.step()
    counts = [r.r(p+"vcount") for p in players]
    assert counts == expected, (case,locks,counts)


def check_divider_deadline():
    # The outside double needs three shifts. Press three arrives on
    # tick nine. A drop onto the divider on that tick wins the race.
    # The inner single stays available on both sides of the deadline.
    r = Rom(ROM, LAB)
    r.start_game(0,2,27,37,mode=3,speed2=2,boards=0,nocopro=True)
    start = r.nes.save()
    # First occupied row, last speed step that fits, first that misses.
    for row, slow, fast in ((1,5,6), (2,28,29), (3,33,34), (4,38,39)):
        for gear,remaining in ((slow,3),(fast,6)):
            r.nes.load(start)
            for side,p in enumerate(("P1::","P2::")):
                for i in range(128):
                    y,x = divmod(i,8)
                    cell = 2+y%2 if x == 5 and y >= row else 0
                    if x in (3,6,7) and y >= 13:
                        cell = 5
                    r.w(0x400+256*side+(i^(7*side)),cell)
                r.w(r.L[p+"speedups"],gear)
            plan_pair(r,1,1,9,reaction=12,uninterrupted=True)
            check_planned_locks(r,[remaining]*2,("divider",row,gear))
    print("PASS both CPUs cross the divider only when three shifts fit")


def check_shaft_entry():
    # A flat approach to column 6 would catch on 7. Turn a tap
    # sooner and descend beside the lip, with either color on top.
    # The outside shafts instead require crossing a full-height
    # divider. The right wall takes five taps, the left takes four.
    for outside,gear,expected in ((False,10,[3,3]),(True,2,[3,3]),
                                  (True,3,[6,3]),(True,7,[6,6])):
        r = Rom(ROM,LAB)
        r.start_game(0,1,27,37,mode=3,boards=0,nocopro=True,speed2=1)
        for side,p in enumerate(("P1::","P2::")):
            for j in range(128):
                y,x = divmod(j,8)
                cell = 0
                if outside:
                    if x == 6 and y:
                        cell = 1+2*(y%2)
                    if x == 2 and y >= 13:
                        cell = 7
                elif (x == 5 and y >= 2) or (x == 7 and y):
                    cell = 1+2*((x+y)%2)
                if x == (7 if outside else 6) and y >= 4:
                    cell = 5+side if y <= 6 else 1+2*(y%2)
                r.w(0x400+side*256+(j^(7 if outside and side else 0)),cell)
            r.w(r.L[p+"speedups"],gear)
            r.w(r.L[p+"k_pace"],0)
        plan_pair(r,1,2,6,reaction=12)
        check_planned_locks(r,expected,(outside,gear))
    print("PASS upright shaft entries and both wall deadlines")


def check_ceiling_timing():
    # Mirrored six-germ clears need three shifts and two turns on row
    # zero. At MED+2 the fifth press on tick 17 just fits. MED+3 gives
    # only 16 ticks. Late reactions and slower hands also cost the clear.
    players = ("P1::","P2::")
    for gear,reaction,pace,left in ((2,12,0,3),(3,12,0,6),(0,19,0,6),
                                    (0,12,1,6),(12,12,0,6)):
        r = Rom(ROM,LAB)
        r.start_game(0,1,27,37,mode=3,boards=0,nocopro=True,speed2=1)
        for side,p in enumerate(players):
            for j in range(128):
                y,x = divmod(j,8)
                cell = 7 if x == 5 and y >= 13 else 0
                if x < 2 and y:
                    cell = 6-(x^side) if y <= 3 else 1+2*(y%2 == 0)
                r.w(0x400+side*256+(j^(7*side)),cell)
            r.w(r.L[p+"speedups"],gear)
            r.w(r.L[p+"k_pace"],pace)
        plan_pair(r,1,2,9,reaction=reaction)
        check_planned_locks(r,[left,left],(gear,reaction,pace))
    print("PASS both CPUs finish ceiling clears within the available taps")


def check_ledge_timing():
    # Both walls offer six germs after three shifts and two turns.
    # At HI+7 the fifth press on tick 17 fits before the row-one
    # lock on tick 18. At HI+8 the same lock comes on tick 16.
    # Lowering the stacks by one row buys back the double.
    for depth, gear, left in ((1,7,3), (1,8,6), (1,14,6), (2,8,3),
                              (2,31,6), (3,21,3), (3,39,6)):
        r = Rom(ROM, LAB)
        r.start_game(0,2,27,37,mode=3,boards=0,nocopro=True,speed2=2)
        for side,p in enumerate(("P1::","P2::")):
            for j in range(128):
                y,x = divmod(j,8)
                cell = 7 if x == 5 and y >= 13 else 0
                if x < 2 and y > depth:
                    # Alternating supports never extend a run of germs.
                    cell = 6-(x^side) if y <= depth+3 else 3-2*((y-depth)%2)
                r.w(0x400+side*256+(j^(7*side)), cell)
            r.w(r.L[p+"speedups"],gear)
            r.w(r.L[p+"k_pace"],0)
        plan_pair(r,1,2,9,reaction=12)
        check_planned_locks(r,[left,left],(depth,gear))
    print("PASS both CPUs downshift to a reachable single when a ledge locks too early")


def check_flat_pair():
    # The same pair must face opposite ways to clear both stacks.
    # An upright drop can only clear one, even in the right column.
    r = Rom(ROM, LAB)
    r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
    for i in range(2):
        for j in range(128):
            y, x = divmod(j, 8)
            cell = 0
            if y >= 13 and x in (1,2):
                cell = x + (4 if y == 15 else 0)
            r.w(0x400+256*i+(j^(7*i)), cell)
    plan_pair(r, 1, 2, 2)
    for i, p in enumerate(("P1::","P2::")):
        assert r.r(p+"ai_have") == 2 and r.r(p+"ai_ok")
        assert (r.r(p+"ai_fin"), r.r(p+"ai_ty"), r.r(p+"ai_o")) == (1+4*i,12,2*i)
        # Both open lanes admit the target pose on every descent row.
        assert r.ram(0x3C0+16*i,13) == [(2*i << 3) | (1+4*i)]*13
    for _ in range(180):
        r.step()
        if not (r.r("P1::vcount") or r.r("P2::vcount")):
            break
    for base in (0x400, 0x500):
        assert not any(r.ram(base,128)), r.ram(base,128)


def check_delayed_turn(a,b,rotation):
    # A ceiling block separates each outer stack from spawn on row
    # zero. Both CPUs must descend flat, then turn toward opposite walls.
    r = Rom(ROM, LAB)
    r.start_game(0, 0, 27, 37, mode=3, boards=0, nocopro=True)
    sides = ("P1::","P2::")
    for i in range(2):
        for j in range(128):
            value = 6 if j in (104,112,120) else 7 if j in (2,97) else 0
            r.w(0x400+256*i+(j^(7*i)), value)
    plan_pair(r, a, b, 5)
    for i,p in enumerate(sides):
        assert r.r(p+"ai_ok") and r.r(p+"ai_ty") == 12
        # The other side must not overwrite this plan in shared scratch.
        assert r.ram(0x3C0+16*i,13) == [3] + [8*rotation+7*i]*12, p
    r.step(0,180)
    for i,p in enumerate(sides):
        assert r.r(p+"vcount") == 2
        assert all(not r.nes[0x400+256*i+8*y+7*i] & 4 for y in range(13,16))


def check_blocked_candidate():
    # A blocked first drop used to leave the previous turn's scratch board
    # in service. Seed a tempting phantom clear and a different real one.
    r = Rom(ROM, LAB)
    r.start_game(0, 0, 27, 37, mode=3, boards=0, nocopro=True)
    sides = ("P1::", "P2::")
    targets = (7, 5)
    for i, col in enumerate(targets):
        for j in range(128):
            germ = j % 8 == col and j // 8 >= 13
            r.w(0x400+256*i+j, 5 if j == 0 else 6 if germ else 0)
            r.w(0x7D00+256*i+j, 6 if j in (98,106,114) else 0)
    for _ in range(80):
        r.step(0)
        if all(r.r(p+"state") == 1 for p in sides):
            break
    for p in sides:
        for key,value in (("cur_a",2),("cur_b",2),("k_nz",0),("pflags",3)):
            r.w(r.L[p+key],value)
    for _ in range(80):
        r.step(0)
        if all(r.r(p+"ai_have") == 2 for p in sides):
            break
    for i,p in enumerate(sides):
        assert r.r(p+"ai_have") == 2
        col = r.r(p+"ai_fin")
        assert col == targets[i] and r.r(p+"ai_o") & 1, (p,col)
        assert r.ram(0x400+256*i,128) == [
            5 if j == 0 else 6 if j%8 == col and j//8 >= 13 else 0 for j in range(128)]
        assert r.ram(0x7D00+256*i,128) == [6 if j in (98,106,114) else 0 for j in range(128)]
    for _ in range(240):
        r.step(0)
        if all(r.r(p+"vcount") == 1 for p in sides):
            break
    for i,p in enumerate(sides):
        assert r.r(p+"vcount") == 1 and r.nes[0x400+256*i] == 5
    print("PASS both CPUs ignore stale clears when column one is blocked")


def check_edge_scores():
    # Each player scans a different scratch page. Pair a scoring
    # clear with a setup or a different edge so a stale pointer or
    # bonus from the previous candidate changes the expected score.
    sides = ("P1::","P2::")
    clear = 3*48 + 12
    positions = (({120,121,122,119}, 15, clear + 4),  # horizontal neighbour
                 ({104,112,120}, 12, clear),
                 ({8,16,24}, 0, clear),
                 ({120,121}, 15, 16 + 4),            # three with a germ
                 ({120}, 15, 6 + 4))                 # two with a germ
    for n in range(len(positions)):
        pair = positions[n], positions[(n+2) % len(positions)]
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
        for i, (cells, _, _) in enumerate(pair):
            # Opposite edges on the two boards. Offset 119 abuts
            # 120 in memory but belongs to a different row.
            for j in range(128):
                r.w(0x400+256*i+(j^(7*i)),6 if j in cells else 0)
            # A stray step past row 15 or above 0 would count another
            # germ outside the bottle. Seed the idle mask after spawn.

        for _ in range(80):
            r.step(0)
            if all(r.r(p+"state") == 1 for p in sides):
                break
        for i in range(2):
            for j in (*range(128,136), *range(248,256)):
                r.w(0x400+256*i+j,6)
        for p in sides:
            for key in ("k_wr","k_wm","k_wg","k_wc","k_tp","k_nz"):
                r.w(r.L[p+key],0)
            for key,value in (("cur_a",2),("cur_b",1),("pflags",3)):
                r.w(r.L[p+key],value)
        for _ in range(80):
            r.step(0)
            if all(r.r(p+"ai_have") == 2 for p in sides):
                break
        for i,p in enumerate(sides):
            cells, row, bonus = pair[i]
            assert r.r(p+"ai_have") == 2 and r.r(p+"ai_ty") == row, (p,cells,r.r(p+"ai_ty"))
            score = r.nes[0x3AD+10*i]
            assert score == 20 + bonus, (p,cells,score)


def check_trigger_rows():
    # Drive the actual mailbox on both ports. The stack below columns
    # 2-3 makes row 13 the first straight landing, distinct from row 15.
    ports = ("P1::", "P2::")
    for trigger, expected in ((7,7), (16,13), (255,13), (15,15)):
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=3)
        for _ in range(60):
            r.step(0)
            if all(r.nes[0x57f0+i] for i in range(2)):
                break
        else:
            raise AssertionError("missing CPU request")
        for i,p in enumerate(ports):
            for cell in range(128):
                r.w(0x400+i*256+cell, 5 if cell==14*8+2 and trigger!=15 else 0)
            for j,value in enumerate((1,2,2,1,trigger)):
                r.w(0x5484+i*512+j,value)
            r.w(r.L[p+"k_tuck"],1)
            r.w(r.L[p+"pflags"],0)
        for _ in range(60):
            r.step(0)
            if all(r.r(p+"ai_have")==2 for p in ports):
                break
        for p in ports:
            plan = tuple(r.r(p+v) for v in ("ai_have","ai_ok","ai_fin","ai_ty"))
            assert plan == (2,1,2,expected), (p,trigger,plan)


def check_late_plan():
    # Equal reaction delays put both searches on the same game tick.
    # A late reaction can move the pair down during the eight scoring ticks.
    r = Rom(ROM, LAB)
    r.start_game(0,2,27,37,mode=3,speed2=2,boards=0,nocopro=True)
    start = r.nes.save()
    for gear,delay,row in ((29,25,2),(34,19,10),(34,25,0),(39,19,10),
                           (39,25,0),(49,19,2),(29,29,1),(39,29,2)):
        for second in (1,2):
            r.nes.load(start)
            for side,p in enumerate(("P1::","P2::")):
                for j in range(128):
                    y,x = divmod(j,8)
                    cell = 1+y%2 if row and y>=row and x==5 else 0
                    if x in (3,6,7) and y>=13:
                        cell = 5
                    r.w(0x400+256*side+(j^(7*side)),cell)
                r.w(r.L[p+"speedups"],gear)
                r.w(r.L[p+"k_pace"],0)
            plan_pair(r,1,second,9,reaction=delay,uninterrupted=True)
            left = 3 if second == 1 and row in (0,10) else 6
            check_planned_locks(r,[left,left],(gear,delay,row,second))
    print("PASS simultaneous late reactions without missing a tick or a landing")


def check_shaft_lips():
    # Uneven columns. A horizontal approach can catch the outside
    # lip before turning, or both lips can close by the second tap.
    r = Rom(ROM,LAB)
    r.start_game(0,2,27,37,mode=3,speed2=2,boards=0,nocopro=True)
    start = r.nes.save()
    for gear,delay,second,tops,port,expected in (
        (29,12,2,(6,4,7,11,5,8,13,3),0,(6,12,3)),
        (29,12,2,(14,2,12,11,8,11,6,3),1,(5,11,3)),
        (29,19,1,(9,10,8,8,13,2,6,12),0,(4,12,1)),
        (34,25,2,(10,4,1,11,5,14,3,8),1,(3,4,3)),
        (39,25,1,(1,4,12,8,8,11,4,12),0,(2,7,0)),
        (49,19,1,(8,5,5,9,12,14,5,11),0,(3,8,0)),
    ):
        r.nes.load(start)
        for side,p in enumerate(("P1::","P2::")):
            for j in range(128):
                y,x = divmod(j,8)
                cell = 5+(2*x+y)%3 if y>=tops[x] else 0
                r.w(0x400+side*256+(j^(7*side)),cell)
            r.w(r.L[p+"speedups"],gear)
            r.w(r.L[p+"k_pace"],0)
        germs = 128-sum(tops)
        plan_pair(r,1,second,germs,reaction=delay,uninterrupted=True)
        side = ("P1::","P2::")[port]
        target = tuple(r.r(side+k) for k in ("ai_fin","ai_ty","ai_o"))
        assert target == expected, (tops,side,target)
        check_planned_locks(r,[germs,germs],tops)
    print("PASS both CPUs enter open shafts and avoid closed approaches")


def check_late_overhang():
    # Build a high stack with a gap below the right lip. Both ports
    # begin scoring below the neck just before the capsule hits.
    from gen_puzzles import reachable_locks, lock_capsule, count_viruses
    board = [0]*120 + [5,6,7,5,6,7,5,6]
    for pill,x,y,o in (
        (4, 7, 14, 3),(3, 7, 12, 3),(3, 6, 10, 0),(5, 6, 9, 1),(2, 4, 14, 2),
        (8, 6, 14, 1),(5, 4, 13, 2),(8, 1, 14, 1),(5, 2, 14, 1),(2, 6, 7, 0),
        (6, 1, 12, 1),(5, 6, 12, 3),(8, 6, 6, 0),(8, 7, 5, 3),(7, 1, 10, 1),
        (6, 6, 5, 2),(4, 3, 12, 0),(4, 3, 11, 1),(1, 1, 8, 1),(1, 3, 9, 3),
        (0, 2, 12, 0),(4, 4, 11, 1),(2, 7, 4, 1),(4, 6, 2, 2),(5, 5, 1, 2),
        (8, 5, 4, 2),(5, 4, 9, 0),(0, 5, 3, 2),(3, 3, 11, 1),(3, 4, 12, 1),
        (3, 3, 9, 2),(3, 4, 8, 3),(1, 4, 6, 1),(6, 1, 6, 3),(8, 1, 4, 2),
        (5, 2, 11, 3),(4, 1, 3, 3),(4, 7, 1, 3),
    ):
        assert (x,y,o) in reachable_locks(board)
        board,_,_ = lock_capsule(board,pill,x,y,o)
    r = Rom(ROM,LAB)
    r.start_game(0,2,27,37,mode=3,speed2=2,boards=0,nocopro=True)
    for _ in range(80):
        if r.r("P1::throw_t") == 24:
            break
        r.step()
    sides = ("P1::","P2::")
    for side,p in enumerate(sides):
        for j,c in enumerate(board):
            if side and c >= 0x30:
                c ^= 0x70
            r.w(0x400+side*256+(j^(7*side)),c)
        for name,value in (("speedups",39),("k_pace",0),("cur_a",1),("cur_b",2),
                           ("vcount",count_viruses(board)),("react_t",29),("pflags",3)):
            r.w(r.L[p+name],value)
    for tick in range(48):
        before = r.r("ticks")
        r.step()
        assert r.r("ticks") == (before+1)%256, ("late overhang",tick)
        if all(r.r(p+"state")==2 for p in sides):
            break
    else:
        raise AssertionError("missed impact")
    print("PASS simultaneous late starts beneath linked overhangs")


check_late_overhang()
check_shaft_lips()
check_trigger_rows()
check_divider_deadline()
check_late_plan()
check_shaft_entry()
check_ceiling_timing()
check_ledge_timing()
check_flat_pair()
check_sealed_targets()
check_roof_timing()
check_double_choice()
check_double_scores()
check_edge_scores()
check_delayed_turn(2,1,1)
check_delayed_turn(1,2,3)
check_row_masks()
check_overhangs()
check_blocked_candidate()
out = []
for gid in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
    rng = random.Random(gid)
    lv = rng.choice([0, 2, 5, 8]); s0, s1 = rng.randrange(256), rng.randrange(1, 256)
    r = Rom(ROM, LAB)
    r.start_game(lv, 1, s0, s1, mode=3, level2=lv, speed2=1, boards=0, nocopro=True)
    v0 = (r.r("P1::vcount"), r.r("P2::vcount")); f = 0; locks = [0, 0]; last = [None, None]
    missed = 0
    while r.r("mode") == 2 and f < 20000:
        tick = r.r("ticks")
        r.step(0, 1); f += 1
        if gid in (0,4) and 30 < f <= 5030 and tick == r.r("ticks"):
            missed += 1
        for i, p in enumerate(("P1", "P2")):
            pi = r.r(p + "::pidx")
            if pi != last[i]: locks[i] += 1; last[i] = pi
        if r.r("P1::state") in (5, 6) or r.r("P2::state") in (5, 6): break
    if gid in (0,4):
        # The simultaneous handoffs on pairs 30 and 17 used to miss
        # a tick on these seeds. Exclude setup, then check every frame.
        assert f >= 5030 and not missed, (gid,f,missed)
        print(f"Level {lv} simultaneous planning: 5000 uninterrupted ticks")
    out.append(dict(gid=gid, lv=lv, frames=f, v0=v0, v1=(r.r("P1::vcount"), r.r("P2::vcount")),
                    locks=locks, st=(r.r("P1::state"), r.r("P2::state"))))
    print(out[-1], flush=True)
    assert 5 in out[-1]["st"], out[-1]
    assert all(end < start for start, end in zip(v0, out[-1]["v1"])), out[-1]
json.dump(out, open("test/results/builtin_cpu.json", "w"), indent=1)
