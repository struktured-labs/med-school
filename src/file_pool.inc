; MSAV 10.1. Each side contributes ten 90-byte physical case files
; and keeps a private 90-byte directory and 90-byte XOR check. The
; directory maps 19 logical files plus one spare to a permutation of
; 0..19. Editing a file exchanges its slot with the spare. Only the
; inactive directory and the spare may be overwritten before commit.
; All shared profile stripes and both undo journals retain their offsets.
POOL_A = SV10_FIRST+900
POOL_B = SV10_SECOND+900
POOL_VER = 11                 ; internal only, disk major stays 10
.assert POOL_A+180 = SV10_RED, error, "file pool overlaps parity"

.macro pool_addresses
pool_lo:
  .repeat 10,i
    .byte <(SV10_FIRST+90*i)
  .endrepeat
  .repeat 10,i
    .byte <(SV10_SECOND+90*i)
  .endrepeat
pool_hi:
  .repeat 10,i
    .byte >(SV10_FIRST+90*i)
  .endrepeat
  .repeat 10,i
    .byte >(SV10_SECOND+90*i)
  .endrepeat
.endmacro
.scope pool4
pool_addresses
file:
  lda pool_lo,x
  sta ptr
  lda pool_hi,x
  sta ptr+1
  rts
dir:
  lda dlo,x
  sta exp_ui_ptr
  lda dhi,x
  sta exp_ui_ptr+1
  rts
dlo: .lobytes POOL_A,POOL_B
dhi: .hibytes POOL_A,POOL_B
.endscope

; Bootstrap from either v10 side. Its first ten files can stay put.
; Copy its last two files before reusing that space on the NEXT save.
pool_promote:
  jsr sram_begin_save_bank
  ldx sram_target
  jsr pool4::dir
  ldy #89
  lda #0
:
  sta (exp_ui_ptr),y
  dey
  bpl :-
  ldy #0
  lda sram_active
  beq @entry
  lda #10
@entry:
  sta (exp_ui_ptr),y
  clc
  adc #1
  cmp #20
  bcc :+
  lda #0
:
  iny
  cpy #20
  bne @entry
  lda #10
@file:
  sta tmp2
  tay
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  ldx #0
  lda tmp2
  cmp #11
  bne :+
  ldx #90
:
  ldy #0
@copy:
  lda tmp2
  cmp #12
  bcs @zero
  lda sram_active
  bne @b
  lda POOL_A,x
  jmp @put
@b:
  lda POOL_B,x
  jmp @put
@zero:
  lda #0
@put:
  sta (ptr),y
  inx
  iny
  cpy #90
  bne @copy
  inc tmp2
  lda tmp2
  cmp #19
  bcc @file
  lda #POOL_VER
  sta sram_target_version
  jsr v10_publish
  lda #POOL_VER
  sta sram_active_version
  rts

; Clone just the selected file into the spare. The old directory stays
; live, including across a reset during the grade or clock update.
pool_begin:
  ldx sram_target
  jsr pool4::dir
  ldy #179
  cpx #0
  beq @from_b
@from_a:
  lda POOL_A,y
  sta (exp_ui_ptr),y
  dey
  cpy #$ff
  bne @from_a
  beq @which
@from_b:
  lda POOL_B,y
  sta (exp_ui_ptr),y
  dey
  cpy #$ff
  bne @from_b
@which:
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc @done
  bne @relay
  lda exp_puz_idx
  cmp #SALVAGE_FIRST
  bcc @done
  sbc #SALVAGE_FIRST
  ldy #0
  beq @index
@relay:
  cmp #PUZ_SLOT
  bcc :+
  lda exp_puz_idx
  sbc #SLOT_FIRST
  cmp #SLOT_COUNT
  bcs @done
  ldy #18
  bne @exchange
:
  lda exp_puz_idx
  cmp #FIELD_COUNT
  bcs @done
  cmp #RELAY_FIRST
  bcc @done
  sbc #RELAY_FIRST
  ldy #4
@index:
  cmp #18
  bcc @exchange
  sbc #18
  iny
  bne @index
@exchange:
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  tya
  pha
  ldy #19
  lda (exp_ui_ptr),y
  sta tmp2
  txa
  sta (exp_ui_ptr),y
  pla
  tay
  ldx tmp2
  txa
  sta (exp_ui_ptr),y
  lda pool4::pool_lo,x
  sta exp_ui_ptr
  lda pool4::pool_hi,x
  sta exp_ui_ptr+1
  ldy #89
:
  lda (ptr),y
  sta (exp_ui_ptr),y
  dey
  bpl :-
@done:
  rts

; Private directory, file checksums and XOR are themselves covered
; by the generation CRC. Never use a physical index before validation.
pool_seal:
  ldx sram_target
  jsr pool4::dir
  ; Keep a second pointer at the start of the parity row.
  ; The input byte and its parity now use the same Y throughout.
  lda exp_ui_ptr
  clc
  adc #90
  sta tmp3
  lda exp_ui_ptr+1
  adc #0
  sta tmp4
  ; Before promotion all files need sealing. Later saves clone the
  ; validated checksums and parity. Only one file can change through
  ; the spare. Remove its old bytes before adding its replacement.
  lda sram_active_version
  cmp #POOL_VER
  bcc @initial
  ldy #18
@changed:
  lda POOL_A,y
  cmp POOL_B,y
  bne @replace
  dey
  bpl @changed
  rts
@replace:
  sty tmp2
  ldy #19
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  ldy #89
:
  lda (ptr),y
  eor (tmp3),y
  sta (tmp3),y
  dey
  bpl :-
  lda tmp2
  jmp @next
@initial:
  ldy #179
  lda #0
:
  sta (exp_ui_ptr),y
  dey
  cpy #89
  bne :-
  lda #0
@next:
  sta tmp2
  tay
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  lda #$ff
  sta tmp0
  sta tmp1
  ldy #0
@byte:
  ; Alternate CRC bytes in pairs as in v10_seal.
  .repeat 2,i
    lda (ptr),y
    tax
    eor (tmp3),y
    sta (tmp3),y
    txa
    eor tmp1-i
    tax
    lda sram_crc_lo,x
    sta tmp1-i
    lda sram_crc_hi,x
    eor tmp0+i
    sta tmp0+i
    iny
  .endrepeat
  cpy #90
  bcc @byte
  jsr pool_crc_offset
  lda tmp0
  sta (exp_ui_ptr),y
  iny
  lda tmp1
  sta (exp_ui_ptr),y
  lda sram_active_version
  cmp #POOL_VER
  bcs @done
  inc tmp2
  lda tmp2
  cmp #19
  bcc @next
@done:
  rts

pool_crc_offset:
  lda tmp2
  asl
  adc #20
  tay
  rts

; Boot only. The shared-profile validator has finished with $0400
; and $0500. Keep its possible repair at $0700 intact.
pool_check:
  ldx v10_side
  jsr pool4::dir
  ldy #19
  lda #0
:
  sta v10_page,y
  dey
  bpl :-
  ldy #19
@map:
  lda (exp_ui_ptr),y
  cmp #20
  bcs @invalid
  tax
  lda v10_page,x
  bne @invalid
  inc v10_page,x
  dey
  bpl @map
  ldx #0
  ldy #90
:
  lda (exp_ui_ptr),y
  sta v10_diff,x
  inx
  iny
  cpx #90
  bcc :-
  lda #$ff
  sta tmp3
  lda #0
@file:
  sta tmp2
  tay
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  lda #$ff
  sta tmp0
  sta tmp1
  ldy #0
@byte:
  lda (ptr),y
  eor v10_diff,y
  sta v10_diff,y
  lda (ptr),y
  jsr v10_crc
  iny
  cpy #90
  bcc @byte
  jsr pool_match
  beq @next
  bit tmp3
  bpl @invalid
  lda tmp2
  sta tmp3
@next:
  inc tmp2
  lda tmp2
  cmp #19
  bcc @file
  ldy tmp3
  bpl @repair
  ldy #89
:
  lda v10_diff,y
  bne @invalid
  dey
  bpl :-
  sec
  rts
@invalid:
  clc
  rts
@repair:
  sty tmp2
  lda (exp_ui_ptr),y
  tax
  jsr pool4::file
  lda #$ff
  sta tmp0
  sta tmp1
  ldy #0
:
  lda (ptr),y
  eor v10_diff,y
  sta v10_page,y
  jsr v10_crc
  iny
  cpy #90
  bcc :-
  jsr pool_match
  bne @invalid
  ldy #89
:
  lda v10_page,y
  sta (ptr),y
  dey
  bpl :-
  sec
  rts
pool_match:
  jsr pool_crc_offset
  lda (exp_ui_ptr),y
  cmp tmp0
  bne :+
  iny
  lda (exp_ui_ptr),y
  cmp tmp1
:
  rts
