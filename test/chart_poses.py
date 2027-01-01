"""Compare one to three ticks of assembled chart movement with fresh pad presses in medsim."""
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0, "ref")
import medsim as sim
from extended_sram import command, driver

# Use the same reset harness as the save tests. The test cartridge
# exchanges two legal-position masks and four orientation masks with
# the host. No save image or external ROM is involved.
HARNESS = """
.segment "CODE"
extension_reset:
  sei
  cld
  ldx #$ff
  txs
  jsr mmc1_init
  lda #3
  jsr mmc1_set_bank
  jmp pose_loop
.segment "BANK3"
pose_loop:
  lda #0
  sta $7807
@wait:
  lda $7807
  beq @wait
  lda $7800
  sta pc_up
  lda $7801
  sta pc_flat
  ldx #3
@load:
  lda $7802,x
  sta pc_pose,x
  dex
  bpl @load
  lda $7807
  cmp #3
  beq @triple
  cmp #2
  beq @double
  jsr pc_step_poses
  jmp @read
@double:
  jsr pc_two_ticks
  jmp @read
@triple:
  jsr pc_three_ticks
@read:
  ldx #3
@save:
  lda pc_pose,x
  sta $7802,x
  dex
  bpl @save
  jmp pose_loop
"""

TAPS = [d | t for d in (0, sim.LEFT, sim.RIGHT) for t in (0, sim.A, sim.B)]


def reference(game, x, orientation):
    # Keep button history in the frontier. Identical pose and pad
    # states have the same continuations, so expand each only once.
    frontier = {(x, orientation, 0, 0, 0)}
    for _ in range(3):
        after = set()
        masks = [0] * 4
        for state in frontier:
            for key in TAPS:
                game.y = 13
                game.x, game.o, game.cnt, game.das, game.prev = state
                game.frame(key)
                masks[game.o] |= 1 << game.x
                after.add((game.x, game.o, game.cnt, game.das, game.prev))
        yield masks
        frontier = after


def check(r):
    r.step(0, 20)
    game = sim.MedGame(0, 0, 5, 8)
    game.state, game.throw = sim.FALL, 0
    game.b.color[:, :] = 0
    count = 0
    for row in range(256):
        # A set bit means empty. Sweep all lower rows with fully open,
        # solid, alternating, matching and irregular ceilings.
        for top in (0, 255, 0x55, 0xaa, row, random.Random(row).randrange(256)):
            for col in range(8):
                game.b.color[13, col] = not (row & (1 << col))
                game.b.color[12, col] = not (top & (1 << col))
            r.w(0x7800, row & top)
            r.w(0x7801, row & (row >> 1))
            for orientation in range(4):
                for x in range(8):
                    if not game.legal(13, x, orientation):
                        continue
                    for ticks, expected in enumerate(reference(game, x, orientation), 1):
                        for i in range(4):
                            r.w(0x7802+i, 1 << x if i == orientation else 0)
                        command(r, ticks)
                        actual = r.ram(0x7802, 4)
                        assert actual == expected, (ticks, row, top, orientation, x, actual, expected)
                    count += 1
    print("PASS", count, "positions against", count*(9+81+729), "one to three tick inputs")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(driver(Path(folder), HARNESS))
