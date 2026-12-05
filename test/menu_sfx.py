# Headless: stage-select menu SFX on cursor move, value change, bump-at-limit, and confirm.
# Probe sfx_last (id written by audio_sfx) and the APU pulse/noise registers.
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from vs import Rom, ROM, LAB
from PIL import Image
import os

BTN_R, BTN_L, BTN_D, BTN_U, BTN_S, BTN_A = 0x01, 0x02, 0x04, 0x08, 0x10, 0x80
SFX_CUR, SFX_VAL, SFX_OK, SFX_BUMP = 9, 10, 11, 12
APU = list(range(0x4000, 0x4014))

r = Rom(ROM, LAB)
os.makedirs("shots", exist_ok=True)

def sfx():
    return r.r("sfx_last")

def apu():
    return [r.nes[a] for a in APU]

def boot_menu():
    r.step(0, 30)
    r.press(BTN_S)          # title -> menu
    r.step(0, 12)
    assert r.r("mode") == 1, f"mode={r.r('mode')} (expected menu)"

boot_menu()
Image.fromarray(r.frame).save("shots/menu_after.png")

ok = True
def check(name, want, got):
    global ok
    good = got == want
    ok &= good
    print(f"{name}: sfx_last={got} (want {want}) {'OK' if good else 'FAIL'}")

r.w(r.L["sfx_last"], 0xFF)
before = apu()
r.press(BTN_D, hold=1, gap=2)
check("cursor down", SFX_CUR, sfx())
after = apu()
apu_changed = before != after
print(f"APU register change after cursor: {apu_changed} {'OK' if apu_changed else 'FAIL'}")
ok &= apu_changed

# row 0 is MODE (max 3); default 0. RIGHT should increment and play value tick.
r.w(r.L["sfx_last"], 0xFF)
# go back to MODE
r.press(BTN_U, hold=1, gap=2)
r.w(r.L["sfx_last"], 0xFF)
r.press(BTN_R, hold=1, gap=2)
check("value + (MODE)", SFX_VAL, sfx())

# MODE max is 3; set to 3 and press RIGHT -> bump
r.w(0x305, 3)
r.w(r.L["sfx_last"], 0xFF)
r.press(BTN_R, hold=1, gap=2)
check("bump at MODE max", SFX_BUMP, sfx())
assert r.nes[0x305] == 3, "MODE should stay at max"

# LEFT at 0 -> bump
r.w(0x305, 0)
r.w(r.L["sfx_last"], 0xFF)
r.press(BTN_L, hold=1, gap=2)
check("bump at MODE min", SFX_BUMP, sfx())
assert r.nes[0x305] == 0, "MODE should stay at min"

r.w(r.L["sfx_last"], 0xFF)
r.press(BTN_S, hold=1, gap=2)
check("confirm START", SFX_OK, sfx())

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
