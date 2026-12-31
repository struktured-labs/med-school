"""Built-in (no-copro) CPU: CPU vs CPU and VS CPU run on the 6502; check it plays, clears
viruses on both sides and finishes each seeded round."""
import sys, json, random
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
ROM, LAB = "build/medschool.nes", "build/medschool.labels"


def check_row_masks():
    sys.path.insert(0, "tools")
    from gen_puzzles import reachable_locks, is_grounded, can_place
    # Both planners write the same scratch page. Isolate one CPU at a
    # time so the opponent cannot replace its masks before we read them.
    for side in (0,1):
        r = Rom(ROM, LAB)
        r.start_game(0,0,27,37,mode=3,boards=0,nocopro=True)
        p = ("P1::","P2::")[side]
        r.w(r.L[("P2::cpu","P1::cpu")[side]],0)
        # An open spawn, edge blockers, offset roofs and an empty row.
        occupied = [0x81,0x42,0x03,0x60,0,0x05,0x41,0x84,0xC2,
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
        # Compare the complete set of legal landings against the puzzle
        # solver's controller search, including pockets beyond blockers.
        actual = set()
        for i,mask in enumerate(r.ram(0x130,64)):
            y,turn = divmod(i,4)
            for x in range(8):
                if mask & (1 << x):
                    assert can_place(board,x,y,turn), (side,x,y,turn)
                    if is_grounded(board,x,y,turn):
                        actual.add((x,y,turn))
        expected = set(reachable_locks(board))
        assert actual == expected, (side,actual ^ expected)
    print("PASS all row masks and grounded landings on both boards")


def plan_pair(r, a, b, germs):
    sides = ("P1::","P2::")
    for _ in range(80):
        r.step(0)
        if all(r.r(p+"state") == 1 for p in sides):
            break
    for p in sides:
        for key, value in (("vcount",germs),("cur_a",a),("cur_b",b),("pflags",3),("react_t",0)):
            r.w(r.L[p+key],value)
    for _ in range(80):
        r.step(0)
        if all(r.r(p+"ai_have") == 2 for p in sides):
            break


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
        assert r.ram(0x7D00+256*i,128) == r.ram(0x400+256*i,128)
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
            # germ in the unused half of the CPU scratch page.
            for j in (*range(128,136), *range(248,256)):
                r.w(0x7D00+256*i+j,6)
        for _ in range(80):
            r.step(0)
            if all(r.r(p+"state") == 1 for p in sides):
                break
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


check_trigger_rows()
check_flat_pair()
check_edge_scores()
check_delayed_turn(2,1,1)
check_delayed_turn(1,2,3)
check_row_masks()
check_blocked_candidate()
out = []
for gid in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
    rng = random.Random(gid)
    lv = rng.choice([0, 2, 5, 8]); s0, s1 = rng.randrange(256), rng.randrange(1, 256)
    r = Rom(ROM, LAB)
    r.start_game(lv, 1, s0, s1, mode=3, level2=lv, speed2=1, boards=0, nocopro=True)
    v0 = (r.r("P1::vcount"), r.r("P2::vcount")); f = 0; locks = [0, 0]; last = [None, None]
    while r.r("mode") == 2 and f < 20000:
        r.step(0, 1); f += 1
        for i, p in enumerate(("P1", "P2")):
            pi = r.r(p + "::pidx")
            if pi != last[i]: locks[i] += 1; last[i] = pi
        if r.r("P1::state") in (5, 6) or r.r("P2::state") in (5, 6): break
    out.append(dict(gid=gid, lv=lv, frames=f, v0=v0, v1=(r.r("P1::vcount"), r.r("P2::vcount")),
                    locks=locks, st=(r.r("P1::state"), r.r("P2::state"))))
    print(out[-1], flush=True)
    assert 5 in out[-1]["st"], out[-1]
    assert all(end < start for start, end in zip(v0, out[-1]["v1"])), out[-1]
json.dump(out, open("test/results/builtin_cpu.json", "w"), indent=1)
