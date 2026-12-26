#!/usr/bin/env python3
"""Pause shows the commentary overlay (1P and VS), preserving the play
nametable and play sprites; unpause restores exactly and does not tick gameplay.
"""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import Rom

ROM, LAB = "build/medschool.nes", "build/medschool.labels"
BTN_START = 0x10
OAM = 0x0200
BOARD1, TILE1, TILE2 = 0x0400, 0x0700, 0x0780
PAUSE_SLOTS = range(24, 29)

def oam(r):
    return r.ram(OAM, 256)

def play_oam(raw):
    """Bytes for sprites 0-23 (play: pills, next, neck, portraits)."""
    return bytes(raw[:24 * 4])

def pause_letters(raw):
    tiles = []
    for i in PAUSE_SLOTS:
        y, tile, attr, x = raw[i*4:(i+1)*4]
        tiles.append((y, tile, x))
    return tiles

def snap(r):
    return {
        "oam": oam(r),
        "board1": bytes(r.ram(r.L.get("board", r.L.get("board1", BOARD1)), 128)),
        "tile1": bytes(r.ram(r.L.get("tile1", TILE1), 128)),
        "tile2": bytes(r.ram(r.L.get("tile2", TILE2), 128)),
        "nmi": r.r("nmi_count"),
        "px": r.r("px"),
        "py": r.r("py"),
        "pcnt": r.r("pcnt"),
        "state": r.r("state"),
        "paused": r.r("paused"),
    }

def boot(mode):
    r = Rom(ROM, LAB)
    kw = dict(level2=6, speed2=1, boards=0, chars=(0, 1)) if mode else {}
    r.start_game(6, 1, 0x12, 0x34, mode=mode, **kw)
    for _ in range(80):
        r.step(0)
        if r.r("mode") == 2 and r.r("state") == 1 and r.r("throw_t") == 0:
            break
    assert r.r("mode") == 2, f"mode={r.r('mode')}"
    return r

def run_mode(mode, name):
    r = boot(mode)
    r.step(0, 8)  # a few play frames so OAM is settled
    before = snap(r)
    assert before["paused"] == 0
    # edge: press Start one frame, then hold-less
    r.step(BTN_START, 1)
    r.step(0, 3)
    mid = snap(r)
    letters = pause_letters(mid["oam"])
    ok = True
    def fail(msg):
        nonlocal ok
        print(f"  FAIL {name}: {msg}")
        ok = False

    if mid["paused"] != 1:
        fail(f"not paused (paused={mid['paused']})")
    if play_oam(mid["oam"]) != play_oam(before["oam"]):
        # show first differing sprite
        a, b = play_oam(before["oam"]), play_oam(mid["oam"])
        d = next((i for i in range(0, 96, 4) if a[i:i+4] != b[i:i+4]), None)
        fail(f"play OAM changed during pause (sprite {d//4 if d is not None else '?'}"
             f" {list(a[d:d+4]) if d is not None else ''} -> {list(b[d:d+4]) if d is not None else ''})")
    if mid["board1"] != before["board1"] or mid["tile1"] != before["tile1"] or mid["tile2"] != before["tile2"]:
        fail("board/tile buffers changed during pause")
    # nmi_count is allowed to tick (the main loop waits on it); it is restored on unpause
    if (mid["px"], mid["py"], mid["pcnt"], mid["state"]) != (before["px"], before["py"], before["pcnt"], before["state"]):
        fail(f"gameplay ticked during pause px/py/pcnt/state {before['px'], before['py'], before['pcnt'], before['state']} -> {mid['px'], mid['py'], mid['pcnt'], mid['state']}")
    # Commentary overlay is displayed on the second nametable.
    overlay = bytes(r.nes.save())[10210:10210 + 960]
    # Styled banner: "PAUSE - WARD ROUNDS" in the inverted banner font (pattern table 1).
    banner = bytes([0x7C,0x77,0x7F,0x7E,0x79,0x12,0x74,0x12,0x72,0x77,0x7D,0x78,0x12,0x7D,0x7B,0x7F,0x7A,0x78,0x7E])
    if r.r("pc_view") != 1 or banner not in overlay:
        fail("pause commentary overlay missing")
    # unpause: snapshot on the unpause frame itself (no extra play ticks)
    r.step(BTN_START, 1)
    after = snap(r)
    if after["paused"] != 0:
        fail(f"still paused after unpause ({after['paused']})")
    if play_oam(after["oam"]) != play_oam(before["oam"]):
        a, b = play_oam(before["oam"]), play_oam(after["oam"])
        d = next((i for i in range(0, 96, 4) if a[i:i+4] != b[i:i+4]), None)
        fail(f"play OAM not restored after unpause (sprite {d//4 if d is not None else '?'})")
    if after["board1"] != before["board1"] or after["tile1"] != before["tile1"]:
        fail("board/tiles changed after unpause")
    # nmi_count is restored for build_frame, then NMI may increment once after the snapshot point
    if (after["px"], after["py"], after["pcnt"], after["state"]) != (before["px"], before["py"], before["pcnt"], before["state"]):
        fail("gameplay ticked on unpause")
    # PAUSE sprites gone
    if any(after["oam"][i*4] < 240 for i in PAUSE_SLOTS):
        fail(f"PAUSE sprites still visible after unpause: {pause_letters(after['oam'])}")
    print(f"  {name}: paused nmi={mid['nmi']} label={letters} {'OK' if ok else 'FAIL'}")
    return ok

def run():
    ok = True
    ok &= run_mode(0, "1P")
    ok &= run_mode(1, "VS")
    print("PASS" if ok else "FAIL")
    return ok

if __name__ == "__main__":
    sys.exit(0 if run() else 1)
