.segment "CODE"
; ------------------------------------------------------------- Phase 1 Expansion Trampolines (Bank 15)
; Continue the MMC1 call table so UI dispatch can use the same RTS stub.
; Screen ticks come first, followed by entry points in menu order.
UI_VECTOR_BASE = * - bank_targets
.assert UI_VECTOR_BASE = CASE_CUE_VECTOR + 2, error, "UI vectors must follow MMC1 call table"
  .word trn_picker_tick-1, trn_coach_tick-1, trn_result_tick-1
  .word puz_picker_tick-1, puz_result_tick-1, exp_records_tick-1
  .word trn_picker_enter-1, puz_picker_enter-1, exp_records_enter-1

SOLO_TARGET_VECTOR = * - bank_targets
  .word solo_target-1

VS_HEADERS_VECTOR = * - bank_targets
  .word draw_vs_headers-1

VS_FOOTER_VECTOR = * - bank_targets
  .word vs_footer-1

VS_WIN_VECTOR = * - bank_targets
  .word record_vs_win-1

PLAN_VECTOR = * - bank_targets
  .word puz_pause_plan-1

SOLO_RANK_VECTOR = * - bank_targets
  .word solo_rank_card-1

SOLO_LINE_VECTOR = * - bank_targets
  .word solo_line-1

REVIEW_LOCK_VECTOR = * - bank_targets
  .word review_lock-1
REVIEW_AFTER_VECTOR = * - bank_targets
  .word review_after-1
REVIEW_READ_LOCK_VECTOR = * - bank_targets
  .word review_read_lock-1
REVIEW_READ_AFTER_VECTOR = * - bank_targets
  .word review_read_after-1
REVIEW_READ_COMPARE_VECTOR = * - bank_targets
  .word review_read_compare-1

FIELD_FETCH_VECTOR = * - bank_targets
  .word field_fetch-1
RELAY_FETCH_VECTOR = * - bank_targets
  .word relay_fetch-1
SLOT_FETCH_VECTOR = * - bank_targets
  .word slot_fetch-1
PLUS_FETCH_VECTOR = * - bank_targets
  .word plus_fetch-1
LV20_SPRITE_VECTOR = * - bank_targets
  .word lv20_sprites_bank4-1
SAVE_NOTICE_VECTOR = * - bank_targets
  .word title_save_notice-1
PROMOTE_VECTOR = * - bank_targets
  .word v10_promote-1
EXTEND_VECTOR = * - bank_targets
  .word sram_prepare_record-1

PC_PATHS_VECTOR = * - bank_targets
  .word pc_paths-1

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
  bcs card_wait
  ; Wait for release once at screen entry, before mapping a UI bank.
  ; Graduation shares the Records dispatch but has its own input timing.
  lda exp_arm
  ora lv20_active
  beq card_release
  ; Training picker handles UP + SELECT timing itself. Leave Records
  ; and graduation alone. On other cards cancel each conflicting axis.
  cpx #ESCR_RECORDS-1
  bcs exp_dispatch
  cpx #0
  beq exp_dispatch
  jsr cancel_opposite_edges
  jmp exp_dispatch
; Check for release as a list, coach or result card appears. Waiting for
; the first normal tick would discard a new tap on the visible card.
; On subpages remember releases during the redraw. Only buttons held
; across it suppress a new edge. Keep new presses for the normal tick.
screen_on:
  jsr prepare_card
show_prepared_card:
  jsr present_frame
  jsr read_pads
  lda exp_arm
  beq @enter
  lda pad1
  and padprev
  sta pad1
  lda pad2
  and padprev2
  sta pad2
  rts
@enter:
  ldx exp_screen
  dex
card_release:
  lda pad1
  ora pad2
  and card_mask,x
  bne card_wait
  inc exp_arm
card_wait:
  rts
card_mask:
  .repeat ESCR_RECORDS, screen
    .if screen+1 = ESCR_TRN_COACH .or screen+1 = ESCR_TRN_RES .or screen+1 = ESCR_PUZ_RES
      .byte BTN_START|BTN_A|BTN_B|BTN_SELECT  ; coach and both results
    .else
      .byte BTN_START|BTN_A|BTN_B            ; pickers and Records
    .endif
  .endrepeat

cancel_opposite_edges:
  ; Adjacent direction bits overlap after one shift. Expand each hit
  ; to both bits, preserving other directions and all action buttons.
  lda padnew
  lsr
  and padnew
  and #(BTN_DOWN|BTN_RIGHT)
  sta tmp0
  asl
  ora tmp0
  eor padnew
  sta padnew
  rts

exp_ui_banks:
  .byte 1,1,1,2,2,2,1,2,2
exp_dispatch:
  lda exp_ui_banks,x
  jsr mmc1_set_bank
  txa
  asl                       ; indices 0..8, carry clear
  adc #UI_VECTOR_BASE
  tax
  ; Keep the two return addresses expected by puz_picker_refresh.
  jsr bank_invoke
exp_bank_return:
  lda #0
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
  jmp exp_bank_return
@puz:
  lda #2
  jsr mmc1_set_bank
  jsr puz_eval_lock
  jmp exp_bank_return

call_start_round_b0:
  lda #0
  jsr mmc1_set_bank
  jmp start_round

; A deliberate card exit can accept fresh menu taps immediately.
; Keep the post-match grace period on lv20_menu_gate only.
call_enter_menu:
  lda #11
  jsr audio_sfx
  lda #0
  sta exp_mode
  sta exp_screen
  lda exp_orig_mode
  sta cfg_mode
  lda #0
  jsr mmc1_set_bank
  jmp enter_menu


; A = active or pending slot page, X = lesson. Keep X intact while
; locating the four-byte record across the puzzle and clock gaps.
trn_record_address:
  cpx #TRN_FIRST_PAGE
  adc trn_mirror             ; carry skips the puzzle page
trn_record_page:
  sta exp_ui_ptr+1
  lda #0                     ; both slots are page aligned
  sta exp_ui_ptr
  txa
  asl
  asl
  bcc :+
  inc exp_ui_ptr+1           ; wrap at lesson index 64
  inc exp_ui_ptr+1           ; skip the clock page
  clc
:
  adc #SV_TRN_BASE
  bcc :+
  inc exp_ui_ptr+1
:
  tay
  rts

; A = slot high byte including the Mirror offset. Return the clock
; address in (exp_ui_ptr),Y. Both the coach and score writer use this.
; Keep earlier clocks intact when a revised board changes the race.
trn_time_address:
  clc
  adc #>SV_TRN_TIME
  sta exp_ui_ptr+1
  lda exp_lesson
  ldx #@end-@revised-1
@find:
  cmp @revised,x
  beq @new
  dex
  bpl @find
  bmi @slot
@new:
  txa
  adc #TRN_LESSONS-1       ; carry set by CMP
@slot:
  asl
  adc #<SV_TRN_TIME
  bcc :+
  inc exp_ui_ptr+1
:
  tay
  rts
; Append only. These zero-based IDs own slots 85 onward on both sides.
.assert TRN_LESSONS = 85, error, "revised clocks start at slot 85"
@revised: .byte 1,2,3,8,5,12,13,14,4,6,80,82,66,33,83,45,81,20,32,42,48,49,10,16,17,21,25,18,26,9,11,15,7,40,41,44
@end:
.assert SV_TRN_TIME + (TRN_LESSONS + @end - @revised)*2 <= $300+FIELD_LOW, error, "field clocks overlap revised times"
