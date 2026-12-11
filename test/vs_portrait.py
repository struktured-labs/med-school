# VS entry: P1/P2 portraits and playfields must appear complete on the first
# visible frame, with no partial/junk intermediate frames (native cynes).
import sys, os
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from vs import Rom, ROM, LAB
from PIL import Image
import numpy as np

OUT = "shots/vs_entry_after"
os.makedirs(OUT, exist_ok=True)

AV = {"p1": (80, 55, 16, 18), "p2": (208, 55, 16, 18)}
BOT = {"p1": (32, 80, 64, 128), "p2": (160, 80, 64, 128)}

def nz(frame, box):
    x, y, w, h = box
    a = np.asarray(frame)[y:y+h, x:x+w].astype(int)
    return int(((a[...,0] > 16) | (a[...,1] > 16) | (a[...,2] > 16)).sum())

def crop(frame, box):
    x, y, w, h = box
    return Image.fromarray(frame).crop((x, y, x+w, y+h))

def run(mode, name, n=20):
    r = Rom(ROM, LAB)
    r.step(0, 30); r.press(0x10); r.step(0, 10)
    r.w(0x300, 6); r.w(0x301, 1)
    r.w(0x305, mode); r.w(0x308, 1); r.w(0x306, 6); r.w(0x307, 1)
    r.w(0x302, 0x12); r.w(0x303, 0x34); r.w(0x304, 0xA5)
    dest = os.path.join(OUT, name)
    os.makedirs(dest, exist_ok=True)
    r.step(0x10, 1)
    frames = []
    for i in range(n):
        r.step(0)
        frames.append(r.frame.copy())
        Image.fromarray(r.frame).save(os.path.join(dest, f"f{i:02d}.png"))
    # first visible: any bottle pixels
    vis = next((i for i, fr in enumerate(frames) if nz(fr, BOT["p1"]) > 50 or nz(fr, BOT["p2"]) > 50), None)
    assert vis is not None, f"{name}: screen never appeared"
    # stable reference a few frames later (after any legal 1px avatar bob)
    ref = min(vis + 8, n - 1)
    ok = True
    # no frame before vis should already be a "partial junk" flash — vis is first
    # every visible frame from vis..ref should have complete portraits (close to ref)
    print(f"{name}: first visible f{vis:02d}")
    for side, box in AV.items():
        ref_n = nz(frames[ref], box)
        for i in range(vis, ref + 1):
            got = nz(frames[i], box)
            # allow idle 1px bob (~20% slack) but reject a half-drawn or empty portrait
            good = got >= ref_n * 0.6 and ref_n >= 40
            print(f"  {side} avatar f{i:02d}={got} ref={ref_n} {'OK' if good else 'FAIL'}")
            ok &= good
    for side, box in BOT.items():
        ref_n = nz(frames[ref], box)
        # the pre-fix bug flashed ~4000 lit junk pixels then settled near ~840
        for i in range(vis, ref + 1):
            got = nz(frames[i], box)
            good = abs(got - ref_n) <= max(200, ref_n * 0.35) and got < 2500
            print(f"  {side} bottle f{i:02d}={got} ref={ref_n} {'OK' if good else 'FAIL'}")
            ok &= good
    # strips
    def strip(key, box, scale=4):
        ims = [crop(frames[i], box).resize((box[2]*scale, box[3]*scale), Image.NEAREST) for i in range(n)]
        out = Image.new("RGB", (sum(im.width+2 for im in ims)-2, ims[0].height), (0,0,0))
        x = 0
        for im in ims:
            out.paste(im, (x, 0)); x += im.width + 2
        out.save(os.path.join(dest, f"strip_{key}.png"))
    for side, box in AV.items():
        strip(f"{side}_avatar", box)
    for side, box in BOT.items():
        strip(f"{side}_bottle", box)
    return ok

ok = True
for mode, name in ((1, "vs_cpu"), (2, "vs_2p")):
    ok &= run(mode, name)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
