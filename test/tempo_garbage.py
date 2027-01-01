# Headless: danger-tempo must ignore falling garbage and only switch after it has landed.
# RANDOM can start on any of the six calm tracks. song_pend $FF = no pending change.
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from vs import Rom, ROM, LAB

ST_SPAWN, ST_FALL, ST_CHECK, ST_CLEARWAIT, ST_GRAV = 0, 1, 2, 3, 4
BOARD1, GQ_N, GQ_COL, GQ_CLR = 0x0400, 0x0390, 0x0392, 0x039A
DANGER = {0: 1, 2: 8, 7: 9, 10: 13, 11: 14, 12: 15}

r = Rom(ROM, LAB)

def song():
    return r.r("song_cur"), r.r("song_pend")

def zone_occupied():
    b = r.ram(BOARD1, 32)
    return any(b[row * 8 + col] for row in range(4) for col in range(2, 6))

def wait_play(frames=400):
    for _ in range(frames):
        r.step(0)
        if r.r("P1::state") in (ST_FALL, ST_SPAWN) and r.r("mode") == 2 and r.r("mstate") == 0:
            if r.r("P1::state") == ST_FALL:
                return True
    return False

def settle_after_inject():
    """Zero the bottle, optionally stack a column, queue one garbage single, enter ST_SPAWN."""
    pass

def run_case(name, fill_from_row, expect_danger_after):
    # empty bottle; if fill_from_row is not None, fill col 2 from that row to the bottom
    for i in range(128):
        r.w(BOARD1 + i, 0)
    if fill_from_row is not None:
        for row in range(fill_from_row, 16):
            r.w(BOARD1 + row * 8 + 2, 1 + (row & 1))  # alternate colours so the column does not clear
    r.w(GQ_N, 1)
    r.w(GQ_COL, 2)          # column 2 falls through the danger zone (rows 0-3, cols 2-5)
    r.w(GQ_CLR, 1)
    r.w(r.L["P1::state"], ST_SPAWN)
    r.w(r.L["P1::timer"], 0)
    mid_danger = 0
    saw_grav = False
    landed_at = None
    log = []
    for f in range(800):
        st = r.r("P1::state")
        cur, pend = song()
        occ = zone_occupied()
        log.append((f, st, cur, pend, occ))
        if st == ST_GRAV:
            saw_grav = True
            if (cur, pend) != (calm, 0xFF):
                mid_danger += 1
        if saw_grav and st != ST_GRAV and landed_at is None:
            landed_at = f
            break
        r.step(0)
    after = song() in ((calm, DANGER[calm]), (DANGER[calm], 0xFF))
    ok_mid = mid_danger == 0
    ok_after = after if expect_danger_after else song() == (calm, 0xFF)
    print(f"{name}: grav={saw_grav} mid_danger_frames={mid_danger} "
          f"after_danger={after} (want {expect_danger_after}) "
          f"landed_f={landed_at} zone={zone_occupied()} song={song()} "
          f"{'OK' if ok_mid and ok_after else 'FAIL'}")
    if not (ok_mid and ok_after):
        # short trace around first danger or landing
        for row in log[::max(1, len(log)//12)][:16]:
            print("   ", row)
    return ok_mid and ok_after and saw_grav

r.start_game(0, 1, 0x12, 0x34, mode=2, level2=0, speed2=1)
assert wait_play(), "did not reach play"
# let any opening throw finish
for _ in range(40):
    r.step(0)

# music must start calm (empty / low board at level 0 after we clear it)
calm, pending = song()
assert calm in DANGER and pending == 0xFF, song()
ok = True
ok &= run_case("garbage lands low (no tempo change)", fill_from_row=None, expect_danger_after=False)
ok &= run_case("garbage lands in the danger zone (tempo after land only)", fill_from_row=4, expect_danger_after=True)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
