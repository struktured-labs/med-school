"""VS CPU game over -> menu keeps MODE = VS CPU, and a d-pad tap that lands in the first
frames of the menu (still in flight from the game) does not flip it back to 1 PLAYER.

  .venv/bin/python test/menu_mode_keep.py
"""
import sys; sys.path[:0] = ["test", "ref"]
from emu import Rom
ROM, LAB = "build/medschool.nes", "build/medschool.labels"
CFG_MODE = 0x305
r = Rom(ROM, LAB)
r.start_game(11, 1, 0x12, 0x34, mode=1, level2=11, speed2=1, nocopro=True)
checks = []
def check(name, ok, info=""):
    checks.append(ok); print(("PASS" if ok else "FAIL") + "  " + name + " " + info)
f = 0
for f in range(20000):          # idle P1 tops out; START through the round/match screens
    b = 0x10 if r.r("mstate") != 0 and f % 40 < 2 else 0
    r.step(b)
    if r.r("mode") == 1: break
check("match over returns to the menu", r.r("mode") == 1, "frame %d" % f)
check("MODE still VS CPU", r.ram(CFG_MODE)[0] == 1, "cfg_mode=%d" % r.ram(CFG_MODE)[0])
r.step(0, 12); r.step(0x02, 2); r.step(0, 4)  # stray LEFT right after the menu appears
check("stray LEFT in the first frames is ignored", r.ram(CFG_MODE)[0] == 1, "cfg_mode=%d" % r.ram(CFG_MODE)[0])
r.step(0, 40); r.step(0x02, 2); r.step(0, 4)  # a deliberate LEFT later still works
check("LEFT after the grace changes MODE", r.ram(CFG_MODE)[0] == 0, "cfg_mode=%d" % r.ram(CFG_MODE)[0])
ok = all(checks)
print("%d/%d menu-mode checks passed" % (sum(checks), len(checks)) if ok else "MENU MODE CHECKS FAILED")
sys.exit(0 if ok else 1)
