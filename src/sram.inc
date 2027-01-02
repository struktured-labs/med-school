; =====================================================================
;  8 KB Battery-Backed SRAM Driver ($6000-$7FFF)
;  Layout (puzzle-and-scoring-design.md Section 7.2 & 7.3):
;    Versions 1–9 have independent payloads. In v10 the two headers
;    remain in place, but both generations use the A payload with
;    separate journals, parity and extensions. See sram_journal.inc.
;    $6000-$6BFF (3,072 B): Persistent save slot A
;    $6C00-$77FF (3,072 B): Persistent save slot B
;    $7800-$784F: Volatile driver and mode state
;    $7850-$78A7 and $78A8-$78FF: Big Finish records (v9+)
;    $7900-$7AFF: Slot A extension (v2+)
;    $7B00-$7CFF: Slot B extension (v2+)
;    $7D00-$7D3F and $7E00-$7E3F: Triage grades and times (v8+)
;    $7D40-$7D9F and $7E40-$7E9F: Slot A/B Late Turn records (v7+)
;    $7DA0-$7DFF and $7EA0-$7EFF: Slot A/B Long Reach records (v6+)
;    $7F00-$7F7F and $7F80-$7FFF: Slot A/B extra records (v3 and later)
;
;  16-byte Slot Header (+$00..+$0F):
;    +$00..+$03: Magic "MSAV" ($4D $53 $41 $56)
;    +$04:       Format version (1–10)
;    +$05:       Flags (0)
;    +$06..+$07: Generation counter (16-bit LE, wrap-safe comparison)
;    +$08..+$09: Payload length (16-bit LE = $0BF0 v1 or $0DF0 v2 or $0E70 v3–v5 or $0ED0 v6 or $0F30 v7 or $0F70 v8 or $0FC8 v9 or $14E0 v10)
;    +$0A..+$0B: CRC-16/CCITT-FALSE (poly $1021, init $FFFF)
;                over header +$00..+$09 and payload +$10..+$BFF,
;                followed in v2+ by the same slot's two extension pages
;                then in v3+ by 128 bytes, then 96 in v6, 192 in v7 or 256 in v8, plus 88 in v9
;    +$0C..+$0F: Commit marker "OK!" + $00 ($4F $4B $21 $00), written LAST
; =====================================================================

SRAM_SLOT_A      = $6000
SRAM_SLOT_B      = $6C00
SRAM_WORK        = $7800
SRAM_SLOT_SIZE   = $0C00       ; 3,072 bytes
SRAM_HDR_SIZE    = $0010       ; 16 bytes
SRAM_PAYLOAD_LEN = $0BF0       ; 3,056 bytes (+$10..+$BFF)
SRAM_VERSION     = 1
SRAM_EXT_VERSION = 2
SRAM_MORE_VERSION = 3
SRAM_COMPACT = 4
SRAM_FLIP = 5
SRAM_SPAN = 6
SRAM_TURN = 7
SRAM_TRIAGE = 8
SRAM_SWEEP = 9
SRAM_SWEEP_A = $7850
SRAM_SWEEP_SIZE = 88
SRAM_SWEEP_B = SRAM_SWEEP_A+SRAM_SWEEP_SIZE
.assert SRAM_SWEEP_B+SRAM_SWEEP_SIZE = $7900, error, "sweep records"
SRAM_TRIAGE_A = $7D00
SRAM_TRIAGE_B = $7E00
SRAM_TURN_A = $7D40
SRAM_TURN_B = $7E40
SRAM_TURN_SIZE = 96
SRAM_SPAN_A = $7DA0
SRAM_SPAN_B = $7EA0
SRAM_SPAN_SIZE = 96
SRAM_MORE_A = $7F00
SRAM_MORE_B = $7F80
SRAM_MORE_SIZE = 128
SRAM_EXT_A       = $7900
SRAM_EXT_B       = $7B00
SRAM_EXT_SIZE    = $200
SRAM_DST_ZP      = $FD         ; [2] ZP copy dst (shares $FD/$FE with pc_ptr; never overlaps)

; Volatile SRAM driver state in $7800-$780F ($7810-$78FF used by modes)
sram_status      = $7800       ; bit7=present, bit2=inited, bit1=B valid, bit0=A valid
sram_active      = $7801       ; 0 = Slot A active, 1 = Slot B active
sram_gen         = $7802       ; [2] active generation counter (LE)
sram_target_version = $7804 ; inherited at begin, promoted only by extension writes
sram_active_version = $7805
sram_valid_a     = $7808       ; 0 or 1
sram_valid_b     = $7809       ; 0 or 1
sram_slot_ptr    = $780A       ; [2] active slot base ($6000 or $6C00)
sram_target      = $780C       ; inactive slot being written (0 or 1)
sram_target_ptr  = $780D       ; [2] target slot base ($6000 or $6C00)

.segment "BANK4"

; A = slot 0 or 1. Return its address in ptr and A:X (high:low).
.assert <SRAM_SLOT_A = 0 .and <SRAM_SLOT_B = 0, error, "unaligned save slots"
sram_set_ptr_slot:
  tay
  ldx #0
  stx ptr
  lda @pages,y
  sta ptr+1
  rts
@pages: .byte >SRAM_SLOT_A, >SRAM_SLOT_B

sram_compute_slot_crc:
sram_hash:
  lda ptr+1
  pha
  lda #$FF
  sta tmp0                 ; crc_lo
  sta tmp1                 ; crc_hi
  ; Header bytes +$00..+$09 (10 bytes)
  ldy #0
@hdr:
  lda (ptr),y
  eor tmp1
  tax
  lda tmp0
  eor sram_crc_hi,x
  sta tmp1
  lda sram_crc_lo,x
  sta tmp0
  iny
  cpy #10
  bne @hdr
  ; Skip the slot header. INY wraps to zero for every full page.
  ldy #SRAM_HDR_SIZE
  lda #>SRAM_SLOT_SIZE
  sta tmp2
  jsr @pages
  pla
  sta ptr+1
  ldy #4
  lda (ptr),y
  cmp #SRAM_EXT_VERSION
  bcc @done
  lda ptr+1
  pha
  ldx #0
  cmp #>SRAM_SLOT_A
  beq :+
  inx
:
  lda sram_ext_pages,x
  sta ptr+1
  ldy #0
  lda #>SRAM_EXT_SIZE
  sta tmp2
  jsr @pages
  pla
  sta ptr+1
  ldy #4
  lda (ptr),y
  cmp #SRAM_MORE_VERSION
  bcc @done
  ; Start Y at $80 so the page walker stops after 128 bytes.
  lda ptr+1
  pha
  cmp #>SRAM_SLOT_A
  beq :+
  lda #>(SRAM_MORE_B-$80)
  bne @more
:
  lda #<(SRAM_MORE_A-$80)
  sta ptr
  lda #>(SRAM_MORE_A-$80)
@more:
  sta ptr+1
  lda #1
  sta tmp2
  ldy #$80
  jsr @pages
  lda #0
  sta ptr
  pla
  sta ptr+1
  ldy #4
  lda (ptr),y
  cmp #SRAM_SPAN
  bcc @done
  ; v7 authenticates the contiguous $40..$FF tail. v6 starts at $A0.
  ldy #<SRAM_SPAN_A
  cmp #SRAM_TURN
  bcc :+
  ldy #<SRAM_TURN_A
  cmp #SRAM_TRIAGE
  bcc :+
  ldy #0
:
  lda ptr+1
  pha
  cmp #>SRAM_SLOT_B
  lda #>SRAM_SPAN_A
  adc #0
  sta ptr+1
  lda #1
  sta tmp2
  jsr @pages
  pla
  sta ptr+1
  ldy #4
  lda (ptr),y
  cmp #SRAM_SWEEP
  bcc @done
  jsr @sweep
@done:
  ldy #$0A
  rts
@sweep:
  ; The page walker ends on Y wrap. Bias each base back by 168.
  lda ptr+1
  pha
  ldx #<(SRAM_SWEEP_A-168)
  cmp #>SRAM_SLOT_B
  bcc :+
  ldx #<(SRAM_SWEEP_B-168)
:
  stx ptr
  lda #>(SRAM_SWEEP_A-168)
  adc #0
  sta ptr+1
  ldy #168
  lda #1
  sta tmp2
  jsr @pages
  lda #0
  sta ptr
  pla
  sta ptr+1
  rts
@pages:
  ; Keep the high byte in A. Alternate low-byte storage so each
  ; pair ends with the low byte back in tmp0, including at page wrap.
  .assert tmp1 = tmp0 + 1, error, "CRC needs consecutive temporaries"
  .assert SRAM_HDR_SIZE .mod 8 = 0, error, "CRC needs aligned groups"
  lda tmp1
@pl:
  ; Eight bytes per branch keep first-attempt bookmarks within the
  ; launch budget even when input lands early in the picker redraw.
  .repeat 8, i
    eor (ptr),y
    tax
    lda sram_crc_lo,x
    sta tmp1-(i .mod 2)
    lda sram_crc_hi,x
    eor tmp0+(i .mod 2)
    iny
  .endrepeat
  bne @pl
  inc ptr+1
  dec tmp2
  bne @pl
  sta tmp1
  rts
sram_ext_pages: .byte >SRAM_EXT_A, >SRAM_EXT_B

.segment "BANK4"

; Validate slot in A (0=A, 1=B). Returns C=1 if valid, C=0 if invalid.
sram_len_lo: .lobytes SRAM_PAYLOAD_LEN,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+SRAM_SPAN_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+SRAM_SPAN_SIZE+SRAM_TURN_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+256,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+256+SRAM_SWEEP_SIZE
sram_len_hi: .hibytes SRAM_PAYLOAD_LEN,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+SRAM_SPAN_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+SRAM_SPAN_SIZE+SRAM_TURN_SIZE,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+256,SRAM_PAYLOAD_LEN+SRAM_EXT_SIZE+SRAM_MORE_SIZE+256+SRAM_SWEEP_SIZE
sram_validate_slot:
  jsr sram_set_ptr_slot
  ; Match magic and version. Flags remain covered by the CRC.
  ldy #0
@mag:
  lda (ptr),y
  cmp sram_magic,y
  bne @bad
  iny
  cpy #4
  bne @mag
  lda (ptr),y
  tax
  beq @bad
  cpx #SRAM_SWEEP+1
  bcs @bad
  ldy #8
  lda (ptr),y
  cmp sram_len_lo-1,x
  bne @bad
  iny
  lda (ptr),y
  cmp sram_len_hi-1,x
  bne @bad
  ; Check commit marker "OK!\0" (+$0C..+$0F)
  ldy #$0C
  ; Index the tag with the same header offset.
@com:
  lda (ptr),y
  cmp sram_commit_tag-$0C,y
  bne @bad
  iny
  cpy #SRAM_HDR_SIZE
  bne @com
  ; Verify CRC-16/CCITT-FALSE
  jsr sram_compute_slot_crc
  lda (ptr),y
  cmp tmp0
  bne @bad
  iny
  lda (ptr),y
  cmp tmp1
  bne @bad
  sec
  rts
@bad:
  clc
  rts

; Zero payload (+$10..+$BFF) of slot in A (0=A, 1=B)
sram_zero_slot_payload:
  jsr sram_set_ptr_slot
  lda #0
  ; Skip the slot header. INY wraps to zero for every full page.
  ldy #SRAM_HDR_SIZE
  ldx #>SRAM_SLOT_SIZE
@pl:
  sta (ptr),y
  iny
  bne @pl
  inc ptr+1
  dex
  bne @pl
  rts

; Copy active slot payload (+$10..+$BFF) to inactive slot (sram_target).
sram_copy_active_to_target:
sram_clone:
  lda sram_active
  jsr sram_set_ptr_slot
  lda #0
  sta SRAM_DST_ZP
  lda sram_target_ptr+1
  sta SRAM_DST_ZP+1
  ; Skip the slot header. INY wraps to zero for every full page.
  ldy #SRAM_HDR_SIZE
  ldx #>SRAM_SLOT_SIZE
  jsr @copy
  ldx sram_active
  lda sram_slot_ptr+1
  sta ptr+1
  ldy #4
  lda (ptr),y
  sta sram_target_version
  cmp #SRAM_EXT_VERSION
  bcs :+
  jmp @done
:
  cmp #SRAM_MORE_VERSION
  bcc @ext
  cmp #SRAM_SWEEP
  bcc :+
  jsr sram_copy_sweep
  lda #SRAM_SWEEP
:
  cmp #SRAM_SPAN
  bcc @more
  ldy #<SRAM_SPAN_A
  cmp #SRAM_TURN
  bcc :+
  ldy #<SRAM_TURN_A
  cmp #SRAM_TRIAGE
  bcc :+
  ldy #0
:
  cpx #0
  bne @right
@left:
  lda SRAM_SPAN_A & $FF00,y
  sta SRAM_SPAN_B & $FF00,y
  iny
  bne @left
  beq @more
@right:
  lda SRAM_SPAN_B & $FF00,y
  sta SRAM_SPAN_A & $FF00,y
  iny
  bne @right
@more:
  ldy #127
  cpx #0
  bne @from_b
@from_a:
  lda SRAM_MORE_A,y
  sta SRAM_MORE_B,y
  dey
  bpl @from_a
  bmi @ext
@from_b:
  lda SRAM_MORE_B,y
  sta SRAM_MORE_A,y
  dey
  bpl @from_b
@ext:
  lda sram_ext_pages,x
  sta ptr+1
  ldx sram_target
  lda sram_ext_pages,x
  sta SRAM_DST_ZP+1
  ldy #0
  ldx #>SRAM_EXT_SIZE
@copy:
  ; A launch bookmark shares its frame budget with the board load.
  ; Copy eight bytes per branch. No group crosses the end of a page.
  .assert SRAM_HDR_SIZE .mod 8 = 0, error, "unaligned save payload"
@pl:
  .repeat 8
    lda (ptr),y
    sta (SRAM_DST_ZP),y
    iny
  .endrepeat
  bne @pl
  inc ptr+1
  inc SRAM_DST_ZP+1
  dex
  bne @pl
@done:
  rts

; Promote only the inactive slot on its first new record. A version
; 1 file must also initialize the two earlier extension pages.
; The older format uses bit 7 for solved and bits 0..2 for grade.
; Valid completed grades occupy 1..6. Reserve 7 for a historic clear
; without a grade. Bits 3..6 still belong to earlier expansion cases.
; Only migrate the inactive copy, before editing the first new case.
sram_compact_target:
  jsr sram_more_target
  lda sram_target_version
  cmp #SRAM_COMPACT
  bcs @ready
  lda #<SV_PUZ_BASE
  sta ptr
  lda sram_target_ptr+1
  sta ptr+1
  jsr @pack
  lda sram_target_ptr+1
  clc
  adc #STILL_PAGE
  sta ptr+1
  jsr @pack
  ldx sram_target
  lda @extra,x
  sta ptr
  lda #>SRAM_MORE_A
  sta ptr+1
  lda #0
  ldy #90
@clear:
  sta (ptr),y
  iny
  bpl @clear
  lda #SRAM_COMPACT
  sta sram_target_version
@ready:
  rts
@extra: .lobytes SRAM_MORE_A,SRAM_MORE_B
@pack:
  ldy #0
@next:
  lda (ptr),y
  bmi @solved
  and #$78
  jmp @store
@solved:
  and #7
  beq @ungraded
  lda (ptr),y
  and #$7f
  bpl @store
@ungraded:
  lda (ptr),y
  and #$78
  ora #7
@store:
  sta (ptr),y
  iny
  cpy #PUZ_COUNT
  bcc @next
  rts

; Convert the inactive slot only. Cases 591–594 used to occupy the
; last sixteen contiguous clock bytes. Move them before clearing the
; grade table for 595–612. Never access the other slot's extension.
sram_flip_target:
  jsr sram_compact_target
  lda sram_target_version
  cmp #SRAM_FLIP
  bcc :+
  rts
:
  ldx sram_target
  lda @extra,x
  sta ptr
  lda #>SRAM_MORE_A
  sta ptr+1
  ; Preserve 591 and 592 in the eight bytes after the T6 tag.
  lda sram_target_ptr+1
  sta SRAM_DST_ZP+1
  lda #$78
  sta SRAM_DST_ZP
  ldy #3
@times:
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  dey
  bpl @times
  lda #$7c-8
  sta SRAM_DST_ZP
  ldy #11
@still:
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  dey
  cpy #8
  bcs @still
  ; 593 uses classic sign bits 224..239 after the Three Ways clocks.
  lda #SV_PUZ_BASE+224-256
  sta SRAM_DST_ZP
  inc SRAM_DST_ZP+1
  ldy #4
  jsr @bits
  lda SRAM_DST_ZP+1
  clc
  adc #STILL_PAGE
  sta SRAM_DST_ZP+1
  ldy #12
  jsr @bits
  ; Last pair of bytes in the 512-byte extension and the 128-byte page.
  lda sram_ext_pages,x
  sta SRAM_DST_ZP+1
  lda #248
  sta SRAM_DST_ZP
  inc SRAM_DST_ZP+1
  ldy #6
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  iny
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  ldy #14
  lda (ptr),y
  ldy #18
  sta (ptr),y
  ldy #15
  lda (ptr),y
  ldy #19
  sta (ptr),y
  ldy #17
  lda #0
@clear:
  sta (ptr),y
  dey
  bpl @clear

  ; Recode the solved flags in the remaining expansion grades.
  ; Seven preserves a historic clear with no grade.
  lda sram_target_ptr+1
  jsr @early
  lda sram_target_ptr+1
  clc
  adc #STILL_PAGE
  jsr @early
  lda #<LATE_GRADES
  sta ptr
  lda sram_target_ptr+1
  clc
  adc #>LATE_GRADES
  sta ptr+1
  ldy #35
  jsr @both
  ldx sram_target
  lda sram_ext_pages,x
  sta ptr+1
  lda #0
  sta ptr
  ldy #101
  jsr @pair
  ldx sram_target
  lda @extra,x
  sec
  sbc #108
  sta ptr
  lda #>SRAM_MORE_A
  sta ptr+1
  ldy #17
  jsr @pair
  ldy #107
@last:
  lda (ptr),y
  tax
  lda @two,x
  sta (ptr),y
  dey
  cpy #90
  bcs @last
  lda #SRAM_FLIP
  sta sram_target_version
  rts
@extra: .byte 108,236
@bits:
  lda (ptr),y
  pha
  iny
  lda (ptr),y
  sta exp_tmp3
  pla
  sta exp_tmp2
  ldy #0
@next:
  asl exp_tmp3
  rol exp_tmp2
  lda (SRAM_DST_ZP),y
  and #$7f
  bcc :+
  ora #$80
:
  sta (SRAM_DST_ZP),y
  iny
  cpy #16
  bcc @next
  rts
@early:
  sta ptr+1
  lda #SV_PUZ_BASE
  sta ptr
  ldy #17
  jsr @middle
  lda #SV_PUZ_BASE+90-256
  inc ptr+1
  sta ptr
  ldy #17
  jsr @middle
  lda #SV_PUZ_BASE+180-256
  sta ptr
  ldy #71
  jsr @middle
  lda ptr+1
  sec
  sbc sram_target_ptr+1
  cmp #2
  lda #3
  bcc :+
  lda #7
:
  clc
  adc sram_target_ptr+1
  sta ptr+1
  lda #FIELD_GRADE
  sta ptr
  ldy #17
@both:
  lda (ptr),y
  tax
  lda @first,x
  sta (ptr),y
  dey
  bpl @both
  rts
@middle:
  lda (ptr),y
  tax
  lda @shared,x
  sta (ptr),y
  dey
  bpl @middle
  rts
@pair:
  lda (ptr),y
  tax
  lda @two,x
  sta (ptr),y
  dey
  bpl @pair
  rts

  ; The first two files share each byte with another grade. A classic
  ; byte keeps its clock flag and low grade. Later files share a pair
  ; of nibbles between settings. Each table clears only solved flags.
  .repeat 3,kind
    .if kind = 0
@first:
    .elseif kind = 1
@shared:
    .else
@two:
    .endif
    .repeat 256,i
      .if kind = 0
        .byte ((i & 7) + 7*((i & $87) = $80)) | ((i & $38) + 56*((i & $78) = $40))
      .elseif kind = 1
        .byte (i & $bf) + 56*((i & $78) = $40)
      .else
        .byte (i & $77) + 7*((i & $f) = 8) + 112*((i & $f0) = $80)
      .endif
    .endrepeat
  .endrepeat

sram_span_target:
  jsr sram_flip_target
  lda sram_target_version
  cmp #SRAM_SPAN
  bcs @done
  lda #SRAM_SPAN
  sta sram_target_version
  ldx sram_target
  lda #0
  ldy #SRAM_SPAN_SIZE-1
  cpx #0
  bne @right
@left:
  sta SRAM_SPAN_A,y
  dey
  bpl @left
  rts
@right:
  sta SRAM_SPAN_B,y
  dey
  bpl @right
@done:
  rts

sram_turn_target:
  jsr sram_span_target
  lda sram_target_version
  cmp #SRAM_TURN
  bcs @done
  lda #SRAM_TURN
  sta sram_target_version
  ldx sram_target
  lda #0
  ldy #SRAM_TURN_SIZE-1
  cpx #0
  bne @right
@left:
  sta SRAM_TURN_A,y
  dey
  bpl @left
  rts
@right:
  sta SRAM_TURN_B,y
  dey
  bpl @right
@done:
  rts

; The 64 new bytes, both v6/v7 padding areas and one bit per grade
; in each setting of the three prior files belong to Triage.
sram_triage_target:
  jsr sram_turn_target
  lda sram_target_version
  cmp #SRAM_TRIAGE
  bcs @done
  lda #SRAM_TRIAGE
  sta sram_target_version
  ldx sram_target
  lda #0
  sta ptr
  lda #>SRAM_TRIAGE_A
  clc
  adc sram_target
  sta ptr+1
  lda #0
  ldy #63
@clear:
  sta (ptr),y
  dey
  bpl @clear
  ldy #250
@pad:
  sta (ptr),y
  iny
  bne @pad
  ldy #154
:
  sta (ptr),y
  iny
  cpy #160
  bcc :-
  ldy #15
@mark:
  lda SRAM_TURN_A,y
  cpx #0
  bne @right
  and #$77
  sta SRAM_TURN_A,y
  lda SRAM_SPAN_A,y
  and #$77
  sta SRAM_SPAN_A,y
  lda SRAM_MORE_A+108,y
  and #$77
  sta SRAM_MORE_A+108,y
  jmp @next
@right:
  lda SRAM_TURN_B,y
  and #$77
  sta SRAM_TURN_B,y
  lda SRAM_SPAN_B,y
  and #$77
  sta SRAM_SPAN_B,y
  lda SRAM_MORE_B+108,y
  and #$77
  sta SRAM_MORE_B+108,y
@next:
  dey
  bpl @mark
@done:
  rts

sram_copy_sweep:
  ldy #SRAM_SWEEP_SIZE-1
  cpx #0
  bne @b
@a:
  lda SRAM_SWEEP_A,y
  sta SRAM_SWEEP_B,y
  dey
  bpl @a
  rts
@b:
  lda SRAM_SWEEP_B,y
  sta SRAM_SWEEP_A,y
  dey
  bpl @b
  rts

sram_sweep_target:
  jsr sram_triage_target
  lda sram_target_version
  cmp #SRAM_SWEEP
  bcs @done
  lda #SRAM_SWEEP
  sta sram_target_version
  ldy #SRAM_SWEEP_SIZE-1
  lda #0
  ldx sram_target
  bne @b
  sta SRAM_TRIAGE_A+254
  sta SRAM_TRIAGE_A+255
@a:
  sta SRAM_SWEEP_A,y
  dey
  bpl @a
  rts
@b:
  sta SRAM_TRIAGE_B+254
  sta SRAM_TRIAGE_B+255
:
  sta SRAM_SWEEP_B,y
  dey
  bpl :-
@done:
  rts

sram_prepare_record:
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc sram_extend_target
  lda exp_puz_idx
  cmp #SWEEP_FIRST
  bcc :+
  jmp sram_sweep_target
:
  cmp #TRIAGE_FIRST
  bcc :+
  jmp sram_triage_target
:
  cmp #TURN_FIRST
  bcc :+
  jmp sram_turn_target
:
  cmp #SPAN_FIRST
  bcc :+
  jmp sram_span_target
:
  cmp #FLIP_FIRST
  bcc :+
  jmp sram_flip_target
:
  cmp #THREE_FIRST
  bcc :+
  jmp sram_compact_target
:
  cmp #MORE_FIRST
  bcc sram_extend_target
sram_more_target:
  jsr sram_extend_target
  lda sram_target_version
  cmp #SRAM_MORE_VERSION
  bcs @ready
  ldx sram_target
  lda #0
  ldy #127
  cpx #0
  bne @b
@a:
  sta SRAM_MORE_A,y
  dey
  bpl @a
  bmi @mark
@b:
  sta SRAM_MORE_B,y
  dey
  bpl @b
@mark:
  lda #SRAM_MORE_VERSION
  sta sram_target_version
@ready:
  rts

; Bank 4 writers call after begin, before the first extension edit.
; Never trust the old scratch contents. The active v1 slot remains
; valid until commit, including if power fails during this clear.
; Returns the start of the private target extension in ptr.
sram_extend_target:
  ldx sram_target
  lda sram_ext_pages,x
  sta ptr+1
  ldy #0
  sty ptr
  lda sram_target_version
  cmp #SRAM_EXT_VERSION
  bcs @ready
  lda #0
  ldx #>SRAM_EXT_SIZE
@clear:
  sta (ptr),y
  iny
  bne @clear
  inc ptr+1
  dex
  bne @clear
  lda #SRAM_EXT_VERSION
  sta sram_target_version
  jmp sram_extend_target
@ready:
  rts

.segment "BANK4"
; Write header (+$00..+$09), compute & store CRC (+$0A..+$0B), and write commit marker (+$0C..+$0F) LAST.
; Input: A = slot (0=A, 1=B), sram_gen = generation to write.
sram_finalize_slot:
  jsr sram_set_ptr_slot
  ldy #0
@mag:
  lda sram_magic,y
  sta (ptr),y
  iny
  cpy #4
  bne @mag
  lda sram_target_version
  sta (ptr),y
  iny
  lda #0
  sta (ptr),y
  iny
  lda sram_gen
  sta (ptr),y              ; +$06
  iny
  lda sram_gen+1
  sta (ptr),y              ; +$07
  iny
  ldx sram_target_version
  lda sram_len_lo-1,x
  sta (ptr),y              ; +$08
  iny
  lda sram_len_hi-1,x
  sta (ptr),y              ; +$09
  jsr sram_compute_slot_crc
  lda tmp0
  sta (ptr),y
  iny
  lda tmp1
  sta (ptr),y
  ; Write commit marker LAST (+$0C..+$0F)
  ldy #$0C
@com:
  lda sram_commit_tag-$0C,y
  sta (ptr),y
  iny
  cpy #SRAM_HDR_SIZE
  bne @com
  rts

; Set sram_slot_ptr from sram_active and read sram_gen from active header
sram_load_active_meta:
  lda sram_active
  jsr sram_set_ptr_slot
  stx sram_slot_ptr
  sta sram_slot_ptr+1
  ldy #4
  lda (ptr),y
  sta sram_active_version
  ldy #6
  lda (ptr),y
  sta sram_gen
  iny
  lda (ptr),y
  sta sram_gen+1
  rts

; Boot-time SRAM probe, validation, and auto-init.
; Never clears valid cartridge RAM on reset!
sram_boot_bank:
  lda #$A5
  sta sram_status
  lda sram_status
  cmp #$A5
  beq @p1
  jmp @no_sram
@p1:
  lda #$5A
  sta sram_status
  lda sram_status
  cmp #$5A
  beq @p2
  jmp @no_sram
@p2:
  lda #0
  ldx #$0F
@clr:
  sta SRAM_WORK,x
  dex
  bpl @clr
  jsr v10_detect
  bcc :+
  rts
:
  lda #0
  jsr sram_validate_slot
  lda #0
  rol a
  sta sram_valid_a
  lda #1
  jsr sram_validate_slot
  lda #0
  rol a
  sta sram_valid_b
  lda sram_valid_a
  beq @a_bad
  lda sram_valid_b
  beq @use_a
  ; Both valid: wrap-safe 16-bit comparison (genA - genB)
  sec
  lda SRAM_SLOT_A+6
  sbc SRAM_SLOT_B+6
  lda SRAM_SLOT_A+7
  sbc SRAM_SLOT_B+7
  bpl @use_a
@use_b:
  lda #1
  sta sram_active
  jmp @ready
@a_bad:
  lda sram_valid_b
  bne @use_b
  ; If both generations of a shared profile are beyond repair, leave
  ; the battery untouched for manual recovery. Play without saving.
  ldx #4
:
  lda SRAM_SLOT_A,x
  cmp v10_head,x
  bne @check_b
  dex
  bpl :-
  bmi @no_sram
@check_b:
  ldx #4
:
  lda SRAM_SLOT_B,x
  cmp v10_head,x
  bne @blank
  dex
  bpl :-
  bmi @no_sram
@blank:
  ; Neither valid: initialize both slots with gen = 1 (compute CRC once, mirror header to Slot B)
  lda #0
  jsr sram_zero_slot_payload
  lda #1
  jsr sram_zero_slot_payload
  lda #1
  sta sram_gen
  sta sram_target_version
  lda #0
  sta sram_gen+1
  lda #0
  jsr sram_finalize_slot
  ldx #0
@cp_hdr:
  lda SRAM_SLOT_A,x
  sta SRAM_SLOT_B,x
  inx
  cpx #16
  bne @cp_hdr
  lda #0
  sta sram_active
  lda #$84                 ; present + auto-initialized
  sta sram_status
  jmp sram_load_active_meta
@use_a:
  lda #0
  sta sram_active
@ready:
  jsr sram_load_active_meta
  lda sram_valid_b
  asl a
  ora sram_valid_a
  ora #$80
  sta sram_status
  rts
@no_sram:
  lda #0
  sta sram_status
  rts

; Begin atomic save: invalidate inactive slot commit marker, copy active payload -> inactive slot.
sram_begin_save_bank:
  lda sram_status
  bpl @ret
  lda sram_active_version
  cmp #10
  bcc :+
  sta sram_target_version
  jsr v10_begin
  lda #0
  sta sram_target_ptr
  lda #$60
  sta sram_target_ptr+1
  rts
:
  lda sram_active
  eor #1
  sta sram_target
  jsr sram_set_ptr_slot
  stx sram_target_ptr
  sta sram_target_ptr+1
  ; Invalidate the entire target marker before copying any payload.
  lda #0
  ldy #$0C
@invalidate:
  sta (ptr),y
  iny
  cpy #SRAM_HDR_SIZE
  bne @invalidate
  jmp sram_copy_active_to_target
@ret:
  rts

; Finish atomic save: increment generation, write header + CRC + commit marker LAST, flip sram_active.
sram_commit_save_bank:
  lda sram_status
  bpl @ret
  lda sram_target_version
  cmp #10
  bcc :+
  jmp v10_publish
:
  inc sram_gen
  bne @nc
  inc sram_gen+1
@nc:
  lda sram_target
  jsr sram_finalize_slot
  lda sram_target
  sta sram_active
  jmp sram_load_active_meta
@ret:
  rts

.segment "BANK4_RO"
sram_magic:      .byte "MSAV"
sram_commit_tag: .byte "OK!", $00
.segment "BANK4_RO"
; Keep both CCITT tables in ROM. No work page is needed during a save.
sram_crc_lo:
  .repeat 256,i
    .scope
      folded = i ^ (i >> 4)
      .byte .lobyte(folded ^ (folded << 5))
    .endscope
  .endrepeat
sram_crc_hi:
  .byte $00, $10, $20, $30, $40, $50, $60, $70, $81, $91, $A1, $B1, $C1, $D1, $E1, $F1
  .byte $12, $02, $32, $22, $52, $42, $72, $62, $93, $83, $B3, $A3, $D3, $C3, $F3, $E3
  .byte $24, $34, $04, $14, $64, $74, $44, $54, $A5, $B5, $85, $95, $E5, $F5, $C5, $D5
  .byte $36, $26, $16, $06, $76, $66, $56, $46, $B7, $A7, $97, $87, $F7, $E7, $D7, $C7
  .byte $48, $58, $68, $78, $08, $18, $28, $38, $C9, $D9, $E9, $F9, $89, $99, $A9, $B9
  .byte $5A, $4A, $7A, $6A, $1A, $0A, $3A, $2A, $DB, $CB, $FB, $EB, $9B, $8B, $BB, $AB
  .byte $6C, $7C, $4C, $5C, $2C, $3C, $0C, $1C, $ED, $FD, $CD, $DD, $AD, $BD, $8D, $9D
  .byte $7E, $6E, $5E, $4E, $3E, $2E, $1E, $0E, $FF, $EF, $DF, $CF, $BF, $AF, $9F, $8F
  .byte $91, $81, $B1, $A1, $D1, $C1, $F1, $E1, $10, $00, $30, $20, $50, $40, $70, $60
  .byte $83, $93, $A3, $B3, $C3, $D3, $E3, $F3, $02, $12, $22, $32, $42, $52, $62, $72
  .byte $B5, $A5, $95, $85, $F5, $E5, $D5, $C5, $34, $24, $14, $04, $74, $64, $54, $44
  .byte $A7, $B7, $87, $97, $E7, $F7, $C7, $D7, $26, $36, $06, $16, $66, $76, $46, $56
  .byte $D9, $C9, $F9, $E9, $99, $89, $B9, $A9, $58, $48, $78, $68, $18, $08, $38, $28
  .byte $CB, $DB, $EB, $FB, $8B, $9B, $AB, $BB, $4A, $5A, $6A, $7A, $0A, $1A, $2A, $3A
  .byte $FD, $ED, $DD, $CD, $BD, $AD, $9D, $8D, $7C, $6C, $5C, $4C, $3C, $2C, $1C, $0C
  .byte $EF, $FF, $CF, $DF, $AF, $BF, $8F, $9F, $6E, $7E, $4E, $5E, $2E, $3E, $0E, $1E

.segment "CODE"
sram_boot:
  lda mmc1_bank
  pha
  lda #4
  jsr mmc1_set_bank
  jsr sram_boot_bank
  pla
  jmp mmc1_set_bank
.segment "CODE"
sram_begin_save:
  lda mmc1_bank
  pha
  lda #4
  jsr mmc1_set_bank
  jsr sram_begin_save_bank
  pla
  jmp mmc1_set_bank
.segment "CODE"
sram_commit_save:
  lda mmc1_bank
  pha
  lda #4
  jsr mmc1_set_bank
  jsr sram_commit_save_bank
  pla
  jmp mmc1_set_bank

.include "sram_journal.inc"
