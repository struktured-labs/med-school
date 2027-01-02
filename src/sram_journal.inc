; Version 10. Only opening the first new file triggers migration.
; Leave all $7800–$7FFF ranges in place. Split $6C10–$77FF into
; two 1528-byte records starting at $6C10 and $7208. Per generation:
;   1080 bytes  case records (18 marks + two sets of 18 word clocks)
;    192 bytes  XOR parity over 16 stripes of the common $6010 payload
;     32 bytes  individual stripe CRCs (last stripe has only 176 bytes)
;    224 bytes  undo journal (count, spare, 74 offset/old-value triples)
; The slot CRC covers header bytes 0..9, common payload, v2/v3/v8/v9
; extensions and the first 1304 bytes above. A damaged or interrupted
; journal cannot authorize recovery. Validate the resulting image first.
; A normal save invalidates the target, clones the private records,
; logs each shared write, seals, then commits. Loader tries the newest
; generation first and can repair one bad stripe or undo the other
; generation's writes. No gameplay data is read from the journal.
.segment "BANK4"
v10_detect:
  lda SRAM_SLOT_A+4
  cmp #10
  beq @check
  lda SRAM_SLOT_B+4
  cmp #10
  beq @check
  clc
  rts
@check:
  jsr v10_boot
  lda #0
  sta v10_bad
  sta v10_count
  sta v10_index
  sta v10_limit
  bcc @done
  lda v10_side
  sta sram_active
  tax
  lda #1
  sta sram_valid_a,x
  txa
  ora #$81
  cpx #0
  beq :+
  lda #$82
:
  sta sram_status
  jsr sram_load_active_meta
  ldy #5
  lda (ptr),y
  clc
  adc #10
  sta sram_active_version
  lda #$60
  sta sram_slot_ptr+1
  sec
@done:
  rts
; Boot-time trial recovery of one v10 generation, without writing SRAM.
; $7806 candidate, $780F nonzero to roll back the other side's edits.
; Produces a virtual sector in $0400. $0500 holds the column XOR.
.segment "BANK4"
SV10_FIRST = SRAM_SLOT_B+16
SV10_SECOND = SV10_FIRST+1528
SV10_N = 1080
SV10_META = 224
SV10_RED = SV10_FIRST+SV10_N
SV10_LOG = SV10_RED+SV10_META
.assert SV10_SECOND+SV10_N+SV10_META+224=$7800,error,"log end"
v10_page = $0400
v10_diff = $0500
v10_bad = $0600
v10_count = $0601
v10_index = $0602
v10_limit = $7807
; 10.2 shares the physical $7900..$7FFF range. The three A blocks
; stay put. The B blocks now hold five, two and one new file each.
; Sides still own separate Sweep, directory, parity and undo records.
WIDE_VER = 12
WIDE_LEN = 3056+$700+88+404
WIDE_STRIPES = 26
; Extra stripe checksums start at byte 58 of the mapped directory,
; 122 bytes before SV10_RED. Its original offsets start at 192.
WIDE_CRC_BIAS = 224-(256+58-180)
v10_side = $7806
v10_rollback = $780F
.include "file_pool.inc"
v10_probe:
  ldx v10_side
  lda @redlo,x
  sta exp_ui_ptr
  lda @redhi,x
  sta exp_ui_ptr+1
  lda #0
  sta v10_count
  lda #$FF
  sta v10_bad
  ldy #191
@init:
  lda (exp_ui_ptr),y
  sta v10_diff,y
  dey
  cpy #$FF
  bne @init
  lda v10_rollback
  beq @first
  cpx #0
  bne :+
  lda SV10_LOG+1528
  jmp @check
:
  lda SV10_LOG
@check:
  cmp #75
  bcs @invalid
  asl
  sta tmp5
  lsr
  adc tmp5
  sta v10_count
@first:
  lda #0
  sta v10_index
@loop:
  jsr v10_read
  lda #$FF
  sta tmp0
  sta tmp1
  ldy #0
@stripe:
  lda v10_page,y
  eor v10_diff,y
  sta v10_diff,y
  lda v10_page,y
  jsr v10_crc
  iny
  cpy tmp4
  bne @stripe
  lda v10_index
  asl
  adc #192
  cmp #224
  bcc :+
  sbc #WIDE_CRC_BIAS
  dec exp_ui_ptr+1
:
  tay
  lda (exp_ui_ptr),y
  eor tmp0
  sta tmp0
  iny
  lda (exp_ui_ptr),y
  eor tmp1
  ora tmp0
  cpy #192
  bcs :+
  inc exp_ui_ptr+1
:
  cmp #0
  beq @next
  bit v10_bad
  bpl @invalid
  lda v10_index
  sta v10_bad
@next:
  inc v10_index
  lda v10_index
  cmp v10_limit
  bcc @loop
  jmp v10_validate
@invalid:
  clc
  rts
@redlo: .lobytes SV10_RED,SV10_RED+1528
@redhi: .hibytes SV10_RED,SV10_RED+1528

v10_crc:
  eor tmp1
  tax
  lda tmp0
  eor sram_crc_hi,x
  sta tmp1
  lda sram_crc_lo,x
  sta tmp0
  rts

v10_read:
  ldx v10_index
  lda v10_read_lo,x
  sta ptr
  lda v10_read_hi,x
  sta ptr+1
  ldy #192
  cpx #WIDE_STRIPES-1
  bne @common
  ldy #64
  bne :+
@common:
  cpx #15
  bne :+
  ldy #176
:
  sty tmp4
:
  dey
  lda (ptr),y
  sta v10_page,y
  cpy #0
  bne :-
  ldx v10_count
  beq v10_read_done
  lda v10_side
  bne v10_read_logA
  .macro overlay base
    .local next,skip
next:
    sec
    lda base-1,x
    clc
    adc #16
    sta tmp2
    lda base,x
    adc #0
    sta tmp3
    lda tmp2
    sec
    sbc ptr
    tay
    lda tmp3
    sbc ptr+1
    cmp #$A0
    bne skip
    cpy tmp4
    bcs skip
    lda base+1,x
    sta v10_page,y
skip:
    dex
    dex
    dex
    bne next
    rts
  .endmacro
  overlay SV10_LOG+1528
v10_read_logA:
  overlay SV10_LOG
  .delmacro overlay
v10_read_done:
  rts
v10_read_lo:
  .repeat 16,j
    .byte <($6010+192*j)
  .endrepeat
  .repeat WIDE_STRIPES-16,j
    .byte <($7900+192*j)
  .endrepeat
v10_read_hi:
  .repeat 16,j
    .byte >($6010+192*j)
  .endrepeat
  .repeat WIDE_STRIPES-16,j
    .byte >($7900+192*j)
  .endrepeat

v10_validate:
  lda v10_side
  jsr sram_set_ptr_slot
  ldy #0
  lda #$FF
  sta tmp0
  sta tmp1
@header:
  lda (ptr),y
  jsr v10_crc
  iny
  cpy #10
  bne @header
  ; On a clean boot no stripe needs a virtual repair or undo.
  ; Hash the same contiguous ranges as publication directly, so
  ; START is live by the ordinary title input window even at 10.2.
  lda v10_count
  bne @virtual
  lda v10_bad
  bpl @virtual
  lda #0
  sta ptr
  lda #$60
  sta ptr+1
  lda #12
  sta tmp2
  ldy #16
  jsr v10_hash_pages
  lda v10_limit
  cmp #16
  beq @next
  lda #$79
  sta ptr+1
  lda #7
  sta tmp2
  ldy #0
  jsr v10_hash_pages
  jmp @next
@virtual:
  lda #0
  sta v10_index
@loop:
  jsr v10_read
  ldy #0
  lda v10_index
  cmp v10_bad
  bne @body
@restore:
  lda v10_page,y
  eor v10_diff,y
  sta v10_page,y
  sta $0700,y
  iny
  cpy tmp4
  bne @restore
  ldy #0
@body:
  lda v10_page,y
  jsr v10_crc
  iny
  cpy tmp4
  bne @body
  inc v10_index
  lda v10_index
  cmp v10_limit
  bcc @loop
@next:
  ldx v10_side
  .macro hash_range address1,address2,n
    .local low,high,loop
    lda low,x
    sta ptr
    lda high,x
    sta ptr+1
    lda #>n
    sta tmp4
    ldy #0
loop:
    lda (ptr),y
    jsr v10_crc
    iny
    bne :+
    inc ptr+1
    dec tmp4
:
    cpy #<n
    bne loop
    lda tmp4
    bne loop
    ldx v10_side
    jmp :+
low: .lobytes address1,address2
high: .hibytes address1,address2
:
  .endmacro
  lda v10_limit
  cmp #16
  beq :+
  jmp wide_validate_sweep
:
  hash_range SRAM_EXT_A,SRAM_EXT_B,512
  hash_range SRAM_MORE_A,SRAM_MORE_B,128
  hash_range SRAM_TRIAGE_A,SRAM_TRIAGE_B,256
wide_validate_sweep:
  hash_range SRAM_SWEEP_A,SRAM_SWEEP_B,88
  lda v10_side
  jsr sram_set_ptr_slot
  ldy #5
  lda (ptr),y
  ldx v10_side
  cmp #0
  beq pool_old_validate
  hash_range POOL_A,POOL_B,404
  jmp pool_compare
pool_old_validate:
  hash_range SV10_FIRST,SV10_SECOND,1304
pool_compare:
  .delmacro hash_range
  lda v10_side
  jsr sram_set_ptr_slot
  ldy #10
  lda (ptr),y
  cmp tmp0
  bne @fail
  iny
  lda (ptr),y
  cmp tmp1
  bne @fail
  ldy #5
  lda (ptr),y
  beq @return
  jmp pool_check
@fail:
  clc
@return:
  rts
; Try the newest valid generation first. No SRAM changes until a full
; virtual image has matched a committed header and checksum.
v10_try:
  lda #0
  sta v10_rollback
  jsr v10_probe
  bcs @restore
  inc v10_rollback
  jsr v10_probe
  bcc @fail
@restore:
  ldx v10_count
  beq @fixed
  lda v10_side
  bne @from_a
  jsr v10_undo_b
  jmp @fixed
@from_a:
  jsr v10_undo_a
@fixed:
  ldx v10_bad
  bmi @accepted
  stx v10_index
  jsr v10_read
  ldy tmp4
@write:
  dey
  lda $0700,y
  sta (ptr),y
  cpy #0
  bne @write
@accepted:
  sec
@fail:
  rts

.macro restore_log base
  .local next,skip
next:
  lda base-1,x
  clc
  adc #16
  sta ptr
  lda base,x
  cmp #32
  bcs skip
  adc #0
  sta ptr+1
  lda base-1,x
  cmp #240
  bcc :+
  inc ptr+1
:
  lda ptr+1
  cmp #12
  bcc :+
  cmp #$19
  bcc skip
  cmp #$20
  bcs skip
  lda v10_limit
  cmp #WIDE_STRIPES
  bne skip
  lda ptr+1
  clc
:
  adc #$60
  sta ptr+1
  ldy #0
  lda base+1,x
  sta (ptr),y
skip:
  dex
  dex
  dex
  bne next
  rts
.endmacro
v10_undo_a:
  restore_log SV10_LOG
v10_undo_b:
  restore_log SV10_LOG+1528

v10_committed:
  lda v10_side
  jsr sram_set_ptr_slot
  ldy #0
@bytes:
  lda (ptr),y
  cmp @header,y
  bne @bad
  iny
  cpy #5
  bne @bytes
  lda (ptr),y
  ldx #16
  stx v10_limit
  cmp #2
  bcc @legacy
  bne @bad
  ldx #WIDE_STRIPES
  stx v10_limit
  ldy #8
  lda (ptr),y
  cmp #<WIDE_LEN
  bne @bad
  iny
  lda (ptr),y
  cmp #>WIDE_LEN
  bne @bad
  beq @marker
@legacy:
  cmp #1
  bne @old
  ldy #8
  lda (ptr),y
  cmp #<(3056+984+404)
  bne @bad
  iny
  lda (ptr),y
  cmp #>(3056+984+404)
  bne @bad
  beq @marker
@old:
  ldy #8
@size:
  lda (ptr),y
  cmp @header-2,y
  bne @bad
  iny
  cpy #10
  bne @size
@marker:
  ldy #12
@tag:
  lda (ptr),y
  cmp sram_commit_tag-12,y
  bne @bad
  iny
  cpy #16
  bne @tag
  jmp v10_try
@bad:
  clc
  rts
@header: .byte "MSAV",10,0
  .word 3056+2064+224

v10_boot:
  sec
  lda SRAM_SLOT_A+6
  sbc SRAM_SLOT_B+6
  lda SRAM_SLOT_A+7
  sbc SRAM_SLOT_B+7
  asl
  lda #0
  rol
  sta v10_side
  jsr v10_committed
  bcs @done
  lda v10_side
  eor #1
  sta v10_side
  jmp v10_committed
@done:
  rts
; Two independent copies of 2064 private bytes per generation.
; Common profile writes must precede publication and use v10_store.
.segment "BANK4"
v10_begin:
  lda sram_active
  eor #1
  sta sram_target
  jsr sram_set_ptr_slot
  ldy #12
  lda #0
  sta (ptr),y
  iny
  sta (ptr),y
  iny
  sta (ptr),y
  iny
  sta (ptr),y
  ldx sram_target
  bne @b
  sta SV10_LOG
  jmp @copy
@b:
  sta SV10_LOG+1528
@copy:
  .macro duplicate left,right,size
    .local loop,lo,hi
    lda lo,x
    sta exp_ui_ptr
    lda hi,x
    sta exp_ui_ptr+1
    txa
    eor #1
    tax
    lda lo,x
    sta ptr
    lda hi,x
    sta ptr+1
    ldx #>(size+255)
    ldy #<(0-size)
loop:
    .repeat 8
      lda (ptr),y
      sta (exp_ui_ptr),y
      iny
    .endrepeat
    bne loop
    inc ptr+1
    inc exp_ui_ptr+1
    dex
    bne loop
    ldx sram_target
    jmp :+
lo: .lobytes left-(<(0-size)),right-(<(0-size))
hi: .hibytes left-(<(0-size)),right-(<(0-size))
:
  .endmacro
  lda sram_target_version
  cmp #WIDE_VER
  bcc :+
  jmp wide_copy_sweep
:
  duplicate SRAM_EXT_A,SRAM_EXT_B,512
  duplicate SRAM_MORE_A,SRAM_MORE_B,128
  duplicate SRAM_TRIAGE_A,SRAM_TRIAGE_B,256
wide_copy_sweep:
  duplicate SRAM_SWEEP_A,SRAM_SWEEP_B,88
  lda sram_target_version
  cmp #POOL_VER
  bcc :+
  jmp pool_begin
:
  duplicate SV10_FIRST,SV10_SECOND,1080
  .delmacro duplicate
  rts

; Preserve A, X, Y and flags, like STA (exp_ui_ptr),Y. Count last,
; before changing the shared byte. Never commit a truncated edit.
.segment "CODE"
v10_shift:
  ; Copy the displaced leaderboard record eight bytes higher.
  sty $7807
  iny
  iny
  iny
  iny
  iny
  iny
  iny
  iny
  jsr v10_store
  ldy $7807
  rts
v10_store:
  php
  pha
  lda sram_target_version
  cmp #$FF
  bne :+
  pla
  plp
  rts
:
  cmp #10
  bcs @address
@normal:
  pla
  plp
  sta (exp_ui_ptr),y
  rts
@address:
  tya
  clc
  adc exp_ui_ptr
  sta $7806
  lda exp_ui_ptr+1
  adc #0
  cmp #$60
  bcc @normal
  cmp #$6C
  bcc :+
  cmp #$79
  bcc @normal
  cmp #$80
  bcs @normal
  sta $780F
  lda sram_target_version
  cmp #WIDE_VER
  bne @normal
  lda $780F
:
  sta $780F
  txa
  pha
  lda $7806
  sec
  sbc #16
  sta $7806
  lda $780F
  sbc #$60
  sta $780F
  bcc @abort
  lda sram_target
  bne @b
  ldx SV10_LOG
  cpx #74
  bcs @abort
  txa
  asl
  adc SV10_LOG
  tax
  lda $7806
  sta SV10_LOG+2,x
  lda $780F
  sta SV10_LOG+3,x
  lda (exp_ui_ptr),y
  sta SV10_LOG+4,x
  inc SV10_LOG
  jmp @restore
@b:
  ldx SV10_LOG+1528
  cpx #74
  bcs @abort
  txa
  asl
  adc SV10_LOG+1528
  tax
  lda $7806
  sta SV10_LOG+1528+2,x
  lda $780F
  sta SV10_LOG+1528+3,x
  lda (exp_ui_ptr),y
  sta SV10_LOG+1528+4,x
  inc SV10_LOG+1528
@restore:
  pla
  tax
  jmp @normal
@abort:
  lda #$FF
  sta sram_target_version
  pla
  tax
  pla
  plp
  rts


; Calculate parity and per-stripe CRCs before hashing the entire generation.
.segment "BANK4"
v10_seal:
  ldx sram_target
  lda @low,x
  sta exp_ui_ptr
  lda @high,x
  sta exp_ui_ptr+1
  ldy #192
  lda #0
:
  dey
  sta (exp_ui_ptr),y
  bne :-
  lda #$10
  sta ptr
  lda #$60
  sta ptr+1
  lda #192
  sta tmp2
  sta tmp3
@sector:
  lda #$FF
  sta tmp0
  sta tmp1
  ldy #0
@body:
  .repeat 4,i
    lda (ptr),y
    tax
    eor (exp_ui_ptr),y
    sta (exp_ui_ptr),y
    txa
    eor tmp1-(i .mod 2)
    tax
    lda sram_crc_lo,x
    sta tmp1-(i .mod 2)
    lda sram_crc_hi,x
    eor tmp0+(i .mod 2)
    sta tmp0+(i .mod 2)
    iny
  .endrepeat
  cpy tmp2
  bne @body
  ldy tmp3
  cpy #224
  bcs @wide
  lda tmp0
  sta (exp_ui_ptr),y
  iny
  lda tmp1
  sta (exp_ui_ptr),y
  iny
  sty tmp3
  cpy #224
  beq @more
  cpy #222
  bne :+
  lda #176
  sta tmp2
:
  lda ptr
  clc
  adc #192
  sta ptr
  bcc :+
  inc ptr+1
:
  jmp @sector
@more:
  lda sram_target_version
  cmp #WIDE_VER
  bne @done
  lda #0
  sta ptr
  lda #$79
  sta ptr+1
  lda #192
  sta tmp2
  jmp @sector
@wide:
  tya
  sbc #WIDE_CRC_BIAS
  tay
  dec exp_ui_ptr+1
  lda tmp0
  sta (exp_ui_ptr),y
  iny
  lda tmp1
  sta (exp_ui_ptr),y
  inc exp_ui_ptr+1
  inc tmp3
  inc tmp3
  lda tmp3
  cmp #244
  beq @done
  cmp #242
  bne :+
  lda #64
  sta tmp2
:
  lda ptr
  clc
  adc #192
  sta ptr
  bcc :+
  inc ptr+1
:
  jmp @sector
@done:
  rts
@low: .lobytes SV10_RED,SV10_RED+1528
@high: .hibytes SV10_RED,SV10_RED+1528
v10_publish:
  lda sram_target_version
  cmp #WIDE_VER
  beq @mapped
  cmp #POOL_VER
  bne @normal
@mapped:
  jsr pool_seal
  jmp @publish
@normal:
  cmp #10
  beq :+
  lda #WIDE_STRIPES
  sta v10_limit
  ; Roll back a refused transaction now, before another save can
  ; reuse this journal. No marker or generation number is published.
  lda sram_target
  bne @b
  lda SV10_LOG
  asl
  adc SV10_LOG
  tax
  beq @fail
  jsr v10_undo_a
  jmp @fail
@b:
  lda SV10_LOG+1528
  asl
  adc SV10_LOG+1528
  tax
  beq @fail
  jsr v10_undo_b
@fail:
  clc
  rts
:
@publish:
  jsr v10_seal
  lda sram_target
  jsr sram_set_ptr_slot
  ldy #9
:
  lda v10_head,y
  sta (ptr),y
  dey
  bpl :-
  lda sram_target_version
  cmp #WIDE_VER
  bne @legacy
  ldy #5
  lda #2
  sta (ptr),y
  ldy #8
  lda #<WIDE_LEN
  sta (ptr),y
  iny
  lda #>WIDE_LEN
  sta (ptr),y
  jmp @gen
@legacy:
  cmp #POOL_VER
  bne :+
  ldy #5
  lda #1
  sta (ptr),y
  ldy #8
  lda #<(3056+984+404)
  sta (ptr),y
  iny
  lda #>(3056+984+404)
  sta (ptr),y
:
@gen:
  inc sram_gen
  bne :+
  inc sram_gen+1
:
  ldy #6
  lda sram_gen
  sta (ptr),y
  iny
  lda sram_gen+1
  sta (ptr),y
  lda #$FF
  sta tmp0
  sta tmp1
  ldy #0
:
  lda (ptr),y
  jsr v10_crc
  iny
  cpy #10
  bne :-
  ldx sram_target
  .macro push_region a0,a1,size
    .assert size .mod 8 = 0, error, "CRC loop requires groups of eight"
    .local lo,hi
    lda lo,x
    sta ptr
    lda hi,x
    sta ptr+1
    ldy #<(0-size)
    lda #>(size+255)
    sta tmp2
    jsr v10_hash_pages
    ldx sram_target
    jmp :+
lo: .lobytes a0-(<(0-size)),a1-(<(0-size))
hi: .hibytes a0-(<(0-size)),a1-(<(0-size))
:
  .endmacro
  push_region SRAM_SLOT_A+16,SRAM_SLOT_A+16,3056
  lda sram_target_version
  cmp #WIDE_VER
  bne wide_hash_old
  push_region SRAM_EXT_A,SRAM_EXT_A,$700
  jmp wide_hash_sweep
wide_hash_old:
  push_region SRAM_EXT_A,SRAM_EXT_B,512
  push_region SRAM_MORE_A,SRAM_MORE_B,128
  push_region SRAM_TRIAGE_A,SRAM_TRIAGE_B,256
wide_hash_sweep:
  push_region SRAM_SWEEP_A,SRAM_SWEEP_B,88
  lda sram_target_version
  cmp #POOL_VER
  bcc pool_old_publish
  jsr pool4::dir
  ldy #0
:
  lda (exp_ui_ptr),y
  jsr v10_crc
  iny
  cpy #4
  bne :-
  ldx sram_target
  push_region POOL_A+4,POOL_B+4,400
  jmp pool_finish
pool_old_publish:
  push_region SV10_FIRST,SV10_SECOND,1304
pool_finish:
  .delmacro push_region
  lda sram_target
  jsr sram_set_ptr_slot
  ldy #10
  lda tmp0
  sta (ptr),y
  iny
  lda tmp1
  sta (ptr),y
  iny
:
  lda sram_commit_tag-12,y
  sta (ptr),y
  iny
  cpy #16
  bne :-
  lda sram_target
  sta sram_active
  sec
  rts
v10_head: .byte "MSAV",10,0,0,0
  .word 3056+2064+224
v10_hash_pages:
  lda tmp1
@loop:
  .repeat 8,i
    eor (ptr),y
    tax
    lda sram_crc_lo,x
    sta tmp1-(i .mod 2)
    lda sram_crc_hi,x
    eor tmp0+(i .mod 2)
    iny
  .endrepeat
  bne @loop
  inc ptr+1
  dec tmp2
  bne @loop
  sta tmp1
  rts

.segment "BANK4"
; Leave a complete valid v9 in A before reusing B. Reset between
; any two conversions below must still boot one entire generation.
v10_promote:
  jsr v10_ensure
  lda sram_status
  bpl @done
  lda exp_puz_cat
  cmp #PUZ_RELAY
  bcc @done
  lda exp_puz_idx
  cmp #MAPPED_FIRST
  bcc @done
  lda sram_active_version
  cmp #10
  bne :+
  jsr pool_promote
:
  lda exp_puz_cat
  cmp #PUZ_SLOT
  bcc @done
  lda sram_active_version
  cmp #POOL_VER
  bne @done
  ; The shared extensions must be authoritative in A before
  ; B becomes free. Keep one committed generation at every step.
  lda sram_active
  beq @convert
  jsr sram_begin_save_bank
  jsr v10_publish
@convert:
  jsr sram_begin_save_bank
  ldx #0
  lda #0
:
  sta SRAM_EXT_B,x
  sta SRAM_EXT_B+256,x
  sta SRAM_TRIAGE_B,x
  inx
  bne :-
  ldx #127
:
  sta SRAM_MORE_B,x
  dex
  bpl :-
  lda #WIDE_VER
  sta sram_target_version
  jsr v10_publish
  lda #WIDE_VER
  sta sram_active_version
@done:
  rts
v10_ensure:
  lda sram_status
  bpl @done
  lda sram_active_version
  cmp #10
  bcs @done
@ensure:
  lda sram_active
  bne @copy
  lda sram_active_version
  cmp #9
  beq @convert
@copy:
  jsr sram_begin_save_bank
  jsr sram_sweep_target
  jsr sram_commit_save_bank
  jmp @ensure
@convert:
  jsr sram_begin_save_bank
  ; The target's v9 extensions are already cloned. Initialize only
  ; its new bytes. The common profile remains unchanged.
  lda #0
  sta SV10_LOG+1528
  ldy #0
@blank:
  .repeat 4,k
    sta SV10_SECOND+256*k,y
  .endrepeat
  iny
  bne @blank
  ldy #55
:
  sta SV10_SECOND+1024,y
  dey
  bpl :-
  lda #10
  sta sram_target_version
  jsr v10_publish
  lda #10
  sta sram_active_version
  lda #$60
  sta sram_target_ptr+1
@done:
  rts
