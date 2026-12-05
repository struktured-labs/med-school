"""Attract demo regression: the scripted CPU-vs-CPU attract round must play
end to end without desyncing (same start, checkpoints, final boards, and
return to title). Held DOWN carries into the next capsule in the demo too;
this recording still matches after that gate was removed.

  .venv/bin/python test/attract_demo.py
"""
import hashlib, sys
sys.path[:0] = ["test", "ref"]
from emu import Rom

def bhash(b):
    return hashlib.md5(bytes(b)).hexdigest()[:16]

# Recorded against build/medschool.nes on grok/battle-polish (before and after
# removing the attract-demo down_ok gate the captures were bit-identical).
START_FRAME = 1025
ROUND_FRAMES = 594          # frames after demo start until mstate != 0
BACK_TITLE_FRAME = 1821     # absolute frame (from boot) when mode returns to title
# (tag, abs_frame, p1/p2 board hash, p1_board_nz, pidx)
CHECKPOINTS = [
    ("demo_start", 1025, "f09f35a563783945", 0, 0),
    ("t+60",       1085, "248c441d13c41937", 22, 3),
    ("t+120",      1145, "63228c756bb7d456", 24, 4),
    ("t+180",      1205, "5314665141ecdeea", 26, 5),
    ("t+240",      1265, "623ae7e05d149f50", 28, 6),
    ("t+300",      1325, "77b96cb65435be24", 30, 7),
    ("t+360",      1385, "317fa5340ba0695d", 32, 8),
    ("t+420",      1445, "29eae5a24027671b", 34, 9),
    ("t+480",      1505, "b001396a00409e08", 36, 10),
    ("t+540",      1565, "1e213f60168dce8f", 38, 11),
    ("round_over", 1619, "fdead16f71c8c75f", 40, 11),
    ("back_title", 1821, "fdead16f71c8c75f", 40, 11),
]
FINAL = "fdead16f71c8c75f"

def main():
    r = Rom("build/medschool.nes", "build/medschool.labels")
    r.step(0, 5)
    r.w(r.L["copro_ok"], 0)
    checks = []
    def check(name, ok, info=""):
        checks.append(ok)
        print(("PASS" if ok else "FAIL") + f"  {name} {info}")

    started = None
    for f in range(2000):
        r.step(0)
        if r.r("demo"):
            started = f
            break
    check("demo starts", started is not None, f"frame={started}")
    check("demo starts on the recorded frame", started == START_FRAME, f"got {started} want {START_FRAME}")

    want = {fr: rec for rec in CHECKPOINTS for fr in [rec[1]]}
    ended = None
    titled = None
    for f in range(1, 25000):
        r.step(0)
        absf = started + f
        if r.r("mstate") != 0 and ended is None:
            ended = f
        if ended is not None and r.r("mode") == 0 and r.r("demo") == 0 and titled is None:
            titled = absf
        if absf in want:
            tag, _, h, nz, pidx = want[absf]
            p1 = r.ram(0x400, 128)
            p2 = r.ram(0x500, 128)
            got = bhash(p1)
            check(f"{tag} board", got == h and bhash(p2) == h,
                  f"hash={got} nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")
            check(f"{tag} nz/pidx", sum(1 for x in p1 if x) == nz and r.r("pidx") == pidx,
                  f"nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")
        if titled is not None:
            break
        if ended is not None and f - ended > 800:
            break

    check("round ends on the recorded frame (no early top-out / stuck demo)",
          ended == ROUND_FRAMES, f"got {ended} want {ROUND_FRAMES}")
    check("returns to the title",
          titled == BACK_TITLE_FRAME, f"got {titled} want {BACK_TITLE_FRAME}")
    check("final boards match the recording",
          bhash(r.ram(0x400, 128)) == FINAL and bhash(r.ram(0x500, 128)) == FINAL,
          f"p1={bhash(r.ram(0x400, 128))} p2={bhash(r.ram(0x500, 128))}")

    ok = all(checks)
    print(f"{sum(checks)}/{len(checks)} attract-demo checks passed" if ok else "ATTRACT DEMO CHECKS FAILED")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
