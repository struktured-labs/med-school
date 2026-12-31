"""Boot and soft-drop two horizontal capsules in a fresh solo game."""
import os
from pathlib import Path

from PIL import Image
from emu import Rom

shots = Path(os.environ.get("SMOKE_DIR", "shots"))
shots.mkdir(parents=True, exist_ok=True)
r = Rom("build/medschool.nes", "build/medschool.labels")
r.step(0, 60)
assert r.r("mode") == 0
Image.fromarray(r.frame).save(shots / "smoke_title.png")
r.start_game(5, 1, 0x12, 0x34)
r.step(0, 41)
assert r.r("mode") == 2 and r.r("P1::state") == 1
assert r.r("P1::pidx") == 2 and r.r("P1::py") == 0
opening = r.ram(0x400, 128)
germs = {i:c for i,c in enumerate(opening) if c}
assert len(germs) == r.r("P1::vcount") == 24
assert set(germs.values()) == {5,6,7}
first = r.r("P1::cur_id")
second = r.r("P1::nxt_id")
r.step(0x04, 79)
assert r.r("mode") == 2 and r.r("P1::state") == 1
assert r.r("P1::pidx") == 4 and r.r("P1::vcount") == 24
# The seed puts support at row 6. A continuous DOWN press must carry
# into the next throw. Check the colors and both horizontal links.
expected = opening.copy()
for row,pill in ((5,first),(4,second)):
    expected[row*8+3:row*8+5] = [0x41+pill//3,0x31+pill%3]
assert r.ram(0x400,128) == expected
Image.fromarray(r.frame).save(shots / "smoke_game.png")
print("PASS title, solo spawn, 24 germs, two linked drops and next throw")
