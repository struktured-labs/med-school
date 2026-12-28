; Left/Right hold-to-repeat for the setup menu and the puzzle picker.
; $0577-$0578 are unused gaps in the menu's borrowed board RAM.
msr_timer = $0577          ; 0 = inactive; otherwise elapsed held frames + 1
msr_last  = $0578          ; nmi_count at the previous input tick

MSR_DELAY = 18
MSR_SLOW  = 8
MSR_FAST_AT = 90
MSR_FAST  = 3
MSR_WRAP  = 120            ; multiple of 6: preserves fast steps and sound cadence

.segment "CODE"
call_msr_tick:
  lda mmc1_bank
  pha
  lda #2
  jsr mmc1_set_bank
  jsr msr_tick
  pla
  jmp mmc1_set_bank

puz_refresh_resume:
  lda #0
  jsr mmc1_set_bank
  jmp main_loop_now

msr_reset:
  pha
  lda #0
  sta msr_timer
  pla
  rts

.segment "BANK2"
msr_tick:
  lda pad1
  ora pad2
  and #(BTN_LEFT|BTN_RIGHT)
  beq msr_clear
  cmp #(BTN_LEFT|BTN_RIGHT)
  beq msr_clear            ; conflicting controllers: retain original edge behavior
  sta tmp0
  lda padnew
  and #(BTN_UP|BTN_DOWN)
  bne msr_vertical
  lda padnew
  and tmp0
  bne msr_begin
  lda padprev
  ora padprev2
  and #(BTN_LEFT|BTN_RIGHT)
  cmp tmp0
  bne msr_begin            ; direction changed across controllers; restart timing
  lda msr_timer
  beq msr_done             ; cancelled by a row/screen change; wait for a fresh press

  lda nmi_count
  sec
  sbc msr_last
  tax
  lda nmi_count
  sta msr_last
  txa
  bne @loop
  inx
@loop:
  inc msr_timer
  lda msr_timer
  cmp #(MSR_FAST_AT + 1 + MSR_WRAP)
  bcc @nowrap
  sec
  sbc #MSR_WRAP
  sta msr_timer
@nowrap:
  ldy msr_timer
  lda msr_table,y
  and #1
  beq @next
  lda padnew
  ora tmp0
  sta padnew
@next:
  dex
  bne @loop
msr_done:
  rts

msr_vertical:
  ; A simultaneous fresh horizontal press still acts once, as before.
  ; Suppress any held repeat until the horizontal button is pressed again.
  lda #0
  sta msr_timer
  rts

msr_begin:
  lda #1
  sta msr_timer
  lda nmi_count
  sta msr_last
  rts

msr_clear:
  lda #0
  sta msr_timer
  rts

; Throttle fast-scroll value ticks and repeated boundary bumps.
; A = sound id. Initial taps always retain their original sound.
msr_sfx:
  ldx msr_timer
  cpx #2
  bcc @play
  cpx #(MSR_FAST_AT + 1)
  bcc @play
  pha
  lda msr_table,x
  and #2
  beq @skip
  pla
@play:
  jmp audio_sfx
@skip:
  pla
  rts

.segment "BANK2_RO"
; bit 0 = repeat this frame, bit 1 = allow a fast-scroll sound
msr_table:
.repeat 256, I
  .if I = 0
    .byte 0
  .elseif (I-1) < MSR_DELAY
    .byte 0
  .elseif (I-1) < MSR_FAST_AT
    .if ((I-1-MSR_DELAY) .mod MSR_SLOW) = 0
      .byte 1
    .else
      .byte 0
    .endif
  .else
    .if ((I-1-MSR_FAST_AT) .mod 6) = 0
      .byte 3
    .elseif ((I-1-MSR_FAST_AT) .mod MSR_FAST) = 0
      .byte 1
    .else
      .byte 0
    .endif
  .endif
.endrepeat

puz_tutor_img_load:          ; TUTORIMG2 is linked right after BANK2_RO
.segment "BANK0"
; Main-menu equivalent of msr_sfx, avoiding a fixed-bank trampoline.
msr_main_sfx:
  ldx msr_timer
  cpx #(MSR_FAST_AT + 1)
  bcc @play
  pha
  txa
  sec
  sbc #(MSR_FAST_AT + 1)
@mod:
  cmp #6
  bcc @check
  sbc #6                   ; carry remains set
  bcs @mod
@check:
  cmp #0
  bne @skip
  pla
@play:
  jmp audio_sfx
@skip:
  pla
  rts
