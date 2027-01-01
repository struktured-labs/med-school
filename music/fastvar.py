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
from collections import Counter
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
print("songs:", total, idmap)

# Keep each channel and its compression references together. Segments append
# to game data, so the linker checks capacity and cart_space counts the gaps.
# Export song numbers precede insertion of the two legacy fast headers.
assert names[8:] == ["Swing Rx", "Trance", "Weird Rx"]

# DPCM is disabled. The engine copies the fifth pointer but skips the
# channel every tick. Reject an export with any actual DPCM events.
def omit_dpcm(match):
    for line in match[0].splitlines():
        if ".byte" not in line or line.startswith("\t.byte $41, "):
            continue
        for value in re.findall(r"\$([0-9a-f]+)", line):
            byte = int(value, 16)
            assert byte == 0x42 or byte >= 0x81 and byte & 1, line
    return ""

s = re.sub(r"(?ms)^@song\d+ch4:.*?(?=^@song\d+ch0:|\Z)", omit_dpcm, s)
s = re.sub(r"\.word @song\d+ch4\b", ".word 0", s)
# Intern the most common four-byte reference instructions. Labels stay
# relocatable, so every reference still points into its original channel.
ref = re.compile(r"\t\.byte \$41, \$(..)\n\t\.word (@song\d+ref\d+)")
common = Counter(ref.findall(s)).most_common(0x70 - 0x49)
codes = {pair: 0x49+i for i, (pair, _) in enumerate(common)}
assert len(codes) == 39
assert s.splitlines()[2] == "", "Packed opcodes require an export without additional FamiStudio flags"
s = ref.sub(lambda m: f"\t.byte ${codes[m.groups()]:02x}" if m.groups() in codes else m[0], s)
tables = [
    "med_ref_len:\n\t.byte " + ",".join("$"+n for n, _ in codes),
    "med_ref_lo:\n\t.byte " + ",".join("<"+label for _, label in codes),
    "med_ref_hi:\n\t.byte " + ",".join(">"+label for _, label in codes),
]
parts = re.split(r"(?m)(?=^@song\d+ch\d+:)", s)
out = [parts[0]]
for block in parts[1:]:
    song, channel = map(int, re.match(r"@song(\d+)ch(\d+):", block).groups())
    # Compress stop + 1..16 empty rows within each data line. Never
    # cross a label (possible reference target) or a reference operand.
    def stop_rest(m):
        return f"${0x70 + (int(m[1], 16) - 0x81)//2:02x}"
    block = re.sub(r"\$00, \$([89][13579bdf])", stop_rest, block)
    segment = "BANK0_RO" if song <= 2 and (song, channel) != (2, 3) else "MUSIC_HI"
    out.append(f'.segment "{segment}"\n' + block)
out.append('.segment "MUSIC_HI"\n')
out.extend(table + "\n" for table in tables)
# The three public table labels end the scope of ca65 cheap locals.
open(p, "w").write("".join(out).replace("@", "med_"))
