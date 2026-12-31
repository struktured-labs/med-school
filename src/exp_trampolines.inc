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

call_exp_enter_mode:
  lda cfg_mode
  sta exp_orig_mode
  cmp #4
  beq @trn
  cmp #5
  beq @puz
  ; 6 = RECORDS (Bank 2)
  lda #2
  jsr mmc1_set_bank
  jsr exp_records_enter
  lda #0
  jmp mmc1_set_bank
@trn:
  lda #1
  jsr mmc1_set_bank
  jsr trn_picker_enter
  lda #0
  jmp mmc1_set_bank
@puz:
  lda #2
  jsr mmc1_set_bank
  jsr puz_picker_enter
  lda #0
  jmp mmc1_set_bank

call_exp_ui_tick:
  lda exp_screen
  cmp #ESCR_TRN_PICK
  beq @b1_pick
  cmp #ESCR_TRN_COACH
  beq @b1_coach
  cmp #ESCR_TRN_RES
  beq @b1_res
  cmp #ESCR_PUZ_PICK
  beq @b2_pick
  cmp #ESCR_PUZ_RES
  beq @b2_res
  cmp #ESCR_RECORDS
  beq @b2_rec
  rts
@b1_pick:
  lda #1
  jsr mmc1_set_bank
  jsr trn_picker_tick
  lda #0
  jmp mmc1_set_bank
@b1_coach:
  lda #1
  jsr mmc1_set_bank
  jsr trn_coach_tick
  lda #0
  jmp mmc1_set_bank
@b1_res:
  lda #1
  jsr mmc1_set_bank
  jsr trn_result_tick
  lda #0
  jmp mmc1_set_bank
@b2_pick:
  lda #2
  jsr mmc1_set_bank
  jsr puz_picker_tick
  lda #0
  jmp mmc1_set_bank
@b2_res:
  lda #2
  jsr mmc1_set_bank
  jsr puz_result_tick
  lda #0
  jmp mmc1_set_bank
@b2_rec:
  lda #2
  jsr mmc1_set_bank
  jsr exp_records_tick
  lda #0
  jmp mmc1_set_bank

; Study opens in Bank 1 and must restore that bank after reading the board.
call_stage_b1:
  lda #1
  jsr mmc1_set_bank
  jsr trn_stage
  lda #2
  jmp mmc1_set_bank

call_study_b2:
  lda #2
  jsr mmc1_set_bank
  jsr apply_preset_b2
  lda #1
  jmp mmc1_set_bank

call_exp_apply_preset:
  lda #2
  jsr mmc1_set_bank
  jsr apply_preset_b2
  lda #0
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

