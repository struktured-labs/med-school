#!/usr/bin/env python3
"""Post-export step: give the song table a fixed ID layout and append "danger" variants
that reuse an existing song channel data but play it 20% faster. Header byte +2 = 1 makes
the stock engine tempo lookup return 2 ("NTSC song on PAL"), so every 5th frame runs a
double song frame: 96-frame bars become 80, 80-frame bars become 67.
No extra song data is stored.

ID layout (stable for the game code):
  0..7  Rounds, Code Blue, Pulse, Title Theme, Stage Clear, Game Over, Level Select, Vitals
  8, 9  Pulse Rx, Vitals Rx (fast variants of 2, 7)
  10..  new gameplay songs in project order (Swing Rx, Trance, Weird Rx, ...)
  then  one fast danger variant per new gameplay song, in the same order.
Usage: python3 fastvar.py export/med_school_music.s"""
import re, sys
p = sys.argv[1]; s = open(p).read()
m = re.search(r"music_data_med_school:\n\t\.byte (\d+)\n", s); n = int(m.group(1))
assert n >= 8, n
start = m.end()
end = s.index("\n.export music_data_med_school")
block = s[start:end]
parts = re.split(r"\n(?=; [0-9a-f]{2} : )", block)
head = parts[0]
ents = {}
for part in parts[1:]:
    mm = re.match(r"; ([0-9a-f]{2}) : (.*)\n", part)
    ents[int(mm.group(1), 16)] = (mm.group(2).strip(), part[mm.end():].rstrip("\n"))
assert len(ents) == n, (len(ents), n)
names = [ents[i][0] for i in range(n)]
assert names[:8] == ["Rounds", "Code Blue", "Pulse", "Title Theme", "Stage Clear", "Game Over", "Level Select", "Vitals"], names
new = list(range(8, n))

def fast(src, label, idx):
    body = ents[src][1]
    assert body.rstrip().endswith(", 0, 0"), body
    body = body.rstrip()[:-len(", 0, 0")] + ", 1, 0"
    assert body.rstrip().endswith(", 1, 0"), body
    return f"; {idx:02x} : {label}\n" + body

out = [head.rstrip("\n")]
for i in range(8):
    out.append(f"; {i:02x} : {ents[i][0]}\n" + ents[i][1])
out.append(fast(2, "Pulse Rx (song 2 data, fast)", 8))
out.append(fast(7, "Vitals Rx (song 7 data, fast)", 9))
idx = 10
idmap = {}
for src in new:
    out.append(f"; {idx:02x} : {ents[src][0]}\n" + ents[src][1]); idmap[ents[src][0]] = idx; idx += 1
for src in new:
    out.append(fast(src, f"{ents[src][0]} Rx ({ents[src][0]} data, fast)", idx)); idx += 1
total = idx
s = s[:m.start(1)] + str(total) + s[m.end(1):start] + "\n".join(out) + "\n" + s[end:]
open(p, "w").write(s)
print("songs:", total, idmap)
