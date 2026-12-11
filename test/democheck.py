"""Attract with no copro (copro_ok forced 0): the scripted (capped) demo must reproduce the
recorded input stream (boards on the last demo frame == build/demo_final.txt from tools/mkdemo.py)
and return to the title within 900 frames."""
import sys; sys.path[:0] = ["test", "ref"]
from emu import Rom
r = Rom("build/medschool.nes", "build/medschool.labels")
r.step(0, 5); r.w(r.L["copro_ok"], 0)
for f in range(1300):
    r.step(0)
    if r.r("demo"): break
print("demo started at frame", f, "game_mode", r.r("game_mode"))
final = None
for f in range(3000):
    r.step(0)
    if r.r("demo") == 0: break
    final = (r.ram(0x400, 128), r.ram(0x500, 128))
match = repr(final) == open("build/demo_final.txt").read()
print("demo ended after", f, "frames; boards match recording:", match)
print("back at title:", r.r("mode") == 0)
sys.exit(0 if match and f <= 900 and r.r("mode") == 0 else 1)
