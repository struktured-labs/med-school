#!/usr/bin/env python3
"""Frame strips of the neck entry (1P layout): last frames of the throw + the frames after the
handoff, for a few input scripts. Tooling only (not part of the suite).
  .venv/bin/python test/spawn_strips.py OUTDIR [rom labels]  (writes strip_<scenario>.png)"""
import sys; sys.path[:0] = ["test", "ref"]
from PIL import Image, ImageDraw
from emu import Rom
out = sys.argv[1]; ROMF = sys.argv[2] if len(sys.argv) > 2 else "build/medschool.nes"
LABF = sys.argv[3] if len(sys.argv) > 3 else ROMF.replace(".nes", ".labels")
BTN_R, BTN_L, BTN_A, BTN_B = 0x01, 0x02, 0x80, 0x40
SC = {
 "left3":      ({2: BTN_L, 6: BTN_L, 10: BTN_L}, 0),
 "right4":     ({1: BTN_R, 5: BTN_R, 9: BTN_R, 13: BTN_R}, 0),
 "rotate_then_slide": ({0: BTN_A, 8: BTN_L, 12: BTN_L, 16: BTN_L}, 0),
 "tight_rot_slide": ({0: BTN_A, 8: BTN_L, 12: BTN_L, 16: BTN_L}, 1),
}
def go(name, script, tight):
    r = Rom(ROMF, LABF); r.start_game(11, 1, 0x12, 0x34, mode=0)
    for _ in range(600):
        if r.r("state") == 1 and r.r("throw_t") >= 23: break
        r.step(0)
    if tight:
        for x in range(8):
            if x not in (3, 4): r.w(0x400 + 8 + x, 1 + x % 3)     # row 1 stacked except under the neck
    frames = []; i = 0; end = None
    while True:
        fr = r.step(script.get(i, 0)); t = r.r("throw_t")
        frames.append((i, t, r.r("px"), r.r("po"), fr.copy())); i += 1
        if t == 0 and end is None: end = len(frames) - 1
        if end is not None and len(frames) - 1 >= end + 5: break
    sel = frames[max(0, end - 4):end + 6]
    W, H, S = 150, 84, 4
    cols = 5; rows = (len(sel) + cols - 1) // cols
    img = Image.new("RGB", (cols * W * S // 2 * 1, rows * H * S // 2 + rows * 14), (20, 20, 20))
    d = ImageDraw.Draw(img)
    for k, (i, t, px, po, fr) in enumerate(sel):
        crop = Image.fromarray(fr).crop((88, 28, 88 + W, 28 + H)).resize((W * S // 2, H * S // 2), Image.NEAREST)
        x0 = (k % cols) * (W * S // 2); y0 = (k // cols) * (H * S // 2 + 14)
        img.paste(crop, (x0, y0 + 14))
        d.text((x0 + 3, y0 + 2), f"f{i} thr{t} px{px} po{po}" + (" <HAND-OFF" if i == frames[end][0] else ""), fill=(255, 255, 0))
    img.save(f"{out}/strip_{name}.png"); print("wrote", name, len(sel))
for n, (s, t) in SC.items(): go(n, s, t)
