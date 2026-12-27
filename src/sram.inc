; =====================================================================
;  8 KB Battery-Backed SRAM Driver ($6000-$7FFF)
;  Layout (puzzle-and-scoring-design.md Section 7.2 & 7.3):
;    $6000-$6BFF (3,072 B): Persistent save slot A
;    $6C00-$77FF (3,072 B): Persistent save slot B
;    $7800-$7FFF (2,048 B): Volatile working state
;
;  16-byte Slot Header (+$00..+$0F):
;    +$00..+$03: Magic "MSAV" ($4D $53 $41 $56)
;    +$04:       Format version (1)
;    +$05:       Flags (0)
;    +$06..+$07: Generation counter (16-bit LE, wrap-safe comparison)
;    +$08..+$09: Payload length (16-bit LE = $0BF0 = 3,056 bytes)
;    +$0A..+$0B: CRC-16/CCITT-FALSE (poly $1021, init $FFFF)
;                over header +$00..+$09 and payload +$10..+$BFF
;    +$0C..+$0F: Commit marker "OK!" + $00 ($4F $4B $21 $00), written LAST
; =====================================================================

SRAM_SLOT_A      = $6000
SRAM_SLOT_B      = $6C00
SRAM_WORK        = $7800
SRAM_SLOT_SIZE   = $0C00       ; 3,072 bytes
SRAM_HDR_SIZE    = $0010       ; 16 bytes
SRAM_PAYLOAD_LEN = $0BF0       ; 3,056 bytes (+$10..+$BFF)
SRAM_VERSION     = 1
SRAM_DST_ZP      = $FD         ; [2] ZP copy dst (shares $FD/$FE with pc_ptr; never overlaps)

; Volatile SRAM driver state in $7800-$780F ($7810-$7FFF free for modes/buffers)
sram_status      = $7800       ; bit7=present, bit2=inited, bit1=B valid, bit0=A valid
sram_active      = $7801       ; 0 = Slot A active, 1 = Slot B active
sram_gen         = $7802       ; [2] active generation counter (LE)
sram_crc         = $7804       ; [2] CRC-16/CCITT-FALSE accumulator (lo, hi)
sram_len         = $7806       ; [2] reserved
sram_valid_a     = $7808       ; 0 or 1
sram_valid_b     = $7809       ; 0 or 1
sram_slot_ptr    = $780A       ; [2] active slot base ($6000 or $6C00)
sram_target      = $780C       ; inactive slot being written (0 or 1)
sram_target_ptr  = $780D       ; [2] target slot base ($6000 or $6C00)

.segment "CODE"

; Set ptr = base address of slot A (0 -> $6000, 1 -> $6C00)
sram_set_ptr_slot:
  ldx #$00
  stx ptr
  cmp #0
  bne @b
  lda #>SRAM_SLOT_A
  sta ptr+1
  rts
@b:
  lda #>SRAM_SLOT_B
  sta ptr+1
  rts

; Feed one byte in A into CRC-16/CCITT-FALSE (sram_crc lo, sram_crc+1 hi).
; Clobbers A, X. Preserves Y.
sram_crc16_byte:
  eor sram_crc+1
  tax
  lda sram_crc
  eor sram_crc_hi,x
  sta sram_crc+1
  lda sram_crc_lo,x
  sta sram_crc
  rts

; Fast inlined CRC-16/CCITT-FALSE for slot in A (0=A, 1=B).
; Uses tmp0 (crc_lo) and tmp1 (crc_hi) in ZP (~31 cycles/byte, ~3.2 frames/slot).
; Result stored in sram_crc (lo) and sram_crc+1 (hi).
sram_compute_slot_crc:
  sta tmp2                 ; slot argument (A); tmp2 is free until the page loop sets it
  lda mmc1_bank            ; CRC tables live in bank 1 (fixed bank holds music data)
  pha
  lda #1
  jsr mmc1_set_bank
  lda tmp2
  jsr sram_set_ptr_slot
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
  ; Payload first page: +$10..+$FF ($F0 bytes)
  ldy #$10
@p0:
  lda (ptr),y
  eor tmp1
  tax
  lda tmp0
  eor sram_crc_hi,x
  sta tmp1
  lda sram_crc_lo,x
  sta tmp0
  iny
  bne @p0
  ; Remaining 11 full pages (+$100..+$BFF)
  inc ptr+1
  lda #11
  sta tmp2
@pg:
  ldy #0
@pl:
  lda (ptr),y
  eor tmp1
  tax
  lda tmp0
  eor sram_crc_hi,x
  sta tmp1
  lda sram_crc_lo,x
  sta tmp0
  iny
  bne @pl
  inc ptr+1
  dec tmp2
  bne @pg
  lda tmp0
  sta sram_crc
  lda tmp1
  sta sram_crc+1
  pla
  jmp mmc1_set_bank

; Validate slot in A (0=A, 1=B). Returns C=1 if valid, C=0 if invalid.
sram_validate_slot:
  sta tmp3
  jsr sram_set_ptr_slot
  ; Check magic "MSAV" (+$00..+$03)
  ldy #0
@mag:
  lda (ptr),y
  cmp sram_magic,y
  bne @bad
  iny
  cpy #4
  bne @mag
  ; Check version (+$04)
  lda (ptr),y              ; y = 4
  cmp #SRAM_VERSION
  bne @bad
  ; Check payload length (+$08..+$09) == $0BF0
  ldy #8
  lda (ptr),y
  cmp #<SRAM_PAYLOAD_LEN
  bne @bad
  iny
  lda (ptr),y
  cmp #>SRAM_PAYLOAD_LEN
  bne @bad
  ; Check commit marker "OK!\0" (+$0C..+$0F)
  ldy #$0C
  ldx #0
@com:
  lda (ptr),y
  cmp sram_commit_tag,x
  bne @bad
  iny
  inx
  cpx #4
  bne @com
  ; Verify CRC-16/CCITT-FALSE
  lda tmp3
  jsr sram_compute_slot_crc
  lda tmp3
  jsr sram_set_ptr_slot
  ldy #$0A
  lda (ptr),y
  cmp sram_crc
  bne @bad
  iny
  lda (ptr),y
  cmp sram_crc+1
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
  ldy #$10
@p0:
  sta (ptr),y
  iny
  bne @p0
  inc ptr+1
  ldx #11
@pg:
  ldy #0
@pl:
  sta (ptr),y
  iny
  bne @pl
  inc ptr+1
  dex
  bne @pg
  rts

; Copy active slot payload (+$10..+$BFF) to inactive slot (sram_target).
sram_copy_active_to_target:
  lda sram_active
  jsr sram_set_ptr_slot
  lda #0
  sta SRAM_DST_ZP
  lda sram_target_ptr+1
  sta SRAM_DST_ZP+1
  ldy #$10
@p0:
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  iny
  bne @p0
  inc ptr+1
  inc SRAM_DST_ZP+1
  ldx #11
@pg:
  ldy #0
@pl:
  lda (ptr),y
  sta (SRAM_DST_ZP),y
  iny
  bne @pl
  inc ptr+1
  inc SRAM_DST_ZP+1
  dex
  bne @pg
  rts

; Write header (+$00..+$09), compute & store CRC (+$0A..+$0B), and write commit marker (+$0C..+$0F) LAST.
; Input: A = slot (0=A, 1=B), sram_gen = generation to write.
sram_finalize_slot:
  sta tmp3
  jsr sram_set_ptr_slot
  ldy #0
@mag:
  lda sram_magic,y
  sta (ptr),y
  iny
  cpy #4
  bne @mag
  lda #SRAM_VERSION
  sta (ptr),y              ; +$04
  iny
  lda #0
  sta (ptr),y              ; +$05
  iny
  lda sram_gen
  sta (ptr),y              ; +$06
  iny
  lda sram_gen+1
  sta (ptr),y              ; +$07
  iny
  lda #<SRAM_PAYLOAD_LEN
  sta (ptr),y              ; +$08
  iny
  lda #>SRAM_PAYLOAD_LEN
  sta (ptr),y              ; +$09
  lda tmp3
  jsr sram_compute_slot_crc
  lda tmp3
  jsr sram_set_ptr_slot
  ldy #$0A
  lda sram_crc
  sta (ptr),y
  iny
  lda sram_crc+1
  sta (ptr),y
  ; Write commit marker LAST (+$0C..+$0F)
  ldy #$0C
  ldx #0
@com:
  lda sram_commit_tag,x
  sta (ptr),y
  iny
  inx
  cpx #4
  bne @com
  rts

; Set sram_slot_ptr from sram_active and read sram_gen from active header
sram_load_active_meta:
  lda #0
  sta sram_slot_ptr
  lda sram_active
  bne @b
  lda #>SRAM_SLOT_A
  jmp @st
@b:
  lda #>SRAM_SLOT_B
@st:
  sta sram_slot_ptr+1
  lda sram_active
  jsr sram_set_ptr_slot
  ldy #6
  lda (ptr),y
  sta sram_gen
  iny
  lda (ptr),y
  sta sram_gen+1
  rts

; Boot-time SRAM probe, validation, and auto-init.
; Never clears valid cartridge RAM on reset!
sram_boot:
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
  ; Neither valid: initialize both slots with gen = 1 (compute CRC once, mirror header to Slot B)
  lda #0
  jsr sram_zero_slot_payload
  lda #1
  jsr sram_zero_slot_payload
  lda #1
  sta sram_gen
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
sram_begin_save:
  lda sram_status
  bpl @ret
  lda sram_active
  eor #1
  sta sram_target
  lda #0
  sta sram_target_ptr
  lda sram_target
  bne @tb
  lda #>SRAM_SLOT_A
  jmp @tst
@tb:
  lda #>SRAM_SLOT_B
@tst:
  sta sram_target_ptr+1
  ; Invalidate target commit marker FIRST
  lda sram_target
  jsr sram_set_ptr_slot
  lda #0
  ldy #$0C
  sta (ptr),y
  iny
  sta (ptr),y
  iny
  sta (ptr),y
  iny
  sta (ptr),y
  jmp sram_copy_active_to_target
@ret:
  rts

; Finish atomic save: increment generation, write header + CRC + commit marker LAST, flip sram_active.
sram_commit_save:
  lda sram_status
  bpl @ret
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

sram_save_slot:
  jsr sram_begin_save
  jmp sram_commit_save

.segment "RODATA"
sram_magic:      .byte "MSAV"
sram_commit_tag: .byte "OK!", $00
.segment "BANK1_RO"
; CRC-16/CCITT-FALSE tables, read only by sram_compute_slot_crc with bank 1 mapped.
sram_crc_lo:
  .byte $00, $21, $42, $63, $84, $A5, $C6, $E7, $08, $29, $4A, $6B, $8C, $AD, $CE, $EF
  .byte $31, $10, $73, $52, $B5, $94, $F7, $D6, $39, $18, $7B, $5A, $BD, $9C, $FF, $DE
  .byte $62, $43, $20, $01, $E6, $C7, $A4, $85, $6A, $4B, $28, $09, $EE, $CF, $AC, $8D
  .byte $53, $72, $11, $30, $D7, $F6, $95, $B4, $5B, $7A, $19, $38, $DF, $FE, $9D, $BC
  .byte $C4, $E5, $86, $A7, $40, $61, $02, $23, $CC, $ED, $8E, $AF, $48, $69, $0A, $2B
  .byte $F5, $D4, $B7, $96, $71, $50, $33, $12, $FD, $DC, $BF, $9E, $79, $58, $3B, $1A
  .byte $A6, $87, $E4, $C5, $22, $03, $60, $41, $AE, $8F, $EC, $CD, $2A, $0B, $68, $49
  .byte $97, $B6, $D5, $F4, $13, $32, $51, $70, $9F, $BE, $DD, $FC, $1B, $3A, $59, $78
  .byte $88, $A9, $CA, $EB, $0C, $2D, $4E, $6F, $80, $A1, $C2, $E3, $04, $25, $46, $67
  .byte $B9, $98, $FB, $DA, $3D, $1C, $7F, $5E, $B1, $90, $F3, $D2, $35, $14, $77, $56
  .byte $EA, $CB, $A8, $89, $6E, $4F, $2C, $0D, $E2, $C3, $A0, $81, $66, $47, $24, $05
  .byte $DB, $FA, $99, $B8, $5F, $7E, $1D, $3C, $D3, $F2, $91, $B0, $57, $76, $15, $34
  .byte $4C, $6D, $0E, $2F, $C8, $E9, $8A, $AB, $44, $65, $06, $27, $C0, $E1, $82, $A3
  .byte $7D, $5C, $3F, $1E, $F9, $D8, $BB, $9A, $75, $54, $37, $16, $F1, $D0, $B3, $92
  .byte $2E, $0F, $6C, $4D, $AA, $8B, $E8, $C9, $26, $07, $64, $45, $A2, $83, $E0, $C1
  .byte $1F, $3E, $5D, $7C, $9B, $BA, $D9, $F8, $17, $36, $55, $74, $93, $B2, $D1, $F0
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
