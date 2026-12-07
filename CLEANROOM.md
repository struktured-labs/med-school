# Med School: clean-room provenance

Med School is an original NES game. Its rules match the falling-capsule puzzle behaviour that
Carmelo's own simulators and rule notes describe. **No Nintendo ROM was opened, disassembled,
dumped or byte-copied to build this project.** No code, tiles, music, text, title or trade dress
was taken from any commercial game.

## Behaviour sources (the only ones used)
| What | Source (owner's own work) | How it was used |
|---|---|---|
| Board rules: 4+ row/column clears, simultaneous clears, unlinking partners, rigid-body gravity passes, cascades, spawn-blocked loss | `struktured-labs/dr_mario_rl` @ `worktree-faithful-sim` (7ec4d5e): `src/drmario/faithful_game.py` (`FaithfulBoard`) | Re-implemented in 6502. The reference model imports `FaithfulBoard` unchanged. |
| Virus count `min(4(L+1),84)`, top row `min(6, 16-ceil(n/8))`, rejection loop (no 4-runs; avoid 3-runs for the first 70% of attempts) | same file, `place_viruses` | Same algorithm. Its RNG is the capsule LFSR below, not numpy, so the cart can reproduce it. |
| Capsule generator: 16-bit LFSR, `id = (id + nibble) mod 9`, 128-entry buffer filled backwards, first capsule is element 1 | `dr_mario_rl/tmp/pillrng/nes_pills.py`; `struktured-labs/dr-mario-te` `MECHANICS_NES.md` §1 | Re-implemented in 6502. The reference model imports `gen_sequence`. |
| Frame rules: gravity→lateral→rotation order, lock on first failed drop, soft drop on odd frames with DOWN as the only direction held, rising-edge rotation (A = -1, B = +1), one left kick, gravity table and speed bases (15/25/31), speed-up cap 49, DAS 16/6 | `dr-mario-te` `experiments/tuck_enum.py` docstring and constants; `MECHANICS_NES.md` §4 | Numbers transcribed from the spec into `src/main.s` and `ref/medsim.py`. `st_fall` follows this order exactly (restored Dec 2026, see "NES frame order and kick" below). |
| Speed-up every 10 capsules | `MECHANICS_NES.md` §4, `docs/ROM_ARCHITECTURE_SURVEY.md` | Implemented as "+1 after every 10th lock". The exact phase is a spec assumption. |
| Copro register map `$5000-$5086` | `dr-mario-te` @ `grok/c-port` `c_port/drm_copro.h` | Stub only, behind `COPRO=1`. |

### Not covered by the owner's specs
These come from general public knowledge and our own design choices. None comes from the ROM.
- **Scoring:** each virus in one lock's cascade is worth 100 x 2^(k-1), capped at 3200. The total is multiplied by 1 on LOW, 2 on MED and 3 on HI. This is commonly documented public play knowledge and has not been checked against hardware.
- **Timing between pieces** (our own choice): the clear flash lasts 16 frames, gravity passes run every 4 frames, and checking a clear and spawning a piece take 1 frame each.
- **DAS blocked-retry:** when a held move is blocked, it is retried every frame. This follows a note in the tuck_enum docstring.
- **Simultaneous-button quirks** are not modelled: there is no extra left shift after a kick while LEFT is held.

### Legal-review flag
The gravity table (81 numbers) and the speed bases are functional timing parameters. They were taken
from the owner's spec file, and that file says it extracted them from the original ROM. They are
facts about game behaviour, not creative expression. Still, they are the one place where data
traceable to the original appears in this project, so they are flagged for counsel. If needed,
they can be replaced with a re-derived curve, which would change gravity timing.

## Original assets
- Every tile (font, capsule halves, germs, pop burst, bottle, 2x title letters) is drawn as ASCII art in `tools/mkassets.py`.
- The palette is classic red/yellow/blue. A pastel build is available with `PASTEL=1`.
- The name "MED SCHOOL" and the menu text ("PRESCRIPTION", etc.) are original.
- Music and SFX are original FamiStudio compositions in `music/` (see `music/README.md`). The engine is stock FamiStudio, MIT license.

## Tools
ca65/ld65 (cc65 2.19), cynes (headless emulator used for verification), fceux 2.6.5 (screenshots under a private Xvfb).

## Phase 2 additions (versus + copro CPU)
- Copro register protocol (W=$5000 P1 / $5200 P2; board $00-$7F, $80-$83 capsule/speed bytes, GO/DONE $84, answers $85-$88) was taken from Carmelo's own `drm_copro.h` and C port (grok/c-port 785105c0). No Nintendo code involved.
- The emulator-side copro used in tests is a patched cynes (`tools/cynes_copro_window.patch`) plus a shim (`copro/ms_copro_shim.c`) linked against the unmodified C port. Test-only; not part of the ROM.
- Garbage rules (≥2 lines per cascade → min(lines,4) singles, column sets, colours, no-send-while-pending) are our own design following MECHANICS_NES.md §5 in spirit; exact column/colour/timing details are UNVERIFIED against real hardware.
- Driver extension: for tuck descriptors whose approach column equals the target, the CPU searches nearby columns for a straight-fall approach with an open trigger row. This is Med School behaviour, not cart behaviour; registers unchanged.
- Without a copro on the cart, CPU pills free-fall (open-bus answers fail validation).

## Oct 2026 additions
- Avatar art (GRAD cap virus, MONITR heart-monitor robot, PILL capsule with stethoscope,
  BANDGE walking bandage, PETRI petri-dish slime) is original pixel art drawn in
  `tools/mkassets.py` (AVATARS). Nothing was traced from or modelled on Nintendo sprites.
- RNG FAIR (bag) is a Med School design. It is not in any spec.
- The DOWN release gate is a Med School design choice. The rule docs do not specify DOWN
  carry-over between capsules (no documented spawn delay). The gate addresses the playtest
  report that held DOWN carries into the next pill too easily.
- The built-in CPU evaluator is original. The mapper-100 window protocol ($5000-$5088) comes
  from the NES_MiSTer-dist CoproDrMario.sv header comment and xlate().
- Visual pass (Oct 21 2026), all original and drawn in `tools/mkassets.py`:
  - seamed pill halves with rounded join corners
  - 3-frame germ wiggle (tiles $60-$67, phase cycle 0,1,0,2)
  - dotted lattice wallpaper with small crosses, framed HUD panels, glass-tube bottle
  - drop-shadow font (shadow removed Dec 2026), gold title frame and a title parade of the cast
  - avatar moods done as sprite transforms (idle bob, clear hop, danger shake, victory bounce/flip, defeat sink with pale palette)
  - capsule throw arc
- Capsule throw (THROW_F = 24 frames from spawn until the capsule enters play): Med School design value, not from any spec.
  The sim (`ref/medsim.py`) models it, so frame parity holds.
- Copro anytime steering: the driver follows the copro's live-published best ($5085/$5086, with $86 = $FF meaning none yet)
  and soft-drops only after DONE. The protocol comes from the NES_MiSTer-dist CoproDrMario.sv window map and the
  copro cart's interface comments (Carmelo's code, not Nintendo's).

## Personalities / difficulty / poses (Oct 2026)
- The CPU styles, knob tables, and difficulty layer are our own design. They are tuning parameters on our own built-in evaluator and driver. No reference AI code or data was consulted.
- The DRDANGER copro firmware is unchanged. Personality is applied on the Med School side only (see README for the limits).
- The 10 pose drawings (win and lose for each of the 5 avatars, tiles $00-$1F and $A8-$AF) are original pixel art authored in tools/mkassets.py.

## Nov 2026 sprite refine
- Hand-authored pass in `tools/mkassets.py`: clearer virus faces and a wider wiggle, more oval capsule halves that join at the seam (highlights stay backdrop holes), avatar win/lose acting (GRAD, MONITR heart, PILL stethoscope/lose, BANDGE/PETRI lose), font/title weight, and a sharper bottle rim. Tile IDs, palettes and OAM budgets are unchanged.
- GPT Image mockups were used only as reference for this pass. No model output was downsampled or pasted into CHR.

## Dec 2026 readability pass
- Capsule halves (tiles $81-$93: single, left, right, top, bottom in 3 colours) were re-pixeled by hand at native 8x8 in `tools/mkassets.py`. Each half now has a 1px backdrop outline on its open sides, a 2px shine streak (a backdrop hole) on its lit edge, and a 1px seam groove that stays bridged at the outer rows. Two halves of one capsule read as joined, and same-coloured neighbours are always split by a 2px gap. This is original hand-drawn art with one colour per tile, using the existing palettes and no new colours. No reference image was traced or downsampled.
- Font: the 1px drop shadow was removed (crisp 1px strokes, colour 1 only). The doubled strokes on `8` were evened out, and `0` keeps a full diagonal slash so it stays distinct from `8` and `O`. The 2x title wordmark is unchanged.
- Bold `!` tile $72 (original) is used by the spawn-blocked warning sprite in the bottle neck. That warning is our own UI design, display only. The top-out rule is unchanged.
- Music: song 3 is now "Title Theme", an original 8-bar looping processional in Eb major, generated in `music/gen_songs.py`. It replaces the old title fanfare, which reused the opening of our own Rounds melody. The attract demo started from the title keeps the title theme.

## Dec 2026 battle polish (backdrop)
- The battle screens (VS and 1P) replace the sparse dotted wallpaper with an original quilted-diamond backdrop: one 16x16 metatile (tiles $B0-$B3), hand-drawn as ASCII in `tools/mkassets.py` (`QUILT`). It's drawn in BG palette 2 only, so the bottle interior (palette 0, plain backdrop colour) and the HUD panels stay plain.
- Five original colour sets (navy, teal, indigo, forest, umber) are swapped into palette 2 per stage at round start (`stage_palette` in `src/main.s`). The title and menu restore the default palette.
- Designed from general NES layout practice and our own screens only. No commercial game screen or art was viewed or referenced.

## Dec 2026 held-DOWN fix
- Playtest bug: DOWN held while a capsule locked did not soft-drop the next capsule until DOWN was released and pressed again (the Oct 2026 release gate). Held DOWN now carries over: the next capsule soft-drops as soon as its 24-frame throw ends, including in the attract demo. `ref/medsim.py` matches. The recorded demo input stream still plays back identically after the gate was removed. Med School design choice; not from any spec.

## Dec 2026 battle polish (trophies)
- Match-win trophies on the VS screen: a 16x16 gold cup with a medical-cross emblem (tiles $B4-$B7) and an outline empty slot ($B8-$BB), hand-drawn as ASCII in `tools/mkassets.py` (`TROPHY`, `TROPHY_EMPTY`). Original art in the gold title-frame palette (BG palette 3). Two slots per player, because a match is first to 2 wins, shown between the HUD cards. They are driven by the existing `wins` counters, and `hud_vs` rewrites one row per frame. Our own UI design; no commercial game screen or art was viewed or referenced.

## Dec 2026 danger-tempo (garbage)
- The in-game BGM switches to the faster danger variant when any *settled* cell sits in rows 0-3 of columns 2-5 of either bottle. Falling garbage is written into the board at the top and then drops through that zone, which used to trip the faster tempo mid-fall and then drop it again after a low landing. `music_logic` now leaves the calm/danger choice unchanged while either player is in `ST_GRAV` (garbage delivery or chain gravity) and re-evaluates only once every loose piece has landed. A live capsule in `ST_FALL` is a sprite, not a board cell, so it never had this flaw. Original logic; no commercial game code was referenced.

## Dec 2026 stage-select menu (SFX + styling)
- Original short menu SFX (cursor blip, value tick, confirm, soft bump at min/max) authored in `music/med_school_sfx.txt` and queued through the existing FamiStudio SFX engine (ids 9-12). They use short square or noise bursts so they do not hold the menu theme's channels. Horizontal dividers, section colour bands (1P cyan, 2P white, title/options gold), a gold cursor-row bar (sprites behind the font), and clearer labels (`STAGE SELECT`, `PLAYER 1` / `PLAYER 2`, `OPTIONS`) are original nametable/palette work in `tools/mkassets.py`. No commercial menu was viewed or copied.

## Dec 2026 VS match length (best of 5)
- A VS match is first to 3 wins (best of 5), via `WIN_TARGET`. The trophy shelf between the HUD cards now has three 16x16 slots per player (same original gold cup with a medical-cross emblem, outline empty slots), still driven by `P1::wins` / `P2::wins`. There is no match-length menu option; the target is fixed. Our own rule and layout.
## Dec 2026 pause music
- Pausing (Start on either pad, 1P or VS) freezes the FamiStudio sequencer and mutes BGM plus any in-flight SFX; unpause resumes the same track from the frozen position at the same tempo (including the fast/danger variant). A short original cursor blip marks the pause edge. Soft reset from pause still silences the APU and restarts on the title theme. The previous path called `famistudio_music_pause` but then kept ticking the calm/danger bar timer, which could call `music_play` and clear the pause flag mid-pause; `audio_nmi` now skips that path while paused and forces the BGM/noise registers silent.
## Dec 2026 VS entry (P2 portrait / playfield scan)
- On VS screen entry the P2 side (and P1) could flash garbage playfield tiles and leftover sprites for a few frames, looking like a top-down "scan" from black into the portrait and bottle. Two causes, both our own code: `new_round`/`build_tiles` ran before `ctp` (the cell-to-tile pointer) was set, so `upload_full_vs` pushed junk tiles that later NMI uploads repaired half-by-half; and `screen_on` enabled rendering without an OAM DMA, so the first visible frame used stale PPU OAM. `ctp` is now set at the start of `start_round`, and `screen_on` uploads OAM in the same vblank before the picture is turned on. Reproduced and fixed under the native headless emulator, not only in the browser.

## Dec 2026 title parade (petri dish)
- The five 16x16 character metasprites that march along the bottom of the title (including Petri, the dish) are original. A short hop used to overlap the hopper's bottom tiles with the others' top tiles on the same scanlines, so the PPU dropped the last sprites in OAM (Petri) for those lines; a character whose X was past 247 also had its right half wrap onto the left of the screen. The hop is now a full 16 pixels (no shared scanlines) and any 8x8 piece whose X would wrap is hidden for that frame so the metasprite stays intact. No commercial title sequence was referenced.

## Dec 2026 soft reset (real pads)
- The Select+Start+A+B hold is accepted in any order from every mode (title, menu, game, paused, round/game-over): `soft_reset_chk` already ran at the top of the main loop. A one-to-five-frame bounce of any button in the chord no longer zeroes the 0.5 s counter. The web page also offers a Reset button (and the existing keyboard chord) because some browsers / Tesla's in-car browser may swallow a controller's Plus/Minus so the pad chord never reaches the game.

## Dec 2026 stage-select cursor
- The gold cursor-row underline introduced in the menu restyle was drawn with 16 sprites on one scanline. The NES only shows 8, so the bar, the '>' cursor and the character previews flickered, dropped, or looked like a leftover highlight on the wrong row. The underline is now two sprites after the '>' (plus the cursor), which stays within the 8-sprite budget even on the LEVEL/SPEED rows that share a scanline with the 16x16 avatar. Original tile; no commercial menu was referenced.

## Dec 2026 capsule feel
- During the 24-frame throw into the bottle the capsule ignored left/right/rotate; players could not steer until it had already dropped into the neck. Lateral moves and rotation (with the normal rotation rule: in place, else one left kick for a horizontal result) now work from the first throw frame; gravity still waits until the throw ends. The copro/built-in AI uses the same window. Held-Down carry-over is unchanged. Medium gravity used speed_base 25 (~20 frames/row at 0 speedups); it is now 20 (~30 frames/row). DAS was already 16 frames initial / 6 frames repeat and is unchanged.

## Dec 2026 bottle bounds (vertical clip)
- A capsule half must occupy a cell inside the 8x16 bottle. The only exception is the pre-existing spawn-neck convention: a vertical capsule at row 0 may place its upper half in the lid row (row -1) only in columns 3 and 4, the blank neck opening in our bottle art. `legal` now rejects vertical poses at row 0 in any other column. A rotation that would clip or overlap follows the spec kick rule (a vertical result is tested in place only; a horizontal result gets one left kick, x-1); if that is illegal too, the rotation is rejected. There is no right kick (the inc7-inc9 right-kick fallback was removed in Dec 2026), so for example a horizontal capsule at columns 2-3 in row 0 cannot turn vertical: column 2 is outside the neck. The same `legal` check applies during the throw window. The CPU planner's row-0 vertical mask (`PL_LV`) is restricted to the same neck columns so it cannot plan an out-of-bounds pose. Original rule; no commercial ROM was referenced.

## Dec 2026 VS portrait (play, 8-sprite cap)
- During VS play the P2 16x16 portrait could drop tiles about once a second. The idle 1px bob was a red herring: the 24-frame throw arc starts at the NEXT-preview Y (55) and shares those scanlines with both NEXT previews (4 sprites) and both avatar tops (4), plus the 2 flying-capsule sprites — 10 on one line. P2's portrait is later in OAM, so it is what the PPU drops. The NEXT preview for a side is now hidden while that side's capsule is in flight (the flying sprite is leaving that slot). Portrait rows then stay at or under 8 sprites. Original layout; no commercial sprite schedule was referenced.

## Dec 2026 tuck window (superseded by "NES frame order and kick" below)
- Historical (inc7-inc9 only): single-tap tucks felt tighter than in classic falling-capsule games. `st_fall` used to run gravity (and possibly lock) before that frame's left/right/rotate, so a tap on the lock frame was ignored. Public community descriptions of the classic rules (not a commercial ROM) say lateral input is applied before gravity, and a capsule that has landed only locks on the next gravity step, which leaves the whole gravity period at the tuck row usable. Input is now applied first; a landed capsule locks only when a gravity tick still cannot drop it; if gravity does drop the capsule and the first input did not move it, the same press is retried on the new row so a tap as it reaches the tuck point still works. The CPU uses the same `st_fall` path. DAS (16/6) and held-Down carry-over are unchanged.

## Dec 2026 pause visibility (study mode)
- Pausing used to call `hide_sprites` and replace OAM with a large PAUSE/SEED/hex overlay, so the falling capsule, next preview, and portraits vanished (the bottle nametable stayed). Study mode needs the whole board visible: viruses, settled pills, the falling capsule, next preview, portraits, HUD, trophies, and the backdrop all stay; animation and time stay frozen (`nmi_count` is not incremented, music already pauses, and game tick is skipped). A small 5-sprite `PAUSE` is written into unused OAM slots 24-28 on scanlines 217-224, below the bottles and above the footer, so it does not cover a bottle cell, the next piece, portraits, or trophies, and those lines have no other sprites. Unpause redraws via `build_frame` without ticking a gameplay frame, which removes the label and leaves the playfield as it was. Original UI; no commercial pause screen was referenced.

## Dec 2026 CPU tuck technique
- Historical (inc9; the row-planning part was reverted with the NES frame order, see below). Playtest note: the MEDIUM/DEFENSIVE CPU rode normal gravity all the way to a tuck and, because it looked one row ahead of the capsule, pressed the tuck a row early (input is applied before gravity since the tuck-window change) and locked itself out. The CPU now plans against the current row and, when the next planned state change is two or more rows down, soft-drops until it is just above that row, releases DOWN, and taps. This is the generic way a person plays a tuck; it uses only the existing row plan and copro answers (no firmware or rule change). `ref/medsim.py` is unaffected (it has no CPU driver). Med School design choice; not from any spec.

## Dec 2026 NES frame order and kick
- Owner decision (Carmelo, Dec 5 2026): Med School matches NES on frame order and rotation kick. Source is only the owner's spec cited above (`MECHANICS_NES.md` §4 and the `experiments/tuck_enum.py` frame rules); no ROM, disassembly or measurement-lane output was read.
- `st_fall` runs, per frame: gravity (natural tick, or the odd-frame soft drop with DOWN as the only direction), then lateral (tap or DAS 16/6), then rotation. A failed drop locks at once, so nothing moves on the lock frame. The inc7-inc9 order (input first, then gravity) and its `fall_retry` second move after a drop are gone: one press moves at most once.
- Rotation: a vertical result is tested in place only; a horizontal result is tested in place, then with ONE left kick (x-1); otherwise rejected. The +1 right fallback (`@rtry`/`@rrtry`) is removed. The bottle lid rule is unchanged (vertical in row 0 only in the neck, columns 3-4), so a rotation that would leave the bottle is rejected.
- Effect for a person: the single-tap tuck window is exactly P = gravity value + 1 frames, counted from the frame the capsule drops onto the tuck row (that frame counts, because lateral runs after the drop) until the failed drop that locks it. inc7-inc9 allowed P + 1 (a tap on the lock frame also tucked). The test is `test/tuck_window.py`; `test/capsule_bounds.py` now also checks every lateral/rotation result against the spec kick rule.
- CPU: the planner always assumed this order (it predicts whether gravity moves the capsule this frame and plans on that row), so the inc9 "plan on the current row" fix (`k_sdt` bit1) is removed. The soft-drop-to-just-above-the-tuck driver (`k_sdt` bit0) was re-tested under NES order rather than assumed: CPU vs CPU, same avatar both sides, paired seeds, 480 matches at copro latency 3 frames, soft drop on beat off with a match score of 58.9% (95% CI 54.9-62.7, bootstrapped over matches), +0.79 viruses/min, 22% fewer frames per placement, and the same tuck success (98.2%). It stays on for MEDIUM/HARD (`k_sdt` = 1); EASY keeps it off.
- `ref/medsim.py` already used this order and kick rule; it is unchanged. The attract demo was re-recorded because the old input stream desynced under the new order (see test/attract_demo.py).
- Playtest bug: DOWN held while a capsule locked did not soft-drop the next capsule until DOWN was released and pressed again (the Oct 2026 release gate). Held DOWN now carries over: the next capsule soft-drops as soon as its 24-frame throw ends. `ref/medsim.py` matches. The recorded attract demo keeps the old gate because its inputs were recorded with it. Med School design choice; not from any spec.

## Art pass v2 (Dec 2026)
All v2 tiles in `tools/mkassets.py` (shaded capsule halves, per-colour germ designs and wiggle
frames, pop burst, bevelled bottle with shoulders/lip/glints, bevelled HUD frames, wall-panel
wallpaper $F4-$F7, keylined title wordmark) were hand-authored pixel by pixel as text masks at
native 8x8 resolution. No commercial game ROM, tile, sprite or screenshot was opened, traced or
used as a reference.
