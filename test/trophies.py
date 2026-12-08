# headless check: VS trophy shelf shows one gold cup per match win (first to 3, best of 5) (P1 cols 14-15, P2 cols 16-17)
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
        for y0 in (8, 24, 40):
            blk = f[y0:y0+16, x0:x0+16, :3]
            gold = ((blk[...,0] > 200) & (blk[...,1] > 180) & (blk[...,2] < 200)).sum()
            row.append(1 if gold > 40 else 0)
        expected = [[0]*3, [1,0,0], [1,1,0], [1,1,1]]
        out.append(sum(row) if row in expected else -1)
    return out
ok = True
for w1, w2 in ((0,0),(1,0),(0,1),(1,1),(2,0),(0,2),(2,1),(3,0),(0,3),(3,2),(2,3)):
    r.w(r.L["P1::wins"], w1); r.w(r.L["P2::wins"], w2)
    run(8)
    for _ in range(60):          # a capsule thrown from the centre preview can fly over the shelf
        if r.r("P1::throw_t") == 0 and r.r("P2::throw_t") == 0: break
        run(1)
    # The VS trophy shelf is uploaded one nametable row per frame, cycling all 6 rows every 8
    # frames, and an upload shows one frame later. So a poked win count can take up to 9 frames
    # to be fully on screen. Wait for the shelf to settle (up to 12 frames) before judging it.
    for _ in range(12):
        got = cups()
        if got == [w1, w2]: break
        run(1)
    good = got == [w1, w2]; ok &= good
    print(f"wins {w1}-{w2} -> trophies {got} {chr(79)+chr(75) if good else chr(70)+chr(65)+chr(73)+chr(76)}")
    Image.fromarray(r.frame).save(f"shots/trophy_{w1}{w2}.png")
# 2-1 and 3-2 screenshots (best of 5)
r.w(r.L["P1::wins"], 2); r.w(r.L["P2::wins"], 1)
run(8)
Image.fromarray(r.frame).save("shots/trophy_21.png")
r.w(r.L["P1::wins"], 3); r.w(r.L["P2::wins"], 2)
run(8)
Image.fromarray(r.frame).save("shots/trophy_32.png")

# match-over at 3: one more win for P1 from 2-0 should set mstate=2 and wins=3
r.w(r.L["P1::wins"], 2); r.w(r.L["P2::wins"], 0)
r.w(r.L["P2::state"], 6)  # ST_LOSE
for _ in range(8):
    r.step(0)
mo = (r.r("P1::wins") == 3 and r.r("mstate") == 2)
print(f"match-over at 3: wins={r.r('P1::wins')} mstate={r.r('mstate')} {'OK' if mo else 'FAIL'}")
ok = ok and mo

r.w(r.L["P1::wins"], 0); r.w(r.L["P2::wins"], 0)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
