"""VS trophy shelf lag (Carmelo 2026-12-07): after the match-win counts change, the whole shelf
must show the new cups within 2 frames.

CPU-vs-CPU VS game; the test pokes P1::wins/P2::wins through every transition (including the
3-0 -> 0-3 and 3-2 cases that exposed the old 9-frame lag) and counts the frames until the
shelf pixels show exactly those cups. The frame of the poke is frame 0.
  .venv/bin/python test/trophy_lag.py
"""
import sys
sys.path.insert(0, "test"); sys.path.insert(0, "ref")
from emu import KEY_START, Rom, setup_combo
from pause_commentary import nt, NT0, pause
ROM, LAB = "build/medschool.nes", "build/medschool.labels"
import numpy as np
def banners(game):
    page = nt(game, NT0)
    return [page[i:i+8] for i in (0xA4, 0xB4)]


def check_warning():
    # Both mascots see identical low bottles. Move one germ across
    # each upper warning row. Only that side's center should shake.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, chars=(3, 4))
    game.step(0, 24)
    state = game.nes.save()
    for side in (0, 1):
        for row in (2, 3):
            for col in range(8):
                game.nes.load(state)
                game.w(0x400 + 256*side + 8*row + col, 5)
                samples = set()
                for _ in range(8):
                    game.step()
                    samples.add((game.nes[0x243], game.nes[0x253]))
                expected = {(80, 208)}
                if 2 <= col <= 5:
                    expected.add((80,210) if side else (82,208))
                assert samples == expected, (side, row, col, samples)
    print("PASS mascot shake follows each bottle's own center")


def check_first_wave():
    # The left half clears the shaft, freeing the right to fall
    # three rows and complete a second line along the floor.
    for sender in (0, 1):
        for cascade in (False, True):
            game = Rom(ROM, LAB)
            game.start_game(0,0,27,37,mode=2,level2=0,speed2=0)
            game.step(0,36)
            side = f"P{sender+1}::"
            a,b = (game.r(side+k) for k in ("cur_a","cur_b"))
            assert a != b
            board = [0]*128
            board[120] = 5
            for row in (13,14,15):
                board[8*row+3] = 4+a
            if cascade:
                board[125:128] = [4+b]*3
            for i,cell in enumerate(board):
                game.w(0x400+256*sender+i,cell)
            game.w(game.L[side+"vcount"],sum(bool(v) for v in board))
            game.w(game.L[side+"locked"],9)
            history = []
            for _ in range(240):
                game.step(0 if sender else 4,1,4 if sender else 0)
                msg = banners(game)[sender]
                if not history or msg != history[-1]:
                    history.append(msg)
                if msg == b"SPEED UP":
                    break
            assert game.r(side+"vcount") == 1
            assert game.nes[0x391-sender] == (2 if cascade else 0)
            expected = [b" "*8,b" 1 LINE "]
            if cascade:
                expected.append(b" 2 LINES")
            assert history == expected+[b"SPEED UP"], (sender,cascade,history)
    print("PASS VS first line, gravity double, outgoing count and speed notice")


def check_incoming():
    # One human soft-drops into two columns while the other waits.
    # Add a crossing and then a delayed fourth line to grow the volley.
    for sender in (0,1):
        for count, speed_up in ((2, False), (3, False), (4, False), (4, True)):
            game = Rom(ROM, LAB)
            game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
            game.step(0, 36)
            side = f"P{sender+1}::"
            setup_combo(game, sender+1, count)
            if speed_up:
                # On the tenth lock show both waves before SPEED UP.
                game.w(game.L[side+"locked"], 9)
            recv = 1-sender
            queue = 0x390+recv
            base = 0x400+256*recv
            feedback = []
            for _ in range(240):
                game.step(0 if sender else 4, 1, 4 if sender else 0)
                pair = banners(game)
                assert pair[recv] == b" "*8
                if not feedback or feedback[-1] != pair[sender]:
                    feedback.append(pair[sender])
                if game.nes[queue]:
                    break
            # The crossing starts at three lines. Its loose half
            # completes a fourth after gravity, before junk is sent.
            labels = [b" "*8, b" 2 LINES" if count == 2 else b" 3 LINES"]
            if count == 4:
                labels.append(b" 4 LINES")
            assert feedback == labels, (sender, count, feedback)
            assert game.nes[queue] == count and game.nes[0x390+sender] == 0
            cols = game.ram(0x392+4*recv, count)
            colors = game.ram(0x39a+4*recv, count)
            assert len(set(cols)) == count and all(1 <= v <= 3 for v in colors)
            expected = [b" "*8]*2
            if speed_up:
                assert game.r(side+"speedups") == 1
                expected[sender] = b"SPEED UP"
            expected[recv] = f"JUNK   {count}".encode()
            game.step(0, 3)
            assert banners(game) == expected, (sender,count,banners(game))
            if count == 4:
                pause(game, p2=bool(recv))
                game.step(0, 32)
                pause(game, p2=bool(recv))
                game.step(0, 5)
                assert banners(game) == expected
                pending = game.nes.save()
                game.w(game.L[side+"state"], 5)
                game.step(0, 8)
                assert banners(game)[recv] == b"  LOSE  "
                game.nes.load(pending)
            for _ in range(100):
                game.step(4 if sender else 0, 1, 0 if sender else 4)
                if not game.nes[queue]:
                    break
            assert game.nes[queue] == 0
            assert [game.nes[base+x] for x in cols] == colors
            game.step(0, 3)
            expected[recv] = f"{count} GOT IN".encode()
            assert banners(game) == expected
    print("PASS VS queued attack counts, pause, result priority and delivery")


def check_immediate_delivery():
    # The left player finishes a double just as the right player
    # spawns. The queue is filled and emptied within one game tick.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
    game.step(0, 36)
    setup_combo(game, 1, 2)
    for _ in range(240):
        if game.r("P1::state") == 2 and game.r("P1::lines") == 2:
            break
        game.step(4)
    assert banners(game) == [b" 2 LINES", b" "*8]
    game.w(game.L["P2::state"], 0)
    ready = game.nes.save()
    game.step()
    assert game.r("P2::state") == 4 and game.nes[0x391] == 0
    cols = game.ram(0x396, 2)
    assert len(set(cols)) == 2
    for blocked in (0,1,2):
        game.nes.load(ready)
        for x in cols[:blocked]:
            game.w(0x500+x, 7)
        game.step(0, 4)
        assert [game.nes[0x500+x] for x in cols] == [7]*blocked + game.ram(0x39e, 2)[blocked:]
        expected = f"{2-blocked} GOT IN".encode()
        assert banners(game) == [b" "*8, expected], (blocked,banners(game))
        if not blocked:
            pause(game, p2=True)
            game.step(0, 32)
            pause(game, p2=True)
            game.step(0, 5)
            assert banners(game)[1] == expected
            for _ in range(360):
                if game.r("P2::state") != 4:
                    break
                game.step()
            assert game.r("P2::state") != 4
            game.step(0, 4)
            assert banners(game)[1] == b" "*8
    print("PASS immediate, partial and blocked arrivals across pause")


def check_interrupted_speed_notice():
    # A tenth lock starts SPEED UP. The other player's double
    # interrupts it partway through the next controllable capsule.
    for receiver, start in ((0, 39), (1, 39), (0, 40), (1, 40)):
        game = Rom(ROM, LAB)
        game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
        # Setup can span a different number of video frames. Align on
        # gameplay ticks and exercise both phases of alternate-tick DOWN.
        for _ in range(50):
            if game.r("gframe") == start:
                break
            game.step()
        assert game.r("gframe") == start
        setup_combo(game, 2-receiver, 2)
        player = f"P{receiver+1}::"
        for i in range(128):
            game.w(0x400+256*receiver+i, 5 if i == 127 else 0)
        for key, value in (("py", 15), ("pcnt", 69), ("locked", 9), ("vcount", 1)):
            game.w(game.L[player+key], value)
        game.step(4*receiver, 28, 4*(1-receiver))
        assert banners(game)[receiver] == b"SPEED UP"
        # The first throw ends on tick 27. With DOWN starting on
        # even parity the sender locks one tick later.
        arrival = 59 if start == 39 else 60
        game.step(0, arrival-29)
        assert game.nes[0x390+receiver] == 0
        game.step()
        assert game.nes[0x390+receiver] == 2
        game.step(0, 128-arrival)
        assert banners(game)[receiver] == b"JUNK   2"
        game.step(4*(1-receiver), 40, 4*receiver)
        assert game.r(player+"state") == 4  # junk in flight
        assert banners(game)[receiver] == b"2 GOT IN"
        for _ in range(320):
            if game.r(player+"state") == 1 and not game.r(player+"throw_t"):
                break
            game.step()
        assert game.r(player+"state") == 1 and not game.r(player+"throw_t")
        # The arrival tick still displayed SPEED UP. After delivery
        # the receiver gets the balance of 60 controllable ticks.
        game.step(0, 60-(arrival-27))
        assert banners(game)[receiver] == b"SPEED UP"
        game.step()
        assert banners(game)[receiver] == b" "*8, receiver
    print("PASS VS junk warnings suspend and resume speed notices")


def check_junk_clear():
    # Trigger an actual speed increase on lock ten. Interrupt the
    # following pair with a two-half volley in columns 3 and 7.
    # Only one side gets the color that completes its three germs.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
    game.step(0, 40)
    for side in (0, 1):
        p = f"P{side+1}::"
        base = 0x400 + 256*side
        for i in range(128):
            game.w(base+i, 7 if i in (106,114,122) else 5 if i == 127 else 0)
        for field, value in (("locked",9), ("vcount",4), ("pcnt",69), ("py",15)):
            game.w(game.L[p+field], value)
    game.step(0, 31)
    assert banners(game) == [b"SPEED UP"]*2
    start = game.nes.save()
    for receiver in (0, 1):
        game.nes.load(start)
        for side in (0, 1):
            game.w(0x390+side, 2)
            for j, col in enumerate((2,6)):
                game.w(0x392+4*side+j, col)
                game.w(0x39a+4*side+j, 3 if receiver == side else 1)
        history = [[], []]
        flash_ticks = 0
        for tick in range(440):
            key = 4 if tick < 38 else 0
            game.step(key, btn2=key)
            for side, banner in enumerate(banners(game)):
                seen = history[side]
                if not seen or seen[-1] != banner:
                    seen.append(banner)
            if game.r(f"P{receiver+1}::state") == 3:
                flash_ticks += 1
            if flash_ticks == 7:
                assert game.r(f"P{receiver+1}::vcount") == 1
                assert game.r(f"P{2-receiver}::vcount") == 4
                assert banners(game)[receiver] == b"JUNK POP", history
                pause(game)
                pause(game)
                game.step(0, 4)
                assert banners(game)[receiver] == b"JUNK POP"
        assert flash_ticks >= 8
        for side in (0, 1):
            expected = [b"SPEED UP", b"JUNK   2", b"2 GOT IN"]
            if side == receiver:
                expected.append(b"JUNK POP")
            assert history[side] == expected + [b"SPEED UP", b" "*8], history
    print("PASS incoming clears take priority over interrupted speed notices")


def check_headers():
    # Independent levels, all speeds, and both kinds of opponent.
    for mode, roles in ((1, (b"1P HUMAN", b"2P   CPU")),
                        (2, (b"1P HUMAN", b"2P HUMAN")),
                        (3, (b"1P   CPU", b"2P   CPU"))):
        game = Rom(ROM, LAB)
        game.start_game(3, 0, 27, 37, mode=mode, level2=20, speed2=2, nocopro=True)
        game.step(0, 32)
        for phase in ("start", "resume", "result", "next"):
            page = nt(game, NT0)
            footer = b"FIRST TO 3"
            if phase == "result":
                footer = KEY_START + b":MENU" if mode == 3 else KEY_START + b":NEXT"
            if mode != 3:
                assert page[558:562] != b"NEXT"
            assert page[27*32+11:27*32+21] == footer, (phase, mode, page[27*32+11:27*32+21])
            for x, role, setting in zip((4, 20), roles, (b"LV03 LOW", b"LV20  HI")):
                assert page[32+x:40+x] == role, (mode, phase, x, page[32+x:40+x])
                assert page[64+x:72+x] == setting, (mode, phase, x, page[64+x:72+x])
            if phase == "start":
                pause(game)
                game.step(0, 40)
                assert game.r("paused")
                pause(game)
                game.step(0, 10)
            elif phase == "resume":
                game.w(game.L["P1::state"], 5)
                game.step(0, 16)
                assert banners(game)[0] == b"  WIN!  "
            elif phase == "result":
                if mode != 3:
                    game.press(0x10)
                game.step(0, 230 if mode == 3 else 45)  # CPU exhibition advances automatically
                assert game.r("mstate") == 0 and game.r("round_no") == 2, (mode,game.r("mstate"),game.r("round_no"))
    print("PASS VS roles and independent levels and speeds through resume and next round")


def check_overscan(game, cue):
    # Crop 16 scanlines per edge. START must remain an inverted
    # keycap and every action glyph must be visible in the last row.
    frame = game.frame[16:-16, 16:-16]
    page = nt(game, NT0)
    pos = page.index(cue)
    row, col = divmod(pos, 32)
    for k in range(len(cue)):
        y, x = (row-2)*8, (col+k-2)*8
        glyph = frame[y:y+8, x:x+8]
        assert glyph.shape[:2] == (8,8), (row, col+k)
        white = np.all(glyph > 200, axis=2).sum()
        assert 0 < white < 64 and (white > 32) == (k < 5), (k, white)
    for base in (3, 19):
        edge = 26*32+base
        assert page[edge:edge+10] == bytes([0xA4]+[0xA1]*8+[0xA5])


def check_banners():
    for side in (1, 2):
        for wins in (0, 2):
            game = Rom(ROM, LAB)
            game.start_game(6, 1, 27, 37, mode=2, level2=6, nocopro=True, chars=(3, 4))
            game.step(0, 32)
            assert nt(game, NT0)[68:76] == b"LV06 MED"
            assert banners(game) == [b" " * 8] * 2
            game.w(game.L[f"P{side}::wins"], wins)
            game.w(game.L[f"P{side}::state"], 5)  # ST_WIN
            game.step(0, 16)
            assert game.r("mstate") == (2 if wins else 1)
            expected = [b"CHAMPION", b"  LOSE  "] if wins else [b"  WIN!  ", b"  LOSE  "]
            if side == 2:
                expected.reverse()
            assert banners(game) == expected, (side, wins, banners(game))
            for n, pose in enumerate((0x18, 0xA8), 1):
                slot = 0x240 + (n-1)*16
                lost = n != side
                assert game.nes[slot+1] == pose + 4*lost
                assert game.nes[slot+2] & 3 == int(lost)
            cue = KEY_START + b":MENU" if wins else KEY_START + b":NEXT"
            assert nt(game, NT0)[27*32+11:27*32+21] == cue
            check_overscan(game, cue)
            game.step(0x10 if side == 1 else 0, 1, 0x10 if side == 2 else 0)
            game.step(0, 45)
            if wins:
                assert game.r("mode") == 1
            else:
                assert nt(game, NT0)[27*32+11:27*32+21] == b"FIRST TO 3"
                assert game.r("mstate") == 0 and banners(game) == [b" " * 8] * 2
    print("PASS round and match banners for either winner")


def check_top_out():
    # Losing to the other player's clear and blocking one's own
    # spawn are different outcomes. Exercise a real spawn on each
    # side, including garbage delivered to an already full column.
    game = Rom(ROM, LAB)
    game.start_game(3, 0, 34, 37, mode=2, level2=3)
    game.step(0, 32)
    state = game.nes.save()
    for side in (0, 1):
        player = f"P{side+1}::"
        other = f"P{2-side}::"
        for col in (3, 4):
            for delivery in (False, True):
                game.nes.load(state)
                base = 0x400+side*256
                game.w(game.L[player+"state"], 0)
                if delivery:
                    for y in range(1, 16):
                        game.w(base+8*y+col, 5+y%3)
                    game.w(0x390+side, 1)
                    game.w(0x392+4*side, col)
                    game.w(0x39a+4*side, 1)
                    game.w(game.L[other+"wins"], 2)
                else:
                    game.w(base+col, 2)
                for _ in range(120):
                    game.step()
                    if game.r("mstate"):
                        break
                assert game.r(player+"state") == 6 and game.nes[base+col]
                assert game.r("round_winner") == 1-side
                game.step(0, 15)
                expected = b"CHAMPION" if delivery else b"  WIN!  "
                assert banners(game)[side] == b"TOP OUT!", (side, col, delivery, banners(game))
                assert banners(game)[1-side] == expected
                game.press(0x10, gap=32)
                if delivery:
                    assert game.r("mode") == 1
                else:
                    assert banners(game) == [b" "*8]*2
    print("PASS VS top-out reason for both spawn cells, direct and junk, round and match")


def check_decider():
    # Play both paths to 2-2. Drive the real round transitions and
    # verify that advancing, pausing and finishing replace the footer.
    for leader, mode in ((1, 2), (2, 2), (1, 3), (2, 3)):
        game = Rom(ROM, LAB)
        game.start_game(3, 0, 34, 37, mode=mode, level2=3, nocopro=True)
        game.step(0, 32)
        for i, winner in enumerate((leader, leader, 3-leader, 3-leader, leader)):
            cue = (b"FIRST TO 3" if i < 2 else
                   b"LAST ROUND" if i == 4 else f"{leader}P CAN WIN".encode())
            assert game.r("round_no") == i+1
            assert nt(game,NT0)[987:989] == b"\x99\x66"
            assert nt(game,NT0)[429:434] not in (b"MATCH", b"FINAL")
            assert nt(game, NT0)[27*32+11:27*32+21] == cue, (leader, i, nt(game, NT0)[27*32+11:27*32+21])
            if i >= 2:
                pause(game)
                game.step(0, 32)
                assert game.r("paused")
                pause(game)
                game.step(0, 8)
                assert nt(game, NT0)[27*32+11:27*32+21] == cue
            game.w(game.L[f"P{winner}::state"], 5)
            game.step(0, 10)
            assert nt(game, NT0)[27*32+11:27*32+21] == (KEY_START + b":MENU" if i == 4 or mode == 3 else KEY_START + b":NEXT")
            page = nt(game, NT0)
            card = (page[398:402],page[429:434],page[461:466])
            if i in (1,2):
                assert card == (f" {leader}P ".encode(),b"MATCH",b"POINT"), (i,card)
            elif i == 3:
                assert card == (b"2-2 ",b"FINAL",b"ROUND"), card
            else:
                assert page[398:402] == f" {winner}P ".encode()
                assert page[430:434] == b"WINS"
                assert page[461:466] == (b"MATCH" if i==4 else b"ROUND")
            assert page[987:989] == b"\x55\x55"
            if mode == 3:
                game.step(0, 230)
            else:
                game.press(0x10)
                game.step(0, 45)
        if mode == 3:
            assert game.r("round_no") == 1
            assert nt(game, NT0)[27*32+11:27*32+21] == b"FIRST TO 3"
        else:
            assert game.r("mode") == 1
    # The player who equalizes at 1-1 is the latest round winner.
    # Wait through the low-byte timer wrap and advance with pad two.
    for mode,side in ((1,2),(2,1),(2,2)):
        game = Rom(ROM, LAB)
        game.start_game(3,0,34,37,mode=mode,level2=3,nocopro=True)
        game.step(0,32)
        game.w(game.L[f"P{3-side}::wins"],1)
        game.w(game.L[f"P{3-side}::state"],6)
        for delay in (10,260):
            game.step(0,delay)
            assert game.r('P1::wins') == game.r('P2::wins') == 1
            page = nt(game,NT0)
            who = b"CPU " if mode==1 else f" {side}P ".encode()
            assert page[398:402] == who
            assert page[430:434] == b"WINS" and page[461:466] == b"ROUND"
            assert page[875:885] == KEY_START+b":NEXT"
        game.step(0,1,0x10)
        game.step(0,50)
        assert game.r('mstate') == 0
        assert nt(game,NT0)[987:989] == b"\x99\x66"
        assert nt(game,NT0)[461:466] != b"ROUND"
    print("PASS tied score credits latest round winner through timer wrap and pad two")
    print("PASS VS match point on either side and tied final round")


def check_received():
    # Inject two queued volleys and let the real spawn handlers
    # admit each half. A later queue at the result is still pending.
    for mode in (1,2,3):
        game = Rom(ROM,LAB)
        game.start_game(0,0,27,37,mode=mode,level2=0,nocopro=True)
        game.step(0,40)
        live = game.nes.save()
        for blocked, prior in (((0,1),0), ((2,0),0), ((2,3),0), ((1,0),98)):
            game.nes.load(live)
            for side, count in enumerate(blocked):
                player = ("P1::","P2::")[side]
                game.w(0x782a+side,prior)
                game.w(game.L[player+"state"],0)
                game.w(0x390+side,side+2)
                for i,x in enumerate((0,2,7)[:side+2]):
                    game.w(0x392+4*side+i,x)
                    game.w(0x39a+4*side+i,1)
                    if i<count:
                        game.w(0x400+256*side+x,7)
            game.step()
            values = [min(100,prior+2-blocked[0]),min(100,prior+3-blocked[1])]
            assert game.ram(0x782a,2)==values
            assert game.ram(0x390,2)==[0,0]
            game.w(0x390,2)
            game.w(game.L["P2::state"],5)
            game.step(0,12)
            page = nt(game,NT0)
            assert game.r("mstate")==1 and game.nes[0x390]==2
            if any(values):
                stamp = "".join(f"{v:2d} " if v<100 else "99;" for v in values)
                assert page[686:690]==b"JUNK" and page[717:722]==b"TAKEN"
                assert page[749:755]==stamp.encode(), (mode,values,page[749:755])
            else:
                assert page[686:690]!=b"JUNK"
            assert page[558:562]==(b"NEXT" if mode==3 else b"TIME")
            if mode!=3:
                game.press(0x10,gap=45)
                assert not game.r("mstate") and game.ram(0x782a,2)==[0,0]
                assert nt(game,NT0)[686:690]!=b"JUNK"
    print("PASS VS junk taken excludes blocked and pending halves, caps and resets")


def check_round_time():
    for suffix in ("","_pastel"):
        path = "build/medschool"+suffix
        for mode in (1,2):
            game = Rom(path+".nes",path+".labels")
            game.start_game(3,0,34,37,mode=mode,level2=3,nocopro=True)
            game.step(0,40)
            def elapsed():
                return game.r("gframe")+256*game.r("gframe",1)+65536*game.nes[0x782d]
            assert elapsed()<60
            before = elapsed()
            pause(game)
            game.step(0,80)
            pause(game)
            assert elapsed()==before
            seed = game.nes.save()
            for i,end in enumerate((59,60,3599,3600,65536,359999,360000,7*65536)):
                game.nes.load(seed)
                side = "P1::" if i%2 else "P2::"
                deciding = i%4>=2
                if deciding:
                    game.w(game.L[side+"wins"],2)
                game.w(game.L["gframe"],(end-1)&255)
                game.w(game.L["gframe"]+1,((end-1)>>8)&255)
                game.w(0x782d,(end-1)>>16)
                game.w(game.L[side+"state"],5)
                game.step(0,30)
                page = nt(game,NT0)
                expected = b"99:59\x3b" if end>=360000 else f"{end//3600:02}:{end//60%60:02} ".encode()
                assert page[558:562]==b"TIME" and page[589:595]==expected, (mode,end,page[589:595])
                assert page[875:885]==KEY_START+(b":MENU" if deciding else b":NEXT")
                if end==65536:
                    game.step(0,280)
                    assert nt(game,NT0)[589:595]==expected and elapsed()==end
                    game.step(0,1,0x10)
                    game.step(0,42)
                    assert elapsed()<60 and not game.r("mstate")
                    assert nt(game,NT0)[558:562]!=b"TIME"
    print("PASS human VS round time through pause, wrap, cap and next round")


def check_exhibition_exit():
    game = Rom(ROM, LAB)
    game.start_game(3, 0, 34, 37, mode=3, level2=3, nocopro=True)
    game.step(0, 40)
    live = game.nes.save()
    battery = game.ram(0x6000, 0x1800)
    for prior in (0, 2):
        game.nes.load(live)
        game.w(game.L["P2::wins"], prior)
        game.w(game.L["P2::state"], 5)
        game.step(0, 12)
        result = game.nes.save()
        for port in (1, 2):
            game.nes.load(result)
            game.step(0x10 if port == 1 else 0, 1, 0x10 if port == 2 else 0)
            game.step(0, 40)
            assert game.r("mode") == 1, (prior, port, game.r("mode"))
            assert game.nes[0x305] == 3  # cfg_mode
            assert game.ram(0x6000, 0x1800) == battery
        game.nes.load(result)
        assert nt(game, NT0)[27*32+11:27*32+21] == KEY_START + b":MENU"
        # A tap on the last visible START:MENU must beat the automatic
        # rematch. Check the rendered text, since the tilemap also survives
        # into forced blank while the next board is being built.
        game.step()
        footer = game.frame[224:232, 88:168].copy()
        assert np.any(footer != footer[0, 0])
        game.w(game.L["mtimer"], 196)
        for tick in range(4):
            game.step()
            assert np.array_equal(footer, game.frame[224:232, 88:168]), tick
            late = game.nes.save()
            for port in (1, 2):
                game.nes.load(late)
                game.step(0x10 if port == 1 else 0, 1, 0x10 if port == 2 else 0)
                game.step(0, 40)
                assert game.r("mode") == 1, (prior, port, tick)
                assert game.nes[0x305] == 3
                assert game.ram(0x6000, 0x1800) == battery
            game.nes.load(late)
        game.nes.load(result)
        # Check the published frame after each countdown transition,
        # including the last frame before the digit changes. The badge
        # and menu key must survive all three transfers.
        for tick, digit in ((15,3), (79,3), (82,2), (139,2), (142,1), (198,1)):
            game.step(0, tick-game.r("mtimer"))
            card = nt(game, NT0)
            event = b"MATCH" if prior else b"ROUND"
            assert card[461:466] == event
            assert card[494:498] == card[526:530] == b"    "
            assert card[558:562] == b"NEXT" and card[589:594] == event
            assert card[622:626] == f"IN {digit}".encode(), (prior, tick, card[622:626])
            assert card[875:885] == KEY_START+b":MENU"
        assert game.r("mstate") == (2 if prior else 1)
        game.step(0, 39)
        assert nt(game, NT0)[558:562] != b"NEXT"
        assert game.r("mode") == 2 and not game.r("mstate")
        assert game.r("round_no") == (1 if prior else 2)
        assert game.r("P2::wins") == (0 if prior else 1)
        assert nt(game, NT0)[27*32+11:27*32+21] == b"FIRST TO 3"
        assert game.ram(0x6000, 0x1800) == battery
    print("PASS CPU countdown for automatic rounds and rematches")
    print("PASS CPU exhibition exit on either pad and automatic continuation")


def check_falling_warning():
    # An incoming single passes through all four danger rows. A
    # pre-existing stack on the other side of the neck must stay visible.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 34, 37, mode=2, level2=0, speed2=0, chars=(3,4))
    game.step(0, 40)
    initial = game.nes.save()
    for side in (0, 1):
        base = 0x400+256*side
        state = game.L[f"P{side+1}::state"]
        for fill, col in ((16,4), (1,4), (2,3)):
            game.nes.load(initial)
            for i in range(128):
                game.w(base+i, 5 if i == 120 else 0)
            game.w(game.L[f"P{side+1}::vcount"], 1)
            for y in range(fill,16):
                game.w(base+8*y+col, 1+y%2)
            game.w(state, 0)
            game.w(0x390+side, 1)
            game.w(0x392+side*4, 3)
            game.w(0x39a+side*4, 3)
            blink = set()
            shake = set()
            for frame in range(300):
                game.step()
                if game.nes[state] != 4:
                    assert frame >= 24
                    break
                blink.add(tuple(game.nes[0x220+8*side+4*j] != 255 for j in (0,1)))
                shake.add(game.nes[0x243+16*side])
            assert game.nes[state] == 2
            assert blink == {(False,False), (False,fill==1)}, (side,fill,blink)
            x = 80+128*side
            assert shake == ({x,x+2} if fill < 16 else {x}), (side,fill,shake)
            assert game.nes[base+8*(fill-1 if col==3 else 15)+3] == 3
            game.step(0, 3)
            seen = set()
            for _ in range(20):
                game.step()
                seen.add(tuple(game.nes[0x220+8*side+4*j] != 255 for j in (0,1)))
            assert seen == {(False,False), (fill==2,fill==1)}, (side,fill,seen)
    print("PASS neck and mascot warnings track settled stacks through incoming junk")


def check_landing_warning():
    # The last gravity pass can't tell whether the arriving halves
    # will vanish. Try a match and a miss at both warning boundaries.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 34, 37, mode=2, level2=0, speed2=0, chars=(3,4))
    game.step(0, 40)
    initial = game.nes.save()
    for top in (2,4):
        def warning(side):
            if top == 2:
                return game.nes[0x220+8*side] != 255
            return game.nes[0x243+16*side] != 80+128*side

        for match in (True,False):
            game.nes.load(initial)
            for side in (0,1):
                for i in range(128):
                    y,x = divmod(i,8)
                    cell = 0
                    if x in (3,7) and y >= top:
                        cell = 3 if y < top+3 else 1+y%2+(4 if y == 15 else 0)
                    game.w(0x400+256*side+i,cell)
                game.w(game.L[f"P{side+1}::vcount"],2)
                game.w(game.L[f"P{side+1}::state"],0)
                game.w(0x390+side,2)
                for j,x in enumerate((3,7)):
                    game.w(0x392+side*4+j,x)
                    game.w(0x39a+side*4+j,3 if match else 1)
            for _ in range(90):
                if (game.r("P1::timer") == 15 and game.r("P1::state") == 4
                        and game.nes[0x400+8*(top-1)+3]):
                    break
                game.step()
            else:
                raise AssertionError("volley never landed")
            landed = game.nes.save()
            seen = [set(),set()]
            for phase in range(16):
                game.nes.load(landed)
                game.w(game.L["nmi_count"],phase)
                game.step()
                for side in (0,1):
                    assert game.r(f"P{side+1}::state") == 2
                    assert not warning(side), ("premature warning",side,top,match,phase)
                game.step()
                for side in (0,1):
                    assert game.r(f"P{side+1}::state") == (3 if match else 0)
                    assert game.nes[0x400+256*side+8*(top-1)+3] == (0 if match else 1)
                    if not match:
                        seen[side].add(warning(side))
                    elif top == 2:
                        assert not warning(side)
            if not match:
                assert seen == [{False,True}]*2
    print("PASS junk landing holds warnings through the clear check on both sides")


def check_result_previews():
    # On the last spawn the preview pair moves into the neck warning.
    # Both halves must disappear from the shelf, even on the winning side.
    for suffix in ("", "_pastel"):
        name = "build/medschool"+suffix
        game = Rom(name+".nes",name+".labels")
        game.start_game(6,1,27,37,mode=2,level2=6,nocopro=True)
        game.step(0,40)
        live = game.nes.save()
        def rows():
            return game.ram(0x210,16)[::4]
        for side in (0,1):
            for wins in (0,2):
                game.nes.load(live)
                assert rows()==[55]*4
                pair = tuple(game.ram(0x211+side*8,5)[::4])
                game.w(0x403+256*side,7)
                game.w(game.L[f"P{side+1}::state"],0)
                game.w(game.L[f"P{2-side}::wins"],wins)
                game.step(0,8)
                assert game.r("mstate")==1+bool(wins)
                neck = 0x220+side*8
                poses=set()
                for _ in range(34):
                    assert rows()==[255]*4, (side,wins,rows())
                    assert game.ram(neck,8)[::4]==[71,71]
                    poses.add(tuple(game.ram(neck+1,5)[::4]))
                    game.step()
                assert poses=={pair,(0x72,0x72)}, poses
                if not wins:
                    game.press(0x10,gap=45)
                    assert game.r("round_no")==2 and rows()==[55]*4
    print("PASS VS top-out uses one blocked pair and retires both previews")


def check_double_top_out():
    game = Rom(ROM, LAB)
    game.start_game(3, 0, 34, 37, mode=2, level2=3)
    game.step(0, 32)
    initial = game.nes.save()
    for prior in (0, 2):
        for delivery in (False, True):
            game.nes.load(initial)
            for side in (0, 1):
                player = f"P{side+1}::"
                game.w(game.L[player+"wins"], prior)
                game.w(game.L[player+"state"], 0)  # attempt both spawns
                col = 3 + side
                base = 0x400 + side*256 + col
                if delivery:
                    for row in range(1, 16):
                        game.w(base+8*row, 5+row%3)
                    game.w(0x390+side, 1)
                    game.w(0x392+4*side, col)
                    game.w(0x39a+4*side, 1)
                else:
                    game.w(base, 2)
            for _ in range(120):
                game.step()
                if game.r("mstate"):
                    break
            game.step(0, 8)
            assert game.r("P1::state") == game.r("P2::state") == 6
            assert game.r("mstate") == (2 if prior else 1)
            assert game.r("round_winner") == 0
            assert game.r("P1::wins") == prior+1 and game.r("P2::wins") == prior
            expected = b"CHAMPION" if prior else b"  WIN!  "
            assert banners(game) == [expected, b"TIE > 1P"], banners(game)
    print("PASS simultaneous top-outs from direct blocks and incoming junk")


def check_result_flash():
    # One board finishes while its opponent's crossing is flashing.
    # A loose half above the crossing would trigger another clear
    # if the result accidentally continued processing gravity.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
    game.step(0, 40)
    initial = game.nes.save()
    for loser in (0,1):
        for prior in (0,2):
            game.nes.load(initial)
            for side in (0,1):
                setup_combo(game, side+1, 4 if side==loser else 2, finish=True)
                game.w(game.L[f"P{side+1}::wins"],prior)
            for tick in range(100):
                delayed = 0 if tick < 26 else 4
                game.step(delayed if loser==0 else 4, btn2=delayed if loser==1 else 4)
                if game.r("mstate"):
                    break
            player = f"P{loser+1}::"
            base = 0x400+256*loser
            assert game.r("mstate") == (2 if prior else 1)
            assert game.r(player+"state") == 3 and game.r(player+"timer") >= 7
            board = game.ram(base,128)
            assert board[89] and not board[97] and game.r(player+"vcount") == 3
            def field():
                page = nt(game,NT0)
                return [page[(10+y)*32+4+16*loser+x] for y in range(16) for x in range(8)]
            game.step(0,5)
            assert sum(0x99 <= t <= 0x9b for t in field()) == 11
            game.step(0,55)
            tiles = field()
            assert [i for i,t in enumerate(tiles) if t != 0x80] == [89,105,113,121], tiles
            assert game.ram(base,128)==board and game.r(player+"vcount")==3
            assert game.r("round_winner")==1-loser and game.r(player+"wins")==prior
            assert banners(game)[loser] == b"  LOSE  "
    print("PASS VS round and match end retire active flashes without continuing cascades")


def check_simultaneous_clear():
    # Both last germs can disappear before either cascade finishes.
    # Only a finish on the same tick uses the first-player tiebreak.
    game = Rom(ROM, LAB)
    game.start_game(0, 0, 27, 37, mode=2, level2=0, speed2=0)
    game.step(0, 40)
    for player in (1, 2):
        setup_combo(game, player, 2, finish=True)
    initial = game.nes.save()
    for prior in (0, 2):
        for late in (0, 1, 2):
            game.nes.load(initial)
            game.w(game.L["P1::wins"], prior)
            game.w(game.L["P2::wins"], prior)
            for tick in range(150):
                game.step(0 if late == 1 and tick < 2 else 4, 1,
                          0 if late == 2 and tick < 2 else 4)
                if game.r("mstate"):
                    break
            game.step(0, 8)
            winner = int(late == 1)
            assert game.r("mstate") == (2 if prior else 1)
            assert game.r("round_winner") == winner
            for side in (0, 1):
                player = f"P{side+1}::"
                assert game.r(player+"vcount") == 0
                assert game.r(player+"wins") == prior + (side == winner)
                assert (game.r(player+"state") == 5) == (not late or side == winner)
            expected = [b"CHAMPION" if prior else b"  WIN!  ",
                        b"  LOSE  " if late else b"TIE > 1P"]
            if winner:
                expected.reverse()
            assert banners(game) == expected, (prior,late,banners(game))
    print("PASS simultaneous last clears and staggered zero-germ finishes")


check_immediate_delivery()
check_interrupted_speed_notice()
check_junk_clear()
check_result_previews()
check_double_top_out()
check_simultaneous_clear()
check_result_flash()
check_falling_warning()
check_landing_warning()
check_received()
check_round_time()
check_exhibition_exit()
check_decider()
check_top_out()
check_first_wave()
check_incoming()
check_headers()
check_banners()
check_warning()
LIMIT = 2
r = Rom(ROM, LAB); r.start_game(6, 1, 0x12, 0x34, mode=3, level2=6, speed2=1, nocopro=True)
def run(n=1):
    for _ in range(n):
        r.step(0)
run(300)
EXP = {0: [0, 0, 0], 1: [1, 0, 0], 2: [1, 1, 0], 3: [1, 1, 1]}
def shelf():
    f = np.asarray(r.frame).astype(int); out = []
    for x0 in (112, 128):
        row = []
        for y0 in (8, 24, 40):
            blk = f[y0:y0+16, x0:x0+16, :3]
            row.append(1 if ((blk[..., 0] > 200) & (blk[..., 1] > 180) & (blk[..., 2] < 200)).sum() > 40 else 0)
        out.append(sum(row) if row in EXP.values() else -1)
    return out
seq = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (3, 0), (0, 3), (3, 2), (2, 3), (0, 0), (3, 3)]
ok = True; worst = 0
for w1, w2 in seq:
    r.w(r.L["P1::wins"], w1); r.w(r.L["P2::wins"], w2)
    lag = None
    for f in range(30):
        run(1)
        if (r.r("P1::wins"), r.r("P2::wins")) != (w1, w2):
            print(f"wins {w1}-{w2}: game changed the win counts (round ended)"); break
        if shelf() == [w1, w2]:
            lag = f; break
    if lag is None:
        raise AssertionError(f"trophy shelf never reached {w1}-{w2}")
    good = lag <= LIMIT; ok &= good; worst = max(worst, lag)
    print(f"wins {w1}-{w2}: shelf correct after {lag} frame(s) {'OK' if good else 'FAIL'}")
    run(20)
print(f"worst lag {worst} (limit {LIMIT})")
print("PASS  trophy shelf lag" if ok else "FAIL  trophy shelf lag")
sys.exit(0 if ok else 1)
