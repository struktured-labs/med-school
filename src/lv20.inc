; =====================================================================
;  Level 20 Graduation / Honors Cutscene (original Med School scene)
;  Lives in BANK2 / BANK2_RO. Entered from the Bank 0 round-over hook when
;  a 1P (non-training, non-puzzle) Level 20 stage clear is advanced past.
;  Runs as mode 3 with exp_screen = ESCR_RECORDS and lv20_active = 1, so the
;  existing Bank 2 records tick dispatch reaches lv20_tick (no fixed-bank
;  trampoline bytes needed).
; =====================================================================

LV20_GRACE = 120           ; frames before the prompt appears and Start/A is accepted (~2 s)

lv20_active = $7840        ; 1 while the cutscene owns the mode-3 screen
lv20_t      = $7841        ; [2] cutscene frame counter
lv20_shown  = $7843        ; 1 once the prompt has been queued
lv20_speed  = $7844        ; speed the Level 20 stage was cleared on (0 LOW, 1 MED, 2 HI)
lv20_avatar = $7845        ; P1 avatar
lv20_idx    = $7846        ; next free OAM byte
lv20_phase  = $7847
; These three loops do not divide 256. Use idle UI scratch so the
; sprites keep moving when the low byte of the scene timer wraps.
lv20_travel = exp_tmp5
lv20_fall   = exp_tmp6
lv20_pose   = exp_tmp7

.segment "CODE"
; Level 20 cutscene gate: entered by jmp from the Bank 0 round-over hook.
; Maps Bank 2 (visible at $8000-$BFFF) before jumping to lv20_advance.
lv20_round_gate:
  lda #2
  jsr mmc1_set_bank
  jmp lv20_advance

; Bank 2 code cannot switch the $8000 bank and keep executing, so exits from the
; Bank 2 round-over logic jump to these fixed-bank trampolines.
lv20_menu_gate:
  lda #0
  jsr mmc1_set_bank
  jmp enter_menu_game

lv20_match_gate:
  lda #0
  jsr mmc1_set_bank
  jmp exhibition_rematch

.segment "BANK2"

; -------------------------------------------------------------
;  Round-over decision (entered from Bank 0 with Bank 2 mapped)
; -------------------------------------------------------------
lv20_advance:
  lda vs_mode
  bne @vs
  lda P1::state             ; 1P: win -> next level, loss -> menu
  cmp #ST_WIN
  bne @menu
  lda exp_mode
  bne @adv                  ; training / puzzle never show the cutscene
  lda attract
  bne @adv
  lda P1::level
  cmp #20
  beq lv20_enter            ; cleared Level 20: graduation cutscene
@adv:
  lda P1::level
  cmp #99                   ; two-digit HUD: keep counting past 20 up to 99
  bcs @same
  inc P1::level
@same:
  lda P1::level
  cmp #21                   ; only selectable stages carry over into setup
  bcs :+
  sta cfg_level
:
  jmp call_start_round_b0
@menu:
  jmp lv20_menu_gate       ; fixed-bank trampoline maps Bank 0 first
@vs:
  ; The automatic timeout starts a blocking redraw while START:MENU
  ; is still on screen. Sample both pads when that last frame ends.
  lda game_mode
  cmp #3
  bne :+
  ; NMI is still enabled in live play. Polling PPUSTATUS here can
  ; suppress a VBlank and lose an entire frame of input.
  lda #NMI_BLANK
  sta nmi_ready
@wait:
  cmp nmi_ready
  beq @wait
  lda #0
  sta PPUMASK
  sta PPUCTRL
  sta nmi_ready
  jsr read_pads
  lda padnew
  and #BTN_START
  bne @menu
:
  lda mstate
  cmp #2
  beq @match
  jmp call_start_round_b0
@match:
  lda game_mode
  cmp #3
  bne @menu
  jmp lv20_match_gate      ; fixed-bank trampoline maps Bank 0 first

; -------------------------------------------------------------
;  Cutscene entry / drawing
; -------------------------------------------------------------
lv20_enter:
  lda #1
  sta lv20_active
  lda #0
  sta lv20_t
  sta lv20_t+1
  sta lv20_shown
  sta mstate
  lda P1::speed
  sta lv20_speed
  lda P1::avatar
  sta lv20_avatar
  lda #3
  sta mode
  lda #ESCR_RECORDS
  sta exp_screen
  ldx #<lv20_attr
  ldy #>lv20_attr
  jsr ui_card
  jsr lv20_stars

  b2_text 2, 9, str_lv20_congrats
  b2_text 5, 8, str_lv20_cleared
  b2_text 7, 9, str_lv20_degree
  ldx lv20_speed            ; honor by speed
  cpx #3
  bcc @sp
  ldx #2
@sp:
  lda lv20_honor_lo,x
  sta exp_ui_ptr
  lda lv20_honor_hi,x
  sta exp_ui_ptr+1
  lda lv20_honor_col,x
  tax
  lda #9
  jsr ui_set_rc
  jsr b2_puts
  lda lv20_speed
  cmp #2
  bne @nohi
  b2_text 11, 11, str_lv20_deans
@nohi:
  ui_position 22, 2          ; stage floor
  lda #UI_H
  ldx #28
@fl:
  sta PPUDATA
  dex
  bne @fl
  jsr ui_strip
  .byte $F0, $22,$00,$40,$50,$00,$00,$00,$88
  lda #24
  jsr ui_divider
  lda #10
  jsr audio_song            ; SWING RX: upbeat celebration
  lda #0
  sta lv20_travel
  sta lv20_fall
  sta lv20_pose
  jsr lv20_build_sprites
  lda #0
  sta hudbuf
  jsr prepare_card
  jsr lv20_palette
  jmp present_frame

lv20_palette:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #$10
  sta PPUADDR
  ldx #0
@l:
  lda lv20_spr_pal,x
  sta PPUDATA
  inx
  cpx #16
  bne @l
  rts

; starry night: sprinkle PT1 lattice-dot tiles across the sky
lv20_stars:
  ldx #0
@s:
  lda lv20_star_pos,x
  sta PPUADDR
  lda lv20_star_pos+1,x
  sta PPUADDR
  lda #'.'                 ; font period = small star dot
  sta PPUDATA
  inx
  inx
  cpx #LV20_NSTARS*2
  bne @s
  rts

; -------------------------------------------------------------
;  Per-frame tick
; -------------------------------------------------------------
.macro lv20_step counter, period
  inc counter
  lda counter
  cmp #period
  bcc :+
  lda #0
  sta counter
:
.endmacro

lv20_tick:
  inc lv20_t
  bne @t
  inc lv20_t+1
@t:
  lda lv20_t
  lsr
  bcs @draw
  lv20_step lv20_travel, 160
  lv20_step lv20_fall, 76
  lda lv20_t
  and #7
  bne @draw
  lv20_step lv20_pose, 3
@draw:
  jsr lv20_build_sprites
  lda #0
  sta hudbuf
  lda lv20_shown
  bne @shown
  lda lv20_t+1
  bne @show
  lda lv20_t
  cmp #LV20_GRACE
  bcc @shown
@show:
  lda #1
  sta lv20_shown
  ; queue "PRESS START FOR LV 21" at row 26 col 5 through the NMI HUD buffer
  ldx #0
@p:
  lda str_lv20_prompt,x
  beq @pd
  sta hudbuf+3,x
  inx
  bne @p
@pd:
  stx hudbuf
  lda #$23
  sta hudbuf+1
  lda #$45
  sta hudbuf+2
  lda #0
  sta hudbuf+3,x
@shown:
  lda #2
  sta nmi_ready             ; OAM DMA + HUD buffer upload, no board upload
  lda lv20_shown
  beq @ret
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  jmp lv20_exit
@ret:
  rts

lv20_exit:
  lda #0
  sta lv20_active
  sta exp_screen
  sta nmi_ready
  lda #21
  sta P1::level             ; keep setup at the graduation stage
  jmp call_start_round_b0

; -------------------------------------------------------------
;  Sprites
; -------------------------------------------------------------
; X always indexes the dancer or prop. Only Y indexes the bob
; offsets and OAM. Even HI uses at most 3+4+3+6+5+6+4 sprites.
lv20_plain:
  sta exp_tmp2
  lda #0
lv20_spr:
  ldy lv20_idx
  sta oam+2,y
  lda exp_tmp1
  sta oam,y
  lda exp_tmp2
  sta oam+1,y
  lda exp_tmp0
  sta oam+3,y
  tya
  clc
  adc #4
  sta lv20_idx
  rts

lv20_eighth:
  lda lv20_t
  lsr a
  lsr a
  lsr a
  clc
  rts

lv20_bob:
  and #7
  tay
  lda lv20_bob_tab,y
  rts

lv20_build_sprites:
  lda #0
  sta lv20_idx
  ; ---- three viruses dancing on the stage
  ldx #0
@v:
  stx lv20_phase
  ; x = base + sway
  jsr lv20_eighth
  adc lv20_phase
  adc lv20_phase
  and #7
  tay
  lda lv20_sway_tab,y
  clc
  adc lv20_vir_x,x
  sta exp_tmp0
  ; y = base - bob (offset phases per virus)
  jsr lv20_eighth
  adc lv20_vph,x
  jsr lv20_bob
  sta exp_tmp4
  lda #LV20_VIR_Y
  sec
  sbc exp_tmp4
  sta exp_tmp1
  ; tile = frame[(t/8 + i) mod 3] + colour
  lda lv20_pose
  clc
  adc lv20_phase
@m3:
  cmp #3
  bcc @m3d
  sbc #3
  jmp @m3
@m3d:
  tay
  lda lv20_vir_frames,y
  clc
  adc lv20_vir_col,x
  jsr lv20_plain
  inx
  cpx #3
  bne @v

  ; ---- mascot (16x16 win pose) centre stage, hopping
  lda lv20_avatar
  cmp #5
  bcc @av
  lda #0
@av:
  asl a
  tax
  lda pose_tile,x
  sta lv20_phase            ; first tile of win pose
  jsr lv20_eighth
  adc #2
  jsr lv20_bob
  asl a
  sta exp_tmp4
  lda #152
  sec
  sbc exp_tmp4
  sta exp_tmp1
  lda #120
  sta exp_tmp0
  ldx #0
@q:
  txa
  ora lv20_phase
  jsr lv20_plain
  lda exp_tmp0
  clc
  adc #8
  sta exp_tmp0
  cpx #1
  bne @qn
  lda exp_tmp0
  sec
  sbc #16
  sta exp_tmp0
  lda exp_tmp1
  clc
  adc #8
  sta exp_tmp1
@qn:
  inx
  cpx #4
  bne @q

  ; ---- juggled capsules arcing over the viruses
  ldx #0
@c:
  lda lv20_t
  lsr a
  lsr a
  clc
  adc lv20_cph,x
  and #15
  tay
  lda lv20_arc_tab,y
  sta exp_tmp4
  lda #140
  sec
  sbc exp_tmp4
  sta exp_tmp1
  lda lv20_travel
  clc
  adc lv20_cx,x
  ; The rightmost capsule crosses 255 at tick 212. Subtract
  ; the stage width with carry still set on either crossing.
  bcs @wrap
  cmp #200
  bcc @cx
@wrap:
  sbc #160
@cx:
  sta exp_tmp0
  lda lv20_ctile,x
  jsr lv20_plain
  inx
  cpx #3
  bne @c

  ; ---- twinkling sparkles in the sky
  ldx #0
@k:
  stx lv20_phase
  jsr lv20_eighth
  adc lv20_phase
  and #3
  beq @knext                ; twinkle off
  lda lv20_kx,x
  sta exp_tmp0
  lda lv20_ky,x
  sta exp_tmp1
  lda #$5E
  sta exp_tmp2
  lda lv20_kpal,x
  jsr lv20_spr
@knext:
  inx
  cpx #6
  bne @k

  ; ---- floating confetti (capsule singles) drifting down
  ldx #0
@f:
  lda lv20_t
  clc
  adc lv20_fph,x
  sta exp_tmp4
  lda lv20_fph,x
  jsr lv20_drop_y
  sta exp_tmp1
  lda exp_tmp4
  lsr a
  lsr a
  lsr a
  and #7
  tay
  lda lv20_sway_tab,y
  clc
  adc lv20_fx,x
  sta exp_tmp0
  lda lv20_ftile,x
  jsr lv20_plain
  inx
  cpx #5
  bne @f

  ; ---- HI speed: extra sparkle parade + confetti
  lda lv20_speed
  cmp #2
  bne @hide
  ldx #0
@h:
  lda lv20_t
  lsr a
  lsr a
  clc
  adc lv20_hph,x
  and #15
  tay
  lda lv20_arc_tab,y
  lsr a
  sta exp_tmp4
  lda lv20_hy,x
  sec
  sbc exp_tmp4
  sta exp_tmp1
  lda lv20_hx,x
  sta exp_tmp0
  lda #$5E
  sta exp_tmp2
  lda #1
  jsr lv20_spr
  inx
  cpx #6
  bne @h
  ldx #0
@hc:
  lda lv20_hcph,x
  jsr lv20_drop_y
  sta exp_tmp1
  lda lv20_hcx,x
  sta exp_tmp0
  lda lv20_hct,x
  jsr lv20_plain
  inx
  cpx #4
  bne @hc

@hide:
  ldx lv20_idx
  lda #$FF
@hl:
  cpx #0
  beq @hd
  sta oam,x
  inx
  bne @hl
@hd:
  rts

; A = even phase offset in frames. Advance one pixel every two
; frames and wrap only at the bottom of the 76-pixel drop.
lv20_drop_y:
  lsr
  clc
  adc lv20_fall
  adc #96                   ; at most 65 + 75, carry clear
  cmp #172
  bcc :+
  sbc #76
:
  rts

.segment "BANK2_RO"

lv20_spr_pal:
  .byte $0F, $16, $28, $12  ; sprite pal 0: red, yellow, blue (game colours)
  .byte $0F, $28, $30, $16  ; sprite pal 1: gold sparkle
  .byte $0F, $2C, $30, $21
  .byte $0F, $16, $28, $30

lv20_attr:
  ; ui_card expands each byte across one four-row band.
  .byte $50,$55,$55,$AA,$AA,$AA,$00,$00

; star positions as PPU addresses (hi, lo), rows 12..20
lv20_star_pos:
  .byte $21,$8A, $21,$95, $21,$B0, $21,$BC, $21,$C6, $21,$D3, $21,$E9, $21,$F6
  .byte $22,$05, $22,$1A, $22,$24, $22,$37, $22,$4B, $22,$58, $22,$63, $22,$7A
LV20_NSTARS = 16

lv20_bob_tab:  .byte 0, 2, 4, 5, 4, 2, 0, 1
lv20_sway_tab: .byte 0, 1, 2, 3, 3, 2, 1, 0
lv20_arc_tab:  .byte 0, 3, 6, 9, 12, 14, 16, 17, 18, 17, 16, 14, 12, 9, 6, 3
lv20_vir_x:    .byte 56, 88, 176
LV20_VIR_Y = 167
lv20_vph:      .byte 0, 3, 5
lv20_vir_col:  .byte 1, 2, 3
lv20_vir_frames: .byte $94, $60, $64
lv20_cph:      .byte 0, 11, 21
lv20_cx:       .byte 44, 100, 150
lv20_ctile:    .byte $85, $8A, $87
lv20_kx:       .byte 32, 64, 96, 160, 192, 216
lv20_ky:       .byte 104, 128, 100, 104, 126, 108
lv20_kpal:     .byte 0, 1, 0, 1, 0, 1
lv20_fx:       .byte 28, 70, 120, 170, 210
lv20_fph:      .byte 0, 40, 80, 20, 60
lv20_ftile:    .byte $81, $82, $83, $81, $82
lv20_hph:      .byte 0, 5, 10, 16, 21, 26
lv20_hx:       .byte 40, 72, 104, 144, 176, 208
; Stagger adjacent stars by one tile to leave room for falling singles.
lv20_hy:       .byte 112, 120, 112, 120, 112, 120
lv20_hcph:     .byte 10, 50, 90, 130
lv20_hcx:      .byte 48, 96, 150, 200
lv20_hct:      .byte $83, $81, $82, $83

lv20_honor_lo:  .byte <str_lv20_cum, <str_lv20_magna, <str_lv20_summa
lv20_honor_hi:  .byte >str_lv20_cum, >str_lv20_magna, >str_lv20_summa
lv20_honor_col: .byte 12, 9, 9

str_lv20_prompt:   .byte "PRESS START FOR LV 21", 0

.segment "CODE"
