"""AI soft-drop-then-tuck A/B (CPU vs CPU on the C-port copro, latency LAT frames).

The ROM knob P?::k_sdt (bit0; set by setup_cpu: 1 on MEDIUM/HARD) is poked per side after the game
starts, so one ROM plays "new AI" against "old AI" (k_sdt=0 is bit-identical to the pre-change
driver).  Per side we record: match / round wins, frames per placement (throw end -> lock),
tuck attempts and exact tucks (the copro DONE answer asked for a tuck; the capsule landed
exactly where it said), plain exact placements, viruses cleared per minute, top-outs.

  tuck_ai.py ref|h2h N [workers]     env: LAT (3) DIFFS (1,2) LVS ("8,14") SPS ("0,1,2") ROMF LABF OUT
    ref : subject (avatar a, diff d, knob 0/1) vs a fixed reference (GRAD, MEDIUM, knob 0)
    h2h : same avatar + difficulty both sides, one side knob 1, the other knob 0
"""
import sys, os, json, random, time
from multiprocessing import Pool
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom
import vs
from vs import Copro, expected_cells

ROM = os.environ.get("ROMF", "build/medschool.nes"); LAB = os.environ.get("LABF", "build/medschool.labels")
vs.LAB = LAB
LAT = int(os.environ.get("LAT", "3"))
NAMES = ["GRAD", "MONITR", "PILL", "BANDGE", "PETRI"]
MAXF = 60000
P = ("P1::", "P2::"); B = (0x400, 0x500)

def zero():
    return dict(pills=0, place_frames=0, tuck=0, tuck_ok=0, exact=0, clean=0, clean_exact=0,
                clean_tuck=0, clean_tuck_ok=0, vir=0, play=0, rounds=0, rwins=0, topouts=0, mwin=0, matches=0,
                tuck_frames=0, plain_frames=0, plain=0)

def run(args):
    gid, lv, sp, chars, diffs, knobs, s0, s1 = args
    r = Rom(ROM, LAB)
    r.start_game(lv, sp, s0, s1, mode=3, level2=lv, speed2=sp, boards=0, chars=chars, diff=diffs)
    for i in (0, 1):
        r.w(r.L[P[i] + "k_sdt"], knobs[i])
    cop = Copro(r, LAT)
    st = [zero(), zero()]
    prevst = [None, None]; go_b = [None, None]; go_c = [None, None]; fr = [0, 0]
    vc = [r.r("P1::vcount"), r.r("P2::vcount")]
    f = 0; lastms = 0
    while r.r("mode") == 2 and f < MAXF:
        ms = r.r("mstate")
        r.step(0x10 if ms and f % 8 == 0 else 0, 1); f += 1
        cop.poll(None)
        ms = r.r("mstate")
        if ms and not lastms:
            w = r.r("round_winner")
            if w in (0, 1):
                st[w]["rounds"] += 1; st[w]["rwins"] += 1; st[1 - w]["rounds"] += 1
                if r.r(P[w] + "state") != 5: st[1 - w]["topouts"] += 1
        lastms = ms
        if ms == 2: break
        if ms:
            prevst = [None, None]; continue
        for i in (0, 1):
            s = r.r(P[i] + "state"); b = r.ram(B[i], 128)
            st[i]["play"] += 1
            v = r.r(P[i] + "vcount")
            if v < vc[i]: st[i]["vir"] += vc[i] - v
            vc[i] = v
            if s == 1:
                if prevst[i] != 1:
                    go_b[i] = b; go_c[i] = r.r(P[i] + "cur_id"); fr[i] = 0
                if r.r(P[i] + "throw_t") == 0: fr[i] += 1
            if prevst[i] == 1 and s == 2 and go_b[i] is not None:
                ans = cop.answers[i]
                S = st[i]; S["pills"] += 1; S["place_frames"] += fr[i]
                pf = r.r(P[i] + "pflags")
                clean = (pf & 6) == 0
                if ans is not None:
                    placed = {(k // 8, k % 8, b[k] & 3) for k in range(128) if b[k] & 3 and not go_b[i][k] & 3}
                    exp = expected_cells([x for x in go_b[i]], ans, go_c[i])
                    ok = placed == exp; tuck = ans["tuck_col"] != 0xFF
                    S["exact"] += ok; S["tuck"] += tuck; S["tuck_ok"] += ok and tuck
                    if tuck: S["tuck_frames"] += fr[i]
                    else: S["plain_frames"] += fr[i]; S["plain"] += 1
                    if clean:
                        S["clean"] += 1; S["clean_exact"] += ok
                        S["clean_tuck"] += tuck; S["clean_tuck_ok"] += ok and tuck
            prevst[i] = s
    wins = [r.r("P1::wins"), r.r("P2::wins")]
    w = 0 if wins[0] > wins[1] else 1 if wins[1] > wins[0] else None
    for i in (0, 1):
        st[i]["matches"] = 1; st[i]["mwin"] = 1 if w == i else 0
    return dict(gid=gid, lv=lv, sp=sp, chars=chars, diffs=diffs, knobs=knobs, frames=f, wins=wins, winner=w, st=st)

def summarize(rows, pick):
    """pick(row) -> list of (key, side); returns key -> metrics"""
    A = {}
    for row in rows:
        for key, i in pick(row):
            a = A.setdefault(key, zero())
            for k, v in row["st"][i].items(): a[k] += v
    out = {}
    for k, a in sorted(A.items()):
        p = max(a["pills"], 1)
        out[k] = dict(matches=a["matches"], match_win=round(a["mwin"] / a["matches"], 3),
                      round_win=round(a["rwins"] / max(a["rounds"], 1), 3),
                      topout_per_round=round(a["topouts"] / max(a["rounds"], 1), 3),
                      frames_per_placement=round(a["place_frames"] / p, 2),
                      frames_tuck=round(a["tuck_frames"] / max(a["tuck"], 1), 2),
                      frames_plain=round(a["plain_frames"] / max(a["plain"], 1), 2),
                      tuck_per_100=round(100 * a["tuck"] / p, 2),
                      tuck_success=round(a["tuck_ok"] / max(a["tuck"], 1), 3),
                      clean_tuck_success=round(a["clean_tuck_ok"] / max(a["clean_tuck"], 1), 3),
                      exact_placement=round(a["exact"] / p, 3),
                      vir_per_min=round(a["vir"] / max(a["play"], 1) * 3600, 2),
                      pills=a["pills"], tucks=a["tuck"])
    return out

if __name__ == "__main__":
    kind, n = sys.argv[1], int(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 16
    diffs = [int(x) for x in os.environ.get("DIFFS", "1,2").split(",")]
    lvs = [int(x) for x in os.environ.get("LVS", "8,14").split(",")]
    sps = [int(x) for x in os.environ.get("SPS", "0,1,2").split(",")]
    AVS = [int(x) for x in os.environ.get("AVS", "0,1,2,3,4").split(",")]
    KN = [int(x) for x in os.environ.get("KNOBS", "0,1").split(",")]
    jobs = []; gid = 0; sid = 0
    for lv in lvs:
        for sp in sps:
            for a in AVS:
                for d in diffs:
                    for k in range(n):
                        sid += 1; rng = random.Random(sid * 7 + 1); s0, s1 = rng.randrange(256), rng.randrange(1, 256)
                        if kind == "ref":
                            for knob in KN:
                                # side index of the subject alternates; reference is GRAD/MEDIUM knob 0
                                if k % 2 == 0: jobs.append((gid, lv, sp, (0, a), (1, d), (0, knob), s0, s1))
                                else: jobs.append((gid, lv, sp, (a, 0), (d, 1), (knob, 0), s0, s1))
                                gid += 1
                        else:
                            for knob in (0,):
                                if k % 2 == 0: jobs.append((gid, lv, sp, (a, a), (d, d), (KN[1], KN[0]), s0, s1))
                                else: jobs.append((gid, lv, sp, (a, a), (d, d), (KN[0], KN[1]), s0, s1))
                                gid += 1
    t = time.time()
    with Pool(workers) as pool: rows = pool.map(run, jobs, chunksize=1)
    res = dict(kind=kind, lat=LAT, n=n, levels=lvs, speeds=sps, diffs=diffs, games=len(rows),
               seconds=round(time.time() - t, 1), unfinished=sum(r["winner"] is None for r in rows))
    # subject side recorded by layout: replay the same order
    sides = []; gid = 0
    for lv in lvs:
        for sp in sps:
            for a in AVS:
                for d in diffs:
                    for k in range(n):
                        if kind == "ref":
                            for knob in KN:
                                sides.append((1 if k % 2 == 0 else 0, a, d, knob)); gid += 1
                        else:
                            sides.append((None, a, d, None)); gid += 1
    byid = {r["gid"]: r for r in rows}
    if kind == "ref":
        res["subject"] = summarize(rows, lambda r: [("%s %s k%d" % (NAMES[sides[r["gid"]][1]], "MED" if sides[r["gid"]][2] == 1 else "HARD", sides[r["gid"]][3]), sides[r["gid"]][0])])
        res["subject_total"] = summarize(rows, lambda r: [("subject knob%d" % sides[r["gid"]][3], sides[r["gid"]][0])])
        res["subject_by_diff"] = summarize(rows, lambda r: [("%s knob%d" % ("MEDIUM" if sides[r["gid"]][2] == 1 else "HARD", sides[r["gid"]][3]), sides[r["gid"]][0])])
        res["reference_total"] = summarize(rows, lambda r: [("reference (GRAD MED knob0) vs knob%d" % sides[r["gid"]][3], 1 - sides[r["gid"]][0])])
    else:
        res["by_knob"] = summarize(rows, lambda r: [("knob%d" % r["knobs"][0], 0), ("knob%d" % r["knobs"][1], 1)])
        res["by_diff_knob"] = summarize(rows, lambda r: [("%s knob%d" % ("MEDIUM" if r["diffs"][0] == 1 else "HARD", r["knobs"][i]), i) for i in (0, 1)])
        res["by_avatar_knob"] = summarize(rows, lambda r: [("%s knob%d" % (NAMES[r["chars"][0]], r["knobs"][i]), i) for i in (0, 1)])
        pw = {}
        for r in rows:
            for i in (0, 1):
                key = "%s knob%d vs knob%d" % (NAMES[r["chars"][0]], r["knobs"][i], r["knobs"][1 - i])
                w = pw.setdefault(key, [0, 0]); w[1] += 1; w[0] += r["winner"] == i
        res["pair_match_wins"] = {k: "%d/%d" % tuple(v) for k, v in sorted(pw.items()) if ("knob%d vs" % KN[1]) in k}
    out = os.environ.get("OUT", "/home/struktured/tmp/attract-demo/tuck_%s.json" % kind)
    json.dump(dict(res, rows=rows), open(out, "w"))
    print(json.dumps(res, indent=1))
