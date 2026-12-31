; Hold Left/Right in setup and puzzles, or Up/Down in the lesson list.
; $0577-$0578 are unused gaps in the menu's borrowed board RAM.
msr_timer = $0577          ; 0 = inactive; otherwise elapsed held frames + 1
msr_last  = $0578          ; nmi_count at the previous input tick

MSR_DELAY = 18
MSR_SLOW  = 8
MSR_FAST_AT = 90
MSR_FAST  = 3
MSR_WRAP  = 2*MSR_FAST     ; alternate fast steps are silent
.assert MSR_SLOW = 8, error, "slow repeat mask"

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
msr_clear:
  lda #0
  sta msr_timer
  rts

msr_tick:
  ; Training redraws a full card. Stay at the readable slow cadence.
  lda exp_screen
  cmp #ESCR_TRN_PICK
  bne @normal
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT|BTN_SELECT|BTN_A|BTN_START|BTN_B)
  bne msr_clear
  lda #(BTN_UP|BTN_DOWN)
  bne @axis
@normal:
  lda padnew
  ; An automatic step must not eat a launch or edit the next seed digit.
  and #(BTN_UP|BTN_DOWN|BTN_A|BTN_B|BTN_START|BTN_SELECT)
  bne msr_clear
  lda #(BTN_LEFT|BTN_RIGHT)
@axis:
  sta tmp1
  lda pad1
  ora pad2
  and tmp1
  beq msr_clear
  cmp tmp1
  beq msr_clear            ; conflicting controllers: retain original edge behavior
  sta tmp0
  lda padnew
  and tmp0
  bne msr_begin
  lda padprev
  ora padprev2
  and tmp1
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
  cmp #(MSR_DELAY+1)
  bcc @next
  cmp #(MSR_FAST_AT+1)
  bcc @slow
  ldy exp_screen
  cpy #ESCR_TRN_PICK
  bne @fast
  lda #(MSR_DELAY+1)       ; 90 frames coincides with a slow step
  sta msr_timer
@slow:
  and #(MSR_SLOW-1)
  cmp #((MSR_DELAY+1) .mod MSR_SLOW)
  bne @next
  beq @step
@fast:
  cmp #(MSR_FAST_AT+1+MSR_WRAP)
  bcc :+
  lda #(MSR_FAST_AT+1)
  sta msr_timer
:
  cmp #(MSR_FAST_AT+1)
  beq @step
  cmp #(MSR_FAST_AT+1+MSR_FAST)
  bne @next
@step:
  lda padnew
  ora tmp0
  sta padnew
@next:
  dex
  bne @loop
msr_done:
  rts

msr_begin:
  lda #1
  sta msr_timer
  lda nmi_count
  sta msr_last
  rts

; Throttle fast-scroll value ticks and repeated boundary bumps.
; A = sound id. Initial taps always retain their original sound.
msr_sfx:
  ldx msr_timer
  cpx #(MSR_FAST_AT+2)
  bcs :+
  jmp audio_sfx
:
  rts

.segment "BANK2_RO"
puz_tutor_img_load:          ; TUTORIMG2 is linked right after BANK2_RO
.segment "BANK0"
msr_main_sfx:
  ldx msr_timer
  cpx #(MSR_FAST_AT+2)
  bcs :+
  jmp audio_sfx
:
  rts
