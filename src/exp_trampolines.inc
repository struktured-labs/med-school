.segment "CODE"
; ------------------------------------------------------------- Phase 1 Expansion Trampolines (Bank 3)
exp_init_ram:
  lda #0
  ldx #$3F
@l:
  sta $7810,x
  dex
  bpl @l
  rts

; Tick targets occupy entries 0..5 in screen order. The three
; entry points follow in menu order. Share one fixed-bank return.
.assert ESCR_TRN_PICK = 1 .and ESCR_RECORDS = 6, error, "screen range"
call_exp_enter_mode:
  lda cfg_mode
  cmp #7
  bcc :+
  lda #6
:
  sta exp_orig_mode
  clc
  adc #2                    ; modes 4..6 -> entries 6..8
  tax
  bne exp_dispatch

call_exp_ui_tick:
  ldx exp_screen
  dex
  cpx #6
  bcs @wait
  ; Wait for release once at screen entry, before mapping a UI bank.
  ; Graduation shares the Records dispatch but has its own input timing.
  lda exp_arm
  ora lv20_active
  bne exp_dispatch
  lda pad1
  ora pad2
  and @release,x
  bne @wait
  inc exp_arm
@wait:
  rts
@release:
  .repeat ESCR_RECORDS, screen
    .if screen+1 = ESCR_TRN_COACH .or screen+1 = ESCR_TRN_RES .or screen+1 = ESCR_PUZ_RES
      .byte BTN_START|BTN_A|BTN_B|BTN_SELECT  ; coach and both results
    .else
      .byte BTN_START|BTN_A|BTN_B            ; pickers and Records
    .endif
  .endrepeat

exp_dispatch:
  lda @banks,x
  jsr mmc1_set_bank
  txa
  asl
  tax
  lda @targets,x
  sta exp_ui_ptr
  lda @targets+1,x
  sta exp_ui_ptr+1
  ; Keep the two return addresses expected by puz_picker_refresh.
  jsr @invoke
  lda #0
  jmp mmc1_set_bank
@invoke:
  jmp (exp_ui_ptr)
@banks:
  .byte 1,1,1,2,2,2,1,2,2
@targets:
  .word trn_picker_tick, trn_coach_tick, trn_result_tick
  .word puz_picker_tick, puz_result_tick, exp_records_tick
  .word trn_picker_enter, puz_picker_enter, exp_records_enter

; Both board study (Bank 1) and round setup (Bank 0) return to
; the calling bank after decoding the same preset.
call_exp_apply_preset:
  lda mmc1_bank
  pha
  lda #2
  jsr mmc1_set_bank
  jsr apply_preset_b2
  pla
  jmp mmc1_set_bank

call_case_review:
  lda #1
  jsr mmc1_set_bank
  jsr trn_study
  lda #2
  jmp mmc1_set_bank

call_exp_eval_lock:
  lda #1
  jsr mmc1_set_bank
  lda exp_lock_flag
  beq :+
  jsr record_drop
:
  lda exp_mode
  cmp #EXP_TRAINING
  bne @puz
  jsr trn_eval_lock
  lda #0
  jmp mmc1_set_bank
@puz:
  lda #2
  jsr mmc1_set_bank
  jsr puz_eval_lock
  lda #0
  jmp mmc1_set_bank

call_save_training_b2:
  lda #2
  jsr mmc1_set_bank
  jsr exp_save_training_b2
  lda #1
  jmp mmc1_set_bank

call_record_1p_score:
  lda mmc1_bank
  pha
  lda #2
  jsr mmc1_set_bank
  jsr exp_record_1p_score
  pla
  jmp mmc1_set_bank

call_start_round_b0:
  lda #0
  jsr mmc1_set_bank
  jmp start_round

call_enter_menu:
  lda #0
  sta exp_mode
  sta exp_screen
  lda exp_orig_mode
  sta cfg_mode
  lda #0
  jsr mmc1_set_bank
  jmp enter_menu_game


; A = slot high byte including the Mirror offset. Return the clock
; address in (exp_ui_ptr),Y. Both the coach and score writer use this.
; Keep earlier clocks intact when a revised board changes the race.
trn_time_address:
  clc
  adc #>SV_TRN_TIME
  sta exp_ui_ptr+1
  lda exp_lesson
  cmp #80
  bne @gap
  lda #95                   ; Level First once allowed a one-drop finish
@gap:
  cmp #82
  bne @original
  lda #96                   ; Save the Gap now needs two blue clears
@original:
  cmp #15
  bcs :+
  tax
  lda @ids,x
:
  asl
  adc #<SV_TRN_TIME
  bcc :+
  inc exp_ui_ptr+1
:
  tay
  rts
@ids: .byte 0,85,86,87,93,89,94,7,88,9,10,11,90,91,92
