; =====================================================================
;  MED SCHOOL  -  clean-room NES falling-capsule puzzle (Phase 2)
;  100% original code. Behaviour follows the written rule specs listed
;  in CLEANROOM.md; nothing here is derived from any commercial ROM image.
;  NROM-256.  Modes: 1P, 1P vs CPU, 2P, CPU vs CPU (CPU = copro mailbox).
; =====================================================================
.ifndef PASTEL
PASTEL = 0
.endif

; Inverse button tiles in pattern table zero (mkassets.py).
.define KEY_START $BD,$BE,$BF,$75,$BE
PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
OAMDATA   = $2004
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016
JOY2      = $4017

BTN_A = $80
BTN_B = $40
BTN_START = $10
BTN_SELECT = $20
BTN_UP = $08
BTN_DOWN = $04
BTN_LEFT = $02
BTN_RIGHT = $01

ST_SPAWN = 0
ST_FALL  = 1
ST_CHECK = 2
ST_CLEARWAIT = 3
ST_GRAV  = 4
ST_WIN   = 5
ST_LOSE  = 6
WIN_TARGET = 3             ; first to 3 wins (best of 5)

CLEAR_FRAMES = 16
GRAV_FRAMES  = 16           ; loose pieces / garbage fall one row per 16 frames (owner's measured settle gravity)
GARB_DELAY   = 24           ; frames from garbage delivery to its first row of fall (owner spec W(h) = 264 - 16h)
BOARD_X  = 12          ; 1P layout
BOARD_XA = 4           ; versus layout, left bottle
BOARD_XB = 20          ; versus layout, right bottle
BOARD_Y  = 10

; harness-visible config block
cfg_level = $0300
cfg_speed = $0301
seed_s0   = $0302
seed_s1   = $0303
seed_lock = $0304
cfg_mode  = $0305
cfg_level2 = $0306
cfg_speed2 = $0307
cfg_boards = $0308       ; 0 SAME (default) 1 RANDOM
cfg_seedm = $0309        ; 0 RANDOM 1 FIXED
cfg_sd    = $030A        ; [4] seed hex digits (s0 hi, s0 lo, s1 hi, s1 lo)
cfg_char1 = $030E        ; avatar per player (0 = grad-cap virus); 5 = RANDOM (rolled per match)
cfg_char2 = $030F
cfg_diff1 = $03E0        ; CPU difficulty per player: 0 EASY 1 MEDIUM (default) 2 HARD
cfg_diff2 = $03E1
char_pick1 = $783A       ; SRAM work RAM: avatar actually played this match (0..4),
char_pick2 = $783B       ;   RANDOM (cfg_char 5) rolled once at start_match, kept for the best-of-5
cpu_rng   = $783C        ; [2] SRAM work RAM: CPU-pick LFSR, independent of the game RNG
cfg_music = $03E2        ; in-game music: 0 ROUNDS 1 PULSE 2 VITALS 3 OFF 4 RANDOM (default; persists until power-off/reset) 5 SWING 6 TRANCE 7 WEIRD
cfg_rng   = $03A2        ; 0 CLASSIC (faithful 128-pill loop) 1 FAIR (9-combo bag)
NCHARS    = 5
THROW_F   = 24           ; capsule throw (frames from spawn until it enters play)
MR_DIG    = 13           ; first seed-digit menu cursor index
pills   = $0310
gq_n    = $0390        ; [2]   pending garbage count per receiver
gq_col  = $0392        ; [8]
gq_clr  = $039A        ; [8]
oam     = $0200
board1  = $0400
mask1   = $0480
board2  = $0500
mask2   = $0580
hudbuf  = $06A8           ; [88] $06A8-$06FF (free after BSS end $06A7; VS trophies queue 6 rows = up to +82)
; Full trophy refreshes end with a terminator at hudbuf+82.
whole_board = hudbuf+83       ; two flags, one per bottle
upload_stop = hudbuf+85     ; row loop limit, used only during upload
PL_EM   = $0100        ; [16] CPU planner scratch (bottom of the stack page)
PL_LH   = $0110        ; [16]
PL_LV   = $0120        ; [16]
PL_RCH  = $0130        ; [64] reach sets, row*4+o
tile1   = $0700
tile2   = $0780
pc_view = $FF              ; pause overlay: 0 play, 1 chart, 2 restore pending, 3 board view

.include "exp_state.inc"

.segment "HEADER"
  .byte "NES", $1A, 16, 1, $13, $08, $00, $00, $70, $00, $00, $00, $00, $00

.segment "ZEROPAGE"
tmp0: .res 1
tmp1: .res 1
tmp2: .res 1
tmp3: .res 1
tmp4: .res 1
tmp5: .res 1
ptr:  .res 2
ctp:  .res 2           ; cell -> tile table for this frame (germ animation phase)
nmi_count: .res 1
nmi_ready: .res 1
NMI_BLANK = 6             ; count VBlanks above the regular upload modes
layout: .res 1          ; 0 = 1P screen, 1 = versus screen
pad1: .res 1
pad2: .res 1
padprev: .res 1
padprev2: .res 1
raw1: .res 1
raw2: .res 1
padnew: .res 1          ; rising edges of pad1|pad2
mode: .res 1            ; 0 title 1 menu 2 game
game_mode: .res 1       ; 0 1P 1 VSCPU 2 2P 3 CPUCPU
vs_mode: .res 1
attract: .res 1
mstate: .res 1          ; 0 playing 1 round over 2 match over
mtimer: .res 2
round_no: .res 1
round_winner: .res 1
ticks: .res 1           ; logic frames (harness sync)
gframe: .res 2
s0: .res 1
s1: .res 1
lx: .res 1
ly: .res 1
lo_: .res 1
menu_row: .res 1
menu_arm: .res 1     ; 1 after Start has been released since entering the menu
menu_grace: .res 1   ; frames of ignored menu input after a game ends (stray taps must not change MODE)
menu_ph: .res 1
clear_count: .res 1
moved: .res 1
count: .res 1
placed: .res 1
vtop: .res 1
sr_ports: .res 1          ; complete reset chord on each filtered port
attempts: .res 2
max_att: .res 2
thresh: .res 2
vcolor: .res 1
cellidx: .res 1
digits: .res 8
title_idle: .res 2
copro_ok: .res 1
rng_mode: .res 1         ; 0 CLASSIC 1 FAIR (latched from cfg_rng at match start)
boards: .res 1
paused: .res 1
pause_last: .res 1
pause_hold: .res 2        ; buttons continuously held per port across pause
pause_nmi: .res 1         ; nmi_count saved on pause so unpause can restore it
show_pair: .res 1   ; index into the ten title matchups
sr_hold: .res 2     ; per port: low 5 bits held ticks, upper 3 gap ticks
show_seed: .res 2   ; independent of menu seeds and character rolls
pl_sa: .res 4
pl_sb: .res 4
pl_sc: .res 4
pl_y: .res 1
pl_yy: .res 1
pl_k: .res 1
pl_chg: .res 1
pl_want: .res 1
pl_cur: .res 1
pl_row: .res 1
puz_moves: .res 1         ; successful NORMAL shifts and turns less minimum cost

.segment "BANK0"
; 16-bit LFSR. Inlined for the two draws per placement attempt.
; Feedback = bit 1 of s0 XOR bit 1 of s1. Shift both bytes right.
.macro advance_rng
  lda s0
  eor s1
  and #2
  cmp #1
  ror s0
  ror s1
.endmacro

; ------------------------------------------------------------- players
; Both play and the pause chart read the same fall interval.
; X selects a bottle. Bank 3 cannot call the bank 0 routine directly.
.macro read_fall_threshold
  .local ready
  ldy P1::speed,x
  lda P1::speedups,x
  clc
  adc speed_base,y
  cmp #81
  bcc ready
  lda #80
ready:
  tay
  lda gravity_tab,y
.endmacro

.scope P1
  PNUM = 0
  board = board1
  mask = mask1
  tilebuf = tile1
  WIN = $5000
  OAMOFF = 0
  .include "player.inc"
.endscope
.scope P2
  PNUM = 1
  board = board2
  mask = mask2
  tilebuf = tile2
  WIN = $5200
  OAMOFF = 8
  .include "player.inc"
.endscope

.assert PRESET_WORK = P2::new, error, "preset work must spare P2 pad history"
.assert PRESET_WORK+62 = P2::k_sdt, error, "preset scratch escapes P2"
p2_legal = P2::legal
p2_hold_warnings = P2::hold_warnings

; Setup runs before the first round. A is the difficulty and X is
; the zero-page offset of this player relative to P1.
CPU_STRIDE = P2::state - P1::state
.assert P2::speed_notice-P1::speed_notice = 10, error, "speed timer spacing"
.assert P2::k_sdt-P1::k_sdt = CPU_STRIDE, error, "player block stride"
.assert P1::k_alt-P1::k_wr+1 = 13, error, "personality block size"
setup_players:
  lda cfg_diff1
  ldx #0
  jsr setup_cpu
  lda cfg_diff2
  ldx #CPU_STRIDE
setup_cpu:
  pha
  stx tmp0
  ldy P1::avatar,x
  lda @rows,y
  tay
  lda #13
  jsr @copy
  lda #5                   ; soft drop to tuck row, latency-aware
  sta P1::k_sdt,x
  pla
  beq @easy
  cmp #2
  bne @seed
  lda #0
  sta P1::k_mist,x
  sta P1::k_pace,x
  sta P1::k_react,x
  lda #1
  sta P1::k_tuck,x
  lsr P1::k_nz,x
  lsr P1::k_alt,x
  ; Only Grad and Monitr override their five evaluation weights.
  ldy P1::avatar,x
  cpy #2
  bcs @seed
  lda @hard,y
  tay
  lda #5
  jsr @copy
  jmp @seed
@easy:
  lda #64                  ; EASY: 1 in 4 capsules is a deliberate mistake
  sta P1::k_mist,x
  lda P1::k_react,x
  clc
  adc #30
  sta P1::k_react,x
  lda P1::k_pace,x
  clc
  adc #6
  sta P1::k_pace,x
  lda #0
  sta P1::k_tuck,x
  sta P1::k_soft,x
  sta P1::k_live,x
  sta P1::k_sdt,x
  lda P1::k_nz,x
  ora #7
  sta P1::k_nz,x
@seed:
  lda s0
  eor s1
  eor #$A5
  cpx #0
  beq :+
  eor #$FF                 ; P2 salt is $5A
:
  cmp #0
  bne :+
  lda #1
:
  sta P1::crng,x
  lda #0
  sta P1::mist_n,x
  sta P1::mist_n+1,x
  rts
@copy:
  sta tmp1
:
  lda pers_tab,y
  sta P1::k_wr,x
  inx
  iny
  dec tmp1
  bne :-
  ldx tmp0
  rts
@rows:
  .repeat NCHARS, i
    .byte 13*i
  .endrepeat
@hard:
  .byte hard_eval-pers_tab, hard_eval-pers_tab+5

; pl_sa = {state A}  (state = x | o<<3)
set_single:
  ldx #0
  stx pl_sa
  stx pl_sa+1
  stx pl_sa+2
  stx pl_sa+3
  tax
  and #7
  tay
  txa
  lsr a
  lsr a
  lsr a
  tax
  lda bit_tab,y
  sta pl_sa,x
  rts

.assert pad2 = pad1+1 .and padprev2 = padprev+1, error, "pad stride"
paused_controls:
  jsr pause_releases
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @normal
  lda padnew
  and #BTN_B
  bne @leave_play
  lda padnew
  and #BTN_SELECT
  beq @stay
  lda #0
  sta paused
  lda #1
  sta exp_retries
  jmp start_round
@stay:
  rts
@normal:
  ; Only the chart advertises B. A hidden chart must still allow
  ; rotation buttons to be held in preparation for resuming play.
  lda pc_view
  cmp #1
  bne @chart
  lda exp_mode
  bne @preset
  ; Confirm only on the controller that asked. A held across B,
  ; changing views, or pressing both buttons cannot end a match.
  ldx pc_quit_port
  beq @chart
  lda padnew
  and #(BTN_SELECT|BTN_B)
  bne @chart
  dex
  lda padprev,x
  eor #$FF
  and pad1,x
  and #BTN_A
  beq @chart
  bne @leave
@preset:
  lda padnew
  and #BTN_B
  beq @chart
@leave:
  ; The picker rebuilds the palette and hides the chart scratch sprites.
  ; Cancel any pending typewriter upload before returning to normal NMI.
  lda #$11                  ; this exit starts from the chart, not the game
  sta z:visible_ctrl
@leave_play:
  lda #0
  sta nmi_ready
  sta pc_view
  sta paused
  lda exp_mode
  bne :+
  jmp enter_menu_game
:
  lda #6
  jsr audio_song
  lda exp_orig_mode
  sta cfg_mode
  jmp call_exp_enter_mode
@chart:
  lda padnew
  and #BTN_SELECT
  bne :+
  jmp call_pc_tick
:
  jsr call_pc_tick
pause_poll:
  ; Chart entry and toggles span extra frames. Handle the first edge
  ; after rendering resumes before the main loop waits for another NMI.
  jsr read_pads
  lda padnew
  and #(BTN_START|BTN_SELECT|BTN_B)
  beq :+
  jmp game_tick
:
  jmp pause_releases

preset_solo:
  lda #0
  sta exp_screen
  sta game_mode
  sta vs_mode
  sta layout
  sta attract
  sta paused
  sta P1::cpu
  sta P2::cpu
  rts

.segment "CODE"
reset:
  ; A pending VBlank can arrive after the very first instruction,
  ; before PPUCTRL is off. Mark that window in the CPU status, since
  ; no RAM byte (including the HUD queue length) is trustworthy yet.
  sed
  sei
  ldx #0
  stx PPUCTRL
  stx PPUMASK
  stx $4010
  cld
  dex
  txs
  ldx #$40
  stx $4017
  jsr mmc1_init
  bit PPUSTATUS
@v1: bit PPUSTATUS
  bpl @v1
  ; mmc1_init returned A = X = 0.
@clr:
  sta $00,x
  sta $0100,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  inx
  bne @clr
  jsr hide_sprites
@v2: bit PPUSTATUS
  bpl @v2
  jsr load_palette
  lda #1
  sta cfg_speed
  sta cfg_speed2
  sta cfg_diff1            ; CPU difficulty MED by default
  sta cfg_diff2
  lda #5
  sta cfg_char2            ; P2 (CPU in VS CPU) character RANDOM by default
  lda #11
  sta cfg_level
  sta cfg_level2
  lda #4
  sta cfg_music            ; RANDOM by default
  lda #$6D
  sta music_rng
  lda #$C3
  sta music_rng+1
  ; copro present?  An empty $5000 window reads back open bus = the address high byte.
  ; bit0 = P1 window $5000, bit1 = P2 window $5200 (the DRDANGER/winner core has only
  ; the $5200 copro; a player without its own window uses the built-in 6502 CPU)
  ldx #0
  lda $5085
  cmp #$50
  beq @c2
  inx
@c2:
  lda $5285
  cmp #$52
  beq @cp
  inx
  inx
@cp:
  stx copro_ok
  jsr sram_boot
  ; Vary the opening exhibition with saved progress, without a save write.
  lda sram_gen+1
  sta show_seed+1
  lda sram_gen
  sta show_seed
@pair:
  cmp #10
  bcc :+
  sbc #10
  bcs @pair
:
  sta show_pair
  jsr exp_init_ram
  lda #$3D                 ; after exp_init_ram, which clears $7810-$784F
  sta cpu_rng
  lda #$A6
  sta cpu_rng+1
  jsr audio_init
  jsr enter_title
main_loop:
  lda nmi_count
@w: cmp nmi_count
  beq @w
main_loop_now:
  jsr read_pads
  jsr soft_reset_chk
  lda mode
  beq @title
  cmp #1
  beq @menu
  cmp #3
  beq @exp
  jsr game_tick
  jmp main_loop
@exp:
  jsr call_exp_ui_tick
  jmp main_loop
@title:
  jsr title_tick
  jmp main_loop
@menu:
  jsr menu_tick
  jmp main_loop

; soft reset: Select+Start+A+B held together on EITHER pad for SR_HOLD frames (~0.5 s, so a
; stray chord can't trigger it). Silence the APU, blank the screen, wait for every button on
; both ports to be released (so the held Start can't fall through to the title), then restart
; through the cold-boot path (RAM clear, copro re-probe, audio_init, title + title theme).
SR_COMBO = BTN_START|BTN_SELECT|BTN_A|BTN_B
SR_HOLD  = 30
SR_GRACE = 5
.assert SR_HOLD < 32 .and SR_GRACE < 8, error, "reset timer packing"
soft_reset_chk:
  lda sr_ports
  ora sr_hold
  ora sr_hold+1
  beq @done
  ldx #0
@port:
  lsr sr_ports
  bcs @held
  lda sr_hold,x
  beq @next
  ; A brief bounce preserves this port's count. Once the grace
  ; expires, wait for any remaining chord buttons to come up.
  cmp #(SR_GRACE * 32)
  bcs @next
  adc #32                   ; carry clear
  cmp #(SR_GRACE * 32)
  bcc @store
  lda #(SR_GRACE * 32)
  bne @store
@held:
  lda sr_hold,x
  and #31
  clc
  adc #1
  cmp #SR_HOLD
  bcs soft_reset
@store:
  sta sr_hold,x
@next:
  inx
  cpx #2
  bne @port
@done:
  rts
soft_reset:
  sei
  lda #0
  sta PPUCTRL              ; no NMI: the audio engine is not entered again
  sta PPUMASK
  sta $4015                ; all APU channels off
  lda #$30
  sta $4000
  sta $4004
  sta $400C
  lda #$80
  sta $4008
@rel:
  bit PPUSTATUS
@vb: bit PPUSTATUS
  bpl @vb
  ; Require a full release even if the previous sample was a
  ; chord. Do not mask the remaining buttons in this wait loop.
  lda #0
  sta sr_hold
  sta sr_hold+1
  ; Use the same pad filtering as the title and game. A floating
  ; port can read $FF forever, including during the release wait.
  jsr read_pads
  lda pad1
  ora pad2
  ora sr_ports
  bne @rel
  lda #$0F
  sta $4015
  jmp reset

pad_sane:
  tay
  and #(BTN_LEFT|BTN_RIGHT)
  cmp #(BTN_LEFT|BTN_RIGHT)
  beq @bad
  tya
  and #(BTN_UP|BTN_DOWN)
  cmp #(BTN_UP|BTN_DOWN)
  beq @bad
  tya
  rts
@bad:
  lda #0
  rts

; one port (X = 0 for $4016, 1 for $4017) -> A; strobe held high a few cycles,
; full 8-bit read of that port alone
read_port:
  lda #1
  sta JOY1
  nop
  nop
  nop
  nop
  lda #0
  sta JOY1
  sta tmp0
  ldy #8
@l:
  lda JOY1,x
  and #3                   ; bit 0 = standard pad, bit 1 = Famicom expansion pad
  cmp #1
  rol tmp0
  dey
  bne @l
  lda tmp0
  rts

; read a port until two consecutive reads agree (DMC-DMA safe), max 4 tries
read_stable:
  jsr read_port
  sta tmp1
  lda #3
  sta tmp2
@r:
  jsr read_port
  cmp tmp1
  beq @ok
  sta tmp1
  dec tmp2
  bne @r
@ok:
  rts

; Forget released human buttons without ticking movement or DAS.
; Continuous holds keep their history. A released button held again
; on the first playable frame must produce a fresh shift or turn.
pause_releases:
  lda exp_mode
  bne @shared               ; presets also take either controller
  lda game_mode
  cmp #2
  bcc @shared
  bne @done                 ; CPU exhibition
  lda pad2
  and P2::prev
  sta P2::prev
  lda pad1
  jmp @human
@shared:
  ; Only a continuous hold on the same port suppresses a new tap
  ; after resume. Discard releases separately before combining.
  lda pad1
  and pause_hold
  sta pause_hold
  lda pad2
  and pause_hold+1
  sta pause_hold+1
  ora pause_hold
@human:
  and P1::prev
  sta P1::prev
@done:
  rts

read_pads:
  lda pad1
  sta padprev
  lda pad2
  sta padprev2
  ldx #0
  jsr read_stable
  sta raw1
  jsr pad_sane
  sta pad1
  ldx #1
  jsr read_stable
  sta raw2
  jsr pad_sane
  sta pad2
  ; Reserve the chord before merging edges. Other ports remain
  ; playable and the title diagnostic still sees both raw reads.
  lda #0
  sta sr_ports
  lda pad1
  ora pad2
  and #SR_COMBO
  cmp #SR_COMBO
  beq @check
  lda sr_hold
  ora sr_hold+1
  beq @edges
@check:
  ldx #1
@filter:
  lda pad1,x
  and #SR_COMBO
  cmp #SR_COMBO
  rol sr_ports
  cmp #0
  bne :+
  sta sr_hold,x              ; fully released, accept the next fresh press
:
  cmp #SR_COMBO
  bne @partial
  ; A card or chart redraw may sample a chord between game ticks.
  ; Reserve its buttons immediately, without counting an extra tick.
  lda sr_hold,x
  bne @eat
  lda #(SR_GRACE * 32)       ; suppressed, zero held ticks
  sta sr_hold,x
  bne @eat
@partial:
  lda sr_hold,x
  beq @next
@eat:
  lda pad1,x
  and #($FF ^ SR_COMBO)
  sta pad1,x
@next:
  dex
  bpl @filter
@edges:
  ; rising edges per port, then merged (a held button on one pad can't mask the other)
  lda padprev
  eor #$FF
  and pad1
  sta padnew
  lda padprev2
  eor #$FF
  and pad2
  ora padnew
  sta padnew
  rts

; Cards use a different background pattern table than play. Preserve
; the outgoing one until VBlank, even if mode already names the next card.
.pushseg
.segment "ZEROPAGE"
visible_ctrl: .res 1
.popseg
screen_off:
  lda visible_ctrl
  and #$10
  sta PPUCTRL
  lda #0
  sta nmi_ready
  jsr wait_present         ; preserves A = 0 for the blanking write
  sta PPUMASK
  rts

; Forced blank still shows a palette entry when the PPU address
; points into palette RAM. Upload colors in the final VBlank, after
; the long board or card draw, so no color streak crosses the screen.
wait_present:
  bit PPUSTATUS
@w: bit PPUSTATUS
  bpl @w
  rts
prepare_card:
  jsr wait_present
  jmp ui_load_palette
present_frame:
  lda #0
  sta OAMADDR
  lda #>oam
  sta OAMDMA               ; present the OAM we just built; otherwise the first
  lda #0                   ; visible frame would use stale PPU OAM (stray sprites
  sta PPUSCROLL            ; on the P2 bottle, portraits a frame late).
  sta PPUSCROLL
  jsr set_ppu_ctrl
  sta visible_ctrl          ; track full screen changes only, never pause NMIs
  lda #%00011110
  sta PPUMASK
  rts

; One VBlank upload for both round entry and pause restore. Install
; the play palette, then apply one of the five battle backdrops.
restore_play_palette:
  jsr load_palette
  lda round_no
  clc
  adc cfg_level
@m5:
  cmp #5
  bcc @ok
  sbc #5
  jmp @m5
@ok:
  tax
  lda @offset,x            ; NMI must leave the main thread's scratch alone
  tax
  lda #$3F
  sta PPUADDR
  lda #$09
  sta PPUADDR
  lda stage_pals,x
  sta PPUDATA
  lda stage_pals+1,x
  sta PPUDATA
  lda stage_pals+2,x
  sta PPUDATA
  rts

@offset: .byte 0, 3, 6, 9, 12

; Keep the three palettes contiguous. No scratch pointer here because
; unpausing also restores the play palette from NMI.
ui_load_palette:
  bit PPUSTATUS
  ldx #ui_palette-palette
  bne upload_palette
load_menu_palette:
  ldx #menu_palette-palette
  bne upload_palette
load_palette:
  ldx #0
upload_palette:
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldy #32
@copy:
  lda palette,x
  sta PPUDATA
  inx
  dey
  bne @copy
  rts

; expand an LZSS-packed nametable at ptr (exactly 1024 PPU bytes).
; Stream: a flag byte, then 8 tokens, least significant flag bit first.
;   flag bit 1: one literal byte.
;   flag bit 0: match, two bytes: (distance - 1), length (2..255); copy
;               length bytes from distance bytes back in the output.
; The last 256 output bytes are kept in the OAM shadow ($0200) as the
; match window, then cleared back to $FF via hide_sprites on exit.
LZ_RING = oam
; Inline the shared literal and match output. A full-screen redraw
; previously spent 12,288 cycles on a JSR and RTS for every tile.
.macro emit_nt_byte
  sta PPUDATA
  sta LZ_RING,x
  inx
  bne :+
  dec tmp1
:
.endmacro
draw_nt:
  ; Compressed stream address in A (low) and X (high).
  sta ptr
  stx ptr+1
  ; The compressed nametables live in bank 1 (bank 0 tail is reserved for music).
  ; Screen is off at every call site; restore the caller's bank before returning.
  lda mmc1_bank
  pha
  lda #1
  jsr mmc1_set_bank
  lda #$20
  sta PPUADDR
  lda #$00
  sta PPUADDR
  tax                      ; X = ring position and low byte of output count
  lda #4
  sta tmp1                 ; four pages left
  lda #1
  sta tmp2                 ; sentinel forces the first flag fetch
@cmd:
  lda tmp1
  beq @done
  lsr tmp2
  bne @flag
  ; The shifted-out sentinel supplies carry for the next flag byte.
  ; @read preserves carry, including at a source page boundary.
  jsr @read
  ror
  sta tmp2
@flag:
  bcs @lit
  jsr @read
  sta tmp4                 ; distance minus one
  jsr @read
  sta tmp5
  txa
  clc                      ; subtract one more for the actual distance
  sbc tmp4
  tay
@match:
  lda LZ_RING,y
  iny
  emit_nt_byte
  dec tmp5
  bne @match
  jmp @cmd
@lit:
  jsr @read
  emit_nt_byte
  jmp @cmd
@read:
  ldy #0
  lda (ptr),y
  inc ptr
  bne :+
  inc ptr+1
:
  rts
@done:
  jsr b1_preset_labels     ; still in bank 1 with rendering off
  pla
  jsr mmc1_set_bank
  ; fall through to hide_sprites so the LZSS window in OAM ($0200-$02FF) is cleared
hide_sprites:
  lda #$FF
  ldx #0
@l: sta oam,x
  inx
  bne @l
  rts

two_digits:
  ldx #'0'
@l: cmp #10
  bcc @d
  sbc #10
  inx
  bne @l
@d: ora #'0'
  rts

rng_step:
  advance_rng
  lda s0
  rts

mod_a:
@l: cmp tmp5
  bcc @d
  sbc tmp5
  jmp @l
@d: rts

gen_pills:
  ; The preset loader replaces the entire playable queue and NEXT.
  ; Preserve the stream for later rounds without shuffling unused bags.
  lda exp_mode
  beq @live
  ldy #128                  ; CLASSIC takes one sample per entry
  lda rng_mode
  beq @advance
  ldy #120                  ; FAIR shuffles 15 bags with 8 samples each
@advance:
  jsr rng_step
  dey
  bne @advance
  rts
@live:
  lda rng_mode
  beq @classic
  jmp gen_fair
@classic:
  lda #0
  sta tmp0
  ldy #127
@l:
  jsr rng_step
  and #$0F
  clc
  adc tmp0
@m9:
  cmp #9
  bcc @ok
  sbc #9
  jmp @m9
@ok:
  sta tmp0
  sta pills,y
  dey
  bpl @l
  rts

; FAIR: 9-combo bag.  Refill = ids 0..8, Fisher-Yates i = 8..1 with j = (rng_step) mod (i+1);
; dealt in bag order into pills[127] down to pills[0] (same fill direction as CLASSIC).
FBAG = $03A3               ; [9]
gen_fair:
  lda #9
  sta tmp0                 ; bag position (9 = empty)
  ldy #127
@l:
  lda tmp0
  cmp #9
  bcc @deal
  ldx #8
@f: txa
  sta FBAG,x
  dex
  bpl @f
  ldx #8
@sh:
  stx tmp1
  inc tmp1                 ; i+1
  jsr rng_step
@mod:
  cmp tmp1
  bcc @md
  sbc tmp1
  jmp @mod
@md:
  sty tmp2
  tay                      ; j
  lda FBAG,x
  pha
  lda FBAG,y
  sta FBAG,x
  pla
  sta FBAG,y
  ldy tmp2
  dex
  bne @sh
  lda #0
  sta tmp0
@deal:
  ldx tmp0
  lda FBAG,x
  sta pills,y
  inc tmp0
  dey
  bpl @l
  rts

; ------------------------------------------------------------- title / attract
enter_title:
  jsr screen_off
  lda #<nt_title
  ldx #>nt_title
  jsr draw_nt
  lda #0
  sta mode
  ldx attract
  sta attract
  sta paused
  sta title_idle
  sta title_idle+1
  bne :+                   ; X was nonzero on return from a live preview
  lda #3                   ; start the title theme only on boot
  jsr audio_song
:
  lda sram_status
  bmi :+
  ldy #4
  ldx #SAVE_NOTICE_VECTOR
  jsr bank_call_y
  jmp present_frame
:
  jsr wait_present
  jsr load_palette         ; undo any stage backdrop colours
  jmp present_frame

.segment "BANK0"
title_tick:
  ; The live pad display has a constant header, labels and terminator.
  ldx #11
@pad:
  lda @pad_row,x
  sta hudbuf,x
  dex
  bpl @pad
  lda raw1
  ldx #5
  jsr hud_hex2
  lda raw2
  ldx #9
  jsr hud_hex2
  jsr title_parade
  lda #2
  sta nmi_ready
  lda padnew
  and #BTN_START
  beq @idle
@start:
  jmp enter_menu
@idle:
  inc title_idle
  bne @r
  inc title_idle+1
  lda title_idle+1
  cmp #4                 ; ~17 s idle -> CPU vs CPU attract
  bcc @r
  jsr timeout_start
  bne @start
  lda #1
  sta attract
  sta boards               ; independent boards at equal level
  sta P1::speed
  sta P2::speed
  lda #3
  sta game_mode            ; normal CPU drivers on both sides
  ldx show_pair
  lda @left,x
  sta P1::avatar
  lda @right,x
  sta P2::avatar
  lda @level,x
  sta P1::level
  sta P2::level
  inx
  cpx #10
  bcc :+
  ldx #0
:
  stx show_pair
  ; Step by an odd word for a fresh deal even after the lineup wraps.
  clc
  lda show_seed
  adc #$37
  sta show_seed
  sta s0
  lda show_seed+1
  adc #$9E
  sta show_seed+1
  sta s1
  jmp start_match
@r: rts

@pad_row:
  .byte 8, >($2000+27*32+10), <($2000+27*32+10), "1P002P00", 0

  ; Every unordered pairing once, two appearances per side per mascot.
@left:  .byte 0,1,2,3,4,0,1,2,3,4
@right: .byte 2,3,4,0,1,1,2,3,4,0
@level: .byte 4,7,3,6,5,8,4,6,3,7

; ------------------------------------------------------------- menu
; back to the menu from a finished game: the cursor starts on MODE, so ignore the pad for
; ~0.5 s -- a d-pad tap still in flight from the game must not flip VS CPU back to 1 PLAYER
.segment "CODE"
enter_menu_game:
  lda #30
  sta menu_grace
  jmp enter_menu_k
enter_menu:
  lda #0
  sta menu_grace
enter_menu_k:
  jsr msr_reset
  jsr screen_off
  lda #<nt_menu
  ldx #>nt_menu
  jsr draw_nt
  lda #1
  sta mode
  jsr menu_init
  lda #0
  sta menu_row
  sta menu_arm              ; need a fresh Start (release, then press) to begin
  lda #6
  jsr audio_song
  jsr wait_present
  jsr load_menu_palette    ; section colours (title gold, 1P cyan, 2P white, options cream)
  jmp present_frame

.segment "BANK0"
menu_tick:
  lda menu_grace
  beq @live
  dec menu_grace
  lda #0
  sta padnew
  sta msr_timer
  jmp @repeat_done
@live:
  jsr cancel_opposite_edges
  jsr call_msr_tick
@repeat_done:
  lda menu_row
  sta tmp4                 ; previous cursor (for move SFX)
  lda #0
  sta tmp5                 ; 0 = no value SFX, 1 = value tick, 2 = bump
  lda padnew
  and #BTN_DOWN
  beq @nu
  lda menu_row
  cmp #MR_DIG
  bcc @d1
  lda #0
  sta menu_row
  jmp @nu
@d1:
  inc menu_row
  jsr menu_skip
  bcc @nu
  inc menu_row
@nu:
  lda padnew
  and #BTN_UP
  beq @nd
  lda menu_row
  beq @u0
  cmp #MR_DIG
  bcc @u1
  lda #MR_DIG-1
  sta menu_row
  jmp @nd
@u0:
  lda #MR_DIG
  sta menu_row
  jmp @nd
@u1:
  dec menu_row
  jsr menu_skip
  bcc @nd
  dec menu_row
@nd:
  lda menu_row
  cmp #MR_DIG
  bcc @val
  ; seed digit row: LEFT/RIGHT pick a digit, A/B change it
  lda padnew
  and #BTN_RIGHT
  beq @dl
  lda menu_row
  cmp #MR_DIG+3
  bcc @dri
  lda #2
  sta tmp5                 ; bump: already on the last digit
  jmp @dl
@dri:
  inc menu_row
@dl:
  lda padnew
  and #BTN_LEFT
  beq @da
  lda menu_row
  cmp #MR_DIG+1
  bcs @dle
  lda #2
  sta tmp5
  jmp @da
@dle:
  dec menu_row
@da:
  lda padnew
  and #(BTN_A|BTN_B)
  beq @sfx
  cmp #(BTN_A|BTN_B)
  beq @sfx                 ; opposite edits must not enable FIXED
  cmp #BTN_A
  lda #0                   ; A adds 0 + carry
  bcs :+
  lda #$FF                 ; B adds -1 with carry clear
:
  ldx menu_row
  adc cfg_sd-MR_DIG,x
  and #15
  sta cfg_sd-MR_DIG,x
  lda #1
  sta cfg_seedm
  sta tmp5
  jmp @sfx
@val:
  ldx menu_row
  cpx #12
  bne @generic
  jsr music_menu_change
  sta tmp5
  jmp @sfx
@generic:
  ldy menu_addr,x
  lda padnew
  and #BTN_RIGHT
  beq @nor
  lda $0300,y
  cmp menu_max,x
  bcc @rinc
  lda #2
  sta tmp5                 ; already at max
  jmp @sfx
@rinc:
  clc
  adc #1
  sta $0300,y
  lda #1
  sta tmp5
  jmp @sfx
@nor:
  lda padnew
  and #BTN_LEFT
  beq @sfx
  lda $0300,y
  bne @ldec
  lda #2
  sta tmp5                 ; already at min
  jmp @sfx
@ldec:
  sec
  sbc #1
  sta $0300,y
  lda #1
  sta tmp5
@sfx:
  lda tmp5
  beq @row
  cmp #1
  bne @bump
  lda #10                  ; value tick
  jsr msr_main_sfx
  jmp @row
@bump:
  lda #12                  ; soft bump at the end of a range
  jsr msr_main_sfx
@row:
  lda menu_row
  cmp tmp4
  beq @nol
  lda #9                   ; cursor move blip
  jsr audio_sfx
@nol:
  ; Selection is rendered into the background, exactly one tile row high.
  ; avatar previews sit at the right end of each player's section heading,
  ; leaving every selectable row clear for the full-width highlight.
  lda cfg_char1
  ldx #6*8-1
  ldy #0
  jsr avatar_at_208
  lda cfg_char2
  ldx #12*8-1
  ldy #16
  jsr avatar_at_208
  jsr menu_values_build
  jsr menu_merge
  jsr menu_prepare
@sde:
  lda #2
  sta nmi_ready
  lda pad1
  ora pad2
  and #BTN_START
  bne @sheld
  lda #1
  sta menu_arm
  rts
@sheld:
  lda menu_arm
  beq @sno                  ; still the title Start hold: ignore
  lda padnew
  and #BTN_START
  bne @go
@sno:
  rts
@go:
  jsr msr_reset
  lda #11                  ; confirm
  jsr audio_sfx
  lda seed_lock
  cmp #$A5
  beq @keep                ; harness-supplied seed
  lda cfg_seedm
  bne @fixed
  ; The two counters advance together on the title. Keep their
  ; samples in separate bytes so a steady setup cadence cannot
  ; cancel the wait. The first RNG draw discards bit 0 of s1.
  lda nmi_count
  sta seed_s0
  lda title_idle
  asl
  eor #$5A
  adc gframe
  sta seed_s1
  jmp @keep
@fixed:
  lda cfg_sd
  asl a
  asl a
  asl a
  asl a
  ora cfg_sd+1
  sta seed_s0
  lda cfg_sd+2
  asl a
  asl a
  asl a
  asl a
  ora cfg_sd+3
  sta seed_s1
@keep:
  lda seed_s0              ; show the seed in use next time
  lsr a
  lsr a
  lsr a
  lsr a
  sta cfg_sd
  lda seed_s0
  and #15
  sta cfg_sd+1
  lda seed_s1
  lsr a
  lsr a
  lsr a
  lsr a
  sta cfg_sd+2
  lda seed_s1
  and #15
  sta cfg_sd+3
  lda seed_s0
  sta s0
  lda seed_s1
  sta s1
  lda cfg_boards
  sta boards
  lda cfg_rng
  sta rng_mode
  jsr cpu_roll_match       ; RANDOM characters: roll once per match, lock for the best-of-5
  lda cfg_mode
  sta game_mode
  lda cfg_level
  sta P1::level
  lda cfg_speed
  sta P1::speed
  lda cfg_level2
  sta P2::level
  lda cfg_speed2
  sta P2::speed
  lda #0
  sta attract
  sta paused
  lda #$FF
  sta oam+252
  lda cfg_mode
  cmp #4
  bcc @norm_match
  jmp call_exp_enter_mode
@norm_match:
  lda #0
  sta exp_mode
  jmp start_match

.segment "CODE"
; A = speed, X = HUD buffer offset. Used by both gameplay and the menu.
hud_speed:
  sta tmp0
  asl a
  adc tmp0
  tay
  lda speed_names,y
  sta hudbuf,x
  lda speed_names+1,y
  sta hudbuf+1,x
  lda speed_names+2,y
  sta hudbuf+2,x
  inx
  inx
  inx
  rts

cpu_pick_rand:
  ; Mix in the free-running counters.  nmi_count and title_idle advance together
  ; while the menu waits, so they are added (carries ripple) rather than XORed,
  ; which would cancel the change from one start delay to the next.
  lda cpu_rng
  eor ticks
  clc
  adc nmi_count
  sta cpu_rng
  lda cpu_rng+1
  adc title_idle
  adc gframe
  eor title_idle+1
  sta cpu_rng+1
  ora cpu_rng
  bne @seeded
  inc cpu_rng
@seeded:
  ldy #16
@step:
  lsr cpu_rng+1
  ror cpu_rng
  bcc @no
  lda cpu_rng+1
  eor #$B4
  sta cpu_rng+1
@no:
  dey
  bne @step
  lda cpu_rng
  eor cpu_rng+1
  and #7
  cmp #NCHARS              ; reject 5..7 so GRAD..PETRI are equally likely
  bcs @seeded
  rts

; ------------------------------------------------------------- match / round
.pushseg
.segment "BANK4"
; Rendering is off here. Leave rows 3-5 to the live counters and banners.
draw_vs_headers:
  lda #0
  sta vs_received
  sta vs_received+1
  sta solo_clock_hi
  ; The result prompt takes over this same
  ; ten-tile footer. Paint it once while the display is off.
  ldx #0
  lda P1::wins
  cmp #WIN_TARGET-1
  bcc @second
  ldx #10
@second:
  lda P2::wins
  cmp #WIN_TARGET-1
  bcs @p2
  cpx #0
  beq @roles
  bne @footer
@p2:
  txa
  clc
  adc #20
  tax
@footer:
  lda #>($2000+27*32+11)
  sta PPUADDR
  lda #<($2000+27*32+11)
  sta PPUADDR
  ldy #10
@tile:
  lda @points-10,x
  sta PPUDATA
  inx
  dey
  bne @tile
  beq @roles
@points:
  .byte "1P CAN WIN","2P CAN WIN","LAST ROUND"
@roles:
  ldx #0
  ldy #$27              ; player 1, row 1 column 7
  jsr @side
  ldx #CPU_STRIDE
  ldy #$37
@side:
  lda P1::cpu,x
  beq @level
  lda #$20
  sta PPUADDR
  sty PPUADDR
  lda #' '
  sta PPUDATA
  sta PPUDATA
  lda #'C'
  sta PPUDATA
  lda #'P'
  sta PPUDATA
  lda #'U'
  sta PPUDATA
@level:
  lda #$20
  sta PPUADDR
  tya
  clc
  adc #31               ; row 2 after LV
  sta PPUADDR
  lda P1::speed,x
  pha
  lda P1::level,x
  jsr two_digits
  stx PPUDATA
  sta PPUDATA
  lda #' '
  sta PPUDATA
  pla
  sta tmp0
  asl a
  adc tmp0
  tay
  lda speed_names,y
  sta PPUDATA
  lda speed_names+1,y
  sta PPUDATA
  lda speed_names+2,y
  sta PPUDATA
  rts
.popseg

; The title and exhibition timeouts start a blocking redraw while
; START is still visible. Sample both pads as that last frame ends.
timeout_start:
  jsr preset_wait_blank
  sta PPUMASK
  sta nmi_ready
  jsr read_pads
  lda padnew
  and #BTN_START
  rts

; As on the pause chart, use the NMI signal instead of polling
; PPUSTATUS at the edge of VBlank. No audio, OAM or scroll work
; can interrupt this handoff. Disable NMI again before bulk writes.
preset_wait_blank:
  lda #NMI_BLANK
  sta nmi_ready
  lda visible_ctrl
  ora #$80
  sta PPUCTRL
  lda #NMI_BLANK
:
  cmp nmi_ready
  beq :-
  lda #0
  sta PPUCTRL
  bit PPUSTATUS
  rts

.pushseg
.segment "BANK0"
; Setup has already rolled its picks. The title preview supplies a
; curated pair. Only a new automatic exhibition needs another draw.
exhibition_rematch:
  jsr cpu_roll_match
  jmp start_match
.popseg
start_match:
  lda #0
  sta P1::wins
  sta P2::wins
  sta round_no
  sta solo_slot
  sta P1::score
  sta P1::score+1
  sta P1::score+2
  lda game_mode
  beq @one
  lda #1
@one:
  sta vs_mode
  sta layout
  lda #0
  sta P1::cpu
  sta P2::cpu
  lda game_mode
  cmp #1
  beq @c2
  cmp #3
  bne @nc
  lda #1
  sta P1::cpu
@c2:
  lda #1
  sta P2::cpu
@nc:
  jsr setup_players
  ; fall through
start_round:
  jsr msr_reset
  lda exp_mode
  beq @regular
  jsr preset_wait_blank
  sta PPUMASK
  sta nmi_ready
  beq @blank
@regular:
  jsr screen_off
@blank:
  lda ctp_lo               ; cell->tile pointer must be valid before new_round
  sta ctp                  ; builds the playfield. Leaving it unset uploaded
  lda ctp_hi               ; garbage tiles, which then "scanned in" over the
  sta ctp+1                ; first few visible frames (especially the P2 bottle).
  ; The first RNG step discards bit zero of s1. Both 0000
  ; and 0001 would sample the same board cell on every try.
  lda s1
  lsr
  ora s0
  bne @seedok
  lda #$89
  sta s0
  lda #$88
  sta s1
@seedok:
  jsr gen_pills
  jsr P1::new_round
  lda exp_mode
  beq @no_preset
  jsr call_exp_apply_preset
  jsr P1::build_tiles
@no_preset:
  lda vs_mode
  beq @clr2
  jsr P2::new_round
  lda boards               ; BOARDS SAME + same level: P2 gets P1's layout
  bne @nop2
  lda P1::level
  cmp P2::level
  bne @nop2
  ldx #127
@cpb:
  lda board1,x
  sta board2,x
  lda mask1,x
  sta mask2,x
  dex
  bpl @cpb
  lda P1::vcount
  sta P2::vcount
  jsr P2::build_tiles
  jmp @nop2
@clr2:
  ldx #0
  txa
@c2l:
  sta board2,x
  inx
  bpl @c2l
@nop2:
  lda #0
  sta gframe
  sta gframe+1
  sta mstate
  sta mtimer
  sta mtimer+1
  inc round_no
  lda #2
  sta mode
  lda layout
  bne @vsnt
  lda #<nt_game
  ldx #>nt_game
  jsr draw_nt
  jsr upload_full_1p
  ldx #SOLO_TARGET_VECTOR
  jsr bank_call
  jmp @hud
@vsnt:
  lda #<nt_vs
  ldx #>nt_vs
  jsr draw_nt
  ldy #4
  ldx #VS_HEADERS_VECTOR
  jsr bank_call_y
  jsr upload_full_vs
@hud:
  jsr build_first_frame
  lda attract
  bne :+                   ; preserve the title sequencer through previews
  jsr music_round_song     ; calm track per MUSIC row; RANDOM picks anew each round
  jsr audio_song
:
  lda exp_mode
  beq @live
  ; Preserve the first HUD upload. Discard a stale VBlank flag
  ; from the nametable copy before re-enabling interrupts.
  lda nmi_ready
  pha
  bit PPUSTATUS
  jsr preset_wait_blank
  pla
  sta nmi_ready
  jmp @show
@live:
  jsr wait_present
@show:
  jsr restore_play_palette
  jmp present_frame

upload_full_1p:
  ldx #4
  jsr upload_half
  ldx #5
  jmp upload_half
upload_full_vs:
  ldx #0
  jsr upload_half
  ldx #2
  jsr upload_half
  ldx #1
  jsr upload_half
  ldx #3
  jmp upload_half

; Puzzle pauses never change nametables or construct the assessment.
; Keep the last sprites, tile buffers and tutor pose until resume.
puzzle_pause:
  lda puz_page
  beq :+
  jsr still_action
:
  lda paused
  bne @enter
  ; The last play frame already uploaded its half before pause.
  ; Resume with the other half as the landing sprites retire.
  lda pause_nmi
  sta nmi_count
  inc nmi_count
  jsr compose_frame
  ldx #PLAN_VECTOR
  jsr bank_call
  jmp publish_frame
@enter:
  lda puz_pauses
  cmp #99
  bcs :+
  inc puz_pauses
:
  ldx #8
@text:
  lda @label,x
  sta hudbuf+30,x
  lda @label+9,x
  sta hudbuf+42,x
  dex
  bpl @text
  ldx #PLAN_VECTOR
  jsr bank_call
  lda #2
  sta nmi_ready
  rts
@label: .byte "  PAUSE  "," ",$BC,":LIST  "

; ------------------------------------------------------------- per frame
game_tick:
  lda mstate
  beq @play
  jmp round_over_tick
@play:
  lda padnew
  and #BTN_START
  beq @np
  lda attract
  beq @tp
  jmp enter_title
@tp:
  ; On a live STILL pair a fresh SELECT owns the frame, even
  ; alongside START. Retry requires an already paused game.
  lda padnew
  and #BTN_SELECT
  beq @pause
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @pause
  lda puz_page
  beq @pause
  lda paused
  ora P1::throw_t
  bne @pause
  lda P1::state
  cmp #ST_FALL
  beq @np
@pause:
  lda paused
  bne :+
  lda padprev
  sta pause_hold
  lda padprev2
  sta pause_hold+1
:
  jsr pause_releases
  lda paused
  eor #1
  sta paused
  ldx exp_mode
  cpx #EXP_PUZZLE
  bne :+
  jmp puzzle_pause
:
  cmp #0
  beq @unp                 ; Start unpause: restore time, redraw, do not tick
  jsr call_pc_start
  jmp pause_poll
@unp:
  jmp call_pc_stop
@np:
  lda paused
  beq @run
  jmp paused_controls
@run:
  lda exp_mode
  beq @noretry
  lda padnew
  and #BTN_SELECT
  beq @noretry
  lda exp_mode
  cmp #EXP_PUZZLE
  bne :+
  lda puz_page
  bne @noretry              ; SELECT locks in STILL, pause + SELECT retries
:
  lda #1
  sta exp_retries
  jmp start_round
@noretry:
  lda attract
  beq :+
  lda gframe+1
  cmp #4                   ; limit the preview to 1024 active ticks
  bcc :+
  jmp enter_title
:
  lda P1::cpu
  beq @h1
  jsr P1::drive
  jmp @t1
@h1:
  lda pad1
  ldx game_mode            ; one human (1P, VS CPU): either port drives P1, so a pad
  cpx #2                   ; that the core put on port 2 (e.g. MiSTer SNAC swap) works
  bcs @h1d
  ; A second controller can tap a button still held on the first.
  ; Preserve the throw and pause release gates in the tick routine.
  lda padnew
  eor #$FF
  and P1::prev
  sta P1::prev
  lda pad1
  ora pad2
@h1d:
  sta P1::btn
@t1:
  jsr tick_speed_notices
  jsr P1::tick
  lda vs_mode
  beq @end1p
  lda P2::cpu
  beq @h2
  jsr P2::drive
  jmp @t2
@h2:
  lda pad2
  sta P2::btn
@t2:
  jsr P2::tick
  jsr advance_clock
  inc ticks
  ; round end?  P1 priority when both resolve on the same frame
  lda P1::state
  cmp #ST_WIN
  beq @p1w
  lda P2::state
  cmp #ST_LOSE
  beq @p1w
  lda P2::state
  cmp #ST_WIN
  beq @p2w
  lda P1::state
  cmp #ST_LOSE
  beq @p2w
  jmp build_frame
@p1w:
  inc P1::wins
  lda #0
  jmp @rend
@p2w:
  inc P2::wins
  lda #1
@rend:
  sta round_winner
  lda #1
  sta mstate
  lda P1::wins
  cmp #WIN_TARGET
  bcs @mo
  lda P2::wins
  cmp #WIN_TARGET
  bcc @so
@mo:
  lda #2
  sta mstate
  ; Only a completed human victory against the CPU is a profile win.
  lda game_mode
  cmp #1
  bne @so
  lda round_winner
  bne @so
  ldx #VS_WIN_VECTOR
  jsr bank_call
@so:
  lda attract
  beq :+
  jmp build_frame          ; an early demo win keeps the title theme
:
  lda #4
  ldx game_mode
  cpx #1
  bne @sg
  ldx round_winner
  beq @sg
  lda #5                    ; human lost to the CPU
@sg:
  jsr audio_song
  jmp build_frame
@end1p:
  ; A long STILL session must never wrap back to a record time.
  lda exp_mode
  cmp #EXP_PUZZLE
  bne :+
  lda gframe
  cmp #<59999
  lda gframe+1
  sbc #>59999
  bcs @g1
:
  jsr advance_clock
@g1:
  inc ticks
  lda exp_mode
  beq @norm1p
  lda exp_lock_flag
  bne @do_eval
  lda P1::state
  cmp #ST_WIN
  beq @do_eval
  cmp #ST_LOSE
  bne @bf
@do_eval:
  jsr call_exp_eval_lock
  lda mode
  cmp #3
  bne @bf
  rts                      ; switched to expansion result card (screen already on)
@norm1p:
  lda P1::state
  cmp #ST_WIN
  bne @nw
  jsr call_record_1p_score
  lda #4                   ; Stage Clear
  jsr audio_song
  jmp @fin
@nw:
  cmp #ST_LOSE
  bne @bf
  jsr call_record_1p_score
  lda #5                   ; Game Over
  jsr audio_song
@fin:
  lda #1
  sta mstate
@bf:
  jmp build_frame

advance_clock:
  inc gframe
  bne @done
  inc gframe+1
  bne @done
  ; Extend the stage clock without changing gravity or the game RNG.
  ; Puzzle saturates below this point and Training has its own HUD.
  lda solo_clock_hi
  cmp #6
  bcs @done
  inc solo_clock_hi
@done:
  rts

; title flourish: the cast parades along the bottom of the title card, hopping in turn
.segment "BANK0"
; RANDOM character (cfg_char 5): choose GRAD..PETRI once at the start of a match
; and keep it in char_pick1/2 (and the avatar) for every round of that best-of-5.
; Explicit picks are copied through unchanged.  Uses its own LFSR, never the game RNG.
cpu_roll_match:
  ldx #1
@p:
  lda cfg_char1,x
  cmp #NCHARS
  bcc @keep
  jsr cpu_pick_rand
@keep:
  sta char_pick1,x
  dex
  bpl @p
  lda char_pick1
  sta P1::avatar
  lda char_pick2
  sta P2::avatar
  rts

.segment "BANK0"
title_parade:
  lda #0
  sta tmp5
@l:
  lda tmp5
  asl a
  asl a
  asl a
  asl a
  sta tmp4                 ; slot
  lda tmp5                 ; x = frame/2 + 48*i
  asl a
  asl a
  asl a
  asl a
  sta tmp2
  asl a
  adc tmp2
  sta tmp2
  ; Half speed needs nine clock bits for a 256-pixel trip.
  lda title_idle+1
  lsr a
  lda title_idle
  ror a
  clc
  adc tmp2
  sta tmp2
  lda #0
  sta tmp3
  ldx #183
  lda title_idle           ; hop when (frame/16) mod 5 == i
  lsr a
  lsr a
  lsr a
  lsr a
  clc
  adc title_idle+1         ; 16 hop slots per page, 16 mod 5 = 1
@m5:
  cmp #5
  bcc @m
  sbc #5
  jmp @m5
@m:
  cmp tmp5
  bne @nh
  ldx #167                 ; 16px hop: bottom (175-182) stays above the others (183+)
@nh:
  ldy tmp4
  lda tmp5
  jsr avatar_draw
  inc tmp5
  lda tmp5
  cmp #NCHARS
  bne @l
  rts

; 16x16 avatar: A = char, X = top y, tmp2 = left x, Y = 0/16 slot pair (OAM 64+Y..)
avatar_at_208:
  pha
  lda #208
  sta tmp2
  lda #0
  sta tmp3
  pla
  jmp avatar_draw          ; menu previews use the selected ID directly

; Player stubs supply the center cells in A, state in tmp4 and
; mascot in tmp5. X is the baseline and Y selects the sprite slot.
avatar_mood:
  sta tmp1
  lda #0
  sta tmp3
  lda mstate
  beq @live
  lda layout
  beq @live
  cpy #16                  ; Y is 0 for P1 or 16 for P2
  lda #0
  rol
  cmp round_winner
  beq @win
  jmp @lose
@live:
  lda tmp4
  cmp #ST_WIN
  beq @win
  cmp #ST_LOSE
  beq @lose
  cmp #ST_CLEARWAIT
  beq @hop
  lda tmp1
  bne @shake
  lda nmi_count            ; idle: 1px bob
  and #16
  beq @go
  dex
  jmp @go
@shake:
  lda nmi_count
  and #2
  beq @go
  inc tmp2
  inc tmp2
  jmp @go
@hop:
  txa
  sec
  sbc #5
  tax
  lda nmi_count
  and #4
  beq @go
  lda #$40
  sta tmp3
  jmp @go
@win:
  lda nmi_count            ; triangle bounce 0..7 px
  and #15
  cmp #8
  bcc @w1
  eor #15
@w1:
  sta tmp4
  txa
  sec
  sbc tmp4
  tax
  lda nmi_count
  and #16
  beq @pw
  lda #$40
  sta tmp3
@pw:
  clc
  bcc @pose
@lose:
  inx
  inx
  inx
  inx
  lda #1                   ; pale (sprite palette 1)
  sta tmp3
  lda nmi_count
  and #8
  beq @pl
  inc tmp2
@pl:
  sec
@pose:
  lda tmp5
  rol                      ; two tileset entries per mascot, carry selects loss
  sty tmp4
  tay
  lda pose_tile,y
  ldy tmp4
  jmp avatar_draw_t
@go:
  lda tmp5
  jmp avatar_draw

avatar_draw:               ; tmp3 = OAM attribute (bit6 = h-flip swaps the columns)
  cmp #5                   ; RANDOM: the blue ? lives at $78-$7B ($F4-$FF = professor tutor)
  bne @notq
  lda #$78
  bne avatar_draw_t
@notq:
  asl a
  asl a
  ora #$E0
avatar_draw_t:             ; A = first tile of a 2x2 block
  sta tmp1                 ; first tile
  tya
  clc
  adc #64
  tay
  lda #0
  sta tmp0                 ; quadrant
@q:
  txa
  sta oam,y
  lda tmp0
  and #2
  beq @y0
  txa
  clc
  adc #8
  sta oam,y
@y0:
  lda tmp1
  ora tmp0
  sta oam+1,y
  lda tmp3
  sta oam+2,y
  lda tmp3
  asl a
  asl a                    ; C = h-flip
  lda tmp0
  and #1
  bcc @nf
  eor #1
@nf:
  asl a
  asl a
  asl a
  clc
  adc tmp2
  sta oam+3,y
  bcc @xok
  lda #$FF                  ; X wrapped: hide this half so the metasprite doesn't split
  sta oam,y
@xok:
  iny
  iny
  iny
  iny
  inc tmp0
  lda tmp0
  cmp #4
  bne @q
  rts

; waiting for START (or a timeout when no human is playing)
round_over_tick:
  inc mtimer
  bne @t
  inc mtimer+1
@t:
  lda attract
  beq @na
  lda padnew
  and #BTN_START
  bne @tt
  lda mtimer
  cmp #200
  bcc @wait
@tt:
  jmp enter_title
@na:
  lda padnew
  and #BTN_START
  beq @idle
  lda game_mode
  cmp #3
  bne @go
  jmp enter_menu_game       ; spectator can leave between rounds
@idle:
  lda game_mode
  cmp #3
  bne @wait
  lda mtimer
  cmp #200
  bcs @go
@wait:
  ; A VS finish can catch the other bottle mid-flash. Finish only
  ; that display interval. Never step gravity or resolve another wave.
  lda layout
  beq @draw
  lda P1::state
  cmp #ST_CLEARWAIT
  bne :+
  jsr P1::st_clearwait
:
  lda P2::state
  cmp #ST_CLEARWAIT
  bne @draw
  jsr P2::st_clearwait
@draw:
  jmp build_frame
@go:
  ; Level 20 graduation cutscene hook: the whole round-over decision (1P next
  ; level / menu, VS next round / match, and the Level 20 cutscene) lives in
  ; Bank 2 (lv20_advance) to keep Bank 0 small.
  jmp lv20_round_gate      ; fixed-bank trampoline: maps Bank 2, then lv20_advance

; Only the menu and pause chart borrow the live HUD queue. Install
; the six fixed length/address triples on round entry and after pause.
; The first build_frame fills every gap and appends trophies or tutor.
build_first_frame:
  ldx #0
  ldy #0
  lda layout
  beq @header
  ldy #18
@header:
  .repeat 3, i
    lda @fields+i,y
    sta hudbuf+i,x
  .endrepeat
  txa
  clc
  adc @fields,y
  adc #3
  tax
  iny
  iny
  iny
  cpx #40                 ; VS ends at 40, solo at 51
  bcc @header
  beq @ready
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @level
  lda puz_page
  beq @level
  jsr still_action
  jmp build_frame
@level:
  lda P1::level
@hundreds:
  cmp #100
  bcc :+
  sbc #100                 ; static hundreds digit in b1_preset_labels
  bcs @hundreds
:
  jsr two_digits
  sta hudbuf+4
  stx hudbuf+3
  lda P1::speed
  ldx #8
  jsr hud_speed
@ready:
  jmp build_frame
@fields:
  .byte 2,$20,$A3, 3,$21,$03, 2,$21,$63
  .byte 8,$21,$C1, 9,$22,$81, 9,$22,$C1
  .byte 2,$20,$6A, 2,$20,$7A, 1,$20,$8B
  .byte 1,$20,$9B, 8,$20,$A4, 8,$20,$B4

; Combine the normal two- and three-digit transfers into a single
; eight-tile line. Both paths end at hudbuf+11 with no extra uploads.
.segment "BANK0"
still_action:
  ldy #10
  lda paused
  beq :+
  ldy #21
:
  ldx #10
@copy:
  lda @actions,y
  sta hudbuf,x
  dey
  dex
  bpl @copy
  rts
@actions:
  .byte 8,$21,$01,"  DROP  "
  .byte 8,$21,$01," RETRY  "

; ------------------------------------------------------------- display build
.segment "CODE"
build_frame:
  jsr compose_frame
publish_frame:
  lda #3
  sta nmi_ready
  rts
compose_frame:
  lda #$FF
  sta oam+24*4
  sta oam+25*4
  sta oam+26*4
  sta oam+27*4
  sta oam+28*4
  lda nmi_count
  sta pause_nmi            ; last play visual, restored on unpause
  lsr a
  lsr a
  lsr a
  and #3
  tax
  lda ctp_lo,x
  sta ctp
  lda ctp_hi,x
  sta ctp+1
  jsr P1::build_tiles
  lda layout
  bne @vs
  lda #BOARD_X
  sta tmp0
  jsr P1::build_sprites
  ldy P1::nxt_id
  ldx #16
  ; Reveal the new preview below the outgoing pair, then lift it
  ; two pixels per frame as the throw clears the NEXT label.
  lda P1::throw_t
  sec
  sbc #(THROW_F-5)
  bcs :+
  lda #0
:
  asl
  adc #47
  sta tmp1
  lda #192
  jsr next_sprite
  jsr hud_1p
  lda #208                 ; beside the next-capsule preview
  bit oam+16
  bpl :+
  lda #216                 ; make room for the solo destination
:
  sta tmp2
  ldx #47              ; even a seven-pixel victory hop stays below NEXT
  ldy #0
  jsr P1::avatar_anim
  jmp @fin
@vs:
  jsr P2::build_tiles
  jsr hud_vs               ; reserve any one-shot result transfer before sprites
  lda #BOARD_XA
  sta tmp0
  jsr P1::build_sprites
  lda #BOARD_XB
  sta tmp0
  jsr P2::build_sprites
  ; Each round deals fresh pairs. On a top-out the neck animation
  ; already shows the blocked pair, so retire both previews at once.
  lda P1::throw_t
  ora mstate
  beq @n1                  ; hide during the throw arc as well
  lda #$FF
  sta oam+16
  sta oam+20
  jmp @n2
@n1:
  ldy P1::nxt_id
  ldx #16
  lda #55                  ; right above P1's bottle neck
  sta tmp1
  lda #56
  jsr next_sprite
@n2:
  lda P2::throw_t
  ora mstate
  beq @n3
  lda #$FF
  sta oam+24
  sta oam+28
  jmp @n4
@n3:
  ldy P2::nxt_id
  ldx #24
  lda #55
  sta tmp1
  lda #184
  jsr next_sprite
@n4:
  lda #80                  ; beside each bottle neck, right of the NEXT preview
  sta tmp2
  ldx #55
  ldy #0
  jsr P1::avatar_anim
  lda #208
  sta tmp2
  ldx #55
  ldy #16
  jsr P2::avatar_anim
@fin:
  jmp music_logic

; Y = pill id, X = OAM offset, tmp1 = y, A = x
next_sprite:
  sta oam+3,x
  clc
  adc #8
  sta oam+7,x
  lda tmp1
  sta oam,x
  sta oam+4,x
  lda #0
  sta oam+2,x
  sta oam+6,x
  lda pill_a,y
  ora #$84
  sta oam+1,x
  lda pill_b,y
  ora #$88
  sta oam+5,x
  rts

; Charge the controllable tick just spent under SPEED UP. Read both
; queues before either bottle can finish a combo and interrupt the other.
.macro charge_notice player, side
  .local done
  lda player::speed_notice
  beq done
  lda player::state
  cmp #ST_FALL
  bne done
  lda player::throw_t
  ora gq_n+side
  bne done
  dec player::speed_notice
done:
.endmacro

tick_speed_notices:
  charge_notice P1, 0
  lda vs_mode
  beq :+
  charge_notice P2, 1
:
  rts

hud_1p:
  lda P1::vcount
  jsr two_digits
  sta hudbuf+15
  stx hudbuf+14
  jsr score_digits
  ldx #0
@sd: lda digits,x
  sta hudbuf+19,x
  inx
  cpx #8
  bne @sd
  ldy #0
  lda P1::state
  cmp #ST_WIN
  bne @nw
  ldy #18
@nw:
  cmp #ST_LOSE
  bne @nl
  ldy #36
@nl:
  ldx #0
@m:
  lda messages,y
  sta hudbuf+30,x
  lda messages+9,y
  sta hudbuf+42,x
  iny
  inx
  cpx #9
  bne @m
  lda #0
  sta hudbuf+51
  lda exp_mode
  bne :+
  jmp solo_clear_status
:
  jmp preset_status

; The solo HUD already uploads two nine-tile message rows every frame.
; During a preset use those same slots for the budget and live objective.
.segment "BANK0"
.pushseg
.segment "BANK4"
; Cache the settled board once, beyond the solo list terminator.
; Only the first result frame sees a zero round timer.
solo_rank_card:
  ; The next stage deals a fresh queue. Retire both halves of the
  ; old preview immediately, including on the first result frame.
  lda #$FF
  sta oam+16
  sta oam+20
  lda P1::state
  cmp #ST_WIN
  bne @result
  lda mtimer
  ora mtimer+1
  bne @cached
  ldx #127
@scan:
  lda board1,x
  bne @store
  dex
  bpl @scan
@store:
  sta hudbuf+52
@cached:
  lda hudbuf+52
  bne @result
  ldx #8
@empty:
  lda @all,x
  sta hudbuf+30,x
  dex
  bpl @empty
@result:
  jmp solo_result_rows
@all: .byte "ALL CLEAR"
solo_result_rows:
  lda mtimer+1
  bne @stop
  lda mtimer
  beq @stop
  cmp #9
  bcc :+
@stop:
  rts
:
  lda #$21
  sta hudbuf+17
  lda #$22
  sta hudbuf+28
  lda #$81
  sta hudbuf+29
  lda #$C1
  sta hudbuf+18
  sta hudbuf+41
  lda mtimer
  cmp #8
  beq @normal
  cmp #7
  bne :+
  jmp solo_destination
:
  cmp #5
  bcc :+
  jmp solo_clock_row
:
  cmp #4
  bne :+
  jmp solo_peak_row
:
  cmp #3
  bne :+
  jmp solo_drop_count
:
  cmp #2
  beq @show
  ; Retire the combo count before the persistent result
  ; takes over row 18. Row 21 separates the result from START.
  lda hudbuf
  cmp #8
  bne :+
  lda #$A1
  sta hudbuf+2
:
  lda P1::state
  cmp #ST_LOSE
  beq :+
  lda #$41                    ; clear subtotal on row 18
  jmp solo_stage_gain
:
  ; Keep TOP OUT on row 18. Borrow the prompt transfer this tick.
  lda #$41
  sta hudbuf+41
  lda #' '
  sta hudbuf+42
  ldx #7
@reason:
  lda vs_top_out,x
  sta hudbuf+43,x
  dex
  bpl @reason
  lda P1::score
  ora P1::score+1
  ora P1::score+2
  beq @normal
  dec hudbuf+28               ; $21E1, just below the running score
  lda #$E1
  jmp solo_stage_gain
@normal:
  rts
@show:
  lda P1::score
  ora P1::score+1
  ora P1::score+2
  beq @done
  lda #$01                    ; row 16, column 1
  sta hudbuf+29
  lda #$21                    ; row 17, column 1
  sta hudbuf+41
  ldx #8
@copy:
  lda solo_grade_label,x
  sta hudbuf+30,x
  lda solo_rank_label,x
  sta hudbuf+42,x
  dex
  bpl @copy
  ldx exp_grade
  lda ui_grade_chars,x
  bpl :+
  lda #$2B                    ; table zero has the professor at $F4
:
  sta hudbuf+37
  bit sram_status
  bmi @rank
  ; Grade belongs to the run even when the leaderboard is unavailable.
  ldx #8
:
  lda @offline,x
  sta hudbuf+42,x
  dex
  bpl :-
  rts
@offline: .byte " NO SAVE "
@rank:
  ; exp_record_1p_score leaves the insertion offset in exp_tmp6,
  ; including the end offset when the score missed the board.
  lda exp_tmp6
  cmp #SV_1P_BOARD+8*SV_1P_SLOTS
  bcs @done
  lsr
  lsr
  lsr
  clc
  adc #('1'-SV_1P_BOARD/8)
  sta hudbuf+49
  cmp #'1'
  bne @done
  ; An improved leader can still be the only entry.
  lda solo_best
  bne solo_best_heading
@done:
  rts
solo_best_heading:
  ; The score is already visible. Borrow its transfer for one
  ; frame to replace the heading without another VBlank upload.
  lda #$A1
  sta hudbuf+18
  ldx #7
@label:
  lda @best,x
  sta hudbuf+19,x
  dex
  bpl @label
@done:
  rts
@best:  .byte "NEW BEST"
; Show only this stage's contribution. SCORE remains the running total.
solo_stage_gain:
  sta hudbuf+29
  sec
  .repeat 3, i
    lda P1::score+i
    sbc solo_start+i
    sta tmp0+i
  .endrepeat
  jsr format_score
  ldx #0
@pad:
  lda digits,x
  cmp #'0'
  beq @skip
  cmp #' '
  bne @amount
@skip:
  lda #' '
  sta hudbuf+30,x
  inx
  cpx #7
  bcc @pad
@amount:
  lda #$3B
  sta hudbuf+30,x
:
  lda digits,x
  sta hudbuf+31,x
  inx
  cpx #8
  bcc :-
  rts
; One more use of the result message transfer, directly above CLEAR!
; or GAME OVER. The label and up to three digits share nine tiles.
solo_drop_count:
  lda #$61
  sta hudbuf+29
  ldx #8
  lda solo_tens
  cmp #100
  bcc @copy
@cap:
  lda @limit,x
  sta hudbuf+30,x
  dex
  bpl @cap
  rts
@copy:
  lda @label,x
  sta hudbuf+30,x
  dex
  bpl @copy
  lda solo_tens
  jsr two_digits
  sta hudbuf+37
  stx hudbuf+36
  lda P1::locked
  ora #'0'
  sta hudbuf+38
  lda #' '
  cpx #'0'
  bne @done
  sta hudbuf+36
  ldx hudbuf+37
  cpx #'0'
  bne @done
  sta hudbuf+37
@done:
  rts
@label: .byte "DROPS    "
@limit: .byte "999",$3B,"DROPS"
; Use the existing result transfer once, on the row between the
; outcome and START. Simultaneous lines alone are not a chain.
solo_peak_row:
  lda solo_peak
  cmp #2
  bcc @done
  ; Retire the eight-tile combo eraser under the START prompt
  ; transfer, which runs even on the chain update frame.
  lda hudbuf
  cmp #8
  bne :+
  lda #$C1
  sta hudbuf+2
:
  lda #$A1
  sta hudbuf+29
  ldx #8
:
  lda @text,x
  sta hudbuf+30,x
  dex
  bpl :-
  lda solo_peak
  jsr two_digits
  sta hudbuf+31
  cpx #'0'
  beq @done
  stx hudbuf+30
@done:
  rts
@text: .byte "  X CHAIN"
; Replace the two logo rows with elapsed active stage time. Borrow
; the SCORE digits command for two ticks, leaving the score visible.
; Restore its destination on tick eight. No additional VBlank writes.
solo_clock_row:
  ldx #$23
  stx hudbuf+17
  cmp #6
  beq @time
  lda #$16
  sta hudbuf+18
  ldx #7
:
  lda @title,x
  sta hudbuf+19,x
  dex
  bpl :-
  rts
@time:
  lda #$36
  sta hudbuf+18
  jsr round_stamp
  ldx #7
:
  lda digits,x
  sta hudbuf+19,x
  dex
  bpl :-
  rts
@title: .byte $6D," TIME ",$6E

round_stamp:
  ldx #7
:
  lda @cap,x
  sta digits,x
  dex
  bpl :-
  lda gframe
  sta tmp0
  lda gframe+1
  sta tmp1
  lda solo_clock_hi
  sta tmp2
  ; Count completed minutes, leaving 0..3599 frames. Stop at
  ; 100 minutes so the label never wraps to a short time.
  ldx #0
@minute:
  lda tmp0
  sec
  sbc #<3600
  tay
  lda tmp1
  sbc #>3600
  pha
  lda tmp2
  sbc #0
  bcc @rest
  sta tmp2
  pla
  sta tmp1
  sty tmp0
  inx
  cpx #100
  bcc @minute
  rts
@rest:
  pla
  txa
  jsr two_digits
  stx digits+1
  sta digits+2
  ldx #0
  lda tmp0
  ldy tmp1
@seconds:
  cpy #0
  bne :+
  cmp #60
  bcc @write
:
  sec
  sbc #60
  bcs :+
  dey
:
  inx
  bne @seconds
@write:
  txa
  jsr two_digits
  stx digits+4
  sta digits+5
  lda #' '
  sta digits+6
  rts
@cap:   .byte $6D,"99:59",$3B,$6E
; On tick seven, borrow SCORE once more for the row under NEXT.
; Use the same level cap and graduation boundary as lv20_advance.
solo_destination:
  lda attract
  bne @return
  lda #$20
  sta hudbuf+17
  lda #$D6
  sta hudbuf+18
  ldx #0
  lda P1::state
  cmp #ST_WIN
  bne @copy
  ldx #8
  lda P1::level
  cmp #20
  beq @copy
  ldx #16
@copy:
  ldy #0
:
  lda @rows,x
  sta hudbuf+19,y
  inx
  iny
  cpy #8
  bne :-
  cpx #24
  bne @return
  lda P1::level
  cmp #99
  bcs :+
  adc #1
:
  jsr two_digits
  stx hudbuf+22
  sta hudbuf+23
@return:
  rts
@rows: .byte $6D,"MENU  ",$6E
       .byte $6D,"GRAD  ",$6E
       .byte $6D,"LV00  ",$6E
solo_grade_label: .byte " GRADE   "
solo_rank_label:  .byte " RANK  - "

.popseg

solo_clear_status:
  ; A combo reuses the two static fields as a single 8-tile row.
  ; Erase it when the next pair is live or a result takes over.
  lda hudbuf
  cmp #8
  bne :+
  ldx #7
  lda #' '
@erase:
  sta hudbuf+3,x
  dex
  bpl @erase
:
  lda P1::state
  cmp #ST_WIN
  bcc :+
  ldy #4
  ldx #SOLO_RANK_VECTOR
  jmp bank_call_y
:
  cmp #ST_FALL
  bne @check
  lda P1::throw_t
  bne @check
  lda P1::speed_notice
  beq @done
  ldy #0
  jsr speed_message
  ldx #0
@speed:
  lda vs_msgs,y
  sta hudbuf+31,x
  iny
  inx
  cpx #8
  bne @speed
  rts
@check:
  lda P1::throw_t
  sec
  sbc #2
  cmp #3
  bcc @deal
  lda P1::lines
  beq @done
@deal:
  ldy #4
  ldx #SOLO_LINE_VECTOR
  jmp bank_call_y
@done:
  rts

.pushseg
.segment "BANK4"
; The initial flash can upload the whole bottle instead of the HUD.
; Give the new score two more ticks before borrowing its transfer.
solo_live_best:
  lda #$C1
  sta hudbuf+18
  lda solo_best
  beq @return
  lda P1::state
  cmp #ST_CLEARWAIT
  bne @return
  lda P1::timer
  cmp #CLEAR_FRAMES-3
  bne @return
  ldy #SV_1P_BOARD+2
  ; solo_target arms this comparison only for a readable record.
  lda #0
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldx #2
@compare:
  lda P1::score,x
  cmp (exp_ui_ptr),y
  bne @different
  dey
  dex
  bpl @compare
@return:
  rts
@different:
  bcc @return
  lda #0
  sta solo_best
  jmp solo_best_heading

; Reuse the score transfer at the tail of the throw. The score
; is stable and the clear banner still has both its own rows.
solo_line:
  lda #$21
  sta hudbuf+17
  jsr solo_live_best
  lda P1::throw_t
  cmp #3
  bcc @lines
  cmp #5
  bcs @lines
  lda solo_tens
  ora P1::locked
  beq @lines               ; keep the logo until the first lock
  lda #$23
  sta hudbuf+17
  ldx #7
  lda P1::throw_t
  cmp #3
  beq @count
  lda #$16
  sta hudbuf+18
:
  lda @title,x
  sta hudbuf+19,x
  dex
  bpl :-
  bmi @lines
@count:
  lda #$36
  sta hudbuf+18
:
  lda @cap,x
  sta hudbuf+19,x
  dex
  bpl :-
  lda solo_tens
  cmp #100
  bcs @lines
  jsr two_digits
  cmp #'0'
  bne @digits
  cpx #'0'
  bne @digits
  lda #' '
@digits:
  sta hudbuf+22
  cpx #'0'
  bne :+
  ldx #' '
:
  stx hudbuf+21
  lda P1::locked
  ora #'0'
  sta hudbuf+23
  lda #' '
  sta hudbuf+24
@lines:
  lda P1::lines
  bne :+
  rts
:
  lda exp_cur_waves
  cmp solo_peak
  bcc :+
  sta solo_peak
:
  lda P1::lines
  cmp #2
  bcs solo_combo
  jmp solo_single
@title: .byte $6D,"DROPS ",$6E
@cap:   .byte $6D," 999",$3B," ",$6E
solo_combo:
  ldy #0
  lda exp_cur_waves
  cmp #2
  bcc @copy
  ldy #9
@copy:
  ldx #0
@label:
  lda @combo,y
  sta hudbuf+30,x
  lda @lines,x
  sta hudbuf+42,x
  iny
  inx
  cpx #9
  bne @label
  lda exp_cur_waves
  cmp #2
  bcc @total
  jsr two_digits
  sta hudbuf+31
  cpx #'0'
  beq @total
  stx hudbuf+30
@total:
  lda P1::lines
  jsr two_digits
  sta hudbuf+43
  cpx #'0'
  beq :+
  stx hudbuf+42
:
  ; LEVEL and SPEED are on screen before any clear. Replace their
  ; 5 + 6 byte commands with one 11 byte command, leaving all other
  ; offsets intact. The initial frame and pause restore rebuild them.
  ldx #10
@row:
  lda @count,x
  sta hudbuf,x
  dex
  bpl @row
  lda P1::chain_v
  beq @space
  jsr two_digits
  sta hudbuf+4
  cpx #'0'
  beq :+
  stx hudbuf+3
:
  lda P1::chain_v
  cmp #1
  bne @done
  lda #' '
  sta hudbuf+10
@done:
  rts
@space:
  ; A capsule-only chain has no germ score. Keep the line and wave
  ; rows visible while showing the number of cells actually removed.
  ldx #4
:
  lda @cells,x
  sta hudbuf+6,x
  dex
  bpl :-
  lda drop_removed
  cmp #100
  bcc :+
  sbc #100
  ldx #'1'
  stx hudbuf+3
  jsr two_digits
  stx hudbuf+4
  sta hudbuf+5
  ldx #4
@three:
  lda @free,x
  sta hudbuf+6,x
  dex
  bpl @three
  rts
:
  jsr two_digits
  sta hudbuf+4
  cpx #'0'
  beq @done
  stx hudbuf+3
  rts
@cells: .byte "CELLS"
@free: .byte " FREE"
@count: .byte 8,$22,$41,"   GERMS"
@combo: .byte "  COMBO! "
@chain: .byte "  X CHAIN"
@lines: .byte "   LINES "

; A single line can take several germs. Show the actual point gain,
; including partial credit at the score cap, through the next throw.
solo_single:
  lda P1::chain_v
  bne @scored
  ; Only capsule halves disappeared. Show the actual space
  ; recovered and keep zero points distinct from the score cap.
  lda drop_removed
  jsr two_digits
  sta hudbuf+31
  cpx #'0'
  beq :+
  stx hudbuf+30
:
  ldx #6
@halves:
  lda @pieces,x
  sta hudbuf+32,x
  dex
  bpl @halves
  jmp @gain
@pieces: .byte " HALVES"
@scored:
  jsr two_digits
  sta hudbuf+31
  cpx #'0'
  beq :+
  stx hudbuf+30
:
  ldx #5
@labels:
  lda @germs,x
  sta hudbuf+32,x
  dex
  bpl @labels
  lda P1::chain_v
  cmp #1
  bne :+
  lda #' '
  sta hudbuf+37
:
@gain:
  sec
  .repeat 3, i
    lda P1::score+i
    sbc solo_before+i
    sta tmp0+i
  .endrepeat
  jsr format_score
  ldx #0
@skip:
  lda digits+3,x
  cmp #'0'
  bne @copy
  inx
  cpx #4
  bcc @skip
@copy:
  lda digits+3,x
  sta hudbuf+42,x
  inx
  cpx #5
  bcc @copy
  ldx #2
@unit:
  lda @pts,x
  sta hudbuf+48,x
  dex
  bpl @unit
@done:
  rts
@germs: .byte " GERMS"
@pts:   .byte "PTS"
.popseg

preset_status:
  lda exp_caps_par
  sec
  sbc exp_caps_used
  tay
  ora #'0'
  sta hudbuf+38
  ldx #7
@budget:
  lda @caps,x
  sta hudbuf+30,x
  dex
  bpl @budget

  lda exp_obj_type
  cmp #OBJ_HOLD
  bne :+
  ldx #(@hold_text-@labels)
  cpy #1
  bne @message
  ldx #(@now_text-@labels)
@message:
  ldy #0
@copy:
  lda @labels,x
  sta hudbuf+42,y
  inx
  iny
  cpy #9
  bne @copy
  rts
:
  cmp #OBJ_EMPTY
  bne :+
  ldx #(@cells_text-@labels)
  jsr @message
  ; Updated at each placement and erase, even during a cascade.
  lda exp_cells
  jsr two_digits
  sta hudbuf+50
  stx hudbuf+49
  rts
:
  cmp #OBJ_NECK_CLR
  bne :+
  ldx #(@neck_text-@labels)
  jsr @message
  jsr neck_occupied
  ora #'0'
  sta hudbuf+50
  rts
@labels:
@hold_text:  .byte "NO CLEARS"
@now_text:   .byte "CLEAR NOW"
@cells_text: .byte "CELLS  00"
@neck_text:  .byte "BLOCKED 0"
@clock_text: .byte "TIME 0.0S"
@pulse_text: .byte "NEED  00L"
:
  cmp #OBJ_TIME
  bne :+
  jmp @time
:
  cmp #OBJ_COMBO_2L
  bne :+
  ldx #24
  lda exp_max_lines
  cmp exp_cur_lines
  bcs @count
  lda exp_cur_lines
  bcc @count
:
  cmp #OBJ_CHAIN_2X
  bne @multi
  ldx #0
  lda exp_max_chain
  cmp exp_cur_waves           ; show the cascade as each wave starts
  bcs @count
  lda exp_cur_waves
  bcc @count
@multi:
  ldx #6
  cmp #OBJ_RUN
  beq @locks
  ldx #12
  cmp #OBJ_SEND
  beq @locks
  ldx #18
  cmp #OBJ_RELAY
  beq @locks
  cmp #OBJ_PULSE
  bne @done
  ldx #(@pulse_text-@labels)
  jsr @message
  jsr pulse_left
  cmp #10
  bcc :+
  inc hudbuf+48
  sbc #10
:
  ora #'0'
  sta hudbuf+49
  rts
@locks:
  lda exp_successes
@count:
  cmp #10
  bcc :+
  lda #9
:
  ora #'0'
  sta hudbuf+48
  lda #'/'
  sta hudbuf+49
  lda exp_obj_param
  ora #'0'
  sta hudbuf+50
  ldy #0
@name:
  lda @goals,x
  sta hudbuf+42,y
  inx
  iny
  cpy #6
  bne @name
@done:
  rts
@time:
  ; Remaining tenths, rounded up. A lock at exactly zero still qualifies.
  ldx #(@clock_text-@labels)
  jsr @message
  ldx exp_obj_param
  lda gframe+1
  sta tmp0
  lda gframe
@seconds:
  ldy tmp0
  bne @subtract
  cmp #60
  bcc @fraction
@subtract:
  sec
  sbc #60
  bcs :+
  dec tmp0
:
  dex
  bne @seconds
  rts
@fraction:
  ldy #'0'
  cmp #6
  bcc @write
  dex
  ldy #('0'+10)
@tenths:
  dey
  sbc #6
  cmp #6
  bcs @tenths
@write:
  txa
  ora #'0'
  sta hudbuf+47
  sty hudbuf+49
  rts
@caps:  .byte "LEFT    "
@goals: .byte "CHAIN ","DROPS ","SENDS ","RELAY ","LINES "
.segment "CODE"


; Y:A = active frames. Share all six visible clock tiles with the
; result and coach cards. The HUD also copies the two padding spaces.
format_clock:
  ldx #0
@seconds:
  cpy #0
  bne @sub
  cmp #60
  bcc @fraction
@sub:
  sec
  sbc #60
  bcs :+
  dey
:
  inx
  bne @seconds
@fraction:
  ; Six frames make a tenth. The last digit rounds to the nearest
  ; hundredth and never carries into the next tenth.
  ldy #'0'
@tenths:
  cmp #6
  bcc @ones
  sbc #6
  iny
  bne @tenths
@ones:
  sty digits+4
  tay
  lda @rounded,y
  sta digits+5
  txa
  jsr two_digits
  stx digits+1
  sta digits+2
  lda #'.'
  sta digits+3
  lda #'S'
  sta digits+6
  lda #' '
  sta digits
  sta digits+7
  rts
@rounded: .byte "023578"

; Both result cards and the case review use one-digit drop budgets.
preset_put_caps:
  lda exp_caps_par
  ora #'0'
  tax
  lda exp_caps_used
  jmp ui_ratio

; Explain losses with drops still available. Training also sets ST_LOSE
; after the final volley expires at par, when no new capsule was due.
preset_spawn_blocked:
  lda P1::state
  cmp #ST_LOSE
  bne @ordinary
  lda exp_caps_used
  cmp exp_caps_par
  bcs @ordinary
  lda #2
  ldx #7
  jsr ui_set_rc
  ldx #0
@draw:
  lda @title,x
  sta PPUDATA
  inx
  cpx #13
  bcc @draw
  rts                      ; carry set
@title: .byte "SPAWN BLOCKED"
@ordinary:
  clc
  rts

; Pulse stores par in the rule byte. The original 1/2 pattern
; gives a minimum total, with no allocation to specific locks.
pulse_left:
  jsr preset_target
  sec
  sbc exp_successes
  bcs :+
  lda #0
:
  rts
preset_target:
  lda exp_obj_param
  ldx exp_obj_type
  cpx #OBJ_PULSE
  bne :+
pulse_total:
  sta tmp0
  lsr
  clc
  adc tmp0
:
  rts

; Both preset modes evaluate the settled bottle before handling
; mode-specific clocks, volleys or streaks. Negative = fail immediately,
; zero = goal unmet, positive = cleared. A missed target with no germs
; left cannot be retried in the same bottle.
preset_goal:
  lda P1::state
  cmp #ST_LOSE
  beq @fail
  lda exp_obj_type
  ldx P1::vcount
  beq @cleared
  cmp #OBJ_HOLD
  bne @pending
  lda exp_max_lines
  beq @pending
@fail:
  lda #$FF
  rts
@cleared:
  cmp #OBJ_CLEAR_ALL
  beq @pass
  cmp #OBJ_HOLD
  beq @pass
  cmp #OBJ_TIME             ; deadline checked on lock in Training
  beq @pass
  jsr preset_measure
  ldx exp_obj_type
  cpx #OBJ_EMPTY
  beq @zero
  cpx #OBJ_NECK_CLR
  beq @zero
  pha
  jsr preset_target
  sta tmp0
  pla
  cmp tmp0
  bcc @pending
@pass:
  lda #1
  rts
@zero:
  cmp #0
  beq @pass
@pending:
  lda P1::state
  cmp #ST_WIN
  beq @fail
  lda #0
  rts

; A = objective. Result cards and grading use identical counters.
preset_measure:
  cmp #OBJ_NECK_CLR
  beq neck_occupied
  cmp #OBJ_EMPTY
  beq occupied_cells
  cmp #OBJ_CHAIN_2X
  bne :+
  lda exp_max_chain
  rts
:
  cmp #OBJ_COMBO_2L
  bne :+
  lda exp_max_lines
  rts
:
  lda exp_successes
  rts

; Step through overview (0) and recorded drops. Carry means redraw
; with X as the new step. Opposite directions on two pads cancel.
review_step:
  lda padnew
  and #(BTN_DOWN|BTN_UP)
  beq @none
  cmp #(BTN_DOWN|BTN_UP)
  beq @none
  ldx trn_step
  cmp #BTN_UP
  beq @back
  cpx exp_caps_used
  bcc :+
  ldx #$FF
:
  inx
  sec
  rts
@back:
  dex
  bpl :+
  ldx exp_caps_used
:
  sec
  rts
@none:
  clc
  rts

preset_pass:
  ldx #GR_S
  lda exp_retries
  beq :+
  ldx #GR_A
:
  stx exp_grade
  lda #1
  sta exp_result
  rts

; Count the settled bottle only. Both result cards
; and the empty-bottle win check are independent of the live counter.
occupied_cells:
  ldx #127
  ldy #0
@scan:
  lda board1,x
  beq :+
  iny
:
  dex
  bpl @scan
  tya
  rts

; Both preset modes check the same eight cells shown on the live HUD.
; The falling capsule is outside board1 until lock.
neck_occupied:
  ldy #0
  ldx #27
@row:
  lda board1,x
  beq :+
  iny
:
  lda board1+1,x
  beq :+
  iny
:
  txa
  sec
  sbc #8
  tax
  bpl @row
  tya
  rts

; versus HUD: virus counts (row 3), wins (row 4), messages (row 6)
.pushseg
.segment "BANK0"
; Y selects the notice timer. Return a nonzero message offset in Y.
; LOW and MED reach their shortest interval four steps before the
; boost counter stops. The lock logic skips equal-speed steps.
speed_message:
  cpy #0
  beq :+
  ldy #CPU_STRIDE
:
  lda P1::speedups,y
  pha
  lda P1::speed,y
  tay
  pla
  cmp @last,y
  ldy #(speed_up_text-vs_msgs)
  bcc :+
  ldy #(max_pace_text-vs_msgs)
:
  rts
@last: .byte 45,45,49

; Message offsets by state and whether this side lost.
vs_banner:
  ; During play Y is the receiver number. A result always takes
  ; priority, even when the final clear sent a batch on this tick.
  cpy #2
  bcs @result
  lda gq_n,y
  bne @attack
  cpy #0
  beq :+
  ldy #CPU_STRIDE
:
  lda P1::junk_warning,y
  bmi @delivery
  ; Count every wave through settlement. A speed change on the
  ; same lock can wait until the combo has finished sending.
  lda P1::from_lock,y
  beq @notice
  lda P1::lines,y
  beq @blank
  jmp @total
@notice:
  ; An incoming batch can start a clear without a lock. Delivery
  ; owns the banner through its first check. After that keep the
  ; clear visible until spawn, even if a speed notice is waiting.
  lda P1::state,y
  cmp #ST_CHECK
  bcc :+
  ldy #(vs_junk_pop-vs_msgs)
  bne @write
:
  cpy #0
  beq :+
  ldy #(P2::speed_notice-P1::speed_notice)
:
  lda P1::speed_notice,y
  beq @blank
  jsr speed_message
  bne @write
@blank:
  ldy #0
  beq @write
@delivery:
  ; A volley can be sent and delivered on the same tick, with no
  ; queued count ever drawn. Only announce halves that got through.
  and #$1C
  bne :+
  lda P1::from_lock,y        ; a high lock also holds the warning bits
  bne @blank
:
  lsr
  lsr
  ora #'0'
  sta hudbuf+21,x
  inx
  ldy #(vs_delivery-vs_msgs)
  lda #7
  bne @length
@attack:
  ora #'0'
  sta hudbuf+28,x
  ldy #0
@incoming:
  lda @junk,y
  sta hudbuf+21,x
  inx
  iny
  cpy #7
  bne @incoming
  rts
@junk: .byte "JUNK   "
@result:
  lda @offset,y
  tay
  ; Only the losing side can report a blocked spawn. A neck
  ; occupied during a cascade can still clear before the next throw.
  cpy #16
  bne @write
  lda P1::state
  cpx #0
  beq :+
  lda P2::state
:
  ; A losing bottle in ST_WIN finished on the same tick. Two
  ; zero germ counters alone do not imply that both cascades ended.
  cmp #ST_WIN
  bne :+
@tie:
  ldy #(vs_tie-vs_msgs)
  bne @write
:
  cmp #ST_LOSE
  bne @write
  ; On a double block P1 takes the round, just as on two clears.
  cpx #0
  beq :+
  cmp P1::state
  beq @tie
:
  ldy #(vs_top_out-vs_msgs)
@write:
  lda #8
@length:
  sta tmp0
:
  lda vs_msgs,y
  sta hudbuf+21,x
  iny
  inx
  dec tmp0
  bne :-
  rts
@offset:
  .byte 0,0, 8,16, 24,16
@total:
  cmp #1                    ; keep 11 and 21 plural
  php
  stx tmp0
  jsr two_digits
  ldy tmp0
  sta hudbuf+22,y
  txa
  cmp #'0'
  bne :+
  lda #' '
:
  sta hudbuf+21,y
  ldx #0
@label:
  lda @lines,x
  sta hudbuf+23,y
  iny
  inx
  cpx #6
  bne @label
  plp
  bne :+
  lda #' '
  sta hudbuf+22,y           ; Y has advanced six cells to the suffix
:
  rts
@lines: .byte " LINES"
.popseg

.pushseg
.segment "BANK4"
; Human VS stays on the result until START. Display the active time
; once, in the same gap as the automatic exhibition countdown.
vs_round_time:
  lda mtimer
  cmp #3
  bne @done
  jsr round_stamp
  ldx #42
:
  lda @card,x
  sta hudbuf+40,x
  dex
  bpl :-
  ldx #5
:
  lda digits+1,x
  sta hudbuf+50,x
  dex
  bpl :-
@done:
  rts
@card:
  .byte 4,$22,$2E,"TIME"
  .byte 6,$22,$4D,"      "
  .byte 4,$21,$EE,"    "
  .byte 4,$22,$0E,"    "
  .byte 4,$22,$6E,"    "
  .byte 2,$23,$E3,$55,$55,0
  .assert *-@card = 43, error, "round time exceeds HUD buffer"
; One further shelf refresh on tick seven. Leave ticks four through six free for a pending
; whole-bottle gravity transfer. Keep the center clear
; on rounds with no admissions, including completely blocked volleys.
vs_received_card:
  lda vs_received
  ora vs_received+1
  bne @draw
  sta hudbuf+40
  sta hudbuf+47             ; no shelf transfer pending
  rts
@draw:
  ldx #36
:
  lda @card,x
  sta hudbuf+40,x
  dex
  bpl :-
  ldy #0
  lda vs_received
  jsr @count
  ldy #3
  lda vs_received+1
@count:
  cmp #100
  bcs @done
  jsr two_digits
  sta hudbuf+59,y
  txa
  cmp #'0'
  bne :+
  lda #' '
:
  sta hudbuf+58,y
  lda #' '
  sta hudbuf+60,y
@done:
  rts
@card:
  .byte 4,$22,$AE,"JUNK"
  .byte 5,$22,$CD,"TAKEN"
  .byte 6,$22,$ED,"99",$3B,"99",$3B
  .byte 4,$22,$8E,"    "
  .byte 2,$23,$EB,$55,$55,0
  .assert *-@card = 37, error, "junk card size"

vs_footer:
  lda mtimer
  cmp #2
  beq @badge
  cmp #7
  bne :+
  jmp vs_received_card
:
  lda #0
  sta hudbuf+40
  lda game_mode
  cmp #3
  beq :+
  jmp vs_round_time
:
  ldx #41
:
  lda @timer,x
  sta hudbuf+40,x
  dex
  bpl :-
  ldy #0
  lda mstate
  cmp #2
  bne :+
  ldy #5
:
  ldx #0
:
  lda @event,y
  sta hudbuf+50,x
  iny
  inx
  cpx #5
  bne :-
  ldx #'3'
  lda mtimer
  cmp #80
  bcc @digit
  dex
  cmp #140
  bcc @digit
  dex
@digit:
  stx hudbuf+61
@return:
  rts
@timer:
  .byte 4,$22,$2E,"NEXT"
  .byte 5,$22,$4D,"     "
  .byte 4,$22,$6E,"IN 3"
  .byte 4,$21,$EE,"    "
  .byte 4,$22,$0E,"    "
  .byte 2,$23,$E3,$55,$55,0
  .assert *-@timer = 42, error, "exhibition countdown"
@badge:
  ldx #14
  lda game_mode
  cmp #3
  beq :+
  lda mstate
  cmp #2
  beq :+
  ldx #0
:
  ldy #0
@cue:
  lda @prompt,x
  sta hudbuf+40,y
  inx
  iny
  cpy #14
  bne @cue
  lda mstate
  cmp #1
  bne @match
  ; The round winner need not be the leader. A comeback from
  ; 0-2 still leaves the other player one round from victory.
  lda P1::wins
  cmp #WIN_TARGET-1
  bcc @second
  lda P2::wins
  cmp #WIN_TARGET-1
  bcs @tied
  ldy #'1'
  bne @point
@second:
  lda P2::wins
  cmp #WIN_TARGET-1
  bcc @round
  ldy #'2'
@point:
  ldx #28
:
  lda @lead,x
  sta hudbuf+53,x
  dex
  bpl :-
  sty hudbuf+57
  rts
@tied:
  ldx #28
:
  lda @final,x
  sta hudbuf+53,x
  dex
  bpl :-
  rts
@round:
  ldy #0
  beq @result
@match:
  ; A human victory commits before the banners land. Use the saved
  ; total here, including at the cap. Do not borrow the trophy rows.
  lda mstate
  cmp #2
  bne @done
  lda game_mode
  cmp #1
  bne @champ
  lda round_winner
  bne @champ
  ldx #28
@copy:
  lda @career,x
  sta hudbuf+53,x
  dex
  bpl @copy
  bit sram_status
  bmi @count
  ldx #3
@warning:
  lda @offline,x
  sta hudbuf+65,x
  lda @offline+4,x
  sta hudbuf+72,x
  dex
  bpl @warning
  rts
@count:
  lda #0
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #SV_VS_WINS
  lda (exp_ui_ptr),y
  ldx #'0'
  cmp #100
  bcc @pair
:
  sbc #100
  inx
  cmp #100
  bcs :-
  stx hudbuf+72
@pair:
  jsr two_digits
  stx hudbuf+73
  sta hudbuf+74
@done:
  rts
; The same three rows fit under the trophy shelf. Only a human
; match win against the CPU uses them for the saved career count.
@champ:
  ldy #5
@result:
  ldx #27
:
  lda @winner,x
  sta hudbuf+53,x
  dex
  bpl :-
  ldx #0
:
  lda @event,y
  sta hudbuf+70,x
  iny
  inx
  cpx #5
  bne :-
  lda round_winner
  beq @done
  lda game_mode
  cmp #1
  bne @two
  lda #'C'
  sta hudbuf+56
  lda #'P'
  sta hudbuf+57
  lda #'U'
  sta hudbuf+58
  rts
@two:
  lda #'2'
  sta hudbuf+57
  rts
@event: .byte "ROUNDMATCH"
@winner:
  .byte 4,$21,$8E," 1P "
  .byte 4,$21,$AE,"WINS"
  .byte 5,$21,$CD,"     "
  .byte 2,$23,$DB,$55,$55,0
  .assert *-@winner = 28, error, "winner badge"
@lead:
  .byte 4,$21,$8E," 1P "
  .byte 5,$21,$AD,"MATCH"
  .byte 5,$21,$CD,"POINT"
  .byte 2,$23,$DB,$55,$55,0
@final:
  .byte 4,$21,$8E,"2-2 "
  .byte 5,$21,$AD,"FINAL"
  .byte 5,$21,$CD,"ROUND"
  .byte 2,$23,$DB,$55,$55,0
@career:
  .assert @final-@lead = 29 .and @career-@final = 29, error, "round break badges"
  .byte 6,$21,$8D,"VS CPU"
  .byte 4,$21,$AE,"WINS"
  .byte 4,$21,$CE,"    "
  ; Both bottle rims already use palette 1. Change only the four
  ; wallpaper columns between them to that same bright HUD palette.
  .byte 2,$23,$DB,$55,$55,0
  .assert *-@career+53 <= 83, error, "match footer exceeds HUD buffer"
@offline: .byte " NO SAVE"
@prompt:
  .byte 10, >($2000+27*32+11), <($2000+27*32+11), KEY_START,":NEXT", 0
  .byte 10, >($2000+27*32+11), <($2000+27*32+11), KEY_START,":MENU", 0
.popseg

hud_vs:
  lda P1::vcount
  jsr two_digits
  sta hudbuf+4
  stx hudbuf+3
  lda P2::vcount
  jsr two_digits
  sta hudbuf+9
  stx hudbuf+8
  lda P1::wins
  ora #'0'
  sta hudbuf+13
  lda P2::wins
  ora #'0'
  sta hudbuf+17
  ; P1 uses the winner bit directly, P2 the opposite. Ignore
  ; the previous round's winner while a new round is in progress.
  lda mstate
  beq :+
  asl
  ora round_winner
:
  pha
  tay
  ldx #0
  jsr vs_banner
  pla
  eor #1
  tay
  ldx #11
  jsr vs_banner
  ; match-win trophies (cols 14-17, rows 1-6): 4 tiles per nametable row
  ; [P1 L, P1 R, P2 L, P2 R]; slot k (0..2) is a gold cup once that player has more than k wins.
  ; Normally one row per frame, cycling the 6 rows in order (6-frame refresh, no row sent twice).
  ; When either win count changes, all 6 rows are queued in this frame, so the new shelf is on
  ; screen on the next frame (was up to 9). The 6 entries need hudbuf+40..+82, hence hudbuf at $06A8.
TRO_W1   = $FA             ; win counts the shelf was last built for (free zero-page bytes $FA-$FF)
TRO_W2   = $FB
TRO_NEXT = $FC             ; next shelf row (0..5) for the idle refresh
  lda #1
  sta tmp3                 ; rows to queue this frame (idle: 1)
  lda P1::wins
  cmp TRO_W1
  bne @tchg
  lda P2::wins
  cmp TRO_W2
  bne @tchg
  ; After the shelf and banners have landed, borrow one idle shelf
  ; refresh for the footer at tick 2. CPU exhibitions also show
  ; the time to the automatic deal (tick 200) at 3, 80 and 140.
  lda mtimer
  cmp #7
  beq :+
  cmp #80
  beq :+
  cmp #140
  beq :+
  lsr
  cmp #1
  bne @tsame
:
  lda attract
  bne @tsame
  ldy #4
  ldx #VS_FOOTER_VECTOR
  jmp bank_call_y
@tchg:
  lda P1::wins
  sta TRO_W1
  lda P2::wins
  sta TRO_W2
  lda #0
  sta TRO_NEXT
  lda #6
  sta tmp3
@tsame:
  ldy #40
@trow:
  ldx TRO_NEXT
  lda #4
  sta hudbuf,y
  iny
  lda #$20
  sta hudbuf,y
  iny
  lda tro_lo,x
  sta hudbuf,y
  iny
  lda tro_half,x
  sta tmp1
  lda tro_slot,x
  sta tmp2
  lda P1::wins
  jsr tro_base
  sta hudbuf,y
  iny
  ora #1
  sta hudbuf,y
  iny
  lda P2::wins
  jsr tro_base
  sta hudbuf,y
  iny
  ora #1
  sta hudbuf,y
  iny
  inx
  cpx #6
  bcc @tw
  ldx #0
@tw:
  stx TRO_NEXT
  dec tmp3
  bne @trow
  lda #0
  sta hudbuf,y             ; end of hudbuf list
  rts
tro_base:                  ; A = wins -> A = left tile of this half (full $B4/$B6 or empty $B8/$BA)
  cmp tmp2
  beq @e
  bcc @e
  lda #$B4
  ora tmp1
  rts
@e:
  lda #$B8
  ora tmp1
  rts
tro_lo:   .byte 1*32+14, 2*32+14, 3*32+14, 4*32+14, 5*32+14, 6*32+14
tro_half: .byte 0, 2, 0, 2, 0, 2
tro_slot: .byte 0, 0, 1, 1, 2, 2

score_digits:
  lda exp_mode
  cmp #EXP_TRAINING
  bne @score
  lda trn_race
  beq @score
  ldy gframe+1
  lda gframe
  jmp format_clock
@score:
  ldx #2
@copy:
  lda P1::score,x
  sta tmp0,x
  dex
  bpl @copy
; HUD and Records both store points in hundreds. Convert tmp0..2
; (least significant byte first) into the eight display tiles.
format_score:
  .assert tmp2 = tmp0+2 .and tmp1 = tmp0+1, error, "score scratch layout"
  ; Beyond eight point digits show whole thousands with a K.
  ; Keep all three score bytes for ranking, including the hidden hundreds.
  ldx #0
  ldy #2
  lda tmp0
  cmp #<1000000
  lda tmp1
  sbc #>1000000
  lda tmp2
  sbc #^1000000
  bcc @d
  ldy #0
@d:
  lda #'0'
  sta digits,x
@s:
  lda tmp0
  sec
  sbc pow10_0,y
  sta tmp3
  lda tmp1
  sbc pow10_1,y
  sta tmp4
  lda tmp2
  sbc pow10_2,y
  bcc @nx
  sta tmp2
  lda tmp4
  sta tmp1
  lda tmp3
  sta tmp0
  inc digits,x
  jmp @s
@nx:
  inx
  iny
  cpy #8
  beq @units
  cpx #7
  bne @d
  lda #'K'
  sta digits+7
  lda digits
  cmp #'0'
  bne :+
  lda #' '
  sta digits
:
  rts
@units:
  lda #'0'
  sta digits+6
  sta digits+7
  rts

; A fresh solve starts at 100, a retry at 90. Each pause costs
; two points, capped at 40. Grade cutoffs are 95, 85, 75 and 65.
puzzle_cost:
  jsr pause_cost
  sta tmp0
  lda puz_moves
  jsr cap_cost
  clc
  adc tmp0
  rts
pause_cost:
  lda puz_pauses
  jsr cap_cost
  asl
  rts
cap_cost:
  cmp #20
  bcc :+
  lda #20
:
  rts

; PAUSE 02 -04 EXTRA 02 -02
puzzle_receipt:
  ldx #0
  lda puz_pauses
  jsr @text
  jsr pause_cost
  jsr @finish
  jsr ui_space
  ldx #6
  lda puz_moves
  cmp #100
  bcc :+
  lda #99
:
  jsr @text
  lda puz_moves
  jsr cap_cost
@finish:
  jmp ui_put2d
@text:
  pha
  ldy #6
:
  lda @label,x
  sta PPUDATA
  inx
  dey
  bne :-
  pla
  jsr ui_put2d
  jsr ui_space
  lda #'-'
  sta PPUDATA
  rts
@label: .byte "PAUSE EXTRA "

; Keep each bottle's last danger reading during its own gravity.
; A long junk delivery must not mask a lock or rescue on the other side.
.pushseg
.segment "ZEROPAGE"
stack_danger: .res 2
.popseg
music_logic:
  lda mstate
  ora pc_view              ; restoring the paused frame is not a gameplay tick
  bne @r
  .repeat 2, side
    .if side = 1
      lda vs_mode
      beq @solo
      lda P2::state
    .else
      lda P1::state
    .endif
    cmp #ST_WIN
    bcs @r
    cmp #ST_GRAV
    beq :+
    ; Reuse the mascot's rows 2-3 test and include the top two rows.
    .if side = 0
      jsr P1::shake_cells
    .else
      jsr P2::shake_cells
    .endif
    .repeat 2, row
      .repeat 4, col
        ora board1+side*(board2-board1)+row*8+2+col
      .endrepeat
    .endrepeat
    sta stack_danger+side
:
  .endrepeat
  lda stack_danger+1
  bne @select
@solo:
  lda stack_danger
@select:
  tay
  ldx cfg_music
  cpx #MUSIC_RANDOM
  bne @fixed_music
  lda attract
  bne @r
  ldx music_track          ; danger variant follows this round's random track
@fixed_music:
  cpx #3
  beq @r                   ; music OFF
  tya
  beq @calm
  lda music_danger,x
  jmp audio_song_bar
@calm:
  lda music_calm,x
  jmp audio_song_bar
@r: rts
music_calm:   .byte 0, 2, 7, SONG_STOP, 0, 10, 11, 12   ; ROUNDS, PULSE, VITALS, OFF, (RANDOM), SWING RX, TRANCE, WEIRD RX
music_danger: .byte 1, 8, 9, 0,         0, 13, 14, 15   ; CODE BLUE, PULSE RX, VITALS RX, then SWING/TRANCE/WEIRD fast

; ------------------------------------------------------------- NMI
nmi:
  pha
  ; The decimal flag is otherwise clear throughout the game. During
  ; reset leave the mapper, stack frames and video queues alone.
  php
  pla
  and #8
  beq :+
  pla
  rti
:
  txa
  pha
  tya
  pha
  lda mmc1_busy
  beq @mmc1_nmi_ok
  lda #$80
  sta $8000                ; NMI interrupted 5-write MMC1 sequence: reset shift reg
  lda #1
  sta mmc1_nmi_hit         ; main thread will retry atomically
@mmc1_nmi_ok:
  lda pc_view
  cmp #2
  bne @pcview
  lda nmi_ready
  and #1
  beq @pcview
  lda #0
  ; The frozen board and HUD are still in nametable zero. Use the
  ; usual tile upload budget for the palette on this one frame.
  sta pc_view
  sta nmi_ready
  sta OAMADDR
  lda #>oam
  sta OAMDMA
  jsr restore_play_palette
  lda #%00011110
  sta PPUMASK
  jmp nmi_skip
@pcview:
  lda nmi_ready
  bne @nmi_pending
  jmp nmi_skip
@nmi_pending:
  cmp #NMI_BLANK-1
  bcc :+
  beq @training
  ; During a full screen change keep the PPU address intact.
  ; Signal VBlank without touching the scroll, audio or repeat clock.
  inc nmi_ready
  jmp nmi_restore
@training:
  jsr trn_nmi_refresh      ; bank 1 held by the lesson picker
  jmp @refresh_done
:
  cmp #4
  bne @not_puz_refresh
  jsr puz_nmi_refresh       ; only queued while the puzzle picker (bank 2) is active
@refresh_done:
  lda #0
  sta nmi_ready
  jmp nmi_skip
@not_puz_refresh:
  lda #0
  sta OAMADDR
  lda #>oam
  sta OAMDMA
  lda nmi_ready
  and #1
  beq nmi_hud
  lda layout
  bne @vs
  ldx #0
  ldy #0
  lda whole_board
  bne @whole
  lda nmi_count
  and #1
  ora #4
  tax
  jsr upload_half
  ; On Puzzle resume the quilt replaces the PLAN. Skip the unchanged
  ; upper fields to keep that transfer within the normal HUD budget.
  lda hudbuf+51
  cmp #2
  bne nmi_hud
  ldx #27
  jmp nmi_hud_x
@vs:
  lda nmi_count
  and #1
  tax
  lda whole_board,x
  beq @half
  ; Do not displace a one-shot trophy or result transfer. Keep
  ; the crossing queued for this bottle's next turn instead.
  lda hudbuf+47
  bne @shelf
  ldy upload_row,x
@whole:
  ; A clear starts or ends, or a fall crosses the center. Borrow the HUD slot
  ; for eight more rows. The live HUD refreshes on the next tick.
  lda #0
  sta whole_board,x
  tya
  clc
  adc #16
  jsr upload_span
  jmp nmi_finish
@half:
  lda nmi_count
  and #3
  tax
  jsr upload_half
  lda hudbuf+47
  beq nmi_hud
@shelf:
  ; Full shelf and result footer updates each get a dedicated frame.
  ldx #40
  bne nmi_hud_x
nmi_hud:
  lda mode
  cmp #1
  bne @legacy_hud
  jmp menu_nmi
@legacy_hud:
  ldx #0
nmi_hud_x:
@he:
  ldy hudbuf,x
  beq nmi_finish
  lda hudbuf+1,x
  sta PPUADDR
  lda hudbuf+2,x
  sta PPUADDR
  inx
  inx
  inx
@hb:
  lda hudbuf,x
  sta PPUDATA
  inx
  dey
  bne @hb
  jmp @he
nmi_finish:
  lda #0
  sta nmi_ready
nmi_skip:
  lda #0
  sta PPUSCROLL
  sta PPUSCROLL
  jsr set_ppu_ctrl
.if AUDIO
  jsr audio_bank_enter
  bne @audio_skip          ; main thread mid bank switch: defer audio one frame
  jsr audio_nmi
  jsr audio_bank_leave
@audio_skip:
.else
  jsr audio_nmi
.endif
  inc nmi_count
nmi_restore:
  pla
  tay
  pla
  tax
  pla
irq:
  rti

; Result cards and drop reviews share button priority and grading.
; Carry clear if idle. Otherwise N means picker, Z advance, positive retry.
result_action:
  lda padnew
  and #(BTN_B|BTN_SELECT|BTN_START|BTN_A)
  bne :+
  clc
  rts
:
  lda #11
  jsr audio_sfx
  lda padnew
  asl                       ; B moves to the sign bit
  sec
  bmi @done
  and #(BTN_SELECT*2)
  bne @retry
  lda exp_result
  sbc #1                    ; pass (1) advances, fail (2) retries
  bcs @save
@retry:
  lda #1
@save:
  sta exp_retries
  sec
@done:
  rts

; VS cycles A top, B top, A bottom, B bottom. Solo uses slots 4 and 5.
; Both 128-byte tile buffers fit on one page, even at the final unrolled load.
.assert tile2 = tile1+128 .and <tile1 = 0, error, "board tile page"
upload_row:  .byte 16,32,24,40,0,8
upload_src:
  .repeat 3, region
    .repeat 16, row
      .byte (region = 2)*128 + row*8
    .endrepeat
  .endrepeat
upload_half:
  ldy upload_row,x
  tya
  clc
  adc #8
upload_span:
  sta upload_stop
upload_tile1_loop:
  ; Two rows per iteration to keep a full bottle inside VBlank.
  .repeat 2
    ldx upload_src,y
    lda upload_hi,y
    sta PPUADDR
    lda upload_lo,y
    sta PPUADDR
    .repeat 8, i
      lda tile1+i,x
      sta PPUDATA
    .endrepeat
    iny
  .endrepeat
  cpy upload_stop
  beq :+
  jmp upload_tile1_loop
:
  rts
.macro board_addresses part
  .repeat 16, row
    .byte part($214C + row*32)
  .endrepeat
  .repeat 16, row
    .byte part($2144 + row*32)
  .endrepeat
  .repeat 16, row
    .byte part($2154 + row*32)
  .endrepeat
.endmacro
upload_hi: board_addresses .hibyte
upload_lo: board_addresses .lobyte

.segment "BANK0"
; Both drivers search the same scratch page, one player at a time.
; Test x=tmp4, orientation=tmp5 on row pl_yy. Carry marks a candidate
; in pl_sc. On failure Z distinguishes illegal (kick) from legal (no kick).
in_sc_legal:
  ldx pl_yy
  cpx #16
  bcs @illegal
  ldy tmp5
  tya
  and #1
  bne @vertical
  lda PL_LH,x
  jmp @test
@vertical:
  lda PL_LV,x
@test:
  ldx tmp4
  and bit_tab,x
  beq @illegal
  lda pl_sc,y
  and bit_tab,x
  beq @outside
  sec
  rts
@outside:
  lda #1
  clc
  rts
@illegal:
  lda #0
  clc
  rts

; Both quarter turns lead to the two orientations of opposite
; parity. Return their union in tmp1 and Z for horizontal X.
turn_sources:
  stx tmp2
  txa
  and #1
  eor #1
  tax
  lda pl_sa,x
  ora pl_sa+2,x
  sta tmp1
  ldx tmp2
  txa
  and #1
  rts

; in-row closure of pl_sa at row Y under lateral moves and A/B rotation (left kick)
close_fwd:
  ; Often every legal pose can already descend from the row above.
  ; Neither shifting nor kicking can add a pose outside these masks.
  lda pl_sa
  and pl_sa+2
  cmp PL_LH,y
  bne :+
  lda pl_sa+1
  and pl_sa+3
  cmp PL_LV,y
  bne :+
  rts
:
  lda PL_LH,y              ; fully open row: any seed reaches every state
  cmp #$7F
  bne @loop
  lda PL_LV,y
  cmp #$FF
  bne @loop
  lda pl_sa
  ora pl_sa+1
  ora pl_sa+2
  ora pl_sa+3
  beq @loop
  lda #$7F
  sta pl_sa
  sta pl_sa+2
  lda #$FF
  sta pl_sa+1
  sta pl_sa+3
  rts
@loop:
  ldx #0
@lo:                       ; lateral fill of orientation X within its legal mask
  txa
  and #1
  bne @lv
  lda PL_LH,y
  jmp @lm
@lv:
  lda PL_LV,y
@lm:
  sta tmp3                 ; M
  lda pl_sa,x
  beq @next
  cmp tmp3
  beq @next
  ; Addition reaches the high end of each seeded run. For the low
  ; end, extend only across open cells until no new bit appears.
  clc
  adc tmp3
  eor tmp3
  and tmp3
  ora pl_sa,x
  cmp tmp3
  beq @store
@extend:
  sta tmp0
  lsr
  and tmp3
  ora tmp0
  cmp tmp0
  bne @extend
@store:
  sta pl_sa,x
@next:
  inx
  cpx #4
  bne @lo
  ; Both turns from an upright pair have the same set of legal
  ; horizontal anchors. Compute the no-kick and left-kick targets
  ; once and add them to both horizontal orientations.
  lda pl_sa+1
  ora pl_sa+3
  sta tmp1
  lda PL_LH,y
  eor #$FF
  and tmp1
  lsr
  ora tmp1
  and PL_LH,y
  tax
  ora pl_sa
  cmp pl_sa
  sta pl_sa
  bne @changed
  txa
  ora pl_sa+2
  cmp pl_sa+2
  sta pl_sa+2
  bne @again
  ; Turning upright never kicks. Repeat lateral closure whenever
  ; either orientation gains an anchor.
  ora pl_sa
  and PL_LV,y
  tax
  ora pl_sa+1
  cmp pl_sa+1
  sta pl_sa+1
  bne @more
  txa
  ora pl_sa+3
  cmp pl_sa+3
  sta pl_sa+3
  bne @again
  rts
@changed:
  txa
  ora pl_sa+2
  sta pl_sa+2
  jmp @loop
@more:
  txa
  ora pl_sa+3
  sta pl_sa+3
@again:
  jmp @loop

; one backward layer at row Y: pl_sa |= predecessors(pl_sa); pl_chg = changed
pred_layer:
  ldx #0
@o:
  lda pl_sa,x
  asl a
  sta tmp0
  lda pl_sa,x
  lsr a
  ora tmp0
  sta tmp0                 ; lateral preds (masked below)
  jsr turn_sources
  bne @xv
  ; X horizontal: rotating into a vertical target keeps x
  lda tmp1
  and PL_LV,y
  ora tmp0
  and PL_LH,y
  jmp @st
@xv:
  ; X vertical: rotating into a horizontal target lands at x (if legal) else x-1
  lda tmp1
  and PL_LH,y
  sta tmp3                 ; t
  asl a
  sta tmp4
  lda PL_LH,y
  eor #$FF
  and tmp4
  ora tmp3
  ora tmp0
  and PL_LV,y
@st:
  ora pl_sa,x
  sta pl_sb,x
  inx
  cpx #4
  bne @o
  rts
pred_step:
  jsr pred_layer
  lda #0
  sta pl_chg
  ldx #3
@c:
  lda pl_sb,x
  cmp pl_sa,x
  beq @s
  inc pl_chg
  sta pl_sa,x
@s:
  dex
  bpl @c
  rts

; Find the fewest shifts and turns to this lock. Start at the target,
; close upward for free gravity, then add one legal predecessor at each
; row. PL_RCH holds one byte per orientation and row. Every bit is a
; column. Reuse the CPU's collision masks and asymmetric kick rule.
.pushseg
.segment "CODE"
movement_masks:
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @skip
  lda puz_page
  beq @normal
  lda #0
  sta puz_moves
@skip:
  rts
@normal:
  lda P1::py
  clc
  adc #1
  jsr P1::mask_range
  ldx #0
  rts
minimum_moves:
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @skip
  lda puz_moves
  beq @skip
  ldx #63
  lda #0
:
  sta PL_RCH,x
  dex
  bpl :-
  lda P1::po
  asl
  asl
  asl
  ora P1::px
  sta pl_want
@next:
  lda pl_want
  jsr set_single
  lda P1::cur_a
  cmp P1::cur_b
  bne :+
  ; A monochrome pair has the same placement after a half-turn.
  txa
  eor #2
  tay
  lda pl_sa,x
  sta pl_sa,y
:
  ldy P1::py
@row:
  .repeat 4, o
    lda pl_sa+o
    .if o .mod 2
      and PL_LV,y
    .else
      and PL_LH,y
    .endif
    ora PL_RCH+16*o,y
    sta pl_sa+o
  .endrepeat
  jsr pred_layer
  .repeat 4, o
    lda pl_sb+o
    sta PL_RCH+16*o,y
  .endrepeat
  dey
  bpl @row
  ldx #0
  lda pl_sa
  and #8
  bne @skip
  dec puz_moves
  lda pl_sb
  and #8
  beq @next
@skip:
  rts
.popseg

.include "menu_ui.inc"
.segment "BANK0"
menu_values_build:
  ; ---- values -> hudbuf (len, row index, bytes...); a third of the rows per frame
  ldx #0
  inc menu_ph
  lda menu_ph
  cmp #3
  bcc @ph
  lda #0
  sta menu_ph
@ph:
  cmp #1
  bne @p0
  jmp @half_b
@p0:
  bcc @half_a
  jmp @half_c
@half_a:
  lda #10
  ldy #0
  jsr hud_field
  asl
  sta tmp0
  asl
  asl
  adc tmp0
  tay
  lda #10
  jsr hud_copy
  ldy #1
  jsr hud_player
  jmp @sde
@half_b:
  ldy #4
  lda #0
  jsr hud_cpu
  ldy #5
  jsr hud_player
  ldy #8
  lda #1
  jsr hud_cpu
  jmp @sde
@half_c:
  ; The four option rows are all six characters. Keep the source
  ; byte and word table offset together, indexed by row minus nine.
  ldy #0
@option:
  sty tmp3
  tya
  clc
  adc #9
  tay
  lda #6
  jsr hud_field
  pha
  ldy tmp3
  lda @words,y
  tay
  pla
  jsr hud_wordn
  ldy tmp3
  iny
  cpy #4
  bcc @option
  lda #7
  ldy #13
  jsr hud_hdr
  ldy #0
@sdl:
  lda cfg_sd,y
  jsr hexch
  sta hudbuf,x
  inx
  cpy #3
  beq @sde
  lda #' '
  sta hudbuf,x
  inx
  iny
  jmp @sdl
@sde:
  lda #0
  sta hudbuf,x
  rts

@words: .byte <(boards_names-word6), <(rng_names-word6), <(seedm_names-word6), <(music_names-word6)

; Only the Bank 0 menu and seed display use these routines.
; is player A (0/1) CPU-controlled in the selected mode?  Z=0 yes
menu_is_cpu:
  tay
  lda cfg_mode
  cmp #4                  ; Training, Puzzle and Records have no CPU rows
  bcs @human
  cpy #0
  bne @p2
  cmp #3
  beq @y
@human:
  lda #0
  rts
@p2:
  and #1
  rts
@y:
  lda #1
  rts
; C=1 if the cursor sits on a CPU row whose player is human (skip it)
menu_skip:
  lda menu_row
  cmp #4
  beq @a
  cmp #8
  beq @b
  clc
  rts
@a:
  lda #0
  beq @t
@b:
  lda #1
@t:
  jsr menu_is_cpu
  bne @no
  sec
  rts
@no:
  clc
  rts
; CPU row: "CPU      STYLE  DIFF  " for CPU players, blanks for humans.  A = player, Y = row
hud_cpu:
  sta tmp3
  lda #22
  jsr hud_hdr
  lda tmp3
  jsr menu_is_cpu
  bne @c
  lda #22
  sta tmp1
@sp:
  lda #' '
  sta hudbuf,x
  inx
  dec tmp1
  bne @sp
  rts
@c:
  ldy #cpu_lbl-word6
  lda #9
  jsr hud_copy
  ldy tmp3
  lda cfg_char1,y
  ldy #<(style_names-word6)
  jsr hud_wordn
  lda #' '
  sta hudbuf,x
  inx
  ldy tmp3
  lda cfg_diff1,y
  ldy #<(diff_names-word6)
  jmp hud_wordn

; Both players use three consecutive fields, starting at row 1 or 5.
hud_player:
  sty tmp3
  lda #2
  jsr hud_field
  jsr hud_2d
  ldy tmp3
  iny
  lda #3
  jsr hud_field
  jsr hud_speed
  ldy tmp3
  iny
  iny
  lda #6
  jsr hud_field
  ldy #char_names-word6
  jmp hud_wordn

; Read the same configuration byte that editing this row would write.
hud_field:
  jsr hud_hdr
  lda menu_addr,y
  tay
  lda $0300,y
  rts

; hud entry header: A = length, Y = menu value row index; X = hudbuf write offset (advanced)
hud_hdr:
  sta hudbuf,x
  tya
  sta hudbuf+1,x
  inx
  inx
  rts
hud_2d:
  stx tmp2
  jsr two_digits           ; A = ones, X = tens
  ldy tmp2
  sta hudbuf+1,y
  txa
  sta hudbuf,y
  ldx tmp2
  inx
  inx
  rts
hud_wordn:                 ; A = word index, Y = table offset from word6
  sta tmp1
  tya
@w:
  dec tmp1
  bmi @z
  clc
  adc #6
  jmp @w
@z:
  tay
  lda #6
hud_copy:
  sta tmp1
@l:
  lda word6,y
  sta hudbuf,x
  iny
  inx
  dec tmp1
  bne @l
  rts
hud_hex2:                  ; A -> two hex chars at hudbuf+X
  pha
  lsr a
  lsr a
  lsr a
  lsr a
  jsr hexch
  sta hudbuf,x
  pla
  and #15
  jsr hexch
  sta hudbuf+1,x
  rts
hexch:
  cmp #10
  bcc @d
  adc #'A'-11
  rts
@d:
  adc #'0'
  rts

.include "audio.inc"
.include "mmc1.inc"
.include "exp_trampolines.inc"
.include "sram.inc"
.segment "CODE"

; ------------------------------------------------------------- data
.segment "RODATA"
bit_tab: .byte 1,2,4,8,16,32,64,128
palette:
.if PASTEL
  .byte $0F,$25,$38,$31, $0F,$30,$10,$21, $0F,$02,$12,$22, $0F,$30,$27,$38
  .byte $0F,$25,$38,$31, $0F,$30,$10,$21, $0F,$25,$38,$31, $0F,$30,$10,$21
.else
  ; bg: 0 pills/germs, 1 HUD + glass, 2 wallpaper (dark blue), 3 gold title frame
  .byte $0F,$16,$28,$12, $0F,$30,$10,$21, $0F,$01,$11,$21, $0F,$30,$27,$38
  .byte $0F,$16,$28,$12, $0F,$30,$10,$21, $0F,$16,$28,$12, $0F,$30,$10,$21
.endif
; stage-select menu: 0 1P (cyan), 1 2P / help (white), 2 wallpaper, 3 footer buttons
; colour 2 = gold headings and selected row; colour 3 = uniform blue frame
menu_palette:
  .byte $0F,$31,$28,$21, $0F,$30,$28,$21, $0F,$01,$11,$21, $0F,$28,$28,$21
  .byte $0F,$16,$28,$12, $0F,$30,$10,$21, $0F,$16,$28,$12, $0F,$17,$27,$38
.include "ui_shell.inc"
.assert menu_palette-palette = 32 .and ui_palette-palette = 64, error, "palette stride"
; quilt backdrop colour sets (field, seam bevel, cross): navy, teal, indigo, forest, umber (dark, low contrast)
stage_pals:  .byte $01,$02,$11, $0C,$0B,$1C, $02,$03,$12, $09,$0A,$1A, $07,$08,$17
speed_names: .byte "LOWMED HI"
pose_tile:    .byte $00, $04, $08, $0C, $10, $14, $18, $1C, $A8, $AC  ; win/lose per avatar
.pushseg
.segment "BANK0_RO"
; Only the setup menu in Bank 0 reads these fields and names.
menu_max:    .byte 6, 20, 2, NCHARS, 2, 20, 2, NCHARS, 2, 1, 1, 1      ; character rows include RANDOM (5)
menu_addr:   .byte <cfg_mode, <cfg_level, <cfg_speed, <cfg_char1, <cfg_diff1, <cfg_level2, <cfg_speed2, <cfg_char2, <cfg_diff2, <cfg_boards, <cfg_rng, <cfg_seedm, <cfg_music
MROWS = 0
word6:
mode_names:  .byte "1 PLAYER  ", "VS CPU    ", "2 PLAYERS ", "CPU VS CPU", "TRAINING  ", "PUZZLE    ", "RECORDS   "
boards_names: .byte "SAME  RANDOM"
rng_names:    .byte "CLASSCFAIR  "
char_names:   .byte "GRAD  MONITRPILL  BANDGEPETRI "
seedm_names:  .byte "RANDOMFIXED "
music_names:  .byte "ROUNDSPULSE VITALSOFF   RANDOMSWING TRANCEWEIRD "
style_names:  .byte "METHODDEFENDGREEDYCHAOS AGGRO RANDOM"   ; RANDOM character: style not known yet
diff_names:   .byte "EASY  MED   HARD  "   ; short, so "CPU  METHOD MED" stays inside the frame
cpu_lbl:      .byte "CPU      "
.assert *-word6 <= 256, error, "setup names exceed indexed range"
.assert seedm_names = char_names + 6*NCHARS, error, "RANDOM shared with seed mode"
; CPU personality per avatar: wr wm wg wc tp nz pace react soft tuck mist live alt
pers_tab:
  .byte 2, 6, 4, 24, 4, 0,  2, 6, 1, 1,  4, 0, 0   ; GRAD   METHODICAL
  .byte 3, 5, 3, 24, 6, 0,  0, 2, 1, 1,  4, 0, 0   ; MONITR DEFENSIVE
  .byte 1, 6,10, 28, 3, 1,  0, 0, 1, 1,  8, 1, 0   ; PILL   GREEDY
  .byte 2, 6, 4, 24, 4,15,  1, 4, 2, 1, 10, 0,40   ; BANDGE CHAOTIC
  .byte 0, 8, 2, 12, 2, 1,  0, 0, 1, 1,  6, 1, 0   ; PETRI  AGGRESSIVE
hard_eval:
  .assert hard_eval-pers_tab = 13*NCHARS, error, "personality table length"
  .byte 1, 7, 3, 16, 3     ; GRAD
  .byte 2, 6, 4, 24, 6     ; MONITR
.popseg
messages:
  .byte "         ", "         "
  .byte "  CLEAR! ", KEY_START,"NEXT"
  .byte "GAME OVER", KEY_START,"MENU"
vs_msgs:
  .byte "        ", "  WIN!  ", "  LOSE  ", "CHAMPION"
speed_up_text: .byte "SPEED UP"
max_pace_text: .byte "MAX PACE"
vs_top_out: .byte "TOP OUT!"
vs_tie: .byte "TIE > 1P"
vs_delivery: .byte " GOT IN"
vs_junk_pop: .byte "JUNK POP"
pow10_0: .byte <10000000, <1000000, <100000, <10000, <1000, <100, <10, <1
pow10_1: .byte >10000000, >1000000, >100000, >10000, >1000, >100, >10, >1
pow10_2: .byte ^10000000, ^1000000, ^100000, ^10000, ^1000, ^100, ^10, ^1
speed_base:  .byte 15, 25, 31    ; LOW / MED / HI (spec: MECHANICS_NES.md §4 / tuck_enum SPEED_BASE)
; gravity: counter value that must be exceeded to drop one row, indexed by
; speed_base + speedups (0..80).  Timing parameters taken from the rule spec.
gravity_tab:
  .byte 69,67,65,63,61,59,57,55,53,51,49,47,45,43,41,39,37,35,33,31
  .byte 29,27,25,23,21,19,18,17,16,15,14,13,12,11,10, 9, 9, 8, 8, 7
  .byte  7, 6, 6, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 4, 4, 4, 4, 4
  .byte  3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1
  .byte  0
pill_a: .byte 1,1,1,2,2,2,3,3,3
pill_b: .byte 1,2,3,1,2,3,1,2,3
link_delta: .byte 0, <-8, 8, <-1, 1, 0, 0, 0
chain_pts: .byte 1, 2, 4, 8, 16
; copro o4 (0 V a-top, 1 V b-top, 2 H a-left, 3 H b-left) -> Med School o
o4_to_o: .byte 3, 1, 0, 2
; garbage column sets (columns 0 and 4 never receive garbage)
gar2: .byte 1,5, 2,6, 3,7
gar3: .byte 1,3,6, 2,5,7
gar4: .byte 1,3,5,7, 2,3,6,7
; cell byte = colour | germ<<2 | link<<4 (link 0 none,1 up,2 down,3 left,4 right)
; A germ is never linked, so each phase reads offsets 0..7 and
; four 4-byte groups at 16, 32, 48 and 64. Start each new phase
; 20 bytes later to fit in those gaps without changing the play loop.
.macro cell_group base
  .byte $80, base+1, base+2, base+3
.endmacro
cell_tile:
  cell_group $80
  cell_group $94
; germ wiggle: phase 0,1,0,2 every 8 frames
ctp_lo: .byte <cell_tile, <cell_tile1, <cell_tile, <cell_tile2
ctp_hi: .byte >cell_tile, >cell_tile1, >cell_tile, >cell_tile2
  cell_group $90
cell_tile1:
  cell_group $80
  cell_group $60
  .res 4, 0
  cell_group $8C
  cell_group $90
cell_tile2:
  cell_group $80
  cell_group $64
  cell_group $88
  cell_group $8C
  cell_group $90
  .res 4, 0
  cell_group $84
  cell_group $88
  cell_group $8C
  .res 8, 0
  cell_group $84
  cell_group $88
  .res 12, 0
  cell_group $84
.assert cell_tile1-cell_tile = 20 .and cell_tile2-cell_tile1 = 20, error, "tile phase stride"
.assert *-cell_tile2 = 68, error, "tile lookup length"
.segment "BANK0_RO"
.include "throw_tab.inc"
copro_enc:
  .repeat 80, v
    .if (v & 3) = 0
      .byte $FF
    .elseif (v & 4)
      .byte $D0 + (v & 3) - 1
    .elseif (v >> 4) = 0
      .byte $80 + (v & 3) - 1
    .elseif (v >> 4) = 1
      .byte $50 + (v & 3) - 1
    .elseif (v >> 4) = 2
      .byte $40 + (v & 3) - 1
    .elseif (v >> 4) = 3
      .byte $70 + (v & 3) - 1
    .else
      .byte $60 + (v & 3) - 1
    .endif
  .endrepeat
.segment "BANK1_RO"
; Compressed nametables (read only by draw_nt, which maps bank 1 around the decode).
nt_title: .incbin "build/nt_title.bin"
nt_menu:  .incbin "build/nt_menu.bin"
nt_game:  .incbin "build/nt_game.bin"
nt_game_end:
nt_vs:    .incbin "build/nt_vs.bin"

.include "commentary.inc"
.include "tutor.inc"
.include "static_text.inc"
.include "review.inc"
.include "training.inc"
.include "scoring.inc"
.include "puzzle_data.inc"
.include "field_data.inc"
.include "puzzle.inc"
.include "packed_history.inc"
.include "lv20.inc"
.include "menu_repeat.inc"

.segment "VECTORS"
  .word nmi, reset, irq
.segment "CHARS"
  .incbin "build/chr.bin"

; Replace the two decorative rows only when no profile could be opened.
; Keep PRESS START and the live controller display available.
.segment "BANK4"
title_save_notice:
  ; Gold heading and white explanation inside the existing gold frame.
  lda #$23
  sta PPUADDR
  lda #$D9
  sta PPUADDR
  ldx #0
:
  lda @attributes,x
  sta PPUDATA
  inx
  cpx #6
  bne :-
  ldx #0
  lda #$21
  sta PPUADDR
  lda #$A6                    ; row 13, column 6
  sta PPUADDR
:
  lda @message,x
  sta PPUDATA
  inx
  cpx #20
  bne :-
  lda #$21
  sta PPUADDR
  lda #$E6                    ; row 15, column 6
  sta PPUADDR
:
  lda @message,x
  sta PPUDATA
  inx
  cpx #40
  bne :-
  jsr wait_present
  jsr load_palette
  lda #$3F
  sta PPUADDR
  lda #$0D
  sta PPUADDR
  lda #$38
  sta PPUDATA
  rts
@attributes: .byte $7F,$5F,$5F,$5F,$5F,$DF
@message:
  .byte "     SAVE ERROR     "
  .byte "  SAVING DISABLED   "
