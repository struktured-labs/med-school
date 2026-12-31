; =====================================================================
;  Cartoon professor tutor avatar (Training Mode + Puzzle Mode)
;  Original art: 16x24 (2x3 tiles), two poses, CHR sprite tiles $F4-$FF.
;    idle/talking  $F4 TL $F5 TR $F6 ML $F7 MR $F8 BL $F9 BR
;    cheering      $FA TL $FB TR $FC ML $FD MR $FE BL $FF BR
;  Head rows use sprite palette 2, body row sprite palette 3. Those two
;  sprite palettes are unused by the game, so the tutor sets its own colours
;  (auburn hair, skin, grey glasses outline; white coat, teal scrubs).
;
;  Bank 1 draws Training cards and Bank 2 draws Puzzle cards.
;  Both use the same gameplay routine. The common preset loader in
;  Bank 2 (called from start_round while the screen is off) copies the
;  gameplay routine into unused volatile SRAM work RAM at $7900. A 9-byte
;  hook at the top of P1::avatar_anim calls $7900 whenever exp_mode != 0.
;  SRAM stays mapped whichever PRG bank is selected, and the routine only
;  touches RAM / SRAM / OAM / hudbuf, so no bank switch is needed.
; =====================================================================

PUZ_TUTOR_TUTOR_RAM   = $7900
PUZ_TUTOR_TUTOR_TILE  = $F4
PUZ_TUTOR_TUTOR_GX    = 205           ; gameplay: right side of the NEXT box (avatar slot)
PUZ_TUTOR_TUTOR_GY    = 33
PUZ_TUTOR_TUTOR_HUD   = 51            ; hud_1p terminates hudbuf at +51

; ---------------------------------------------------------- ROM (current bank)
; Copy the gameplay routine into SRAM. Called from the preset loaders.
puz_tutor_tutor_install:
  ldx #PUZ_TUTOR_TUTOR_IMG_SIZE-1
@c:
  lda puz_tutor_img_load,x
  sta PUZ_TUTOR_TUTOR_RAM,x
  dex
  cpx #$FF
  bne @c
  rts

; ---------------------------------------------------------- gameplay routine image (runs at $7900)

.pushseg
.segment "TUTORIMG2"
puz_tutor_tutor_img_rom:
puz_tutor_tutor_game:
  ; refresh the tutor sprite palettes through the vblank HUD upload list
  lda #8
  sta hudbuf+PUZ_TUTOR_TUTOR_HUD
  lda #$3F
  sta hudbuf+PUZ_TUTOR_TUTOR_HUD+1
  lda #$18
  sta hudbuf+PUZ_TUTOR_TUTOR_HUD+2
  ldx #0
@p:
  lda puz_tutor_tutor_g_pals,x
  sta hudbuf+PUZ_TUTOR_TUTOR_HUD+3,x
  inx
  cpx #8
  bne @p
  lda #0
  sta hudbuf+PUZ_TUTOR_TUTOR_HUD+11

  ; One-pixel teaching bob, with an extra bounce during clears and wins.
  ldy #PUZ_TUTOR_TUTOR_GY
  lda nmi_count
  and #16
  beq :+
  dey
:
  ldx #PUZ_TUTOR_TUTOR_GX
  lda P1::state
  cmp #ST_CLEARWAIT
  beq @cheer
  cmp #ST_WIN
  beq @cheer
  lda #PUZ_TUTOR_TUTOR_TILE
  bne puz_tutor_tutor_g_emit
@cheer:
  lda nmi_count
  and #8
  beq :+
  dey
  dey
  dey
:
  lda #PUZ_TUTOR_TUTOR_TILE+6
  ; Fall through to the same sprite layout as the cards.
draw_tutor puz_tutor_tutor_g_emit, 16
puz_tutor_tutor_g_pals:
  tutor_colors
puz_tutor_tutor_img_end:
.popseg
PUZ_TUTOR_TUTOR_IMG_SIZE = puz_tutor_tutor_img_end - puz_tutor_tutor_game
