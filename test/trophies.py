# headless check: VS trophy shelf shows one gold cup per match win (P1 cols 14-15, P2 cols 16-17)
import sys, random
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from vs import Rom, ROM, LAB, Copro
from PIL import Image
import numpy as np
r = Rom(ROM, LAB); r.start_game(6, 1, 0x12, 0x34, mode=3, level2=6, speed2=1)
cop = Copro(r, 0)
def run(n):
    for _ in range(n):
        r.step(0); cop.poll(None)
run(240)
def cups():
    f = np.asarray(r.frame).astype(int)
    out = []
    for x0 in (112, 128):
        row = []
        for y0 in (8, 24):
            blk = f[y0:y0+16, x0:x0+16, :3]
            gold = ((blk[...,0] > 200) & (blk[...,1] > 180) & (blk[...,2] < 200)).sum()
            row.append(1 if gold > 40 else 0)
        out.append(sum(row) if row in ([0,0],[1,0],[1,1]) else -1)
    return out
ok = True
for w1, w2 in ((0,0),(1,0),(0,1),(1,1),(2,0),(0,2),(2,1)):
    r.w(r.L["P1::wins"], w1); r.w(r.L["P2::wins"], w2)
    run(8)
    got = cups(); good = got == [w1, w2]; ok &= good
    print(f"wins {w1}-{w2} -> trophies {got} {chr(79)+chr(75) if good else chr(70)+chr(65)+chr(73)+chr(76)}")
    Image.fromarray(r.frame).save(f"shots/trophy_{w1}{w2}.png")
r.w(r.L["P1::wins"], 0); r.w(r.L["P2::wins"], 0)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
