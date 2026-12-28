; =====================================================================
;  Cartoon professor tutor avatar (Training Mode + Puzzle Mode)
;  Original art: 16x24 (2x3 tiles), two poses, CHR sprite tiles $F4-$FF.
;    idle/talking  $F4 TL $F5 TR $F6 ML $F7 MR $F8 BL $F9 BR
;    cheering      $FA TL $FB TR $FC ML $FD MR $FE BL $FF BR
;  Head rows use sprite palette 2, body row sprite palette 3. Those two
;  sprite palettes are unused by the game, so the tutor sets its own colours
;  (auburn hair, skin, grey glasses outline; white coat, teal scrubs).
;
;  Included twice: from training.inc (Bank 1) and from puzzle.inc (Bank 2).
;  Each bank carries its own copy of the UI routines and of the gameplay
;  routine image.
;
;  Gameplay: Bank 0 has no room for a trampoline, so each mode's preset
;  loader (called from start_round while the screen is off) copies the
;  gameplay routine into unused volatile SRAM work RAM at $7900. A 9-byte
;  hook at the top of P1::avatar_anim calls $7900 whenever exp_mode != 0.
;  SRAM stays mapped whichever PRG bank is selected, and the routine only
;  touches RAM / SRAM / OAM / hudbuf, so no bank switch is needed.
; =====================================================================

TRN_TUTOR_TUTOR_RAM   = $7900
TRN_TUTOR_TUTOR_TILE  = $F4
TRN_TUTOR_TUTOR_GX    = 205           ; gameplay: right side of the NEXT box (avatar slot)
TRN_TUTOR_TUTOR_GY    = 33
TRN_TUTOR_TUTOR_HUD   = 51            ; hud_1p terminates hudbuf at +51

; scratch (volatile expansion temps, free while drawing)
trn_tutor_tutor_pose = exp_tmp0
trn_tutor_tutor_x    = exp_tmp1
trn_tutor_tutor_y    = exp_tmp2
trn_tutor_tutor_oam  = exp_tmp3
trn_tutor_tutor_tile = exp_tmp4
trn_tutor_tutor_i    = exp_tmp5
trn_tutor_tutor_ux   = exp_tmp6
trn_tutor_tutor_uy   = exp_tmp7

; ---------------------------------------------------------- ROM (current bank)
; Copy the gameplay routine into SRAM. Called from the preset loaders.
trn_tutor_tutor_install:
  ldx #TRN_TUTOR_TUTOR_IMG_SIZE-1
@c:
  lda trn_tutor_img_load,x
  sta TRN_TUTOR_TUTOR_RAM,x
  dex
  cpx #$FF
  bne @c
  rts

; Sprite palettes 2 and 3 for the tutor. Call with rendering off.
trn_tutor_tutor_ui_pal:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #$18
  sta PPUADDR
  ldx #0
@p:
  lda trn_tutor_tutor_pals,x
  sta PPUDATA
  inx
  cpx #8
  bne @p
  rts

; Draw the tutor on a UI screen: A = pose (0 idle, 1 cheer), trn_tutor_tutor_ux = left x,
; trn_tutor_tutor_uy = top y. Uses sprites 0..5 (hide_sprites cleared OAM just before).
trn_tutor_tutor_ui_draw:
  sta trn_tutor_tutor_pose
  jsr trn_tutor_tutor_ui_pal
  lda trn_tutor_tutor_ux
  sta trn_tutor_tutor_x
  lda trn_tutor_tutor_uy
  sta trn_tutor_tutor_y
  lda #0
  sta trn_tutor_tutor_oam
  jmp trn_tutor_tutor_emit

; Write 6 sprites for trn_tutor_tutor_pose at (trn_tutor_tutor_x, trn_tutor_tutor_y) starting at OAM byte trn_tutor_tutor_oam.
trn_tutor_tutor_emit:
  lda #TRN_TUTOR_TUTOR_TILE
  ldx trn_tutor_tutor_pose
  beq @t0
  lda #TRN_TUTOR_TUTOR_TILE+6
@t0:
  sta trn_tutor_tutor_tile
  lda #0
  sta trn_tutor_tutor_i
@s:
  ldx trn_tutor_tutor_i
  lda trn_tutor_tutor_oam
  clc
  adc trn_tutor_tutor_off,x
  tay                       ; OAM byte offset of this sprite
  lda trn_tutor_tutor_row,x
  clc
  adc trn_tutor_tutor_y
  sec
  sbc #1                    ; OAM Y is screen Y - 1
  sta oam,y
  lda trn_tutor_tutor_tile
  clc
  adc trn_tutor_tutor_i
  sta oam+1,y
  lda trn_tutor_tutor_attr,x
  sta oam+2,y
  lda trn_tutor_tutor_col,x
  clc
  adc trn_tutor_tutor_x
  sta oam+3,y
  inc trn_tutor_tutor_i
  lda trn_tutor_tutor_i
  cmp #6
  bne @s
  rts

trn_tutor_tutor_off:  .byte 0, 4, 8, 12, 16, 20
trn_tutor_tutor_row:  .byte 0, 0, 8, 8, 16, 16
trn_tutor_tutor_col:  .byte 0, 8, 0, 8, 0, 8
trn_tutor_tutor_attr: .byte 2, 2, 2, 2, 3, 3
; sprite palette 2: auburn hair, peach skin, dark grey outline/glasses
; sprite palette 3: light grey shade, white coat, teal scrubs/stethoscope
trn_tutor_tutor_pals: .byte $0F, $17, $36, $00,  $0F, $10, $30, $2C

; ---------------------------------------------------------- gameplay routine image (runs at $7900)

.pushseg
.if 1
.segment "TUTORIMG1"
.else
.segment "TUTORIMG2"
.endif
trn_tutor_tutor_img_rom:
trn_tutor_tutor_game:
  ; refresh the tutor sprite palettes through the vblank HUD upload list
  lda #8
  sta hudbuf+TRN_TUTOR_TUTOR_HUD
  lda #$3F
  sta hudbuf+TRN_TUTOR_TUTOR_HUD+1
  lda #$18
  sta hudbuf+TRN_TUTOR_TUTOR_HUD+2
  ldx #0
@p:
  lda trn_tutor_tutor_g_pals,x
  sta hudbuf+TRN_TUTOR_TUTOR_HUD+3,x
  inx
  cpx #8
  bne @p
  lda #0
  sta hudbuf+TRN_TUTOR_TUTOR_HUD+11

  ; pose: cheering while a clear resolves or the lesson/puzzle is won
  lda #0
  sta trn_tutor_tutor_pose
  lda P1::state
  cmp #ST_CLEARWAIT
  beq @cheer
  cmp #ST_WIN
  bne @posedone
@cheer:
  lda #1
  sta trn_tutor_tutor_pose
@posedone:

  ; teaching bob (1px), livelier bounce when cheering
  lda #TRN_TUTOR_TUTOR_GY
  sta trn_tutor_tutor_y
  lda nmi_count
  and #16
  beq @nobob
  dec trn_tutor_tutor_y
@nobob:
  lda trn_tutor_tutor_pose
  beq @nobounce
  lda nmi_count
  and #8
  beq @nobounce
  lda trn_tutor_tutor_y
  sec
  sbc #3
  sta trn_tutor_tutor_y
@nobounce:
  lda #TRN_TUTOR_TUTOR_GX
  sta trn_tutor_tutor_x
  lda #16*4
  sta trn_tutor_tutor_oam
  jsr trn_tutor_tutor_g_emit
  rts

trn_tutor_tutor_g_emit:
  lda #TRN_TUTOR_TUTOR_TILE
  ldx trn_tutor_tutor_pose
  beq @t0
  lda #TRN_TUTOR_TUTOR_TILE+6
@t0:
  sta trn_tutor_tutor_tile
  lda #0
  sta trn_tutor_tutor_i
@s:
  ldx trn_tutor_tutor_i
  lda trn_tutor_tutor_oam
  clc
  adc trn_tutor_tutor_g_off,x
  tay
  lda trn_tutor_tutor_g_row,x
  clc
  adc trn_tutor_tutor_y
  sec
  sbc #1
  sta oam,y
  lda trn_tutor_tutor_tile
  clc
  adc trn_tutor_tutor_i
  sta oam+1,y
  lda trn_tutor_tutor_g_attr,x
  sta oam+2,y
  lda trn_tutor_tutor_g_col,x
  clc
  adc trn_tutor_tutor_x
  sta oam+3,y
  inc trn_tutor_tutor_i
  lda trn_tutor_tutor_i
  cmp #6
  bne @s
  rts

trn_tutor_tutor_g_off:  .byte 0, 4, 8, 12, 16, 20
trn_tutor_tutor_g_row:  .byte 0, 0, 8, 8, 16, 16
trn_tutor_tutor_g_col:  .byte 0, 8, 0, 8, 0, 8
trn_tutor_tutor_g_attr: .byte 2, 2, 2, 2, 3, 3
trn_tutor_tutor_g_pals: .byte $0F, $17, $36, $00,  $0F, $10, $30, $2C
trn_tutor_tutor_img_end:
.popseg
TRN_TUTOR_TUTOR_IMG_SIZE = trn_tutor_tutor_img_end - trn_tutor_tutor_game
