"""Built-in (no-copro) CPU: CPU vs CPU and VS CPU run on the 6502; check it plays, clears
viruses on both sides and finishes each seeded round."""
import sys, json, random
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
ROM, LAB = "build/medschool.nes", "build/medschool.labels"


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
