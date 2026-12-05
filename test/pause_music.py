# Headless: pause silences BGM and freezes the FamiStudio sequencer; unpause resumes
# at the same tempo. Soft reset from pause returns to the title theme.
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from vs import Rom, ROM, LAB

BTN_S, BTN_SEL, BTN_A, BTN_B = 0x10, 0x20, 0x80, 0x40
SR = BTN_S | BTN_SEL | BTN_A | BTN_B

# Pulse volume is the low nibble; triangle linear counter in $4008 (0 = silent).
def vols(r):
    return r.nes[0x4000] & 0x0F, r.nes[0x4004] & 0x0F, r.nes[0x4008] & 0x7F

def muted(r):
    # cynes may clock write-only APU regs after NMI; mute_shadow is what we forced.
    return r.r("mute_shadow") == 0x30

def seq(r):
    return (r.r("famistudio_tempo_env_idx"), r.r("famistudio_tempo_env_counter"),
            r.r("famistudio_song_speed"))

def bgm_audible(v):
    return v[0] > 0 or v[1] > 0 or v[2] > 0

r = Rom(ROM, LAB)
r.start_game(0, 1, 0x12, 0x34, mode=0)
# wait until in-game BGM is actually producing sound
heard = False
for _ in range(180):
    r.step(0)
    if r.r("mode") == 2 and r.r("paused") == 0 and bgm_audible(vols(r)):
        heard = True
        break
assert heard, f"never heard BGM (vols={vols(r)} song_cur={r.r('song_cur')})"
r.step(0, 40)  # let the first throw get going so Start is a clean rising edge
speed0 = r.r("famistudio_song_speed")
assert speed0 & 0x80 == 0 and speed0 != 0, f"speed not running: {speed0}"

# --- pause (P1 Start) ---
r.step(BTN_S, 2); r.step(0, 2)
assert r.r("paused") == 1, f"paused={r.r('paused')} mode={r.r('mode')} mstate={r.r('mstate')} attract={r.r('attract')}"
# one frame for NMI to apply the mute
r.step(0)
s0 = seq(r)
frozen = []
audible = 0
for i in range(45):
    r.step(0)
    frozen.append(seq(r))
    if not muted(r):
        audible += 1
ok_freeze = all(s[:2] == s0[:2] for s in frozen)
ok_flag = all((s[2] & 0x80) != 0 for s in frozen)
ok_silent = audible == 0
print(f"paused: sequencer frozen={ok_freeze} speed_hi={ok_flag} silent={ok_silent} "
      f"shadow={r.r('mute_shadow'):02x} apu={vols(r)} speed={s0[2]:02x} "
      f"{'OK' if ok_freeze and ok_flag and ok_silent else 'FAIL'}")
if not ok_freeze:
    print("  seq samples", frozen[0], frozen[-1])

# --- unpause ---
r.step(BTN_S, 2); r.step(0, 2)
assert r.r("paused") == 0, f"still paused mode={r.r('mode')}"
s1 = seq(r)
assert s1[2] & 0x80 == 0, f"speed still paused: {s1[2]:02x}"
assert (s1[2] & 0x7F) == (speed0 & 0x7F), f"tempo changed: before {speed0:02x} after {s1[2]:02x}"
advanced = 0
heard2 = False
for _ in range(60):
    r.step(0)
    if seq(r)[:2] != s1[:2]:
        advanced += 1
    if bgm_audible(vols(r)):
        heard2 = True
ok_resume = advanced > 0 and heard2
print(f"unpause: advanced={advanced} heard={heard2} speed={seq(r)[2]:02x} "
      f"{'OK' if ok_resume else 'FAIL'}")

# --- VS, P2 Start also pauses, then soft-reset to the title theme ---
r2 = Rom(ROM, LAB)
r2.start_game(0, 1, 0x12, 0x34, mode=2, level2=0, speed2=1)
for _ in range(120):
    r2.step(0)
    if r2.r("mode") == 2 and r2.r("mstate") == 0:
        break
r2.step(0, 30)
# pad2 only
r2.step(btn=0, btn2=BTN_S, n=2)
r2.step(0, 2)
ok_p2 = r2.r("paused") == 1
print(f"VS P2 Start pauses: paused={r2.r('paused')} {'OK' if ok_p2 else 'FAIL'}")
r2.step(0, 2)
# soft reset chord on P1 for 30+ frames
for _ in range(32):
    r2.step(SR)
# wait for title
title = False
for _ in range(180):
    r2.step(0)
    if r2.r("mode") == 0 and r2.r("paused") == 0:
        title = True
        if r2.r("song_cur") == 3:
            break
ok_sr = title and r2.r("song_cur") == 3
print(f"soft reset from pause: mode={r2.r('mode')} paused={r2.r('paused')} "
      f"song_cur={r2.r('song_cur')} {'OK' if ok_sr else 'FAIL'}")

ok = ok_freeze and ok_flag and ok_silent and ok_resume and ok_p2 and ok_sr
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
