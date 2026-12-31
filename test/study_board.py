"""Check the untimed coach page against all 85 actual drill openings."""
import sys
from pathlib import Path

from training_mode import (Rom, ROM, LAB, TRN_LESSONS, enter_picker, wait_for_play,
                           BTN_LEFT, BTN_RIGHT, BTN_START, BTN_A, BTN_B, BTN_SEL, BTN_DOWN)
from fellowship import frames

sys.path.insert(0, "tools")
import gen_puzzles as gp
from gen_lessons import cards, lessons
from pause_commentary import nt, NT0


def opening(r):
    par = r.nes[0x7818]
    return (r.ram(0x400, 128), r.ram(0x311, par+1), r.ram(0x7818, 3),
            r.r("P1::speed"), r.r("P1::vcount"))


def incoming(screen):
    """Read each announced batch from the eight columns on the study card."""
    batches = []
    for turn, row in enumerate((17,19,21), 1):
        start = row*32+15
        if screen[start] != ord(str(turn)):
            break
        cells = screen[start+3:start+11]
        assert all(0xE0 <= v <= 0xE3 for v in cells), cells
        batch = [(col,v & 3) for col,v in enumerate(cells) if v != 0xE0]
        assert batch
        batches.append(batch)
    return batches


def check_par(title, objective, opening, study):
    board, queue, (par, goal, target), _, _ = opening
    batches = incoming(study)
    lesson = int(title[:2])
    expected = {28:1, 29:1, 30:1, 31:1, 37:2, 38:2, 39:2, 40:3, 56:3}.get(lesson, 0)
    assert len(batches) == expected, (title, batches)
    if lesson == 8:
        # The two supports must be assembled in order. Changing the
        # final red orientation is fine if it still releases both.
        setups = set()
        for first in gp.reachable_locks(board):
            mid, _, _ = gp.lock_capsule(board,queue[0],*first)
            for second in gp.reachable_locks(mid):
                if second[2] >= 2:  # symmetric blue pair
                    continue
                after, _, _ = gp.lock_capsule(mid,queue[1],*second)
                if gp.solve_puzzle(after,queue[2:],goal,target,1):
                    setups.add((first,second))
        assert setups == {((1,13,0),(5,11,0))}, setups
    if lesson == 16:
        # Only a vertical cut on the left can still reach three waves.
        # The opening double has two equivalent orientations per axis.
        viable = []
        for first in gp.reachable_locks(board):
            if first[2] >= 2:
                continue
            mid, _, _ = gp.lock_capsule(board, queue[0], *first)
            if gp.solve_puzzle(mid, queue[1:], goal, target, par-1):
                viable.append(first)
        assert viable == [(0,10,1)], viable
    if lesson == 10:
        doubles, wins = set(), set()
        for first in gp.reachable_locks(board):
            mid, waves, lines = gp.lock_capsule(board,queue[0],*first)
            assert gp.count_viruses(mid)
            if lines == 2:
                assert waves == 1 and gp.count_viruses(mid) == 2
                doubles.add(first)
            for last in gp.reachable_locks(mid):
                end, _, hits = gp.lock_capsule(mid,queue[1],*last)
                if not gp.count_viruses(end):
                    assert hits == 2 and not last[2] % 2
                    wins.add((first,last[:2]))
        assert doubles == {(1,8,0),(2,8,2)}
        assert wins == {((1,8,0),(3,8)),((1,8,0),(3,12))}, wins
    if lesson == 11:
        # Either yellow tower offers an immediate clear. Only the
        # shorter cap opens a crossing for the second turn.
        openings, wins = set(), set()
        for first in gp.reachable_locks(board):
            after, waves, _ = gp.lock_capsule(board, queue[0], *first)
            if waves:
                openings.add(first[0])
            for last in gp.reachable_locks(after):
                end, _, lines = gp.lock_capsule(after, queue[1], *last)
                if not gp.count_viruses(end):
                    wins.add((first[0], first[1], first[2] % 2, last, lines))
        assert openings == {1,6} and wins == {(6,10,1,(6,12,1),2)}, (openings,wins)
    if lesson == 12:
        doubles, wins = set(), set()
        for first in gp.reachable_locks(board):
            mid, waves, lines = gp.lock_capsule(board,queue[0],*first)
            assert gp.count_viruses(mid) == 2
            if lines == 2:
                doubles.add(first)
            for last in gp.reachable_locks(mid):
                end, _, hits = gp.lock_capsule(mid,queue[1],*last)
                if not gp.count_viruses(end):
                    assert mid[104:110] == [7,3,0,0,3,7]
                    assert hits == 1 and not last[2] % 2
                    wins.add((first,last[:2]))
        assert doubles == {(2,10,2),(6,10,0)}
        assert wins == {((2,10,2),(2,13))}, wins
    if lesson == 17:
        # All three germs can disappear on either edge of the right
        # stack. Only the bridge also clears the two fallen halves.
        finishes = set()
        for first in gp.reachable_locks(board):
            after, waves, _ = gp.lock_capsule(board, queue[0], *first)
            assert gp.count_viruses(after)
            for last in gp.reachable_locks(after):
                end, _, _ = gp.lock_capsule(after, queue[1], *last)
                if not gp.count_viruses(end):
                    assert first == (3,11,2) and waves == 2
                    finishes.add((last[0], last[2] % 2, sum(map(bool,end))))
        assert finishes == {(2,0,0),(3,1,3),(7,1,3)}, finishes
    if lesson == 19:
        # Both ends of the red row remove both red germs. Only
        # the double cut releases the linked half over the blue gap.
        cuts, wins = set(), set()
        for first in gp.reachable_locks(board):
            after, _, lines = gp.lock_capsule(board, queue[0], *first)
            assert gp.count_viruses(after)
            if gp.count_viruses(after) == 1:
                cuts.add((first[0], lines, after[10*8+4]))
            for last in gp.reachable_locks(after):
                end, _, _ = gp.lock_capsule(after, queue[1], *last)
                if not gp.count_viruses(end):
                    wins.add((first[0], first[2]%2, last[0], last[2]%2))
        assert cuts == {(0,2,3), (4,1,0)}, cuts
        assert wins == {(0,1,7,1)}, wins
    if lesson == 18:
        # Either two cascades or two simultaneous clears send twice.
        # Count actual lines on each turn, not just germs or total lines.
        wins = set()
        for first in gp.reachable_locks(board):
            after, depth, lines = gp.lock_capsule(board, queue[0], *first)
            if lines < 2:
                continue
            for last in gp.reachable_locks(after):
                end, waves, hits = gp.lock_capsule(after, queue[1], *last)
                if hits >= 2 and not gp.count_viruses(end):
                    wins.add((first, last, depth, waves))
        assert wins == {((4,9,0),(5,9,0),2,2), ((5,9,2),(4,12,2),1,1),
                        ((5,9,2),(4,12,3),1,2)}, wins
    if lesson == 22:
        # Both sides cascade, but only a crossing clear uncaps blue.
        starts, finishes = set(), set()
        for first in gp.reachable_locks(board):
            after, waves, lines = gp.lock_capsule(board, queue[0], *first)
            assert gp.count_viruses(after)
            if waves >= 2:
                starts.add((first, lines, after[9*8+5]))
            for last in gp.reachable_locks(after):
                end, depth, hits = gp.lock_capsule(after, queue[1], *last)
                if not gp.count_viruses(end):
                    assert first == (1,8,2)
                    finishes.add((last, depth, hits))
        assert starts == {((1,8,2),3,0), ((6,10,1),2,2)}, starts
        assert finishes == {((4,9,0),1,1), ((5,9,3),1,1), ((5,9,2),2,2)}, finishes
    if lesson == 26:
        # Count all attack routes. Either upright opener can earn
        # credit without releasing the germ below the other color.
        paths = [(board, ())]
        for pill in queue[:3]:
            following = []
            for before, path in paths:
                for pose in gp.reachable_locks(before):
                    after, waves, lines = gp.lock_capsule(before, pill, *pose)
                    if lines >= 2:
                        following.append((after, path+(pose,)))
            paths = following
        assert len(paths) == 4
        assert sorted(gp.count_viruses(b) for b,_ in paths) == [0,1,1,2]
        assert [p for b,p in paths if not gp.count_viruses(b)] == [
            ((0,8,2),(3,8,2),(6,9,2))]
    if lesson == 27:
        # Exactly one continuation earns a cascade at each step.
        # Follow the half released by the previous cascade, first
        # yellow into the column, then blue onto the next stack.
        state = board
        for pill, required, cell, color in zip(queue,
                [(0,6,0),(2,10,0),(6,11,0)], [90,102,102], [2,3,0]):
            cascades = {}
            for pose in gp.reachable_locks(state):
                after, waves, lines = gp.lock_capsule(state, pill, *pose)
                if waves >= 2:
                    cascades[pose] = after
            assert set(cascades) == {required}, cascades.keys()
            state = cascades[required]
            assert state[cell] == color
        assert not gp.count_viruses(state)
    if lesson == 33:
        attacks = {}
        for pose in gp.reachable_locks(board):
            after, waves, lines = gp.lock_capsule(board, queue[0], *pose)
            if lines >= 2:
                attacks[pose] = waves, lines, gp.count_viruses(after)
        assert attacks == {(6,12,0):(1,2,5), (3,14,2):(2,3,0)}, attacks
        assert not gp.is_straight_drop_reachable(board, 3, 14, 2)
    if lesson in (49,52,60):
        # Count all reachable ways to earn the required credit on every
        # lock. Once a drop misses, no later chain can make up for it.
        paths = [(board, (), ())]
        for turn, pill in enumerate(queue[:par]):
            following = []
            for before, path, history in paths:
                for pose in gp.reachable_locks(before):
                    after, waves, lines = gp.lock_capsule(before, pill, *pose)
                    hit = {49: waves > 0, 52: lines >= 2,
                           60: waves in (1,2) and history.count(waves)<2}[lesson]
                    if hit and (turn == par-1 or gp.count_viruses(after)):
                        following.append((after, path + ((pose[0], pose[2], lines),), history+(waves,)))
            paths = following
        wins = {path for after, path, _ in paths if not gp.count_viruses(after)}
        if lesson == 49:
            assert wins == {((0,1,1), (1,1,1), (5,0,1), fourth, (0,2,2))
                            for fourth in ((6,0,1), (6,1,1), (5,2,1))}, wins
        elif lesson == 52:
            # Flat and upright cuts can open the center. All must then
            # take both crosses at once, followed by the two wall pairs.
            assert len(wins) == 4, wins
            assert {path[3:] for path in wins} == {((3,2,4),(0,0,2),(6,0,2))}, wins
        else:
            # Either center pair can go first. Both walls require uprights.
            poses = {tuple((x,o) for x,o,_ in path) for path in wins}
            assert poses == {((2,0), (0,1), (4,0), (7,3)),
                             ((4,2), (0,1), (2,2), (7,3))}, poses
    if objective in ("OBJ_RUN", "OBJ_SEND", "OBJ_RELAY", "OBJ_PULSE"):
        # At most one credit per locked capsule, even for a long chain.
        assert target == par, title
        return
    # Relax the timer and the ban on early matches. Even with those
    # removed the board must still require every advertised drop.
    if objective in ("OBJ_HOLD", "OBJ_TIME"):
        goal = gp.OBJ_CLEAR_ALL
    if lesson in (41,42):
        # Exclude the old flat clear in 41 and the right-side tuck in 42.
        wins = []
        for pose in gp.reachable_locks(board):
            after, waves, lines = gp.lock_capsule(board,queue[0],*pose)
            if waves >= 2 or not gp.count_viruses(after):
                wins.append((pose,waves,lines,gp.count_viruses(after)))
        assert wins == [((0,12 if lesson == 41 else 14,1),2,3,0)], wins
    if lesson == 43:
        # Both locks, including possible tucks. Only the flat bridge
        # followed by the left release should clear all four germs.
        wins = []
        for first in gp.reachable_locks(board):
            after, setup, _ = gp.lock_capsule(board,queue[0],*first)
            for last in gp.reachable_locks(after):
                end, waves, lines = gp.lock_capsule(after,queue[1],*last)
                if not gp.count_viruses(end):
                    wins.append((first,last,setup,waves,lines))
        assert wins == [((3,12,2),(0,13,1),0,3,4)], wins
    if lesson in (44,45,65):
        # Include tucks and both rotation directions. The old Twin
        # Levers board allowed nine routes, including two flat drops.
        wins = []
        for first in gp.reachable_locks(board):
            after, w1, _ = gp.lock_capsule(board,queue[0],*first)
            for second in gp.reachable_locks(after):
                end, w2, _ = gp.lock_capsule(after,queue[1],*second)
                if not gp.count_viruses(end):
                    wins.append((first,second,w1,w2))
        if lesson == 65:
            # Either turn works for a double. Keep the four original
            # landings and exclude flat or tucked shortcuts.
            expected = [((1,13,a),(6,13,b),1,1) for a in (1,3) for b in (1,3)]
        elif lesson == 44:
            expected = [((3,12,0),(0,13,1),0,3)]
        else:
            expected = [((1,10,1),(6,10,3),2,2)]
        assert sorted(wins) == expected, (title,wins)
    if lesson == 46:
        wins = []
        for pose in gp.reachable_locks(board):
            after, waves, _ = gp.lock_capsule(board,queue[0],*pose)
            if not any(after):
                wins.append((pose,waves))
        assert wins == [((4,15,2),3)] and not gp.is_straight_drop_reachable(board,4,15,2)
    if lesson in (82,84):
        # Each board has just one winning quiet setup. Check
        # every reachable landing, including overhangs and wall kicks.
        wins = []
        for first in gp.reachable_locks(board):
            after, waves, _ = gp.lock_capsule(board,queue[0],*first)
            if waves:
                continue
            for last in gp.reachable_locks(after):
                final, waves, _ = gp.lock_capsule(after,queue[1],*last)
                if not gp.count_viruses(final):
                    wins.append((first,last,waves))
        if lesson == 82:
            assert wins == [((1,15,3),(2,15,1),2)], wins
            assert not gp.is_straight_drop_reachable(board,1,15,3)
        else:
            assert wins == [((1,15,1),(0,12,1),4)], wins
    if lesson in (21,67):
        # Even without the deadline, neither roof can be bypassed.
        assert not gp.solve_puzzle(board, queue, goal, target, par, max_tucks=1)
        assert not gp.cheap_win(board, queue, par, goal, target, 2)
    if not batches:
        short = gp.solve_puzzle(board, queue, goal, target, par-1)
        assert not short, (title,short)
        return

    # A volley may finish the drill between locks. The normal puzzle
    # solver has no scheduled junk, so play these short queues directly.
    assert goal in (gp.OBJ_CLEAR_ALL, gp.OBJ_EMPTY), title
    def visit(board, path):
        if len(path) >= par-1:
            return
        for lock in gp.reachable_locks(board):
            post, _, _ = gp.lock_capsule(board, queue[len(path)], *lock)
            route = path + [lock]
            if not gp.count_viruses(post):
                assert goal == gp.OBJ_EMPTY and any(post), (title,route)
                continue
            if len(path) < len(batches):
                for col, color in batches[len(path)]:
                    if not post[col]:
                        post[col] = color
                while True:
                    post, moved = gp.gravity_step(post)
                    if not moved:
                        break
                post, _, _ = gp.settle_board(post)
                if not gp.count_viruses(post):
                    assert goal == gp.OBJ_EMPTY and any(post), (title,route,"volley")
                    continue
            if not post[3] and not post[4]:
                visit(post, route)
    visit(board, [])


def check_scale(frame):
    # Read actual pixels. The marker slots were blank before this feature.
    for row, widths in ((4,[2,2,2,3,1,1,1]), (8,[3,2,2,3,2,2,3]),
                        (12,[4,3,2,4,2,2,6]), (16,[4,3,2,4,3,3,6])):
        top = (5+row)*8
        tile = frame[top:top+8,16:24,:3]
        ink = (tile != tile[-1,0]).any(axis=2)
        assert ink.sum(axis=1).tolist() == widths+[0], row


def check_turns(study, queue):
    assert [study[(5+row)*32+2] for row in (4,8,12,16)] == [0xE4,0xE8,0xEC,0xF0]
    for i, label in enumerate((b"FIRST", b"NEXT")):
        row = 6 + 4*i
        start = row*32
        if i == 1 and len(queue) == 2:
            assert not study[start+15:start+30].strip()
            assert not study[start+64+27:start+64+30].strip()
            continue
        assert study[start+15:start+24] == label.ljust(9)
        left, right = divmod(queue[i], 3)
        assert study[start+24:start+30] == bytes((0xE5+left,0xE9+right,32,0xED+left,32,0xED+right))
        assert study[start+32+27:start+32+30] == bytes((0xF1+right,32,0xF1+left))
        assert study[start+64+27:start+64+30] == b"A B"
        # Both letters use the header palette. The capsule art
        # above them uses the live board colors in palette zero.
        for col in (27, 29):
            attr = study[0x3C0 + ((row+2)//4)*8 + col//4]
            assert (attr >> (2*((col//2)%2))) & 3 == 2
        attr = 0x3CE + 8*i
        assert study[attr] & 0xF0 == 0 and study[attr+1] == 0x8A


def check_live_turns(r, study):
    # Lock both capsules in sequence on the first drill. Check the linked
    # halves before each clear scan, independently of the queue-to-tile rules.
    state = r.nes.save()
    for button, col in ((BTN_A, 27), (BTN_B, 29)):
        r.nes.load(state)
        for row in (6, 10):
            for _ in range(150):
                if r.r("P1::state") == 1 and not r.r("P1::throw_t"):
                    break
                r.step()
            else:
                raise AssertionError(("missing preview capsule", row))
            r.press(button, hold=1, gap=1)
            for _ in range(120):
                if r.r("P1::state") == 2:
                    break
                r.step(BTN_DOWN)
            assert r.r("P1::state") == 2
            base = 0x400 + r.r("P1::py")*8 + r.r("P1::px")
            top, bottom = r.nes[base-8], r.nes[base]
            assert (top >> 4, bottom >> 4) == (2, 1)
            assert (top & 3, bottom & 3) == (study[row*32+col] & 3, study[(row+1)*32+col] & 3)
    r.nes.load(state)


def check_text_pairs():
    from gen_lessons import dictionary
    # Left-to-right packing turns five spaces into two pairs and a
    # single space. Moving the single to the front exposes a third
    # occurrence of "  A", enough to pay for a dictionary entry.
    lines = [b"     A", b"  A  ", b"A  A"]
    _, pairs, encoded = dictionary(lines, lines, 128)
    assert len(pairs)+sum(map(len,encoded)) <= 11
    words = [bytes([i]) for i in range(128)]
    for left,right in zip(pairs[::2],pairs[1::2]):
        words.append(words[left]+words[right])
    assert [b"".join(words[c] for c in line) for line in encoded] == lines


def main():
    check_text_pairs()
    source = Path("src/lessons.txt").read_text()
    objectives = ["OBJ_CLEAR_ALL", "OBJ_CHAIN_2X", "OBJ_COMBO_2L", "OBJ_NECK_CLR",
                  "OBJ_EMPTY", "OBJ_SEND", "OBJ_TIME", "OBJ_RELAY", "OBJ_RUN",
                  "OBJ_PULSE", "OBJ_HOLD"]
    maps = list(lessons(source))
    coach = list(cards(source))
    assert len(maps) == TRN_LESSONS
    paths = {}
    for row in Path("src/lesson_paths.txt").read_text().splitlines():
        path = [int(value)-1 for value in row.split("#")[0].split()]
        for lesson in path:
            assert lesson not in paths
            paths[lesson] = path
    assert sorted(paths) == list(range(TRN_LESSONS))
    for idx, (title, objective, param, speed, queue, board) in enumerate(maps):
        r = Rom(ROM, LAB)
        enter_picker(r)
        for page in (16, 24, 32, 40, 48, 56, 64, 72, 80):
            if idx >= page:
                r.press(BTN_SEL, gap=8)
        for _ in range(idx-r.nes[0x7812]):
            r.press(BTN_DOWN, hold=1, gap=6)
        picker = nt(r, NT0)
        saved = r.ram(0x6000, 0x1800)
        r.press(BTN_A, gap=10)
        assert r.ram(0x7810, 3) == [0, 2, idx]
        # Compare all 425 on-screen strings with their uncompressed source.
        screen = nt(r, NT0)
        controls = b"PLAY  A/B:TURN DOWN:DROP" if idx < 16 else b"PLAY START:PAUSE SEL:RETRY"
        assert screen[17*32+3:17*32+30] == controls.ljust(27), title
        for line, (row, x) in zip(coach[idx][1], ((5,4),(11,3),(13,3),(15,3),(20,9))):
            start = row*32+x
            assert screen[start:start+len(line)] == line.encode(), (title, line, screen[start:start+26])
        # The briefing and advanced picker must agree with the actual
        # opening, including HI lessons that allow little setup time.
        pace = (b"LOW", b"MED", b"HI")[speed]
        line = f"PAR: {len(queue)-1}  SPEED: ".encode() + pace
        assert screen[22*32+3:22*32+23] == line.ljust(20), title
        assert screen[25*32+3:25*32+29] == b"RIGHT:STUDY  SEL: 5 DRILLS", title
        if idx >= 16:
            assert picker[19*32+3:19*32+23] == line.ljust(20), title
        def preview(current):
            return b"PATH:" + b"".join((b"\x82" if lesson == current else b" ") +
                                       f"{lesson+1:02}-".encode() for lesson in paths[idx])
        assert screen[23*32+3:23*32+28] == preview(idx), title
        # Check the path offered by each card, then restore the emulator
        # to that card to launch its ordinary lesson as well.
        state = r.nes.save()
        # A direct launch cannot borrow par or speed from Study.
        # SELECT reloads the record from gameplay without a coach card.
        r.press(BTN_START,gap=8)
        wait_for_play(r)
        direct = opening(r)
        # Read the rule back from live play. A simultaneous double
        # satisfies SEND but never counts as two waves for RELAY.
        par, goal, target = direct[2]
        rule = {gp.OBJ_CHAIN_2X: f"GERMS + {target}-WAVE CHAIN",
                gp.OBJ_NECK_CLR: "CLEAR NECK & GERMS",
                gp.OBJ_EMPTY: "EMPTY THE BOTTLE",
                gp.OBJ_HOLD: "NO EARLY CLEARS",
                gp.OBJ_PULSE: f"1X:{(target+1)//2} 2X:{target//2} ANY ORDER",
                objectives.index("OBJ_TIME"): f"CLEAR IN {target} SECONDS",
                gp.OBJ_SEND: "2+ LINES EACH DROP",
                gp.OBJ_RELAY: "2+ WAVES EACH DROP",
                objectives.index("OBJ_RUN"): "CLEAR ON EVERY DROP"}.get(goal)
        if rule:
            assert screen[20*32+9:20*32+30] == rule.encode().ljust(21), title
            if idx >= 16:
                assert picker[16*32+9:16*32+30] == rule.encode().ljust(21), title
        if goal in (gp.OBJ_SEND, gp.OBJ_RELAY, gp.OBJ_PULSE, objectives.index("OBJ_RUN")):
            assert target == par, title
        assert r.ram(0x311,127) == queue + [queue[-1]] * (127-len(queue)), title
        r.press(BTN_SEL,gap=8)
        wait_for_play(r)
        assert r.nes[0x781D] == 1 and opening(r) == direct, title
        assert r.ram(0x6000,0x1800) == saved
        r.nes.load(state)
        # Independent browsing follows the same five titles, including
        # wraparound, without entering the path or changing saved grades.
        following = paths[idx][(paths[idx].index(idx)+1)%5]
        name = coach[following][1][0].encode()
        offer = f"DOWN: {following+1:02} ".encode()+name
        assert screen[8*32+3:8*32+29] == offer.ljust(26), title
        r.step(0 if idx%2 else BTN_DOWN, 2, BTN_DOWN if idx%2 else 0)
        r.step(0,12)
        other = nt(r,NT0)
        assert r.ram(0x7811,2) == [2,following] and r.nes[0x7820] == 0
        assert other[5*32+4:5*32+21] == name.ljust(17), title
        assert other[23*32+3:23*32+28] == preview(following), title
        assert r.ram(0x6000,0x1800) == saved
        r.nes.load(state)
        r.press(BTN_SEL, gap=12)
        first, second = paths[idx][:2]
        assert r.ram(0x7811,2) == [2,first]
        assert nt(r,NT0)[23*32+3:23*32+28] == preview(first), title
        assert b"PATH 1/5" + bytes([0x82]) + f"{second+1:02}".encode() in nt(r,NT0)
        assert r.ram(0x6000,0x1800) == saved
        r.nes.load(state)
        r.press(BTN_RIGHT, gap=12)
        assert r.nes[0x782F] == 2
        study = nt(r,NT0)
        header = f"{idx+1:02}. {coach[idx][1][0]}".encode()
        assert study[66:94] == header.ljust(28), title
        assert study[803:830] == coach[idx][1][4].encode().ljust(22)+b"- 0/3", title
        assert study[27*32+3:27*32+29] == b"L:TIPS UP:FLIP A:GO B:LIST", title
        check_scale(r.frame)
        check_turns(study, queue)
        speed_label = (b"LOW", b"MED", b"HI")[speed]
        info = f"PAR {len(queue)-1}   ".encode() + speed_label
        assert study[13*32+15:13*32+26] == info.ljust(11)
        assert study[0x3DB] & 12 == 4  # gold P as well as AR
        plan = study[4*32+3:4*32+28]
        if len(queue) > 3:
            icons = [bytes((0xE5+pill//3,0xE9+pill%3)) for pill in queue[:-1]]
            assert plan == (b"PLAN " + b" ".join(icons)).ljust(25), (title, plan)
            assert study[0x3CA:0x3CF] == bytes((0,0xA0,0xA0,0xA0,0))
        else:
            assert not plan.strip(), (title,plan)
        before = opening(r)
        assert before == direct, title
        assert before[:2] == (board, queue), title
        assert before[2] == [len(queue)-1, objectives.index(objective), param], title
        assert before[3] == speed, title
        check_par(title, objective, before, study)
        assert any(before[0]) and before[4] == sum(bool(c & 4) for c in before[0])
        if idx in (0, 18, 39):
            time = frames(r)
            r.step(0, 360)
            assert frames(r) == time and opening(r) == before
            r.press(BTN_LEFT, gap=12)
            assert r.nes[0x782F] == 1 and r.nes[0x7811] == 2
            r.press(BTN_RIGHT, gap=12)
            r.press(BTN_B, gap=12)
            assert r.ram(0x7811, 2) == [1, idx]
            r.press(BTN_A, gap=10)
            r.press(BTN_RIGHT, gap=12)
        assert r.ram(0x6000, 0x1800) == saved
        r.press(BTN_A if idx % 2 else BTN_START, gap=5)
        wait_for_play(r)
        assert r.ram(0x7810, 3) == [1, 0, idx] and frames(r) < 15
        assert opening(r) == before, idx
        if idx == 0:
            check_live_turns(r, study)
        instructor = (b"GRAD",b"MONITR",b"PILL",b"BANDGE",b"PETRI")[r.r("P1::avatar")]
        assert instructor == coach[idx][2].split()[-1].encode(), title
        assert screen[7*32+4:7*32+10].strip() == instructor, (idx,instructor)
        assert b"COACH: " + instructor in picker[22*32:23*32], (idx,instructor)
    print("OK  All Study Board openings match live play and need every drop")


if __name__ == "__main__":
    main()
