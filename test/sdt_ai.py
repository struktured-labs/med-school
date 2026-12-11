"""Soft-drop-then-tuck AI regression (fast, deterministic; CPU vs CPU on the C-port copro).

Poke P?::k_sdt per side (0 = ride gravity to the tuck, 1 = soft-drop to just above the tuck row,
release DOWN, tuck). NES frame order (gravity, lateral, rotation) since Dec 2026.  Over fixed seeds, the new driver must be
clearly faster per placement and must not tuck less reliably than the old one.  Also checks
EASY never gets the behaviour and that setup_cpu defaults MEDIUM/HARD to 5 (1 | 4).

  .venv/bin/python test/sdt_ai.py
"""
import sys
sys.path[:0] = ["test", "ref"]
import tuck_ai as T
from emu import Rom

T.MAXF = 7000
checks = []
def check(name, ok, info=""):
    checks.append(ok); print(("PASS" if ok else "FAIL") + f"  {name} {info}")

# defaults: MEDIUM/HARD = 5 (bit0 soft-drop tuck + bit2 latency-aware, Dec 10 evening), EASY = 0
for d, want in ((0, 0), (1, 5), (2, 5)):
    r = Rom(T.ROM, T.LAB)
    r.start_game(8, 1, 0x31, 0x77, mode=3, level2=8, speed2=1, boards=0, chars=(0, 0), diff=(d, d))
    got = (r.r("P1::k_sdt"), r.r("P2::k_sdt"))
    check(f"k_sdt default diff={d}", got == (want, want), f"got {got} want {want}")

rows = []
gid = 0
for lv, sp in ((8, 1), (8, 2), (14, 1)):
    for av in (0, 1, 2):
        for flip in (0, 1):
            knobs = (1, 0) if not flip else (0, 1)
            rows.append(T.run((gid, lv, sp, (av, av), (1, 1), knobs, 0x20 + gid * 13 & 255, 0x41 + gid * 7 & 255)))
            gid += 1
S = T.summarize(rows, lambda r: [("old", 0 if r["knobs"][0] == 0 else 1), ("new", 0 if r["knobs"][0] == 1 else 1)])
print({k: {m: v[m] for m in ("pills", "frames_per_placement", "frames_tuck", "tuck_success", "tucks", "exact_placement", "vir_per_min")} for k, v in S.items()})
old, new = S["old"], S["new"]
check("enough tucks to judge", new["tucks"] >= 30 and old["tucks"] >= 30, f"old={old['tucks']} new={new['tucks']}")
check("new AI places faster (frames/placement <= 85% of old)", new["frames_per_placement"] <= 0.85 * old["frames_per_placement"],
      f"{new['frames_per_placement']} vs {old['frames_per_placement']}")
check("tuck placements much faster (<= 50% frames)", new["frames_tuck"] <= 0.5 * old["frames_tuck"],
      f"{new['frames_tuck']} vs {old['frames_tuck']}")
check("tuck success not worse (>= old - 0.02) and >= 0.85", new["tuck_success"] >= old["tuck_success"] - 0.02 and new["tuck_success"] >= 0.85,
      f"{new['tuck_success']} vs {old['tuck_success']}")
check("exact placements not worse", new["exact_placement"] >= old["exact_placement"] - 0.01, f"{new['exact_placement']} vs {old['exact_placement']}")
ok = all(checks); print(f"{sum(checks)}/{len(checks)} sdt checks passed" if ok else "SDT CHECKS FAILED"); sys.exit(0 if ok else 1)
