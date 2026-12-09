#!/usr/bin/env python3
"""Spawn / neck-entry regression (Dec 2026, "weird pill displacement when it leaves the bottle").

Spec: owner's MECHANICS_NES.md + dr-mario-te experiments/tuck_enum.py (a vertical pill at y=0 has
its top half off the field and is legal at every column; the half is clipped away if it locks;
one left kick; no right/up/floor kick).

Checks (1P, VS P1, VS P2 layouts for the display ones; CPU-vs-CPU for the AI one):
  A. Handoff: while the capsule is thrown into the neck (24 frames) the player may already move and
     rotate it. The sprite must follow without a teleport: on the frame the throw ends the sprite
     moves no more than the arc's own last step, and it lands exactly on the logical cell.
     Per-frame sprite motion stays within the arc step plus one column per tap.
  B. Rule: at row 0 a horizontal capsule rotates to vertical in EVERY column (top half clipped),
     and a vertical capsule at row 0 moves across all columns; the top half sprite is hidden
     outside the neck so it never pokes through the shoulder; locking there leaves a single cell.
  C. Tight spawns: stack under the neck (row 1 full except the neck / full all the way), pressing
     LEFT/RIGHT/A/B on the very first throw frames: no teleport, pose always legal.
  D. CPU vs CPU: over many spawns the handoff jump never exceeds the arc step.

  .venv/bin/python test/spawn_tight.py [rom labels] [--strips DIR]
"""
import sys; sys.path[:0] = ["test", "ref"]
import os
from emu import Rom
args = [a for a in sys.argv[1:]]
STRIPS = None
if "--strips" in args:
    i = args.index("--strips"); STRIPS = args[i + 1]; del args[i:i + 2]
ROMF = args[0] if args else "build/medschool.nes"
LABF = args[1] if len(args) > 1 else ROMF.replace(".nes", ".labels")
BTN_R, BTN_L, BTN_A, BTN_B, BTN_D = 0x01, 0x02, 0x80, 0x40, 0x04
# layout: name, game mode, board x (tiles), RAM prefix, board base, OAM offset, 1P?
LAYOUTS = (("1P", 0, 12, "P1::", 0x400, 0), ("VS_P1", 2, 4, "P1::", 0x400, 0), ("VS_P2", 2, 20, "P2::", 0x500, 8))
checks = []
def check(name, ok, info=""):
    checks.append(bool(ok)); print(("PASS" if ok else "FAIL") + "  " + name + " " + info, flush=True)

def start(mode, pfx, level=0):
    r = Rom(ROMF, LABF); r.start_game(level, 1, 0x12, 0x34, mode=mode, level2=level, speed2=1, nocopro=True)
    return r

def step(r, pfx, b):
    return r.step(b) if pfx == "P1::" else r.step(0, btn2=b)

def wait_throw_start(r, pfx):
    """advance (no input) until the next capsule has just been thrown (throw_t == 24)."""
    for _ in range(3000):
        if r.r(pfx + "state") == 1 and r.r(pfx + "throw_t") >= 23:
            return True
        step(r, pfx, 0)
    return False

def spr(r, off):
    o = r.ram(0x200 + off, 8)
    return o

def pose_cells(px, py, po):
    return [(px, py), (px, py - 1)] if po & 1 else [(px, py), (px + 1, py)]

def run_throw(r, pfx, off, bx, script, frames_after=6, grab=False):
    """Step until the throw ends (+frames_after); script: {frame_index: button}. Returns the log."""
    log = []; frs = []; i = 0
    while True:
        b = script.get(i, 0)
        fr = step(r, pfx, b)
        o = spr(r, off)
        log.append(dict(i=i, b=b, t=r.r(pfx + "throw_t"), px=r.r(pfx + "px"), py=r.r(pfx + "py"), po=r.r(pfx + "po"),
                        st=r.r(pfx + "state"), y0=o[0], x0=o[3], y1=o[4], x1=o[7]))
        if grab: frs.append(fr.copy())
        i += 1
        if r.r(pfx + "state") != 1 and i > 2: break
        if log[-1]["t"] == 0 and sum(1 for l in log if l["t"] == 0) > frames_after: break
        if i > 80: break
    return log, frs

def analyse(log, bx):
    """returns (handoff_dx, handoff_dy, max_step_dx_nontap, landed_ok)"""
    end = next((k for k, l in enumerate(log) if l["t"] == 0), None)
    assert end is not None
    h = log[end]; p = log[end - 1] if end > 0 else h
    # leftmost/lowest sprite is the anchor pair; compare the bottom-left sprite (sprite 0 is the
    # anchor cell: left when horizontal, bottom when vertical)
    dx = h["x0"] - p["x0"]; dy = h["y0"] - p["y0"]
    landed = (h["x0"] == (h["px"] + bx) * 8 and h["y0"] == (h["py"] + 10) * 8 - 1)
    worst = 0
    for k in range(1, len(log)):
        if log[k]["y0"] == 0xFF or log[k - 1]["y0"] == 0xFF: continue
        tap = log[k]["b"] & (BTN_L | BTN_R) or log[k]["px"] != log[k - 1]["px"]
        d = abs(log[k]["x0"] - log[k - 1]["x0"])
        if not tap: worst = max(worst, d)
    return dx, dy, worst, landed, end

SC = {
 "none":      {},
 "left1":     {3: BTN_L},
 "left3":     {2: BTN_L, 6: BTN_L, 10: BTN_L},
 "right4":    {1: BTN_R, 5: BTN_R, 9: BTN_R, 13: BTN_R},
 "rot_first": {0: BTN_A, 6: BTN_L, 10: BTN_L},
 "rot_B_far": {0: BTN_B, 4: BTN_R, 8: BTN_R, 12: BTN_R, 16: BTN_R},
}
# ARC_STEP: the arc's own last step is (-3, +6)
for name, mode, bx, pfx, bbase, off in LAYOUTS:
    for sc, script in SC.items():
        r = start(mode, pfx)
        assert wait_throw_start(r, pfx)
        log, _ = run_throw(r, pfx, off, bx, script)
        dx, dy, worst, landed, end = analyse(log, bx)
        # 1P arc ends moving (-3,+6); VS arc ends moving (0,+1). A landing may add nothing more.
        lim = 4 if mode == 0 else 2
        check(f"{name} throw '{sc}': no teleport at handoff", abs(dx) <= lim and 0 <= dy <= 7,
              f"(dx={dx}, dy={dy}, lands on cell={landed}, px {log[end]['px']})")
        check(f"{name} throw '{sc}': lands exactly on the logical cell", landed)
        check(f"{name} throw '{sc}': smooth between taps (max non-tap step {worst}px)", worst <= lim + 1)

# ---- B. rule at row 0: rotate to vertical in every column, vertical slides across the row ----
def boot_play(mode=0, pfx="P1::", level=0):
    r = start(mode, pfx, level)
    for _ in range(600):
        step(r, pfx, 0)
        if r.r(pfx + "state") == 1 and r.r(pfx + "throw_t") == 0: break
    return r

def clear_board(r, base, occ=()):
    for i in range(128): r.w(base + i, 0)
    for (x, y, c) in occ: r.w(base + y * 8 + x, c)

def plant(r, pfx, base, px, po, occ=()):
    clear_board(r, base, occ)
    r.w(r.L[pfx + "px"], px); r.w(r.L[pfx + "py"], 0); r.w(r.L[pfx + "po"], po)
    r.w(r.L[pfx + "throw_t"], 0); r.w(r.L[pfx + "pcnt"], 0); r.w(r.L[pfx + "pdas"], 0)

r = boot_play(); base = 0x400; bad = []
for px in range(0, 7):
    plant(r, "P1::", base, px, 0)
    step(r, "P1::", 0); step(r, "P1::", BTN_A); step(r, "P1::", 0)
    got = (r.r("px"), r.r("py"), r.r("po"))
    if got != (px, 0, 3): bad.append((px, got))
check("row 0: horizontal rotates to vertical in every column 0-6 (top half clipped, spec tuck_enum)", not bad, f"bad={bad}")
bad = []
plant(r, "P1::", base, 0, 3)
seen = [r.r("px")]
for _ in range(8):
    step(r, "P1::", BTN_R); step(r, "P1::", 0); seen.append(r.r("px"))
check("row 0: vertical capsule slides across all 8 columns", seen[-1] == 7 and r.r("py") == 0, f"cols {seen}")
# kick rule intact: vertical in col 7 rotates back to horizontal with ONE left kick
step(r, "P1::", BTN_A); step(r, "P1::", 0)
check("row 0: vertical at col 7 -> horizontal uses the one left kick (px 6)", r.r("px") == 6 and r.r("po") & 1 == 0, f"px={r.r('px')} po={r.r('po')}")
# the clipped top half is not drawn outside the neck; inside the neck it is
vis = {}
for px in (0, 2, 3, 4, 5, 7):
    plant(r, "P1::", base, px, 3); step(r, "P1::", 0); step(r, "P1::", 0)
    o = spr(r, 0); vis[px] = (o[0] != 0xFF and o[4] != 0xFF, o[0], o[4])
ok = all(vis[p][0] for p in (3, 4)) and not any(vis[p][0] and vis[p][2] < 79 - 8 + 1 and vis[p][2] != 0xFF for p in (0, 2, 5, 7))
check("row 0: top half sprite hidden outside the neck, shown inside it", ok, f"{vis}")
# lock at row 0: single cell, never a 2-cell capsule with an out-of-board half
r = boot_play()
plant(r, "P1::", base, 1, 3, occ=[(1, 1, 1)])      # something right under: first gravity tick locks it
for _ in range(60):
    step(r, "P1::", 0)
    if r.r("P1::state") != 1: break
cells = [(x, y) for y in range(16) for x in range(8) if r.ram(base + y * 8 + x)[0]]
check("row 0 vertical lock leaves exactly the bottom cell (top half clipped)", (1, 0) in cells and (1, -1) not in cells and len([c for c in cells if c[1] == 0]) == 1, f"cells={cells}")

# ---- C. tight spawns ----
for name, occ in (("row1 stacked except the neck", [(x, 1, 1) for x in range(8) if x not in (3, 4)]),
                  ("row1 full under the neck", [(3, 1, 1), (4, 1, 1)]),
                  ("walls: cols 2 and 5 stacked to row 0", [(2, y, 1) for y in range(0, 16)] + [(5, y, 2) for y in range(0, 16)])):
    for sc in ("left3", "rot_first", "rot_B_far"):
        r = start(0, "P1::"); assert wait_throw_start(r, "P1::")
        clear_board(r, 0x400, occ)
        log, _ = run_throw(r, "P1::", 0, 12, SC[sc], frames_after=3)
        dx, dy, worst, landed, end = analyse(log, 12)
        legal = all(0 <= x <= 7 and (y >= 0 or y == -1) and (x, y) not in [(o[0], o[1]) for o in occ if y >= 0]
                    for l in log for x, y in pose_cells(l["px"], l["py"], l["po"]))
        check(f"tight '{name}' / '{sc}': pose legal, no teleport", legal and abs(dx) <= 4 and landed, f"(dx={dx}, dy={dy}, final pose {log[-1]['px']},{log[-1]['py']},{log[-1]['po']})")

# ---- D. CPU vs CPU: handoff jumps over many spawns ----
worst = {"P1": 0, "P2": 0}; n = {"P1": 0, "P2": 0}
for seed in (0x12, 0x57):
    r = Rom(ROMF, LABF); r.start_game(8, 1, seed, 0x34, mode=3, level2=8, speed2=1, boards=0, nocopro=True)
    prev = {"P1": None, "P2": None}
    for f in range(3600):
        r.step(0, 1)
        for p, off in (("P1", 0), ("P2", 8)):
            t = r.r(p + "::throw_t"); st = r.r(p + "::state"); o = spr(r, off)
            cur = (t, st, o[3], o[0], r.r(p + "::px"), r.r(p + "::po"))
            pv = prev[p]
            if pv and pv[0] == 1 and t == 0 and st == 1 and pv[2] != 0 and o[0] != 0xFF:
                # a tap on the hand-off frame itself moves one column (8 px), like any slide in play
                worst[p] = max(worst[p], abs(o[3] - pv[2]) - 8 * abs(cur[4] - pv[4])); n[p] += 1
            prev[p] = cur
        if r.r("mode") != 2: break
check(f"CPU vs CPU: handoff x-jump <= 2px over {n['P1']}+{n['P2']} spawns (VS arc ends moving 0px)", n["P1"] > 10 and max(worst.values()) <= 2, f"worst={worst}")


# ---- E. Throw lock (Carmelo 2026-12-08, OG behaviour): no moves / rotations / drops are accepted
# while the capsule is thrown into the bottle; a button still HELD when it lands is a fresh press
# on the first frame control starts; a press released before that is ignored. Human and CPU.
BTN_DOWN = 0x04
for name, mode, bx, pfx, bbase, off in LAYOUTS:
    # tapped LEFT/RIGHT/A/B/DOWN during the throw, all released again before it ends
    taps = {2: BTN_L, 3: 0, 5: BTN_R, 6: 0, 8: BTN_A, 9: 0, 11: BTN_B, 12: 0, 14: BTN_DOWN}
    r = start(mode, pfx); assert wait_throw_start(r, pfx)
    log, _ = run_throw(r, pfx, off, bx, taps, frames_after=0)
    end = next(k for k, l in enumerate(log) if l["t"] == 0)
    inflight = log[:end + 1]
    moved = [(l["i"], l["px"], l["po"]) for l in inflight if (l["px"], l["po"], l["py"]) != (3, 0, 0)]
    check(f"{name} throw lock: taps during the throw are ignored (pose stays spawn 3,0,0)", not moved, f"moved={moved[:3]}")
    # held LEFT from the start of the throw through the landing
    r = start(mode, pfx); assert wait_throw_start(r, pfx)
    log, _ = run_throw(r, pfx, off, bx, {i: BTN_L for i in range(40)}, frames_after=4)
    end = next(k for k, l in enumerate(log) if l["t"] == 0)
    inflight = [(l["px"], l["po"]) for l in log[:end + 1] if (l["px"], l["po"]) != (3, 0)]
    after = [l["px"] for l in log[end + 1:end + 4]]
    check(f"{name} throw lock: held LEFT ignored in flight, acts on the first free frame after landing", not inflight and after and after[0] == 2, f"in-flight moved={inflight[:2]} px after landing={after}")
    # held rotate
    r = start(mode, pfx); assert wait_throw_start(r, pfx)
    log, _ = run_throw(r, pfx, off, bx, {i: BTN_A for i in range(40)}, frames_after=4)
    end = next(k for k, l in enumerate(log) if l["t"] == 0)
    inflight = [l["po"] for l in log[:end + 1] if l["po"] != 0]
    after = [l["po"] for l in log[end + 1:end + 4]]
    check(f"{name} throw lock: held A (rotate) ignored in flight, acts after landing", not inflight and after and after[0] == 3, f"in-flight rotated={inflight[:2]} po after landing={after}")

# CPU vs CPU (built-in CPU): no CPU input reaches the game while the capsule is thrown
bad = 0; n = 0
for seed in (0x12, 0x57, 0x9c):
    r = Rom(ROMF, LABF); r.start_game(8, 1, seed, 0x34, mode=3, level2=8, speed2=1, boards=0, nocopro=True)
    for f in range(3000):
        r.step(0, 1)
        for p in ("P1", "P2"):
            if r.r(p + "::state") == 1 and r.r(p + "::throw_t"):
                n += 1
                if (r.r(p + "::px"), r.r(p + "::po")) != (3, 0) or r.r(p + "::btn") != 0: bad += 1
        if r.r("mode") != 2: break
check(f"CPU vs CPU throw lock: CPU never moves / rotates / presses while thrown ({n} in-flight frames)", n > 100 and bad == 0, f"bad={bad}")

ok = all(checks)
print("%d/%d spawn checks passed" % (sum(checks), len(checks)) if ok else "SPAWN CHECKS FAILED (%d/%d passed)" % (sum(checks), len(checks)))
sys.exit(0 if ok else 1)
