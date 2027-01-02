"""Cold boot, recoverable damage, and gameplay with saving suspended."""
from catalog import TOTAL, fixture
from mmc1_sram import read_sram, write_sram
from recovery import record, private
from solo_run import finish_stage
from still import (Rom, BTN_START, BTN_RIGHT, BTN_LEFT, BTN_A, BTN_B, BTN_SEL,
                   wait_pair, result, nt, NT0)


def verify(suffix, healthy, damaged, lost, render=None):
    path = "build/medschool"+suffix
    for image in (healthy, damaged, lost):
        r = Rom(path+".nes", path+".labels")
        write_sram(r, 0x6000, image)
        r.step(0, 215)
        title = nt(r, NT0)
        assert r.r("mode") == 0 and b"PRESS" in title
        if image is not lost:
            assert b"SAVE ERROR" not in title and b"DISABLED" not in title
            assert read_sram(r, 0x6010, 3056) == healthy[16:3072]
            continue
        assert b"SAVE ERROR" in title[416:448]
        assert b"SAVING DISABLED" in title[480:512]
        if render:
            render(r.frame)
        r.press(BTN_START, gap=14)
        assert r.r("mode") == 1
        r.press(BTN_START, gap=24)
        assert r.r("mode") == 2
        finish_stage(r, r.r("P1::level"), False)
        r.step(0, 48)
        page = nt(r, NT0)
        assert b"CLEAR!" in page and page[449:457] == b"00001400"
        assert page[513:522] == b" GRADE C "
        assert page[545:554] == b" NO SAVE "
        r.press(BTN_START, gap=42)
        assert nt(r, NT0)[545:554] == b" "*9
        finish_stage(r, r.r("P1::level"), True)
        r.step(0, 48)
        page = nt(r, NT0)
        assert page[513:522] == b" GRADE C "
        assert page[545:554] == b" NO SAVE " and page[577:586] == b" TOP OUT!"
        assert read_sram(r, 0x6000, 6144) == lost[:6144]
        assert read_sram(r, 0x7850, 1968) == lost[0x1850:]
    print("PASS warning, repair and no-write solo", path)


def training(suffix, lost, render=None):
    from training_mode import enter_picker, select_lesson, steer_and_drop
    path = "build/medschool"+suffix
    r = Rom(path+".nes", path+".labels")
    write_sram(r, 0x6000, lost)
    r.step(0, 215)
    enter_picker(r)
    select_lesson(r, 0)
    steer_and_drop(r, 2, 0)
    steer_and_drop(r, 7, 1)
    r.step(0, 12)
    page = nt(r, NT0)
    assert b"TIME 04.23S  NOT SAVED" in page[256:288], page[256:288]
    assert b"NEW BEST" not in page
    assert b"GRADE:      \xf4" in page and b"STARS:      3/3" in page
    assert read_sram(r, 0x6000, 6144) == lost[:6144]
    assert read_sram(r, 0x7850, 1968) == lost[0x1850:]
    if render:
        render(r.frame)
    print("PASS Training clear without saving", path)


def images():
    b = bytearray(fixture(702))
    for k,v in record(b, 0, 0, [], private(b, 1)):
        b[k] = v
    damaged = b.copy()
    damaged[42] ^= 1
    lost = damaged.copy()
    lost[400] ^= 1
    return b, damaged, lost


def check_modes(lost, suffix="", render=None):
    for option in (6, 5):
        path = "build/medschool"+suffix
        r = Rom(path+".nes", path+".labels")
        write_sram(r, 0x6000, lost)
        r.step(0, 215)
        for key in [BTN_START]+[BTN_RIGHT]*option+[BTN_START]:
            r.press(key, gap=20)
        if option == 6:
            assert b"RECORDS UNAVAILABLE" in nt(r, NT0)
            assert b"B/START MENU" in nt(r, NT0)[832:864]
            r.press(BTN_B, gap=16)
            assert r.r("mode") == 1
        else:
            card = nt(r, NT0)
            assert b"#01 (-)" in card and b"SOLVED: 00/" in card
            assert b"BEST: 00    DAILY: 0/5" in card
            # Still playable with a session-only setting. Visit Spare Parts.
            for key in [BTN_START]+[BTN_LEFT]*(3+(TOTAL-702)//18):
                r.press(key, gap=18)
            assert b"#685 (-)" in nt(r, NT0)
            r.press(BTN_A, gap=20)
            opening = r.nes.save()
            for _ in range(2):
                wait_pair(r)
                r.press(BTN_SEL, gap=5)
            miss = result(r)
            assert b"CASE SOLVED!" not in miss and r.r("P1::vcount") > 0
            assert b"SAVING IS DISABLED" in miss[512:544] and b"STREAK:" not in miss
            assert b"TIME" not in miss[192:224]
            assert read_sram(r, 0x6000, 6144) == lost[:6144]
            assert read_sram(r, 0x7850, 1968) == lost[0x1850:]
            r.nes.load(opening)
            for keys in ((BTN_RIGHT, BTN_SEL), (BTN_B, BTN_RIGHT, BTN_SEL)):
                wait_pair(r)
                assert r.nes[0xc6] == 9
                for key in keys:
                    r.press(key, gap=5)
            from fellowship import frames
            card = result(r)
            assert b"CASE SOLVED!" in card
            if render:
                render(r.frame)
            stamp = f"{frames(r)/60:06.2f}S".encode()
            assert b"TIME:         "+stamp in card[192:224], card[192:224]
            assert b"SAVING IS DISABLED" in card[512:544] and b"STREAK:" not in card
            assert b"BEST TIME" not in card
        assert read_sram(r, 0x6000, 6144) == lost[:6144]
        assert read_sram(r, 0x7850, 1968) == lost[0x1850:]
    print("PASS unavailable Records and session-only STILL win")


if __name__ == "__main__":
    profiles = images()
    for suffix in ("", "_pastel", "_silent"):
        verify(suffix, *profiles)
        training(suffix, profiles[2])
        check_modes(profiles[2], suffix)
