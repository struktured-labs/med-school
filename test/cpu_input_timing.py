"""CPU input timing (Carmelo 2026-12-07: the CPU uses human inputs at human rates).

For every difficulty x style, CPU vs CPU over several seeds (copro C port, LAT 3; plus the
built-in CPU without copro), read each side's per-frame button byte (P?::dbg_inp) and check:
  - any two new presses >= HUM_GAP frames apart (k_pace may only make it slower);
  - same button class (LEFT/RIGHT, A/B, DOWN) re-pressed >= HUM_REP frames apart;
  - at most one new button per frame;
  - no input (press or hold) in the first HUM_REACT frames after a capsule spawns (throw included).
Prints the first-input reaction distribution per difficulty.
  .venv/bin/python test/cpu_input_timing.py [frames_per_game] [seeds] [lats=3] [diffs=0,1,2] [workers=1]
Gaps are frames between consecutive new presses of one side (dbg_inp rising bits). Gaps within one
capsule and gaps straddling two capsules are both asserted >= HUM_GAP (4); histograms are printed.
"""
import sys, statistics as S
sys.path[:0] = ["test", "ref"]
from vs import Rom, ROM, LAB, Copro
HUM_REP, HUM_GAP, HUM_REACT = 4, 4, 12   # HUM_GAP 4: Carmelo 2026-12-07 19:37, any two new presses
NAMES = ["GRAD", "MONITR", "PILL", "BANDGE", "PETRI"]; DIFFS = ["EASY", "MED", "HARD"]
FR = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
SEEDS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
LATS = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [3]
DIFFL = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [0, 1, 2]
WORKERS = int(sys.argv[5]) if len(sys.argv) > 5 else 1
import collections
from multiprocessing import Pool
CLS = ((0x03, "LR"), (0xC0, "AB"), (0x04, "DN"))
viol = []; react = {d: [] for d in DIFFS}; npress = 0
def run(args):
    av, diff, seed, copro, LAT = args
    r = Rom(ROM, LAB)
    kw = dict(mode=3, level2=11, speed2=1, boards=0, chars=(av, (av + seed) % 5), diff=(diff, diff))
    if not copro: kw["nocopro"] = True
    r.start_game(11, 1, 0x10 + seed * 37 & 255, 0x55 + seed * 11 & 255, **kw)
    cop = Copro(r, LAT if copro else 0) if copro else None
    st = {s: dict(prev=0, last_any=-99, last=dict(LR=-99, AB=-99, DN=-99), spawn=None, first=None, pst=None,
                  pill=-99, lpill=-99) for s in ("P1::", "P2::")}
    out = dict(viol=[], react=[], npress=0, gaps=[], mixed=[], within=[], lat=(LAT if copro else "builtin"))
    for f in range(FR):
        if r.r("mode") != 2: break
        r.step(0)
        if cop: cop.poll(None)
        for P, S_ in st.items():
            stt = r.r(P + "state"); b = r.r(P + "dbg_inp")
            if stt == 1 and S_["pst"] != 1: S_["spawn"] = f; S_["first"] = None; S_["pill"] = f
            S_["pst"] = stt
            if stt == 1 and S_["spawn"] is not None:
                if b and S_["first"] is None:
                    S_["first"] = f - S_["spawn"]; out["react"].append((DIFFS[diff], S_["first"]))
                    if S_["first"] < HUM_REACT: out["viol"].append((NAMES[av], DIFFS[diff], seed, "reaction", S_["first"]))
            new = b & ~S_["prev"]
            if new:
                out["npress"] += 1
                classes = [n for m, n in CLS if new & m]
                if len(classes) > 1: out["viol"].append((NAMES[av], DIFFS[diff], seed, "two new buttons in one frame", classes))
                if S_["last_any"] >= 0 and S_["lpill"] == S_["pill"]:
                    g = f - S_["last_any"]; out["gaps"].append(g)
                    prevc = [n for m, n in CLS if S_["prevp"] & m]
                    if set(prevc) != set(classes): out["mixed"].append(g)
                    if g < HUM_GAP: out["viol"].append((NAMES[av], DIFFS[diff], seed, "gap", g))
                elif S_["last_any"] >= 0:
                    g = f - S_["last_any"]
                    out["within"].append(g)                      # gaps straddling two capsules
                    if g < HUM_GAP: out["viol"].append((NAMES[av], DIFFS[diff], seed, "gap across capsules", g))
                for n in classes:
                    if f - S_["last"][n] < HUM_REP: out["viol"].append((NAMES[av], DIFFS[diff], seed, "repeat " + n, f - S_["last"][n]))
                    S_["last"][n] = f
                S_["last_any"] = f; S_["lpill"] = S_["pill"]; S_["prevp"] = new
            S_["prev"] = b
    return out
jobs = [(av, diff, seed, True, lat) for lat in LATS for diff in DIFFL for av in range(5) for seed in range(SEEDS)]
jobs += [(av, diff, seed, False, 0) for diff in DIFFL for av in range(5) for seed in range(SEEDS)]
if WORKERS > 1:
    with Pool(WORKERS) as pool: res = pool.map(run, jobs)
else: res = [run(j) for j in jobs]
viol = [v for o in res for v in o["viol"]]; npress = sum(o["npress"] for o in res)
gaps = [g for o in res for g in o["gaps"]]; mixed = [g for o in res for g in o["mixed"]]
cross = [g for o in res for g in o["within"]]
for d in DIFFS:
    v = [x for dd, x in (y for o in res for y in o["react"]) if dd == d]
    if v: print(f"{d}: first input after spawn n={len(v)} min={min(v)} median={S.median(v)} p90={sorted(v)[int(0.9*len(v))]} max={max(v)}")
def hist(v):
    c = collections.Counter(v); return " ".join(f"{k}:{c[k]}" for k in sorted(c) if k <= 12) + (f"  >12:{sum(n for k, n in c.items() if k > 12)}" if any(k > 12 for k in c) else "")
print(f"presses checked: {npress}  consecutive-press gaps within a capsule: {len(gaps)} (mixed-class {len(mixed)})  straddling capsules: {len(cross)}")
mm = min(mixed) if mixed else "-"
if gaps: print(f"min gap (all classes, within a capsule): {min(gaps)}   mixed-class min: {mm}")
print("gap histogram (all classes):  ", hist(gaps))
print("gap histogram (mixed-class):  ", hist(mixed))
if cross: print(f"cross-capsule gaps: min {min(cross)}, histogram {hist(cross)}")
print("violations:", len(viol))
for x in viol[:20]: print("  VIOLATION", x)
for lat in LATS + ["builtin"]:
    rr = [o for o in res if o["lat"] == lat]
    if not rr: continue
    g = [x for o in rr for x in o["gaps"]]; m = [x for o in rr for x in o["mixed"]]; c = [x for o in rr for x in o["within"]]
    v = [x for o in rr for x in o["viol"]]
    print(f"LAT {lat}: presses {sum(o['npress'] for o in rr)}, gaps within capsule {len(g)} (mixed {len(m)}), "
          f"min gap {min(g) if g else '-'}, mixed min {min(m) if m else '-'}, cross-capsule min {min(c) if c else '-'}, violations {len(v)}")
    print(f"   all-class histogram:   {hist(g)}")
    print(f"   mixed-class histogram: {hist(m)}")
ok = not viol and npress > 500
print("PASS  CPU input timing within human limits" if ok else "FAIL  CPU input timing")
sys.exit(0 if ok else 1)
