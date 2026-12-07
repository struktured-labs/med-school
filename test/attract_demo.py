"""Attract demo regression: the scripted (capped) CPU-vs-CPU attract round must play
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

# Re-recorded Dec 2026 (tools/mkdemo.py, seed 5219, capped at 780 logic frames so the title
# returns after ~13 s instead of a full ~7000-frame round).
START_FRAME = 1025
DEMO_LEN = 801           # frames from demo start until back on the title (capped demo, ~13 s)
CHECKPOINTS = [
    ('demo_start', 1025, 'f09f35a563783945', 'f09f35a563783945', 0, 0),
    ('t+60', 1085, 'c2c3b72e80c88cb5', 'c2c3b72e80c88cb5', 22, 3),
    ('t+120', 1145, 'a4d5d23e0fdb071f', 'a4d5d23e0fdb071f', 24, 4),
    ('t+180', 1205, '64577b83c40b62c7', '64577b83c40b62c7', 26, 5),
    ('t+240', 1265, 'ffede6ca4be743ba', 'ffede6ca4be743ba', 30, 6),
    ('t+300', 1325, 'dbbd96d7f031f880', 'dbbd96d7f031f880', 32, 8),
    ('t+360', 1385, '1140d120f6387050', '1140d120f6387050', 34, 9),
    ('t+420', 1445, 'b2d11adbd46efe0d', 'b2d11adbd46efe0d', 36, 10),
    ('t+480', 1505, '642164bcf0bc5ee3', '642164bcf0bc5ee3', 34, 10),
    ('t+540', 1565, '62d340cb6fba75c7', '62d340cb6fba75c7', 30, 10),
    ('t+600', 1625, '4142d64e04c24b9c', '4142d64e04c24b9c', 26, 10),
    ('t+660', 1685, '567bd3009626d5e8', '567bd3009626d5e8', 26, 10),
    ('t+720', 1745, '619d1a9e53967eec', '619d1a9e53967eec', 26, 10),
    ('t+780', 1805, '5d445b98c97202ca', '3c468215c2ab85d0', 29, 10),
]
FINAL = ('3c14dca59219ad0c', 'b6175752a2ebfda1')              # boards on the last demo frame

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
    # cynes leaves some power-on state (open bus) unset, so the title can reach the demo one frame
    # early or late from boot; everything after the demo starts is checked relative to that frame.
    check("demo starts on the recorded frame (+-1 power-on jitter)", started is not None and abs(started - START_FRAME) <= 1,
          f"got {started} want {START_FRAME}")
    shift = started - START_FRAME
    want = {rec[1] + shift: rec for rec in CHECKPOINTS}
    titled = None
    last = None
    topout = False
    for f in range(1, 3000):
        r.step(0)
        absf = started + f
        if r.r("demo") == 0 and r.r("mode") == 0:
            titled = absf
            break
        if r.r("mstate") != 0:
            topout = True
        last = (bhash(r.ram(0x400, 128)), bhash(r.ram(0x500, 128)))
        if absf in want:
            tag, _, h, h2, nz, pidx = want[absf]
            p1 = r.ram(0x400, 128)
            p2 = r.ram(0x500, 128)
            got = bhash(p1)
            check(f"{tag} board", got == h and bhash(p2) == h2,
                  f"hash={got} nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")
            check(f"{tag} nz/pidx", sum(1 for x in p1 if x) == nz and r.r("pidx") == pidx,
                  f"nz={sum(1 for x in p1 if x)} pidx={r.r('pidx')}")

    check("no top-out / round end during the demo", not topout)
    check("demo is short (returns to the title within 900 frames)", titled is not None and titled - started <= 900,
          f"len={None if titled is None else titled - started}")
    check("returns to the title on the recorded frame", titled is not None and titled - started == DEMO_LEN,
          f"got {None if titled is None else titled - started} want {DEMO_LEN}")
    check("final boards match the recording", last == FINAL, f"got {last}")

    ok = all(checks)
    print(f"{sum(checks)}/{len(checks)} attract-demo checks passed" if ok else "ATTRACT DEMO CHECKS FAILED")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
