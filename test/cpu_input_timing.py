"""CPU input timing (Carmelo 2026-12-07: the CPU uses human inputs at human rates).

For every difficulty x style, CPU vs CPU over several seeds (copro C port, LAT 3; plus the
built-in CPU without copro), read each side's per-frame button byte (P?::dbg_inp) and check:
  - any two new presses >= HUM_GAP frames apart (k_pace may only make it slower);
  - same button class (LEFT/RIGHT, A/B, DOWN) re-pressed >= HUM_REP frames apart;
  - at most one new button per frame;
  - no input (press or hold) in the first HUM_REACT frames after a capsule spawns (throw included).
Prints the first-input reaction distribution per difficulty.
  .venv/bin/python test/cpu_input_timing.py [frames_per_game] [seeds]
"""
import sys, statistics as S
sys.path[:0] = ["test", "ref"]
from vs import Rom, ROM, LAB, Copro
HUM_REP, HUM_GAP, HUM_REACT = 4, 2, 12
NAMES = ["GRAD", "MONITR", "PILL", "BANDGE", "PETRI"]; DIFFS = ["EASY", "MED", "HARD"]
FR = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
SEEDS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
CLS = ((0x03, "LR"), (0xC0, "AB"), (0x04, "DN"))
viol = []; react = {d: [] for d in DIFFS}; npress = 0
def run(av, diff, seed, copro):
    global npress
    r = Rom(ROM, LAB)
    kw = dict(mode=3, level2=11, speed2=1, boards=0, chars=(av, (av + seed) % 5), diff=(diff, diff))
    if not copro: kw["nocopro"] = True
    r.start_game(11, 1, 0x10 + seed * 37 & 255, 0x55 + seed * 11 & 255, **kw)
    cop = Copro(r, 3) if copro else None
    st = {s: dict(prev=0, last_any=-99, last=dict(LR=-99, AB=-99, DN=-99), spawn=None, first=None, pst=None) for s in ("P1::", "P2::")}
    for f in range(FR):
        if r.r("mode") != 2: break
        r.step(0)
        if cop: cop.poll(None)
        for P, S_ in st.items():
            stt = r.r(P + "state"); b = r.r(P + "dbg_inp")
            if stt == 1 and S_["pst"] != 1: S_["spawn"] = f; S_["first"] = None
            S_["pst"] = stt
            if stt == 1 and S_["spawn"] is not None:
                if b and S_["first"] is None:
                    S_["first"] = f - S_["spawn"]; react[DIFFS[diff]].append(S_["first"])
                    if S_["first"] < HUM_REACT: viol.append((NAMES[av], DIFFS[diff], seed, "reaction", S_["first"]))
            new = b & ~S_["prev"]
            if new:
                npress += 1
                classes = [n for m, n in CLS if new & m]
                if len(classes) > 1: viol.append((NAMES[av], DIFFS[diff], seed, "two new buttons in one frame", classes))
                if f - S_["last_any"] < HUM_GAP: viol.append((NAMES[av], DIFFS[diff], seed, "gap", f - S_["last_any"]))
                for n in classes:
                    if f - S_["last"][n] < HUM_REP: viol.append((NAMES[av], DIFFS[diff], seed, "repeat " + n, f - S_["last"][n]))
                    S_["last"][n] = f
                S_["last_any"] = f
            S_["prev"] = b
for copro in (True, False):
    for diff in range(3):
        for av in range(5):
            for seed in range(SEEDS):
                run(av, diff, seed, copro)
for d in DIFFS:
    v = react[d]
    if v: print(f"{d}: first input after spawn n={len(v)} min={min(v)} median={S.median(v)} p90={sorted(v)[int(0.9*len(v))]} max={max(v)}")
print("presses checked:", npress, "violations:", len(viol))
for x in viol[:20]: print("  VIOLATION", x)
ok = not viol and npress > 500
print("PASS  CPU input timing within human limits" if ok else "FAIL  CPU input timing")
sys.exit(0 if ok else 1)
