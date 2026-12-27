; Setup-screen rendering. The menu borrows the finished game's board RAM and
; tile buffer only while the menu is active; start_round rebuilds both.
MS        = $0400          ; 14 rows x 25 columns (screen columns 4-28)
MS_DIRTY  = $0560          ; [14]
MS_SHOWN  = $0570
MS_WANT   = $0571
MS_ROW    = $0572
MS_COL    = $0573
MS_LEN    = $0574
MS_TMP    = $0575
MS_INIT   = $0576
MQ        = $0700          ; two 32-byte upload records
MQ_COUNT  = $0579
MQ_END    = $057A

MUSIC_RANDOM = 4
MUSIC_COUNT  = 8           ; entries in the MUSIC selector
MUSIC_POOL   = 6           ; gameplay tracks in the RANDOM pool
music_track = $03F6
music_prev  = $03F7        ; previous random track + 1, 0 before the first pick
music_rng   = $03F8        ; [2], independent of the gameplay RNG

.segment "CODE"

set_ppu_ctrl:
  lda pc_view
  cmp #1
  bne @notpause
  lda #%10010001           ; pause commentary nametable $2400, BG pattern table 1
  sta PPUCTRL
  rts
@notpause:
  lda mode
  cmp #1
  beq @menu
  cmp #3
  beq @menu
  lda #%10000000
  sta PPUCTRL
  rts
@menu:
  lda #%10010000           ; menu / expansion UI: BG pattern table 1; sprites: table 0
  sta PPUCTRL
  rts

.segment "BANK0"

; CPU difficulty display order: RANDOM, EASY, MED, HARD.
; Stored IDs 0 EASY, 1 MED, 2 HARD stay unchanged; RANDOM is 3.
cpu_diff_menu_change:
  ldx #0                   ; row 4 = P1 CPU, row 8 = P2 CPU
  lda menu_row
  cmp #8
  bne @p1
  inx
@p1:
  lda cfg_diff1,x
  cmp #4
  bcc @ok
  lda #3
@ok:
  stx tmp3
  tax
  ldy cpu_diff_pos,x
  lda padnew
  and #BTN_RIGHT
  beq @left
  cpy #3
  bcs @bump
  iny
  jmp @set
@left:
  lda padnew
  and #BTN_LEFT
  beq @none
  cpy #0
  beq @bump
  dey
@set:
  lda cpu_diff_order,y
  ldx tmp3
  sta cfg_diff1,x
  lda #1
  rts
@bump:
  lda #2
  rts
@none:
  lda #0
  rts


menu_norm:
  cmp #MR_DIG
  bcc @r
  lda #MR_DIG
@r:
  rts

menu_init:
  ldx #0
  lda #' '
@clr:
  sta $0400,x
  sta $0500,x
  inx
  bne @clr
  ldx #13
  lda #0
@cd:
  sta MS_DIRTY,x
  dex
  bpl @cd
  sta MS_SHOWN
  sta MS_WANT
  sta MQ_COUNT
  sta MQ_END
  sta hudbuf
  sta menu_ph

  ldx #0
  stx MS_ROW
@row:
  ldy MS_ROW
  lda ms_lo,y
  sta ptr
  lda ms_hi,y
  sta ptr+1
  ldy #3
@ch:
  lda menu_labels,x
  inx
  cmp #0
  beq @endlabel
  sta (ptr),y
  iny
  jmp @ch
@endlabel:
  inc MS_ROW
  lda MS_ROW
  cmp #14
  bne @row

  ; Fill every value before the screen becomes visible.
  jsr menu_values_build
  jsr menu_merge
  jsr menu_values_build
  jsr menu_merge
  jsr menu_values_build
  jsr menu_merge
  lda #0
  sta MS_INIT
@all:
  lda MS_INIT
  jsr menu_enqueue
  jsr menu_flush
  inc MS_INIT
  lda MS_INIT
  cmp #14
  bne @all
  rts

; Copy the generated value records into the menu shadow, marking changed rows.
menu_merge:
  lda #0
  sta nmi_ready
  ldx #0
@entry:
  lda hudbuf,x
  bne @have
  sta hudbuf
  rts
@have:
  sta MS_LEN
  ldy #0
@find:
  lda val_lo,y
  cmp hudbuf+2,x
  bne @next
  lda val_hi,y
  cmp hudbuf+1,x
  beq @found
@next:
  iny
  cpy #14
  bne @find
  lda #0
  sta hudbuf
  rts
@found:
  sty MS_ROW
  lda #12                  ; column 16 - 4
  cpy #4
  beq @cpu
  cpy #8
  bne @col
@cpu:
  lda #3                   ; column 7 - 4
@col:
  sta MS_COL
  lda ms_lo,y
  sta ptr
  lda ms_hi,y
  sta ptr+1
  inx
  inx
  inx
@copy:
  ldy MS_COL
  lda hudbuf,x
  cmp (ptr),y
  beq @same
  sta (ptr),y
  ldy MS_ROW
  lda #1
  sta MS_DIRTY,y
@same:
  inc MS_COL
  inx
  dec MS_LEN
  bne @copy
  jmp @entry

; Prepare at most two complete rows for the next vblank.
menu_prepare:
  lda #0
  sta nmi_ready
  ldx #0
@rec:
  cpx MQ_END
  beq @reclaimed
  ldy MQ+31,x
  lda #1
  sta MS_DIRTY,y
  txa
  clc
  adc #32
  tax
  jmp @rec
@reclaimed:
  lda #0
  sta MQ_END
  sta MQ_COUNT

  lda menu_row
  sta MS_WANT
  cmp MS_SHOWN
  beq @dirty
  lda MS_SHOWN
  jsr menu_norm
  sta MS_TMP
  lda MS_WANT
  jsr menu_norm
  cmp MS_TMP
  beq @same
  pha
  lda MS_TMP
  jsr menu_enqueue
  pla
@same:
  jsr menu_enqueue
  lda MS_WANT
  sta MS_SHOWN
  rts

@dirty:
  ldy #0
@d:
  lda MS_DIRTY,y
  beq @dn
  tya
  pha
  jsr menu_enqueue
  pla
  tay
  lda MQ_COUNT
  cmp #2
  beq @done
@dn:
  iny
  cpy #14
  bne @d
@done:
  rts

; A = logical row. Render normal or highlighted tiles into the upload queue.
menu_enqueue:
  sta MS_ROW
  tay
  lda #0
  sta MS_DIRTY,y
  ldx MQ_END
  lda ms_ppu_hi,y
  sta MQ,x
  lda ms_ppu_lo,y
  sta MQ+1,x
  lda MS_ROW
  sta MQ+31,x
  lda ms_lo,y
  sta ptr
  lda ms_hi,y
  sta ptr+1

  lda MS_WANT
  jsr menu_norm
  cmp MS_ROW
  beq @selected
  ldy #0
@n:
  lda (ptr),y
  sta MQ+2,x
  inx
  iny
  cpy #25
  bne @n
  jmp @finish

@selected:
  ldy #0
@s:
  lda (ptr),y
  ora #$80
  sta MQ+2,x
  inx
  iny
  cpy #25
  bne @s
  ldx MQ_END
  lda #$80                 ; left rounded cap
  sta MQ+2,x
  lda #$82                 ; selection arrow
  sta MQ+3,x
  lda #$81                 ; right rounded cap
  sta MQ+2+24,x

  lda MS_ROW
  cmp #MR_DIG
  beq @code
  lda #$83
  sta MQ+2+11,x            ; left of value, column 15
  lda #$84
  sta MQ+2+23,x            ; right of value, column 27
  jmp @finish

@code:
  lda MS_WANT
  clc
  sbc #MR_DIG
  asl a
  clc
  adc #12
  tay
  lda (ptr),y
  cmp #'A'
  bcs @letter
  clc
  sbc #'0'
  jmp @digit
@letter:
  clc
  sbc #'A'-10
@digit:
  clc
  adc #$85
  sta MS_TMP
  tya
  clc
  adc MQ_END
  tax
  lda MS_TMP
  sta MQ+2,x

@finish:
  lda MQ_END
  clc
  adc #32
  sta MQ_END
  inc MQ_COUNT
  rts

menu_flush:
  ldx #0
@entry:
  cpx MQ_END
  beq @done
  lda MQ,x
  sta PPUADDR
  lda MQ+1,x
  sta PPUADDR
  ldy #25
@b:
  lda MQ+2,x
  sta PPUDATA
  inx
  dey
  bne @b
  txa
  clc
  adc #7
  tax
  jmp @entry
@done:
  lda #0
  sta MQ_COUNT
  sta MQ_END
  rts

.segment "CODE"
menu_nmi:
  jsr menu_flush
  lda #0
  sta nmi_ready
  jmp nmi_skip

; MUSIC display order: RANDOM, ROUNDS, PULSE, VITALS, SWING, TRANCE, WEIRD, OFF.
; Existing stored IDs 0-3 remain unchanged; RANDOM is 4; new songs are 5 SWING,
; 6 TRANCE, 7 WEIRD.
music_menu_change:
  ldx cfg_music
  ldy music_pos,x
  lda padnew
  and #BTN_RIGHT
  beq @left
  cpy #MUSIC_COUNT-1
  bcs @bump
  iny
  jmp @set
@left:
  lda padnew
  and #BTN_LEFT
  beq @none
  cpy #0
  beq @bump
  dey
@set:
  lda music_order,y
  sta cfg_music
  lda #1
  rts
@bump:
  lda #2
  rts
@none:
  lda #0
  rts

music_round_song:
  lda attract
  beq @play
  lda #3                   ; attract / demo keeps the title theme
  rts
@play:
  ldx cfg_music
  cpx #MUSIC_RANDOM
  bne @fixed

  lda music_rng
  eor nmi_count
  eor ticks
  eor s0
  eor round_no
  sta music_rng
  lda music_rng+1
  eor s1
  eor title_idle
  eor seed_s0
  sta music_rng+1
  ora music_rng
  bne @seeded
  inc music_rng
@seeded:
  ldy #8
@step:
  lsr music_rng+1
  ror music_rng
  bcc @no
  lda music_rng+1
  eor #$B4
  sta music_rng+1
@no:
  dey
  bne @step

  ; Pick a pool slot 0..MUSIC_POOL-1: first pick uniform, later picks
  ; previous + 1 .. previous + MUSIC_POOL-1 (mod MUSIC_POOL), so never the same
  ; track twice in a row.
  lda music_rng
  eor music_rng+1
  ldx music_prev
  bne @subsequent
@modn:
  cmp #MUSIC_POOL
  bcc @chosen
  sbc #MUSIC_POOL
  jmp @modn
@subsequent:
  and #MUSIC_POOL-2        ; 0..MUSIC_POOL-2 (MUSIC_POOL = 6)
  clc
  adc music_prev           ; previous + 1 .. previous + MUSIC_POOL-1 (music_prev = previous + 1)
@wrap:
  cmp #MUSIC_POOL
  bcc @chosen
  sbc #MUSIC_POOL
  jmp @wrap
@chosen:
  tay
  tax
  inx
  stx music_prev
  ldx music_pool,y
  stx music_track          ; cfg-style track ID of this round (danger follows it)
@fixed:
  lda music_calm,x
  rts

.segment "RODATA"
music_pool:  .byte 0, 1, 2, 5, 6, 7         ; RANDOM pool: ROUNDS PULSE VITALS SWING TRANCE WEIRD
.segment "CODE"
.segment "BANK0_RO"
cpu_diff_order: .byte 3, 0, 1, 2
cpu_diff_pos:   .byte 1, 2, 3, 0   ; stored ID -> display position
music_order: .byte 4, 0, 1, 2, 5, 6, 7, 3
music_pos:   .byte 1, 2, 3, 7, 0, 4, 5, 6   ; stored ID -> display position

menu_labels:
  .byte "MODE",0
  .byte "LEVEL",0,"SPEED",0,"CHAR",0,0
  .byte "LEVEL",0,"SPEED",0,"CHAR",0,0
  .byte "BOARDS",0,"RNG",0,"SEED",0,"MUSIC",0,"CODE",0

ms_lo:
.repeat 14, I
  .byte <(MS + I*25)
.endrepeat
ms_hi:
.repeat 14, I
  .byte >(MS + I*25)
.endrepeat
ms_ppu_hi: .byte >($2000+5*32+4), >($2000+8*32+4), >($2000+9*32+4), >($2000+10*32+4), >($2000+11*32+4), >($2000+14*32+4), >($2000+15*32+4), >($2000+16*32+4), >($2000+17*32+4), >($2000+20*32+4), >($2000+21*32+4), >($2000+22*32+4), >($2000+23*32+4), >($2000+24*32+4)
ms_ppu_lo: .byte <($2000+5*32+4), <($2000+8*32+4), <($2000+9*32+4), <($2000+10*32+4), <($2000+11*32+4), <($2000+14*32+4), <($2000+15*32+4), <($2000+16*32+4), <($2000+17*32+4), <($2000+20*32+4), <($2000+21*32+4), <($2000+22*32+4), <($2000+23*32+4), <($2000+24*32+4)
