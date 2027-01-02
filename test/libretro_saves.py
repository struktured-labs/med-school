"""Boot a Med School cartridge, solve a case, and reload its battery image in a local libretro core."""
from pathlib import Path
import ctypes as c
import os
import sys
import tempfile
import binascii


class Game(c.Structure):
    _fields_ = [('path', c.c_char_p), ('data', c.c_void_p), ('size', c.c_size_t), ('meta', c.c_char_p)]


def check(core_path, old, new, folder, *, packed=False, extended=False, wide=False, height=False, flip=False, span=False, turn=False, triage=False, sweep=False, salvage=False, lastcolor=False, axis=False, gravity=False, relay=False, tandem=False, buried=False, lead=False, shared=False, trade=False, flash=False, peak=False, choice=False, long_lines=False, loose=False, debris=False, double=False, after=False, color_sweep=False, depth=False, room=False, hang=False, revisit=False):
    core = c.CDLL(core_path)
    folder = os.fsencode(folder)
    button = -1
    callbacks = []

    def hook(name, result, args, fn):
        callback = c.CFUNCTYPE(result, *args)(fn)
        callbacks.append(callback)
        getattr(core, 'retro_set_'+name)(callback)

    log = c.CFUNCTYPE(None, c.c_int, c.c_char_p)(lambda *_: None)
    def environment(cmd, arg):
        if cmd == 27:
            c.cast(arg, c.POINTER(c.c_void_p))[0] = c.cast(log, c.c_void_p).value
            return True
        if cmd in (9, 31):
            c.cast(arg, c.POINTER(c.c_char_p))[0] = folder
            return True
        if cmd == 3:
            c.cast(arg, c.POINTER(c.c_bool))[0] = True
            return True
        return cmd == 10

    u, ptr, size = c.c_uint, c.c_void_p, c.c_size_t
    hook('environment', c.c_bool, [u,ptr], environment)
    core.retro_init()
    hook('video_refresh', None, [ptr,u,u,size], lambda *args: None)
    hook('audio_sample_batch', size, [ptr,size], lambda data,n: n)
    hook('audio_sample', None, [c.c_int16,c.c_int16], lambda *args: None)
    hook('input_poll', None, [], lambda: None)
    hook('input_state', c.c_int16, [u,u,u,u], lambda port,dev,idx,key: int(not port and key == button))
    core.retro_get_memory_data.restype = ptr
    core.retro_get_memory_size.restype = size
    core.retro_load_game.restype = c.c_bool

    def run(n=1, key=-1):
        nonlocal button
        button = key
        for _ in range(n):
            core.retro_run()

    def tap(key):
        run(2, key)
        run(18)

    def boot(path, image):
        rom = Path(path).read_bytes()
        buf = c.create_string_buffer(rom)
        info = Game(os.fsencode(path), c.addressof(buf), len(rom), None)
        assert core.retro_load_game(c.byref(info))
        assert core.retro_get_memory_size(0) == len(image) == 8192
        data = core.retro_get_memory_data(0)
        assert data
        c.memmove(data, image, len(image))
        run(60)
        tap(3)
        run(18)
        for key in [7]*5+[3]:
            tap(key)
        return data, buf

    assert not (wide and (packed or extended))
    extension = bytes((i*13+i//256)&255 for i in range(512))
    promoted = False
    extra = None

    def elapsed():
        # gframe in system RAM freezes on the winning lock. Longer save
        # writes can move the first playable frame within a fixed pad trace.
        ram = core.retro_get_memory_data(2)
        assert ram and core.retro_get_memory_size(2) >= 32
        return int.from_bytes(c.string_at(ram+0x1e,2),"little")

    def flip_slot(data,version):
        ram=c.string_at(data,8192)
        i=ram[0x1801]
        slot=ram[3072*i:3072*(i+1)]
        ext=ram[0x1900+i*512:0x1b00+i*512]
        tail=ram[0x1f00+i*128:0x1f80+i*128]
        assert slot[4]==version and slot[12:16]==b"OK!\0",slot[:16]
        if version>=8:
            tail += ram[0x1d00+i*256:0x1e00+i*256]
        if version>=9:
            tail += ram[0x1850+i*88:0x18a8+i*88]
        if version==10:
            slot = slot[:16]+ram[16:3072]
            start = 3088+1528*i
            if slot[5] in (1,2):
                if slot[5] == 2:
                    ext = ram[0x1900:0x1b00]
                from file_pool import load
                side, _, body, logical = load(bytearray(ram))
                assert side == i and body == slot[16:] and logical[:512] == ext
                if slot[5] == 2:
                    logical += ram[0x1b00:0x1c68]
                return ram,slot,bytes(logical[512:])
            tail += ram[start:start+1304]
        if version==7:
            tail += ram[0x1d40+i*256:0x1e00+i*256]
        if version==6:
            tail += ram[0x1da0+i*256:0x1e00+i*256]
        assert binascii.crc_hqx(slot[:10]+slot[16:]+ext+tail,65535)==int.from_bytes(slot[10:12],"little")
        return ram,slot,tail

    def shared_ticks(slot,start):
        return sum((v>>7)<<(15-k) for k,v in enumerate(slot[start:start+16]))-512

    if turn or triage or sweep or salvage or lastcolor or axis or gravity or relay or tandem or buried or lead or shared or trade or flash or peak or choice or long_lines or loose or debris or double or after or color_sweep or depth or room or hang or revisit:
        # First STILL wins on the last file of one release, then the
        # first new file. Reload the battery between the two builds.
        moves = {613: ((7,7,7,2),(6,8,2)), 631: ((0,7,2),(8,6,6,6,2)),
                 649: ((6,2),(0,7,2)), 667: ((0,7,2),(8,6,6,6,2)),
                 685: ((7,2),(0,7,2)), 703: ((2,),(8,7,7,2)),
                 721: ((6,6,6,2),(0,6,2)), 739: ((7,7,2),(2,)),
                 757: ((0,6,6,6,2),(8,6,2)), 775: ((0,7,7,2),(6,6,2)),
                 793: ((7,7,2),(0,7,7,7,7,2)), 811: ((8,7,7,2),(6,2)), 829: ((8,2),(6,6,2)), 847: ((6,2),(8,2)), 865: ((6,2),(7,7,7,2)), 883: ((8,2),(0,7,7,7,2)), 901: ((0,7,2),(0,6,6,6,2)), 919: ((6,2),(0,7,7,7,2)), 937: ((6,6,2),(6,6,2)), 955: ((0,6,2),(0,7,7,7,7,2)), 973: ((6,2),(8,2)), 991: ((8,2),(0,6,2)), 1009: ((8,8,6,6,2),(8,7,7,2)), 1027: ((6,2),(0,7,7,7,7,2)), 1045: ((8,8,6,6,2),(0,6,2)), 1063: ((7,7,7,2),(2,)), 1081: ((8,2),(6,2))}
        # Version, first grade, first STILL clock, permanent bookmark.
        layout = {613:(6,128,182,127), 631:(7,128,182,109),
                  649:(8,128,166,91), 667:(9,384,438,73),
                  685:(10,472,526,55), 703:(10,562,616,37),
                  721:(10,652,706,19), 739:(10,742,796,1),
                  757:(10,832,886,1), 775:(10,922,976,19),
                  793:(10,1012,1066,37), 811:(10,1102,1156,55), 829:(10,1192,1246,73), 847:(10,1282,1336,91), 865:(10,1372,1426,109), 883:(10,1462,1516,127), 901:(10,1552,1606,145), 919:(10,1642,1696,163), 937:(10,1732,1786,181), 955:(10,1822,1876,199), 973:(10,1912,1966,217), 991:(10,2002,2056,235), 1009:(10,2092,2146,1), 1027:(10,2182,2236,19), 1045:(10,2272,2326,37), 1063:(10,2362,2416,55), 1081:(10,2452,2506,73)}
        first = next(n for n,selected in zip(layout,(turn,triage,sweep,salvage,lastcolor,axis,gravity,relay,tandem,buried,lead,shared,trade,flash,peak,choice,long_lines,loose,debris,double,after,color_sweep,depth,room,hang,revisit)) if selected)
        previous,prior_grade,prior_clock,_ = layout[first]
        version,grade,clock,bookmark = layout[first+18]
        def solve(number):
            for keys,delay in zip(moves[number],(220,330)):
                for key in keys:
                    tap(key)
                run(delay)
        try:
            data,buf=boot(old,bytes(8192))
            for key in (3,6,6,6,8):
                tap(key)
            run(70)
            solve(first)
            old_ram,prior,more=flip_slot(data,previous)
            ticks=int.from_bytes(more[prior_clock:prior_clock+2],"big")-512
            assert 0<ticks==elapsed() and more[prior_grade]==0x50
            core.retro_unload_game()
            data,buf=boot(new,old_ram)
            assert flip_slot(data,previous)[1:]==(prior,more)
            tap(7)
            tap(8)
            run(70)
            _,pending,extra=flip_slot(data,version)
            if depth or room or hang or revisit:
                assert pending[0x1b] == prior[0x1b] == 255
            elif color_sweep:
                assert pending[0x1b] == 255 and prior[0x1b] == 254
            elif tandem or buried or lead or shared or trade or flash or peak or choice or long_lines or loose or debris or double or after:
                assert pending[0x1b] == prior[0x1b] == 254
            if relay:
                assert pending[0x1b] == 254 and prior[0x1b] == 253
            assert pending[0x19]==bookmark and extra[clock]==1
            solve(first+18)
            saved,slot,extra=flip_slot(data,version)
            second=int.from_bytes(extra[clock:clock+2],"big")-512
            assert 0<second==elapsed() and extra[grade]==0x50,(second,elapsed())
            if lastcolor or axis or gravity or relay or tandem or buried or lead or shared or trade or flash or peak or choice or long_lines or loose or debris or double or after or color_sweep or depth or room or hang or revisit:
                assert extra[:grade] == more[:grade]
            elif salvage:
                assert extra[:472] == more
            elif sweep:
                assert extra[:384]==more
            else:
                assert extra[:128]+extra[192 if triage else 224:]==more
            core.retro_unload_game()
            data,buf=boot(new,saved)
            assert flip_slot(data,version)[1:]==(slot,extra)
            core.retro_unload_game()
            print(f"PASS case {first} to case {first+18} controller upgrade and reload",ticks,second)
        finally:
            core.retro_deinit()
        return

    if span:
        try:
            data,buf=boot(old,bytes(8192))
            for key in (3,6,6,6,8):
                tap(key)
            run(70)
            tap(2)
            run(210)
            for key in (0,7,7,7,2):
                tap(key)
            run(310)
            old_ram,prior,more=flip_slot(data,5)
            ticks=shared_ticks(prior,0x7d4)
            assert 0<ticks==elapsed() and more[108]==0x50
            core.retro_unload_game()
            data,buf=boot(new,old_ram)
            assert flip_slot(data,5)[1:]==(prior,more)
            tap(7)
            tap(8)
            run(70)
            _,pending,extra=flip_slot(data,6)
            assert pending[0x19]==127 and extra[128+54]==1
            for key in (7,7,7,2):
                tap(key)
            run(220)
            for key in (6,8,2):
                tap(key)
            run(330)
            saved,slot,extra=flip_slot(data,6)
            second=int.from_bytes(extra[182:184],"big")-512
            assert 0<second==elapsed() and extra[128]==0x50,(second,elapsed(),extra)
            assert shared_ticks(slot,0x7d4)==ticks and extra[:128]==more
            core.retro_unload_game()
            data,buf=boot(new,saved)
            assert flip_slot(data,6)[1:]==(slot,extra)
            core.retro_unload_game()
            print("PASS case 595 to case 613 controller upgrade and reload",ticks,second)
        finally:
            core.retro_deinit()
        return

    if flip:
        # An actual Three Ways save from the previous cartridge. Upgrade
        # by moving one category right after the cold boot on that case.
        try:
            data,buf=boot(old,bytes(8192))
            for key in (3,6,6,6,8):
                tap(key)
            run(70)
            tap(6)
            tap(2)
            run(240)
            tap(7)
            tap(2)
            run(310)
            old_ram,prior,more=flip_slot(data,4)
            ticks=shared_ticks(prior,0x9c0)
            assert 0<ticks==elapsed() and more[90]==0xd0
            core.retro_unload_game()
            data,buf=boot(new,old_ram)
            assert flip_slot(data,4)[1:]==(prior,more)
            tap(7)
            tap(8)
            run(70)
            _,pending,extra=flip_slot(data,5)
            assert pending[0x19]==145 and shared_ticks(pending,0x7d4)==-256
            tap(2)
            run(210)
            for key in (0,7,7,7,2):
                tap(key)
            run(310)
            saved,slot,extra=flip_slot(data,5)
            second=shared_ticks(slot,0x7d4)
            assert 0<second==elapsed() and extra[108]==0x50,(second,elapsed(),extra)
            assert shared_ticks(slot,0x9c0)==ticks and extra[90]==0x50
            core.retro_unload_game()
            data,buf=boot(new,saved)
            assert flip_slot(data,5)[1:]==(slot,extra)
            core.retro_unload_game()
            print("PASS case 577 to case 595 controller upgrade and reload",ticks,second)
        finally:
            core.retro_deinit()
        return

    def snapshot(data):
        ram = c.string_at(data,8192)
        i = ram[0x1801]
        assert i in (0,1)
        slot = ram[3072*i:3072*(i+1)]
        assert slot[:4] == b"MSAV" and slot[12:16] == b"OK!\0"
        tail = b""
        if promoted:
            start = 0x1900+i*512
            tail = ram[start:start+512]
            assert tail == extension
            if extra is None:
                assert slot[4] == 2 and slot[8:10] == b"\xf0\x0d"
            else:
                start = 0x1f00+i*128
                assert slot[4] == 3 and slot[8:10] == b"\x70\x0e"
                assert ram[start:start+128] == extra
                tail += extra
        assert binascii.crc_hqx(slot[:10]+slot[16:]+tail,65535) == int.from_bytes(slot[10:12],"little")
        return ram, slot

    try:
        data, buf = boot(old, bytes(8192))
        tap(3)  # STILL
        tap(8)
        run(42)
        tap(6)
        tap(6)
        tap(2)
        run(160)
        ram, slot = snapshot(data)
        assert slot[0x9c0] in (133,134)
        core.retro_unload_game()
        if extended:
            # Model a profile with every byte of the new storage in use.
            # The driver's own v1 promotion is tested by extended_sram.py.
            i = ram[0x1801]
            start = 0x1900+i*512
            ram = bytearray(ram)
            slot = bytearray(slot)
            slot[4] = 2
            slot[9] = 13
            crc = binascii.crc_hqx(slot[:10]+slot[16:]+extension,65535)
            slot[10:12] = crc.to_bytes(2,"little")
            ram[3072*i:3072*(i+1)] = slot
            ram[start:start+512] = extension
            ram = bytes(ram)
            promoted = True
        data, buf = boot(new, ram)
        assert snapshot(data)[1] == slot
        tap(3)  # NORMAL
        tap(8)
        run(35)
        for _ in range(2):
            run(1,6)
            run(1)
        run(48,5)
        run(160)
        final, both = snapshot(data)
        assert both[0x9c0] == slot[0x9c0] and both[0xc0] in (133,134)
        core.retro_unload_game()
        data, buf = boot(new, final)
        assert snapshot(data)[1] == both
        def open_file(first):
            # Start at case 1, passing Daily and Random on the way back.
            frames = Path(__file__).resolve().parents[1] / "src/field_frames.txt"
            total = 252 + len(frames.read_text().splitlines())
            assert (first - 1) % 18 == 0 and first <= total
            for _ in range(3 + (total - first) // 18):
                tap(6)
            tap(8)

        if height:
            assert extended and not (wide or packed)
            # Enter 559 from a v2 file with both first-case times.
            tap(3)
            open_file(559)
            run(50)
            extra = bytearray(128)
            extra[54] = 1
            pending, attempt = snapshot(data)
            assert attempt[0x1b] == 253 and attempt[0x19] == 181
            for key in [6,6,6,2]:
                tap(key)
            run(220)
            for key in [8,7,7,7,2]:
                tap(key)
            run(300)
            saved = c.string_at(data,8192)
            start = 0x1f00 + 128*saved[0x1801]
            ticks = int.from_bytes(saved[start+54:start+56],"big")-512
            assert 0 < ticks < 1500, ticks
            extra[0] = 13<<4
            extra[54:56] = (ticks+512).to_bytes(2,"big")
            saved, solved = snapshot(data)
            assert solved[0x9c0] == both[0x9c0] and solved[0xc0] == both[0xc0]
            core.retro_unload_game()
            data, buf = boot(new, saved)
            assert snapshot(data)[1] == solved
            print("PASS case 559 v3 controller promotion, solve and reload",ticks)
        if wide:
            # Case 451, normal save upgraded by the actual STILL bookmark.
            tap(3)
            open_file(451)
            run(50)
            expected = bytearray(512)
            expected[306] = 1
            extension = bytes(expected)
            promoted = True
            pending, attempt = snapshot(data)
            assert attempt[0x1b] == 199
            for key in [6,2]:
                tap(key)
            run(240)
            for key in [6,8,2]:
                tap(key)
            run(300)
            saved = c.string_at(data,8192)
            start = 0x1900+512*saved[0x1801]
            ticks = int.from_bytes(saved[start+306:start+308],"big")-512
            assert 0 < ticks < 1500, ticks
            expected[0] = 13<<4
            expected[306:308] = (ticks+512).to_bytes(2,"big")
            extension = bytes(expected)
            saved, solved = snapshot(data)
            assert solved[0x91d] == 1 and solved[0xc0] == both[0xc0]
            assert solved[0x9c0] == both[0x9c0]
            core.retro_unload_game()
            data, buf = boot(new, saved)
            assert snapshot(data)[1] == solved
            print("PASS case 451 controller promotion, solve and reload", ticks)
        if packed:
            # From case 1, go to STILL and open Forked Path 307. Keep the
            # inputs slow enough to be ordinary taps on a physical pad.
            tap(3)
            open_file(307)
            run(42)
            for key in [7]*3+[2]:
                tap(key)
            run(180)
            for key in [8]+[7]*4+[2]:
                tap(key)
            run(280)
            saved, expanded = snapshot(data)
            assert expanded[0x1b] == 55 and expanded[0x91d] == 1
            assert expanded[0x9c0] == slot[0x9c0] and expanded[0xc0] == both[0xc0]
            values = [expanded[0x9c0+90+18*i] for i in range(5)]
            assert all(v & 0x87 == 0 for v in values), values
            grade, h0, h1, lo, hi = [v >> 3 for v in values]
            assert elapsed() in (658,659), elapsed()
            assert grade == 13 and ((h0+16*h1-2)*256+lo+16*hi) == elapsed(), values
            core.retro_unload_game()
            data, buf = boot(new, saved)
            assert snapshot(data)[1] == expanded
            # Cross to the next category. In STILL the rotations, shifts
            # and locks are separate button taps on the same controller.
            tap(7)
            tap(8)
            run(50)
            for shifts in (4,3):
                for key in [0]+[7]*shifts+[2]:
                    tap(key)
                run(400)
            saved, split = snapshot(data)
            assert split[0x1b] == 73 and split[0x91d] == 2, (split[0x1b],split[0x91d])
            assert split[0x9c0+180] == 13<<3
            assert [split[0x9c0+90+18*i] for i in range(5)] == values
            a,b,d,e = split[0x480:0x484]
            assert (a|b|d|e)&15 == 0
            ticks = ((a+(b>>4)-2)<<8)+d+(e>>4)
            assert ticks == elapsed() and ticks in (744,745), (ticks,elapsed())
            core.retro_unload_game()
            data, buf = boot(new, saved)
            assert snapshot(data)[1] == split
            print("PASS packed cases 307 and 325, both case 1 records and reload",ticks)
        core.retro_unload_game()
        if promoted:
            print("PASS v2 extension intact across controller saves and reloads")
        print("PASS boot, two controller solves and both save reloads")
    finally:
        core.retro_deinit()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        check(*sys.argv[1:4], Path(tmp).resolve(), packed="--packed" in sys.argv[4:],
              extended="--extended" in sys.argv[4:], wide="--wide" in sys.argv[4:],
              height="--height" in sys.argv[4:], flip="--flip" in sys.argv[4:], span="--span" in sys.argv[4:], turn="--turn" in sys.argv[4:], triage="--triage" in sys.argv[4:], revisit="--revisit" in sys.argv[4:], hang="--hang" in sys.argv[4:], room="--room" in sys.argv[4:], depth="--depth" in sys.argv[4:], color_sweep="--color-sweep" in sys.argv[4:], after="--after" in sys.argv[4:], double="--double" in sys.argv[4:], debris="--debris" in sys.argv[4:], loose="--loose" in sys.argv[4:], long_lines="--long" in sys.argv[4:], choice="--choice" in sys.argv[4:], peak="--peak" in sys.argv[4:], flash="--flash" in sys.argv[4:], trade="--trade" in sys.argv[4:], shared="--shared" in sys.argv[4:], lead="--lead" in sys.argv[4:], buried="--buried" in sys.argv[4:], tandem="--tandem" in sys.argv[4:], relay="--relay" in sys.argv[4:], gravity="--gravity" in sys.argv[4:], axis="--axis" in sys.argv[4:], lastcolor="--lastcolor" in sys.argv[4:], salvage="--salvage" in sys.argv[4:], sweep="--sweep" in sys.argv[4:])
