; =====================================================================
;  Med School Residency: Training / Story Mode (Phase 2, Lessons 1-85)
;  Lives in BANK1 / BANK1_RO alongside pause commentary.
; =====================================================================
.segment "BANK1"

; -------------------------------------------------------------
;  Bank 1 Pattern Table 1 UI Helpers (compact, mirrors Bank 2)
; -------------------------------------------------------------
.macro b1_text row, col, msg
  jsr b1_at
  label_entry row, col, msg
.endmacro

; draw_nt leaves ptr just past the compressed stream. Only patch the
; solo playfield, never the menu, title or a versus board. These labels
; live in the static left panel and cost no additional vblank writes.
; Read two threshold bytes in forced blank before drawing the HUD.
; During Puzzle play the Training clock is free until the grade is set.
puz_read_threshold:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc classic_threshold
  ldy #3
  ldx #FIELD_TIME_VECTOR
  jmp bank_call_y
.segment "BANK3"
field_threshold:
  lda exp_puz_cat
  cmp #PUZ_RELAY
  bcc @prior
  lda exp_puz_idx
  sbc #RELAY_FIRST
  asl
  asl
  ldx puz_page
  beq :+
  ora #2
:
  tax
  lda field_times+8*FIELD_COUNT,x
  sta trn_best
  lda field_times+8*FIELD_COUNT+1,x
  sta trn_best+1
  rts
@prior:
  cmp #PUZ_PLUS
  bcc @old
  lda exp_puz_idx
  sec
  sbc #PLUS_FIRST
  asl
  asl
  ldx puz_page
  beq :+
  ora #2
:
  tax
  bcs @second
  ; Beyond 128 plus cases the two shifts wrap back to offset zero.
  lda exp_puz_idx
  cmp #PLUS_FIRST+128
  bcc :+
  lda field_times+4*FIELD_COUNT+$200,x
  sta trn_best
  lda field_times+4*FIELD_COUNT+$201,x
  sta trn_best+1
  rts
@second:
  ; Bit 6 selected the odd page. Bit 7 distinguishes pages 1 and 3.
  lda exp_puz_idx
  cmp #PLUS_FIRST+128
  bcc @page1
  lda field_times+4*FIELD_COUNT+$300,x
  sta trn_best
  lda field_times+4*FIELD_COUNT+$301,x
  sta trn_best+1
  rts
@page1:
  lda field_times+4*FIELD_COUNT+$100,x
  sta trn_best
  lda field_times+4*FIELD_COUNT+$101,x
  sta trn_best+1
  rts
:
  lda field_times+4*FIELD_COUNT,x
  sta trn_best
  lda field_times+4*FIELD_COUNT+1,x
  sta trn_best+1
  rts
@old:
  lda exp_puz_idx
  asl
  asl
  ldx puz_page
  beq :+
  ora #2
:
  tax
  ; Four bytes per case. BIT tests page 2 via the original bit 7
  ; and keeps the second ASL carry (bit 6) for the first two pages.
  .assert FIELD_COUNT <= 256, error, "field timing table exceeds four pages"
  bit exp_puz_idx
  bpl @first_two
  bcc @third
  lda field_times+$300,x
  sta trn_best
  lda field_times+$301,x
  sta trn_best+1
  rts
@third:
  lda field_times+$200,x
  sta trn_best
  lda field_times+$201,x
  sta trn_best+1
  rts
@first_two:
  bcc :+
  lda field_times+$100,x
  sta trn_best
  lda field_times+$101,x
  sta trn_best+1
  rts
:
  lda field_times,x
  sta trn_best
  lda field_times+1,x
  sta trn_best+1
  rts
.segment "BANK1"
classic_threshold:
  lda exp_puz_idx
  lsr
  lsr
  lsr
  tax
  bit PPUSTATUS
  lda @slots+32,x
  sta PPUADDR
  lda exp_puz_idx
  and #7
  asl
  ora @slots,x
  sta PPUADDR
  bit PPUDATA               ; discard buffered read
  lda PPUDATA
  sta trn_best
  lda PPUDATA
  lsr
  sta exp_tmp0
  lda #0
  rol
  sta trn_best+1
  ldx exp_caps_par
  lda trn_best
@add:
  clc
  adc #64
  bcc :+
  inc trn_best+1
:
  dex
  bne @add
  ldx puz_page
  beq @ready
  sec
  sbc exp_tmp0
  bcs @ready
  dec trn_best+1
@ready:
  sta trn_best
  rts
@slots:
.include "build/time_slots.inc"

b1_preset_labels:
  lda ptr
  cmp #<nt_game_end
  bne @return
  lda ptr+1
  cmp #>nt_game_end
  bne @return
  lda exp_mode
  bne :+
@return:
  rts
:
  cmp #EXP_PUZZLE
  bne :+
  jsr puz_read_threshold
:
  ui_position 4, 2
  ldx #0
  lda exp_mode
  cmp #EXP_TRAINING
  beq :+
  lda puz_page
  beq @header
  ldx #30
  bne @header
:
  ldx #6
  lda trn_mirror
  beq :+
  ldx #18
:
  lda trn_race
  beq @header
  txa
  clc
  adc #6
  tax
@header:
  ldy #6
@title:
  lda @titles,x
  sta PPUDATA
  inx
  dey
  bne @title
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @level
  lda puz_page
  bne :+
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcs @wide
  bne @level
:
  ; STILL has no speed. Draw the number once, freeing both small
  ; live fields for one SELECT action that changes during pause.
  jsr still_down_label
  ui_position 7, 2
  ldx #0
@button:
  lda @select,x
  sta PPUDATA
  inx
  cpx #6
  bne @button
  beq @number
@select: .byte $BD,$76,$77,$76,$DD,$BE
@number:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcs @wide
  lda exp_puz_idx
  cmp #99
  bcc :+
@wide:
  ui_position 5, 2
  jmp @id
:
  ui_position 5, 3
@id:
  jsr ui_case_number
  jmp @run
@level:
  lda P1::level
  cmp #100
  bcc @run
  ui_position 5, 2
  lda P1::level
  cmp #200
  lda #'1'
  adc #0
  sta PPUDATA
@run:
  ; Five-step paths share a byte with the zero-based Daily Dose index.
  ; Ordinary puzzle launches can leave a stale index after a Daily run.
  ldy trn_path_step
  lda exp_mode
  cmp #EXP_TRAINING
  beq @path
  lda exp_in_daily
  beq @par
  iny
@path:
  tya
  beq @par
  ui_position 5, 6
  tya
  jsr ui_fifths
@par:
  lda exp_mode
  cmp #EXP_TRAINING
  bne @ordinary
  lda trn_race
  beq @ordinary
  b1_text 13, 2, st_elapsed
  b1_text 16, 2, st_best
  ui_position 17, 2
  jsr trn_print_best
  ui_position 19, 2
  jmp trn_par_label
@ordinary:
  ui_position 16, 2
  jsr trn_par_label
  lda exp_obj_type
  beq @done
  cmp #OBJ_CHAIN_2X
  beq @goal
  cmp #OBJ_TIME
  beq @goal
  tay
  cmp #OBJ_COMBO_2L
  bne @label
  lda exp_obj_param
  cmp #3
  bcc @label
  ldy #OBJ_HOLD+1
@label:
  ui_position 18, 2
  lda @labels-2,y
  jmp trn_board_text
; The HUD labels fit in the same byte-offset window as the study card.
; Objective 6 (timed) uses the parameter below instead.
@labels:
  .byte st_hud_combo-st_board_flipped, st_hud_neck-st_board_flipped
  .byte st_hud_empty-st_board_flipped, st_hud_send-st_board_flipped, 0
  .byte st_hud_relay-st_board_flipped, st_hud_run-st_board_flipped
  .byte st_hud_pulse-st_board_flipped, st_hud_hold-st_board_flipped
  .byte st_hud_triple-st_board_flipped
@goal:
  ui_position 18, 2
  lda exp_obj_param
  ora #'0'
  sta PPUDATA
  ldx #0
  lda exp_obj_type
  cmp #OBJ_TIME
  bne :+
  ldx #7
:
  ldy #7
@text:
  lda @goals,x
  sta PPUDATA
  inx
  dey
  bne @text
@done:
  rts
@titles: .byte "CASE  ","DRILL ","RACE  ","MIRROR","M RACE","STILL "
@goals:  .byte "X CHAIN","S LIMIT"

still_down_label:
  ; Use the small logo box for the second lock control.
  ldy #0
  .repeat 4, line
    ui_position (23+line), 23
:
    lda @down,y
    sta PPUDATA
    iny
    cpy #(6*(line+1))
    bne :-
  .endrepeat
  rts
@down: .byte " ",$22,$23,$24,$25," "," STEP "," THEN "," LOCK "

; Instructor, goal stats, page titles and feedback use one 256-byte
; window. Keep X intact for the stat value after printing its label.
trn_short_text:
  clc
  adc #<trn_grad
  sta exp_ui_ptr
  lda #>trn_grad
  adc #0
  sta exp_ui_ptr+1
  bne b1_puts             ; string pointer points into bank 1
b1_at:
  jsr ui_inline_label
b1_puts:
  txa
  pha
  ldy #0
@l:
  lda (exp_ui_ptr),y
  jsr @expand
  bcs @d
  iny
  bne @l
@d:
  pla
  tax
  rts
; Zero terminates, then come the glyphs in use, then two-symbol phrases.
; A terminator can only appear at the end, so its carry propagates.
@expand:
  cmp #0
  bne :+
  rts
:
  tax
  cmp #TRN_LITERALS
  bcc @literal
  lda a:trn_part1-TRN_LITERALS,x
  pha
  lda a:trn_part0-TRN_LITERALS,x
  jsr @expand
  pla
  jmp @expand
@literal:
  ; Only punctuation and digits use the lookup table.
  cmp #TRN_LETTER_A
  bcc @lookup
  adc #('A'-TRN_LETTER_A-1)
  bne @emit
@lookup:
  cmp #7
  bcc @emit                ; chart substitutions
  cmp #7+TRN_SIDE_COUNT
  bcs @plain
  ; Directional cues and the final wall turn have alternate wording on the reflected board.
  ; The chart and card emitters both preserve Y.
  ldx trn_mirror
  beq :+
  adc #TRN_SIDE_COUNT
:
  tax
  tya
  pha
  ldy trn_side_offsets-7,x
@word:
  lda trn_side_words,y
  jsr @expand
  iny
  bcc @word
  pla
  tay
  clc
  rts
@plain:
  lda a:trn_alphabet-(7+TRN_SIDE_COUNT),x
  clc
@emit:
  ldx paused
  beq trn_emit
  jsr pc_token
  clc                      ; only the terminator ends a compressed string
  rts
trn_emit:
  bit exp_arm              ; bit 7 only during picker staging
  bmi @stage
  sta PPUDATA
  rts
@stage:
  ldx exp_tmp6
  sta mask1,x
  inc exp_tmp6
  rts

; -------------------------------------------------------------
;  Residency Lesson Picker (ESCR_TRN_PICK)
; -------------------------------------------------------------
trn_list_number:
  jsr ui_one_based
  lda #'.'
  jmp ui_put_spaced

; Training and Daily Dose never run together. Track the current
; path through the same session bytes. Ordinary play uses step zero.
trn_path_step = exp_daily_step
trn_path_pos = exp_puz_list
trn_list_side = exp_puz_list+1  ; unaffected by UP on a single coach card
PATH_COUNT = TRN_LESSONS / 5

; The second bottle is idle in the list. Keep the position before
; the first button so slightly staggered UP and SELECT still move one page.
trn_page_from = $057B
trn_page_grace = $057C
trn_page_keys = $057D
trn_page_held = $057E
trn_picker_enter:
  ; Setup starts a new visit. A coach, review or pause exit returns
  ; to the same list, even if the player flipped that single board.
  lda exp_screen
  ora exp_mode
  bne :+
  sta trn_list_side
:
  jsr msr_reset
  ldx #ESCR_TRN_PICK
  jsr ui_enter_card
  sta trn_path_step
  sta trn_page_grace
  sta trn_page_keys
  lda trn_list_side
  sta trn_mirror
  jsr screen_off
  jsr trn_picker_draw
  jmp screen_on


; Rendering a new page takes several frames in forced blank. Sample
; the buttons between rows. Save rising edges for the next list tick
; and keep the sampled pad state so a release can separate two taps.
trn_page_poll:
  lda nmi_ready
  cmp #NMI_BLANK+1
  bcc @ret
  dec nmi_ready            ; consume the VBlank signal once
  jsr read_pads
  jsr trn_pending_keys
  sta trn_page_keys
@ret:
  rts

trn_picker_draw:
  ldx #<b1_trn_attr
  ldy #>b1_trn_attr
  jsr ui_card_blank
  jsr trn_page_poll

  ; Gold Banner (row 2)
  lda trn_mirror
  beq :+
  b1_text 2, 5, str_trn_mirror
  jmp @best
:
  b1_text 2, 5, str_trn_title
@best:

  ui_position 4, 10
  jsr trn_picker_best

  ; Curriculum header (row 5)
  ui_position 5, 3
  lda exp_lesson
  lsr
  lsr
  lsr
  tax
  lda trn_page_offset,x
  jsr trn_short_text

  ; Count the saved stars of each visible lesson as we draw it.
  lda #0
  sta exp_tmp5
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs :+
  lda #0
:
  and #$F8
  sta exp_tmp7
  sta exp_tmp6
@lrow:
  lda exp_tmp6
  jsr trn_arrow
  lda exp_tmp6
  cmp exp_lesson
  bne @na
  lda #UI_ARROW
  jmp @pa
@na:
  lda #' '
@pa:
  sta PPUDATA
  lda exp_tmp6
  jsr trn_list_number
  ; Lesson name (up to 17 characters)
  ldx exp_tmp6
  jsr trn_show_name

  ; Leave a column between even a 17-letter title and its grade.
  lda exp_tmp6
  ldx #26
  jsr trn_list_position
  lda #'('
  sta PPUDATA
  ldx exp_tmp6
  jsr trn_grade
  jsr ui_put_grade
  cpx #0                    ; no grade, including unavailable SRAM
  beq :+
  iny
  iny
  lda (exp_ui_ptr),y        ; stars are two bytes beyond the grade
  and #3
  clc
  adc exp_tmp5
  sta exp_tmp5
:
  lda #')'
  sta PPUDATA


  inc exp_tmp6
  jsr trn_page_poll
  lda exp_tmp6
  cmp #TRN_FIRST_PAGE
  beq @lrow_done
  bcc @more_rows
  cmp #TRN_LESSONS
  beq @objective
  and #7
  bne @more_rows
@objective:
  ; Show the selected advanced objective below the shorter list.
  b1_text 16, 3, str_coach_obj
  ldx exp_lesson
  jsr trn_show_obj
  b1_text 19, 3, str_coach_par
  jsr trn_draw_par
  jmp @lrow_done
@more_rows:
  jmp @lrow
@lrow_done:
  b1_text 5, 17, st_page_stars
  lda exp_tmp6
  sec
  sbc exp_tmp7
  sta exp_tmp0
  asl
  adc exp_tmp0              ; three stars per visible lesson
  tay
  lda exp_tmp5
  jsr ui_total
  jsr trn_picker_coach

  ; Divider row 23 + Footer
  lda #23
  jsr ui_divider

  jsr trn_page_hint
  b1_text 25, 3, str_trn_f1

  b1_text 26, 3, str_trn_f2
  b1_text 27, 3, str_trn_side
  jsr ui_strip
  .byte $F0, $66,$55,$00,$45,$05,$00,$10,$88
  jmp trn_page_poll

; Within a page, only two arrows, coach, objective and pace change.
; Expand them before VBlank into unused match RAM, with space padding.
trn_picker_move:
  ; A fresh confirm edge belongs to the newly selected lesson.
  lda padnew
  and #(BTN_START|BTN_A)
  beq :+
  jmp trn_picker_buttons
:
  lda #9
  jsr audio_sfx
  lda exp_tmp7
  ora exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @stage
  lda exp_tmp7
  eor exp_lesson
  cmp #8
  bcc @stage
@full:
  jsr pc_blank
  jsr trn_page_poll
  jsr trn_picker_draw
  jsr pc_present
  jsr ui_load_palette
  jsr present_frame
  jmp trn_resume
@stage:
  lda #$81
  sta exp_arm
  ldx #50
  lda #' '
:
  sta mask1,x
  dex
  bpl :-
  inx
  stx exp_tmp6
  jsr trn_instructor
  ldx #10
  lda #' '
:
  sta mask1+101,x
  dex
  bpl :-
  lda #101
  sta exp_tmp6
  jsr trn_picker_best
  ldx exp_lesson
  cpx #TRN_FIRST_PAGE
  bcc :+
  lda #17
  sta exp_tmp6
  jsr trn_show_obj
:
  jsr trn_stage_par
trn_publish:
  lda #1
  sta exp_arm
  lda #5
  sta nmi_ready
:
  lda nmi_ready
  bne :-
trn_resume:
  ; Like the puzzle selector, resume input on this same frame.
  pla
  pla
  pla
  pla
  jmp puz_refresh_resume

; mask1 holds 51 tiles for the selection, a 25-tile page hint cached
; at page entry, a 25-tile search notice and 11 tiles for the best time.
trn_nmi_refresh:
  ldy #76
  lda exp_tmp7
  cmp exp_lesson
  bne :+
  jmp trn_upload_hint     ; failed search keeps the same selection
:
  ; Only undo a displayed search notice. Ordinary cursor moves
  ; leave the 25-tile page hint untouched.
  lda mask1+76
  beq :+
  jsr trn_restore_hint
:
  ui_position 4, 10
  ldy #101
  ldx #11
  jsr trn_write
  lda exp_tmp7
  jsr trn_arrow
  lda #' '
  sta PPUDATA
  lda exp_lesson
  jsr trn_arrow
  lda #UI_ARROW
  sta PPUDATA
  ui_position 22, 11
  ldy #0
  ldx #17
  jsr trn_write
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc trn_first_par
  ui_position 16, 9
  ldx #21
  jsr trn_write
  ui_position 19, 8
  ldx #13
trn_write:
  lda mask1,y
  sta PPUDATA
  iny
  dex
  bne trn_write
  rts

; Stage the same "2  SPEED: MED" field for both lists. Fill the
; final tile for the shorter HI label even on the first full draw.
trn_stage_par:
  lda #' '
  sta mask1+50
  lda #38
  sta exp_tmp6
  jmp trn_draw_par

; Fit the par digit and "SPD: MED" around the personal best.
trn_first_par:
  ui_position 4, 8
  lda mask1+38
  sta PPUDATA
  ui_position 4, 22
  ldy #41                  ; SP
  ldx #2
  jsr trn_write
  ldy #45                  ; D: MED
  ldx #6
  jmp trn_write

trn_arrow:
  ldx #3
trn_list_position:
  cmp #TRN_FIRST_PAGE
  bcc :+
  and #7
:
  clc
  adc #6
  jmp ui_set_rc

trn_par_label:
  lda #(st_board_par-st_board_flipped)
  jsr trn_board_text
  lda exp_caps_par
  ora #'0'
  sta PPUDATA
  rts

trn_board_text:
  clc
  adc #<st_board_flipped
  sta exp_ui_ptr
  lda #>st_board_flipped
  adc #0
  sta exp_ui_ptr+1
  jmp b1_puts

trn_page_hint:
  lda exp_lesson
  lsr
  lsr
  lsr
  bne :+
  lda #1                  ; lessons 1 through 16 share the first page
:
  jsr two_digits
  stx mask1+51
  sta mask1+52
  lda exp_arm
  pha
  lda #$81
  sta exp_arm
  ; Reuse hint staging after page totals have consumed the scan index.
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs :+
  jsr trn_stage_par
:
  lda #53
  sta exp_tmp6
  lda #(st_prev_page-st_board_flipped)
  jsr trn_board_text
  pla
  sta exp_arm
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs trn_restore_hint
  b1_text 4, 3, str_coach_par
  jsr trn_first_par
trn_restore_hint:
  lda #0
  sta mask1+76
  ldy #51
trn_upload_hint:
  ui_position 24, 3
  ldx #25
  jmp trn_write

trn_picker_coach:
  b1_text 22, 4, str_trn_coach
trn_instructor:
  ldy exp_lesson
  lda trn_budgets,y
  and #7
  tax
  lda trn_inst_offset,x
  jmp trn_short_text

; X = lesson. Return best grade without disturbing the scan index.
trn_grade:
  lda sram_status
  bmi :+
  lda #0
  rts
:
  lda sram_slot_ptr+1
  jsr trn_record_address
  iny                       ; grade follows the completion byte
  lda (exp_ui_ptr),y
  and #7
  rts

; RIGHT finds the next ungraded lesson. LEFT finds a completed drill
; that can still earn stars. Never leave the current lesson on no match.
trn_find:
  and #BTN_LEFT
  sta exp_tmp4
  ldx exp_lesson
@next:
  inx
  cpx #TRN_LESSONS
  bcc :+
  ldx #0
:
  cpx exp_lesson
  beq @none
  jsr trn_grade
  ldy exp_tmp4
  bne @improve
  cmp #GR_NONE
  bne @next
  beq @found
@improve:
  cmp #GR_NONE
  beq @next
  cmp #GR_S
  bcs @next
@found:
  stx exp_lesson
  jmp trn_picker_move
@none:
  ; Only the current lesson may qualify. Leave the selection intact.
  lda #$81
  sta exp_arm
  lda #76
  sta exp_tmp6
  lda exp_tmp4
  beq :+
  lda #(st_no_improve-st_board_flipped)
  bne :++
:
  lda #(st_no_new-st_board_flipped)
:
  jsr trn_board_text
  jmp trn_publish

; Preserve edits through the first confirm edge, including a held
; chord on that poll. A later cancel still takes priority. Continue
; sampling both controllers so the coach sees real releases.
trn_pending_keys:
  lda trn_page_keys
  and #(BTN_A|BTN_START)
  beq @open
  lda padnew
  and #BTN_B
  ora trn_page_keys
  rts
@open:
  lda pad1
  ora pad2
  sta trn_page_held
  lda padnew
  ora trn_page_keys
  rts

trn_picker_tick:
  jsr trn_pending_keys
  sta padnew
  lda #0
  sta trn_page_keys
  ; Cancel before edits from either port can change the remembered selection.
  bit padnew
  bvc :+
  jmp call_enter_menu
:
  lda exp_lesson
  sta exp_tmp7
  ; Sample real edges before repeat. Allow eight input polls for
  ; the other button, including when the first press changed pages.
  ldx #0
  ; Opposing fresh edges cancel only their own axis. Ignore conflicting
  ; UP before it can turn SELECT into a backwards page turn.
  lda padnew
  and #(BTN_UP|BTN_DOWN)
  cmp #(BTN_UP|BTN_DOWN)
  bne :+
  eor padnew
  sta padnew
  jmp @set
:
  ; RIGHT + SELECT swaps lists. As with UP + SELECT, restore
  ; the original selection if the first edge already moved it.
  lda trn_page_held
  ora padnew
  and #(BTN_LEFT|BTN_RIGHT|BTN_SELECT|BTN_UP)
  cmp #(BTN_RIGHT|BTN_SELECT)
  beq @side
  lda trn_page_held
  ora padnew                ; the whole chord can fit inside a redraw
  and #(BTN_SELECT|BTN_UP|BTN_RIGHT)
  beq @set
  and #(BTN_SELECT|BTN_UP)
  cmp #(BTN_SELECT|BTN_UP)
  beq @both
  lda padnew
  beq @age
  and #(BTN_SELECT|BTN_UP|BTN_RIGHT)
  beq @set
  lda exp_lesson
  sta trn_page_from
  ldx #8
  bne @set
@age:
  ldx trn_page_grace
  beq @normal
  dex
@set:
  stx trn_page_grace
@normal:
  jsr call_msr_tick
  lda padnew
  and #BTN_SELECT
  bne @forward
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT)
  beq @vertical
  cmp #(BTN_LEFT|BTN_RIGHT)
  beq @vertical
  jmp trn_find
@side:
  ldy #(BTN_RIGHT|BTN_SELECT)
  bne @chord
@both:
  ldy #(BTN_UP|BTN_SELECT)
@chord:
  sty tmp0
  tya
  and padnew
  beq @set
  jsr msr_reset
  cmp tmp0
  lda exp_lesson
  bcs @choose
  ldx trn_page_grace
  beq @choose
  lda trn_page_from
@choose:
  ldx #0
  stx trn_page_grace
  cpy #(BTN_UP|BTN_SELECT)
  beq @back
  sta exp_lesson
  lda trn_list_side
  eor #TRN_MIRROR_PAGE
  sta trn_list_side
  sta trn_mirror
  lda #$FF                 ; force a full page, including all grades
  sta exp_tmp7
  jmp trn_picker_move
@back:
  cmp #TRN_FIRST_PAGE
  bcs :+
  lda #((TRN_LESSONS-1) & $F8)
  bne @page
:
  and #$F8
  sbc #8                  ; carry set above
  cmp #TRN_FIRST_PAGE
  bcs @page
  lda #0
  beq @page
@forward:
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @fellow
  and #$F8
  clc
  adc #8
  cmp #TRN_LESSONS
  bcc @page
  lda #0
  beq @page
@fellow:
  lda #TRN_FIRST_PAGE
@page:
  tax
@select:
  stx exp_lesson
  jmp trn_picker_move
@vertical:
  lda padnew
  and #(BTN_DOWN|BTN_UP)
  beq @nb
  ldx exp_lesson
  cmp #BTN_UP
  beq @up
  inx
  cpx #TRN_LESSONS
  bcc @select
  ldx #0
  beq @select
@up:
  dex
  bpl @select
  ldx #(TRN_LESSONS-1)
  bne @select
@nb:
trn_picker_buttons:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  lda #0
  sta exp_retries
  jmp trn_coach_enter
@ret:
  rts

; -------------------------------------------------------------
;  Mascot Instructor Coach Card (ESCR_TRN_COACH)
; -------------------------------------------------------------
trn_load_best:
  lda #0
  sta trn_faster
  sta trn_best
  sta trn_best+1
  lda sram_status
  bpl @done
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  clc
  adc trn_mirror
  jsr trn_time_address
  lda (exp_ui_ptr),y
  sta trn_best
  iny
  lda (exp_ui_ptr),y
  sta trn_best+1
@done:
  rts

trn_print_best:
  lda trn_best+1
  sta exp_tmp1
  lda trn_best
  jmp trn_print_frames

trn_coach_enter:
  lda #0
  sta trn_race
  ldx trn_path_step
  bne :+                   ; paths always start on the regular side
  lda trn_list_side
:
  sta trn_mirror
  jsr trn_load_best
  ldx #ESCR_TRN_COACH
  jsr ui_enter_card
  jmp trn_coach_draw

trn_card_frame:
  ldx #<b1_coach_attr
  ldy #>b1_coach_attr
  jmp ui_card

; Y indexes the final token of the previous line.
trn_next_text:
  tya
  sec
  adc exp_ui_ptr
  sta exp_ui_ptr
  bcc :+
  inc exp_ui_ptr+1
:
  rts

trn_coach_draw:
  jsr trn_card_frame

  ; Gold Banner (row 2): LESSON X - BRIEFING
  b1_text 2, 5, str_coach_hdr
  lda exp_lesson
  jsr ui_one_based
  lda trn_mirror
  beq :+
  b1_text 2, 16, st_board_flipped
  jmp :++
:
  lda #(str_coach_hdr2-trn_grad)
  jsr trn_short_text
:

  ; Instructor role line (row 7)
  ui_position 7, 4
  jsr trn_instructor

  ; Divider row 9
  lda #9
  jsr ui_divider

  ; Lesson title (row 5)
  ui_position 5, 4
  ldx exp_lesson
  jsr trn_show_name

  ; The title leaves the pointer and Y on the token containing its terminator.
  lda #11
  sta exp_tmp4
@tip:
  jsr trn_next_text
  lda exp_tmp4
  ldx #3
  jsr ui_set_rc
  jsr b1_puts              ; Y points at the last token
  inc exp_tmp4
  inc exp_tmp4
  lda exp_tmp4
  cmp #17
  bcc @tip

  ; Reopen the original advice without reinitializing a retry or a path.
  lda exp_screen
  cmp #ESCR_TRN_RES
  bne :+
  b1_text 17, 3, str_trn_rf1
  jsr ui_strip
  .byte $E0, $26,$05,$01,$00,$00,$00,$00,$88
  jmp @line
:
  lda trn_best
  ora trn_best+1
  bne @clock
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs @practice
  b1_text 17, 3, st_controls
  jsr ui_strip
  .byte $E0, $22,$00,$05,$00,$05,$01,$00,$88
  jmp @line
@practice:
  b1_text 17, 3, st_practice
  jsr ui_strip
  .byte $E0, $22,$00,$05,$01,$00,$05,$00,$88
  jmp @line
@clock:
  b1_text 17, 3, st_best
  jsr trn_print_best
  lda #(st_race-trn_grad)
  jsr trn_short_text
  jsr ui_strip
  .byte $E0, $22,$00,$00,$00,$05,$01,$00,$88

@line:
  ; Divider row 18
  lda #18
  jsr ui_divider

  ; Objective & Par (rows 20, 22)
  b1_text 20, 3, str_coach_obj
  ldx exp_lesson
  jsr trn_show_obj

  b1_text 22, 3, str_coach_par
  jsr trn_draw_par

  ui_position 22, 23
  jsr trn_progress
  lda exp_screen
  cmp #ESCR_TRN_RES
  bne @brief
  lda #24
  jsr ui_divider
  b1_text 25, 3, st_tip_back
  b1_text 26, 3, str_trn_rp2
  jsr ui_strip
  .byte $F0, $66,$55,$10,$00,$45,$11,$00,$88
  jmp @tutor
@brief:
  ; Paths use the regular profile even on a Mirror list.
  lda trn_mirror
  beq :+
  b1_text 23, 3, st_base_path
  jmp @preview
:
  b1_text 23, 3, st_path
@preview:
  jsr trn_path_preview
  jsr ui_strip
  .byte $F0, $66,$05,$40,$10,$05,$40,$00,$88
  b1_text 25, 3, str_study
  lda trn_path_step
  beq @offer
  jsr ui_fifths
  lda trn_path_step
  cmp #5
  beq @footer
  lda #UI_ARROW
  sta PPUDATA
  ldx trn_path_pos
  lda trn_paths+PATH_COUNT,x
  jsr ui_one_based
  b1_text 8, 3, st_next
  jsr trn_path_next
  jsr trn_destination
  jmp @footer
@offer:
  lda trn_mirror
  beq :+
  b1_text 25, 16, st_base_offer
  jmp :++
:
  b1_text 25, 16, str_offer
:
  ; DOWN steps through the preview without committing to a full path.
  jsr ui_strip
  .byte $D0, $26,$05,$00,$00,$00,$00,$00,$88
  b1_text 8, 3, st_browse
  jsr trn_path_next
  jsr trn_destination
@footer:

  ; Footer (row 26)
  lda #24
  jsr ui_divider

  lda trn_mirror
  beq :+
  b1_text 26, 3, st_flip_back
  jsr ui_strip
  .byte $F0, $66,$05,$40,$10,$05,$10,$00,$88
  jmp @tutor
:
  b1_text 26, 3, str_coach_foot

@tutor:
  ; professor tutor beside the lesson briefing header (idle / talking)
  lda #$F4
  ldx #208
  ldy #36
  jsr call_card_tutor
  jmp screen_on

trn_progress:
  ; Grade and stars belong to the displayed side, even on older
  ; profiles without a time. No grade also covers unavailable SRAM.
  ldx exp_lesson
  jsr trn_grade
  jsr ui_put_grade
  jsr ui_space
  txa                      ; X holds the displayed grade, Y its offset
  beq @stars
  iny
  iny
  lda (exp_ui_ptr),y
  and #3
@stars:
  ldx #'3'
  jmp ui_ratio

; trn_budgets packs speed, par and instructor in 2, 3 and 3 bits.
trn_prepare_budget:
  jsr trn_budget
  sta exp_caps_par
  sty P1::speed
  ; Every goal starts with its rule. A negative tag uses the
  ; capsule budget as its target. Keep X for the instructor.
  ldy trn_obj_offset,x
  lda trn_goals,y
  and #15
  sta exp_obj_type
  lda trn_goals,y
  bmi @each
  lsr
  lsr
  lsr
  lsr
  bpl @set
@each:
  lda exp_caps_par
@set:
  sta exp_obj_param
  rts

; X = lesson, A = par, Y = speed. Check the index before the bank
; switch so the header and the board always refer to the same drill.
trn_budget:
  ldx exp_lesson
  cpx #TRN_LESSONS
  bcc :+
  ldx #0
  stx exp_lesson
:
  lda trn_budgets,x
  lsr
  lsr
  lsr
  pha
  lsr
  lsr
  lsr
  tay
  pla
  and #7
  rts

trn_draw_par:
  jsr trn_budget
  ora #'0'
  jsr trn_emit
  lda @speed,y
  jmp trn_short_text
@speed: .byte str_coach_low-trn_grad, str_coach_med-trn_grad, str_coach_hi-trn_grad

; Five columns on every coach card. Mark this lesson even if SELECT
; would start earlier in its path. Grades use the ordinary profile.
trn_path_preview:
  lda trn_mirror
  pha
  lda #0
  sta trn_mirror
  jsr trn_find_path
@next:
  sta exp_tmp6
  tax
  lda trn_paths,x
  cmp exp_lesson
  bne :+
  stx trn_path_pos
  lda #UI_ARROW
  bne @mark
:
  lda #' '
@mark:
  sta PPUDATA
  lda trn_paths,x
  pha
  jsr ui_one_based
  pla
  tax
  jsr trn_grade
  jsr ui_put_grade
  lda exp_tmp6
  clc
  adc #PATH_COUNT
  cmp #TRN_LESSONS
  bcc @next
  pla
  sta trn_mirror
  rts

; Display a lesson without advancing the selection or the path.
trn_destination:
  pha
  jsr ui_one_based
  jsr ui_space
  pla
  tax
  jmp trn_show_name

trn_path_next:
  lda trn_path_pos
  clc
  adc #PATH_COUNT
  cmp #TRN_LESSONS
  bcc :+
  sbc #TRN_LESSONS
:
  tax
  lda trn_paths,x
  rts

trn_path_begin:
  jsr trn_find_path
  jmp trn_path_load

trn_find_path:
  ldx #TRN_LESSONS-1
@find:
  lda trn_paths,x
  cmp exp_lesson
  beq @found
  dex
  bpl @find
@found:
  txa
@first:
  cmp #PATH_COUNT
  bcc :+
  sbc #PATH_COUNT
  bcs @first
:
  rts
trn_path_load:
  sta trn_path_pos
  tax
  lda trn_paths,x
  sta exp_lesson
  inc trn_path_step
  jmp trn_coach_enter

trn_coach_tick:
  lda padnew
  and #BTN_B
  beq @ngo
  lda #11
  jsr audio_sfx
  jmp trn_picker_enter
@ngo:
  lda exp_arm
  cmp #2
  beq @tips
  lda padnew
  and #BTN_UP
  beq :+
@flip:
  lda trn_mirror
  eor #TRN_MIRROR_PAGE
  sta trn_mirror
  jsr trn_load_best
  jmp trn_study
:
  lda trn_path_step
  bne :+
  lda padnew
  and #BTN_SELECT
  bne trn_path_begin
  lda padnew
  and #BTN_DOWN
  beq :+
  jsr trn_path_next
  sta exp_lesson
  jmp trn_coach_enter
:
  lda padnew
  and #BTN_LEFT
  beq :+
@race:
  lda trn_best
  ora trn_best+1
  beq @start
  lda #1
  sta trn_race
  bne @launch
:
  lda padnew
  and #BTN_RIGHT
  beq @start
  jmp trn_study
@tips:
  lda padnew
  and #BTN_DOWN
  bne @race
  lda padnew
  and #BTN_UP
  bne @flip
  lda padnew
  and #BTN_LEFT
  beq @start
  lda #1
  sta exp_arm
  ; LEFT reads the tips for the displayed side. UP changes sides.
  jmp trn_coach_draw
@start:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
@launch:
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ret:
  rts

trn_color:
  lda trn_hits,y
  and #$1F
  lsr
  lsr
  lsr
  rts

trn_column:
  and #7
  pha
  lda trn_mirror
  beq :+
  pla
  eor #7
  rts
:
  pla
  rts

; Look up the incoming batch after capsule X (one-based). Return its
; offset in Y, or set Z if none. The study card and the game share this.
trn_volley:
  lda exp_lesson
  cmp #55
  bne :+
  lda #40                   ; fifth series follows Night Watch
  bne @series
:
  cmp #TRN_LINK
  bcs @none
  cmp #36
  bcs @series
  cpx #1
  bne @none
  sec
  sbc #27
  cmp #4
  bcs @none
  bcc @batch
@series:
  cpx #4
  bcs @none
  stx exp_tmp2
  sec
  sbc #36
  sta exp_tmp0
  asl
  adc exp_tmp0
  adc exp_tmp2
  adc #4                   ; lesson 31 occupies two pairs
@batch:
  asl
  tay
  lda trn_hits,y
  rts
@none:
  lda #0
  rts

; Untimed board study. Read the actual staged board and opening pair
; from the preset loader. No gameplay frames or save writes run here.
trn_study:
  jsr screen_off
  jsr hide_sprites
  lda exp_screen
  cmp #ESCR_TRN_COACH
  bne @display
  lda exp_mode
  pha
  lda #EXP_TRAINING
  sta exp_mode
  jsr trn_prepare_budget
  jsr call_exp_apply_preset
  pla
  sta exp_mode
@display:
  lda #2
  sta exp_arm
  jsr ui_blank
@palette_map:
  lda @attr,y
  sta PPUDATA
  iny
  cpy #64
  bne @palette_map
  jsr ui_draw_shell

  lda exp_screen
  cmp #ESCR_PUZ_RES
  bne @lesson
  ui_position 2, 3
  lda #3
  sta exp_arm
  lda trn_step
  bpl :+
  and #127
  sta trn_step
  inc exp_arm
  bne @boards              ; comparison supplies its own heading below
:
  lda #(st_board_case-st_board_flipped)
  jsr trn_board_text
  jsr ui_case_number
  jmp @boards
@lesson:
  ; Four tiles for the number, seventeen for the title, then a gap
  ; before MIRROR. Keep the same heading throughout drop review.
  ui_position 2, 2
  lda exp_lesson
  jsr trn_list_number
  ldx exp_lesson
  jsr trn_show_name
  lda trn_mirror
  beq @boards
  b1_text 2, 24, st_board_flipped
@boards:
  ; Lock arrows take precedence when a marked row lands on a tick.
  ldx #2
  jsr @scale
  lda exp_screen
  cmp #ESCR_TRN_COACH
  beq @opening
  ldx #29
  jsr @scale
  ui_position 4, 5
  ldx #(st_board_compare-st_board_flipped)
  lda trn_step
  beq :+
  ldx #(st_board_locked-st_board_flipped)
  lda exp_arm
  cmp #4
  bne :+
  ldx #(st_board_coach-st_board_flipped)
:
  txa
  jsr trn_board_text
  ; Mirror the left bottle's attributes onto columns 20..27.
  ldx #9
@mirror:
  lda #$23
  sta PPUADDR
  txa
  clc
  adc #$C3
  sta PPUADDR
  lda #$AA
  sta PPUDATA
  lda @attr,x
  sta PPUDATA
  sta PPUDATA
  lda #$AA
  sta PPUDATA
  txa
  adc #8
  tax
  cpx #48
  bcc @mirror
  lda trn_step
  beq @overview
  jsr @show_step
  jsr @mark_locks
  jmp @foot
@overview:
  ldy #4
  ldx #REVIEW_READ_LOCK_VECTOR
  jsr bank_call_y
  ldx #3
  jsr @bottle
  ldx #19
  jsr @live
  jmp @foot
@opening:
  ; FIRST and NEXT already cover a two-drop lesson. Show longer
  ; sequences across the top, excluding the unused preview after par.
  lda exp_caps_par
  cmp #3
  bcc @short
  ui_position 30, 10
  lda #0
  sta PPUDATA
  lda #$A0
  sta PPUDATA
  sta PPUDATA
  sta PPUDATA
  lda #0
  sta PPUDATA
  ui_position 4, 3
  ldx #24
  jsr @four
  ldx #0
@order:
  jsr ui_space
  inx
  ldy pills,x
  jsr @pill
  cpx exp_caps_par
  bcc @order
@short:
  ldx #3
  jsr @live
  lda #6
  ldy #0
  jsr @turns
  lda exp_caps_par
  cmp #2
  bcc :+                   ; no second drop to plan in a one-drop drill
  lda #10
  ldy #1
  jsr @turns
:
  ui_position 13, 15
  jsr trn_par_label
  ldx P1::speed
  lda @speed,x
  jsr trn_board_text

  ldx #1
  jsr trn_volley
  bne @incoming
  ui_position 16, 14
  lda #(st_board_germs-st_board_flipped)
  jsr trn_board_text
  ldx #$F5
  jsr @three
  ui_position 18, 14
  lda #(st_board_junk-st_board_flipped)
  jsr trn_board_text
  ldx #$E1
  jsr @three
  ui_position 20, 14
  lda #(st_board_link-st_board_flipped)
  jsr trn_board_text
  ldy #2
  jsr @pill
  jmp @foot

@incoming:
  ui_position 14, 15
  lda #(st_board_after-st_board_flipped)
  jsr trn_board_text
  ui_position 15, 18
  jsr @numbers
  lda #1
  sta exp_tmp5
@batch:
  ldx exp_tmp5
  jsr trn_volley
  beq @foot
  sty exp_tmp4
  lda exp_tmp5
  asl
  clc
  adc #15
  ldx #15
  jsr ui_set_rc
  lda exp_tmp5
  ora #'0'
  jsr ui_put_spaced
  sta PPUDATA
  ldx #0
@column:
  ldy exp_tmp4
@check:
  lda trn_hits,y
  jsr trn_column
  sta exp_tmp0
  cpx exp_tmp0
  beq @hit
  iny
  lda trn_hits-1,y
  bmi @check
  bpl @empty
@hit:
  jsr trn_color
  ora #$E0
  bne @put
@empty:
  lda #$E0
@put:
  sta PPUDATA
  inx
  cpx #8
  bne @column
  inc exp_tmp5
  bne @batch
@foot:
  lda #24
  jsr ui_divider
  ui_position 25, 3
  lda exp_screen
  cmp #ESCR_PUZ_RES
  bne @drill
  lda exp_arm
  cmp #4
  bne :+
  ldx #CASE_CUE_VECTOR
  jsr bank_call
  jmp @review_actions
:
  lda puz_pauses
  ora puz_moves
  beq :+
  jsr puzzle_receipt
  jsr ui_space
  lda exp_grade
  jsr ui_put_grade
  jmp @review_actions
:
  lda #(st_board_caps-st_board_flipped)
  jsr trn_board_text
  jsr preset_put_caps
  jmp @review_actions
@drill:
  ldx exp_lesson
  jsr trn_show_obj
  ui_position 25, 25
  jsr trn_progress
  ; Race the side on display. Review screens have their own step controls.
  lda exp_screen
  cmp #ESCR_TRN_COACH
  bne @review_actions
  lda trn_best
  ora trn_best+1
  beq @controls_row
  ui_position 26, 3
  lda #(st_board_race-st_board_flipped)
  jsr trn_board_text
  jsr trn_print_best
  jmp @controls_row
@review_actions:
  lda exp_result
  cmp #1
  beq @won
  b1_text 26, 3, st_review_miss
  jsr ui_strip
  .byte $F0, $6E,$5F,$AF,$AF,$9F,$AF,$9F,$AB
  jmp @controls_row
@won:
  ui_position 26, 4
  lda #(st_review_pass-trn_grad)
  ldx review_final
  beq :+
  lda #(st_review_end-trn_grad)
:
  jsr trn_short_text
  b1_text 26, 11, st_review_keys
  b1_text 27, 2, st_win_back
  jsr ui_strip
  .byte $F0, $6E,$9F,$6F,$9F,$AF,$6F,$AF,$AB
  jmp @present
@controls_row:
  ui_position 27, 3
  ldx #(st_board_controls-st_board_flipped)
  lda exp_screen
  cmp #ESCR_TRN_COACH
  beq :+
  ldx #(st_board_back-st_board_flipped)
  cmp #ESCR_PUZ_RES
  bne :+
  lda exp_result
  cmp #2
  bne :+
  ldy hint_turn
  iny
  cpy trn_step
  bne :+
  ldx #(st_swap-st_board_flipped)
:
  txa
  jsr trn_board_text
@present:
  jsr prepare_card
  ; Gameplay colors in palette zero, including the Pastel variant.
  jsr b1_palette_start
@pal:
  lda palette,x
  sta PPUDATA
  inx
  cpx #4
  bne @pal
  jmp show_prepared_card
@mark_locks:
  ; Highlight the bottom or left half on the numbered column rail.
  ldx trn_step
  lda trn_col-1,x
  ldx #3
  jsr @highlight
  lda exp_arm
  cmp #4
  bne :+
  ; In Compare the second board is the coach lock, not a resolved drop.
  ldx hint_turn
  lda hint_target,x
  and #$7F
  pha
  lsr
  lsr
  lsr
  clc
  adc #6
  ldx #29
  jsr ui_set_rc
  lda #UI_LEFT_ARROW
  sta PPUDATA
  pla
  and #7
  clc
  adc #1
  ldx #19
  jsr @highlight
:
  rts
@highlight:
  tay
  stx exp_tmp1
  clc
  adc exp_tmp1
  tax
  lda #23
  jsr ui_set_rc
  tya
  clc
  adc #UI_INVERSE_ZERO
  sta PPUDATA
  rts
@show_step:
  ldx trn_step
  lda trn_credit-1,x
  beq @stats
  asl
  ldy #(st_hit-st_board_flipped)
  bcc :+
  ldy #(st_miss-st_board_flipped)
:
  ui_position 7, 14
  tya
  jsr trn_board_text
@stats:
  ; The six tiles between bottles fit a two-digit counter and label.
  ldx #0
  stx exp_tmp4
@stat:
  lda exp_tmp4
  asl
  clc
  adc exp_tmp4
  adc #6
  ldx #13
  jsr ui_set_rc
  lda exp_tmp4
  asl
  asl
  tax
  jsr @four
  lda exp_tmp4
  asl
  asl
  asl
  clc
  adc trn_step
  tax
  lda trn_step
  cpx #8
  bcc :+
  ; The four per-drop arrays are spaced eight bytes apart.
  lda trn_waves-9,x
:
  cmp #10
  bcs @double
  ldx #' '
  stx PPUDATA
  ora #'0'
  sta PPUDATA
  jmp @more
@double:
  jsr ui_put2d
@more:
  inc exp_tmp4
  lda exp_tmp4
  cmp #5
  bcs @preview
  cmp #3
  bne @stat
  lda exp_arm
  cmp #4
  bne @stat
  ; Compare the two anchors beneath the matching column and row labels.
  ui_position 14, 14
  ldx #12
  jsr @four
  ui_position 15, 13
  ldx trn_step
  lda trn_col-1,x
  jsr @to_coach
  and #7
  jsr ui_one_based
  ui_position 17, 14
  ldx #16
  jsr @four
  ui_position 18, 13
  ldx trn_step
  lda trn_row-1,x
  jsr @to_coach
  lsr
  lsr
  lsr
  jsr ui_one_based
@preview:
  ; Show the preview visible when this capsule was played. Preset
  ; queues start at index one and include the preview after the par lock.
  ui_position 21, 14
  ldx #20
  jsr @four
  ui_position 22, 15
  ldx trn_step
  ldy pills+1,x
  jsr @pill
  ; $23EB and $23EC. Use the gameplay palette only below NEXT.
  ui_position 31, 11
  lda #$2A
  sta PPUDATA
  lda #$8A
  sta PPUDATA
  ; Mark the row of the left or bottom half of the capsule.
  ldx trn_step
  lda trn_row-1,x
  clc
  adc #5
  ldx #2
  jsr ui_set_rc
  lda #UI_ARROW
  sta PPUDATA
  ldx trn_step
  ldy #4
  ldx #REVIEW_READ_LOCK_VECTOR
  jsr bank_call_y
  jsr @player_lock
  lda trn_step
  cmp #7
  beq @last_drop
  lda exp_arm
  cmp #4
  beq @coach_board
  ldy #4
  ldx #REVIEW_READ_AFTER_VECTOR
  jsr bank_call_y
  jmp @right
@coach_board:
  lda #<mask1
  sta exp_ui_ptr
  lda #>mask1
  sta exp_ui_ptr+1
  ldy hint_turn
  lda hint_target,y
  and #$7F
  ldx #8
  jsr @bracket
@right:
  ldx #19
  jmp @bottle
@last_drop:
  ldx #19
  jmp @live

@player_lock:
  ldy trn_step
  lda trn_row-1,y
  asl
  asl
  asl
  clc
  adc trn_col-1,y
  sec
  sbc #9                   ; one-based row and column to board offset
  ldx #0
  jsr @bracket
  ldx #3
  jmp @bottle

; The lock snapshot already records which half is linked. A is the
; left or bottom cell. X selects the player or coach sprite pair.
@bracket:
  tay
  and #$78
  clc
  adc #47
  sta oam,x
  sta oam+4,x
  tya
  and #7
  asl
  asl
  asl
  adc #32
  cpx #8
  bcc :+
  ora #128
:
  sta oam+3,x
  sta oam+7,x
  lda #$20                 ; behind the artwork, visible in the border
  sta oam+2,x
  lda (exp_ui_ptr),y
  and #$50
  beq @single
  cmp #$40
  bcc @vertical
  lda oam+3,x
  clc
  adc #8
  sta oam+7,x
  lda #$60
  ldy #$7C
  bne @pair
@vertical:
  lda oam,x
  sec
  sbc #8
  sta oam+4,x
  lda #$A0
  ldy #$7D
@pair:
  sta oam+6,x
  tya
  sta oam+1,x
  sta oam+5,x
  rts
@single:
  lda #$FF
  sta oam+4,x
  lda #$7E
  sta oam+1,x
  rts

@to_coach:
  jsr ui_put2d
  lda #UI_ARROW
  sta PPUDATA
  ldx hint_turn
  lda hint_target,x
  and #$7F                 ; skip the tuck flag
  rts
@four:
  ldy #4
@label:
  lda @labels,x
  sta PPUDATA
  inx
  dey
  bne @label
  rts
@labels: .byte "DROPWAVELINECOL ROW NEXTPLAN"

@live:
  lda #<board1
  sta exp_ui_ptr
  lda #>board1
  sta exp_ui_ptr+1
@bottle:
  stx exp_tmp6
  lda #5
  jsr ui_set_rc
  lda #UI_TL
  sta PPUDATA
  jsr @rule
  lda #UI_TR
  sta PPUDATA
  lda #0
  sta exp_tmp5
@row:
  lda exp_tmp5
  lsr
  lsr
  lsr
  clc
  adc #6
  ldx exp_tmp6
  jsr ui_set_rc
  lda #UI_V
  sta PPUDATA
  ldy exp_tmp5
@cell:
  lda (exp_ui_ptr),y
  tax
  lda cell_tile,x
  ora #$60
  sta PPUDATA
  iny
  tya
  and #7
  bne @cell
  lda #UI_V
  sta PPUDATA
  sty exp_tmp5
  cpy #128
  bne @row
  lda #22
  ldx exp_tmp6
  jsr ui_set_rc
  lda #UI_BL
  sta PPUDATA
  jsr @rule
  lda #UI_BR
  sta PPUDATA
  lda #23
  ldx exp_tmp6
  inx
  jsr ui_set_rc
  jmp @numbers

; A = top row, Y = queue offset. Text preserves X.
@turns:
  sta exp_tmp5
  ldx #15
  jsr ui_set_rc
  tya
  tax
  lda @turn_label,x
  jsr trn_board_text
  ldy pills+1,x
  jsr @pill
  ; Show each first turn from spawn. A puts the left half on top,
  ; B puts the right half on top. Mirror keeps the capsule order.
  jsr ui_space
  lda pill_a,y
  ora #$EC
  jsr ui_put_spaced
  lda pill_b,y
  ora #$EC
  sta PPUDATA
  jsr @turn_row
  lda pill_b,y
  ora #$F0
  jsr ui_put_spaced
  lda pill_a,y
  ora #$F0
  sta PPUDATA
  jsr @turn_row
  lda #'A'
  jsr ui_put_spaced
  lda #'B'
  sta PPUDATA
  rts

@turn_row:
  inc exp_tmp5
  lda exp_tmp5
  ldx #27
  jmp ui_set_rc
@pill:
  lda pill_a,y
  ora #$E4
  sta PPUDATA
  lda pill_b,y
  ora #$E8
  sta PPUDATA
  rts
@rule:
  ldx #8
  lda #UI_H
@dash:
  sta PPUDATA
  dex
  bne @dash
  rts
@three:
  stx PPUDATA
  inx
  stx PPUDATA
  inx
  stx PPUDATA
  rts
; Color-zero slots in the capsule tiles hold compact row numbers.
@scale:
  ldy #16
@tick:
  tya
  clc
  adc #5
  jsr ui_set_rc
  tya
  ora #$E0
  sta PPUDATA
  dey
  dey
  dey
  dey
  bne @tick
  rts
@numbers:
  ldx #'1'
@digit:
  stx PPUDATA
  inx
  cpx #'9'
  bne @digit
  rts
@turn_label: .byte st_board_first-st_board_flipped, st_board_next-st_board_flipped
@speed: .byte st_board_low-st_board_flipped, st_board_med-st_board_flipped, st_board_hi_sp-st_board_flipped
@attr:
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  .byte $AA,$0A,$0A,$AA,$AA,$AA,$0A,$8A
  .byte $AA,$00,$00,$AA,$AA,$AA,$0A,$8A
  .byte $AA,$00,$00,$A6,$55,$55,$59,$AA
  .byte $AA,$00,$00,$AA,$22,$00,$88,$AA
  .byte $AA,$A0,$A0,$AA,$A2,$A0,$A8,$AA
  .byte $6E,$AF,$6F,$AF,$6F,$6F,$AF,$AB
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

trn_launch_play:
  jsr trn_load_best
  lda #EXP_TRAINING
  sta exp_mode
  jsr trn_prepare_budget
  lda trn_budgets,x
  and #7
  sta P1::avatar
  jmp call_start_round_b0

; -------------------------------------------------------------
;  Live Training Objective Evaluator
; -------------------------------------------------------------
record_drop:
  ldx exp_caps_used
  lda exp_cur_waves
  sta trn_waves,x
  lda exp_cur_lines
  sta trn_lines,x
  lda P1::px
  clc
  adc #1
  sta trn_col,x
  lda P1::py
  clc
  adc #1
  sta trn_row,x
  ldy #4
  ldx #REVIEW_AFTER_VECTOR
  jsr bank_call_y
  ; Both modes are still in Bank 1 here. Collect the stats once,
  ; before the evaluator advances exp_caps_used or checks the goal.
  ; X is still the lock index. Keep the verdict alongside the snapshot.
  lda #0
  sta trn_credit,x
  lda exp_obj_type
  cmp #OBJ_PULSE
  bne :+
  ; A setup lock is neutral. Count every line, including gravity clears.
  lda exp_cur_lines
  beq @track
  inc trn_credit,x
  clc
  adc exp_successes
  sta exp_successes
  jmp @track
:
  cmp #OBJ_RUN
  bne :+
  lda exp_cur_lines
  beq @missed
  bne @credit
:
  cmp #OBJ_SEND
  bne @relay
  lda exp_cur_lines
  jmp @qualify
@relay:
  cmp #OBJ_RELAY
  bne @track
  lda exp_cur_waves
@qualify:
  cmp #2
  bcc @missed
@credit:
  inc trn_credit,x
  inc exp_successes
  jmp @track
@missed:
  dec trn_credit,x
  lda first_miss
  bne @track
  ldx exp_caps_used
  inx
  stx first_miss
@track:
  lda exp_cur_waves
  cmp exp_max_chain
  bcc @nc
  sta exp_max_chain
@nc:
  lda exp_cur_lines
  cmp exp_max_lines
  bcc @nl
  sta exp_max_lines
@nl:
  lda #0
  sta exp_cur_waves
  sta exp_cur_lines
  rts

trn_eval_lock:
  ; A volley or blocked spawn can end play without a new lock.
  lda exp_lock_flag
  beq @germs
  lda #0
  sta exp_lock_flag
  inc exp_caps_used

  lda exp_obj_type
  cmp #OBJ_TIME
  bne @germs
  ; Active frame counter resets on launch, freezes on pause.
  ldx exp_obj_param
  lda trn_limit_lo-4,x
  cmp gframe
  lda trn_limit_hi-4,x
  sbc gframe+1
  bcs @germs
@expired:
  jmp @failed
@germs:
  jsr preset_goal
  bmi @expired
  beq @not_met
  ; Resolution is part of the time. Ties keep the old clock.
  lda trn_best
  ora trn_best+1
  beq @best
  lda gframe
  cmp trn_best
  lda gframe+1
  sbc trn_best+1
  bcc @best
  lda trn_race
  beq @success
  lda #$FF                 ; objective met, time to beat missed
  sta trn_faster
  jmp @failed
@best:
  lda #1
  sta trn_faster
@success:
  jsr preset_pass
  .assert GR_S = 5 .and GR_A = 4, error, "star conversion"
  dex
  dex
  stx exp_stars
  jsr trn_record_clear
  lda #4
  jsr audio_song
  jmp trn_result_enter

@not_met:
  lda P1::state
  ; A scheduled volley can still win at par (Free Finish, Rain Check).
  cmp #ST_SPAWN
  bne @par
  ldx exp_caps_used
  jsr trn_volley
  beq @par
  ldx #0
@queue:
  lda trn_hits,y
  jsr trn_column
  sta gq_col,x
  jsr trn_color
  sta gq_clr,x
  iny
  inx
  lda trn_hits-1,y
  bmi @queue
  stx gq_n
  rts
@par:
  lda exp_caps_used
  cmp exp_caps_par
  bcc @keep
@failed:
  lda #2
  sta exp_result
  lda #0
  sta exp_grade
  sta exp_stars
  lda #5
  jsr audio_song
  jmp trn_result_enter
@keep:
  rts

; Replaying a passed lesson can improve any one of four records.
; Leave both save slots alone if the entire result is already covered.
trn_record_clear:
  lda trn_faster
  bne @save
  ldx exp_lesson
  jsr trn_grade             ; Y points at the grade in the active profile
  cmp exp_grade
  bcc @save
  iny
  lda (exp_ui_ptr),y
  and #7
  beq @save                 ; older profile missing a capsule count
  cmp exp_caps_used
  beq @stars
  bcs @save
@stars:
  iny
  lda (exp_ui_ptr),y
  and #3
  cmp exp_stars
  bcc @save
  rts
@save:
  jmp call_save_training_b2

; -------------------------------------------------------------
;  Training Result Card (ESCR_TRN_RES)
; -------------------------------------------------------------
trn_result_enter:
  ldx #ESCR_TRN_RES
  jsr ui_enter_card

trn_result_draw:
  jsr trn_card_frame
  jsr preset_spawn_blocked
  bcs @mirror_tag
  ui_position 2, 6
  lda exp_result
  cmp #1
  bne @ft
  lda #(str_trn_pass-trn_grad)
  bne @pt
@ft:
  lda trn_faster
  bpl :+
  lda #(st_late-trn_grad)
  bne @pt
:
  lda #(str_trn_fail-trn_grad)
@pt:
  jsr trn_short_text

@mirror_tag:
  lda trn_mirror
  beq :+
  b1_text 2, 23, st_board_flipped
:
  lda exp_result
  cmp #2
  bne :+
  b1_text 5, 5, st_tip_review
  jsr ui_strip
  .byte $C8, $A2,$A1,$A0,$A1,$A0,$A1,$A0,$A8
  jmp :++
:
  b1_text 5, 5, str_review
  jsr ui_strip
  .byte $C8, $A2,$A5,$A1,$A0,$A4,$A0,$A0,$A8
:
  jsr trn_clock_result
  ; Lesson name (row 7)
  ui_position 7, 5
  ldx exp_lesson
  jsr trn_show_name

  ; Capsules used / Par (row 10)
  b1_text 10, 5, str_trn_rcaps
  jsr preset_put_caps

  ; The neck and remaining germs are independent parts of the goal.
  lda exp_obj_type
  beq trn_finish_stats
  cmp #OBJ_NECK_CLR
  bne :+
  b1_text 11, 5, st_blocked
  jsr neck_occupied
  jsr ui_put2d
  jmp trn_result_grade
:
  cmp #OBJ_HOLD
  bne trn_report_germs
  lda exp_caps_used
  cmp exp_caps_par
  bcs trn_finish_stats
  lda exp_max_lines
  beq trn_result_grade
  bne trn_report_germs
trn_finish_stats:
  jsr ui_last_drop
  jmp trn_result_grade
trn_report_germs:
  lda P1::vcount
  bne :+
  lda exp_result
  cmp #2
  bne trn_result_grade
  b1_text 11, 5, str_lesson_cleared
  jmp trn_result_grade
:
  b1_text 11, 5, st_germs
  lda P1::vcount
  jsr ui_put2d
trn_result_grade:
  b1_text 16, 5, str_trn_rstars
  lda exp_stars
  ldx #'3'
  jsr ui_ratio
  jsr trn_feedback

  lda #23
  jsr ui_divider

  lda exp_result
  cmp #1
  bne @retry
  lda trn_path_step
  bne @in_path
  lda exp_lesson
  cmp #TRN_LESSONS-1
  bne @advance
  sta review_final
  b1_text 25, 4, str_trn_end
  jmp @retry_line
@in_path:
  cmp #5
  bne @advance
  sta review_final
  b1_text 25, 4, str_path_end
  jmp @retry_line
@advance:
  b1_text 24, 3, st_next
  lda trn_path_step
  beq :+
  jsr trn_path_next
  jmp @destination
:
  lda exp_lesson
  clc
  adc #1
@destination:
  jsr trn_destination
  b1_text 25, 4, str_trn_rp1
  jmp @retry_line
@retry:
  b1_text 25, 4, str_trn_rf1
@retry_line:
  b1_text 26, 4, str_trn_rp2
  jsr ui_strip
  .byte $F0, $26,$55,$15,$00,$00,$10,$00,$88

  ldx exp_lesson
  jsr trn_grade
  jsr call_result_tutor
  jmp screen_on

; Keep the objective visible on the result screen. Report what
; actually happened, including zero-germ failures.
trn_feedback:
  b1_text 19, 3, str_coach_obj
  ldx exp_lesson
  jsr trn_show_obj
  ui_position 21, 3
  lda trn_race
  beq @regular
  lda trn_faster
  beq @regular              ; missed the underlying objective
  lda trn_best
  ldx trn_best+1
  jmp trn_margin
@regular:
  ldx exp_obj_type
  cpx #OBJ_HOLD
  bne :+
  ; A partial clear on the last allowed drop is late enough.
  lda exp_caps_used
  cmp exp_caps_par
  bcs :+
  lda exp_max_lines
  beq :+
  lda P1::vcount
  beq :+
  lda #(st_early-trn_grad)
  jmp trn_short_text
:
  cpx #OBJ_TIME
  bne @stat
  ldy exp_obj_param
  lda trn_limit_lo-4,y
  ldx trn_limit_hi-4,y
  jmp trn_margin
@stat:
  lda trn_stat_offset,x
  jsr trn_short_text
  ; A germ count needs no target. Otherwise use the same counter
  ; as the evaluator and the Puzzle card. Empty asks for zero cells.
  lda trn_stat_offset,x
  cmp #(st_germs-trn_grad)
  bne @measure
  lda P1::vcount
  jmp ui_put_count
@measure:
  txa
  jsr preset_measure
  ldx exp_obj_type
  cpx #OBJ_EMPTY
  bne :+
  jmp ui_put_count
:
  jmp ui_progress
trn_show_name:
  lda trn_name_lo,x
  sta exp_ui_ptr
  txa
  lsr
  lsr
  lsr
  tay
  lda trn_name_hi,y
  sta exp_ui_ptr+1
@walk:
  txa
  and #7
  beq @ready
  dex
  lda trn_name_lo+1,x
  cmp trn_name_lo,x
  bcs @walk
  inc exp_ui_ptr+1
  bne @walk
@ready:
  jmp b1_puts

trn_show_obj:
  lda trn_obj_offset,x
  clc
  adc #<(trn_goals+1)
  sta exp_ui_ptr
  lda #>(trn_goals+1)
  adc #0
  sta exp_ui_ptr+1
  jmp b1_puts

; Report the absolute difference in active frames before rounding.
trn_difference:
  sec
  sbc gframe
  sta exp_tmp0
  txa
  sbc gframe+1
  sta exp_tmp1
  rts

trn_margin:
  jsr trn_difference
  bcc @behind
  ora exp_tmp0
  bne @ahead
  lda trn_faster
  bmi @race_tie
  lda #(st_margin_exact-trn_grad)
  bne @text
@race_tie:
  lda #(st_margin_tie-trn_grad)
@text:
  jmp trn_short_text
@behind:
  lda #0
  sec
  sbc exp_tmp0
  sta exp_tmp0
  lda #0
  sbc exp_tmp1
  sta exp_tmp1
  lda #(st_margin_over-trn_grad)
  bne @show
@ahead:
  lda #(st_margin_spare-trn_grad)
@show:
  jsr trn_short_text
  lda exp_tmp0
  jmp trn_print_frames

trn_print_frames:
  ldy exp_tmp1
  jsr format_clock
  ldy #1
@tile:
  lda digits,y
  jsr trn_emit
  iny
  cpy #7
  bne @tile
  rts

trn_picker_best:
  jsr trn_load_best
  lda trn_best
  ora trn_best+1
  bne trn_best_text
  rts

trn_clock_result:
  b1_text 8, 3, st_elapsed
  lda gframe+1
  sta exp_tmp1
  lda gframe
  jsr trn_print_frames
  lda trn_faster
  cmp #1
  bne @old
  ; A clear with saving suspended has no PB to compare or update.
  bit sram_status
  bmi @record
  ldx #0
:
  lda @offline,x
  sta PPUDATA
  inx
  cpx #11
  bcc :-
  rts
@offline: .byte "  NOT SAVED"
@record:
  lda #(st_new-trn_grad)
  jsr trn_short_text
  ; First clears have no comparison. Keep the last tile just left
  ; of the tutor at column 26. A blocked neck cannot set a record.
  lda trn_best
  ora trn_best+1
  beq @done
  b1_text 9, 3, st_previous
  jsr trn_print_best
  b1_text 9, 14, st_saved
  lda trn_best
  ldx trn_best+1
  jsr trn_difference
  lda exp_tmp0
  jmp trn_print_frames
@old:
  lda trn_best
  ora trn_best+1
  beq @done
  jsr ui_space
  sta PPUDATA
  jmp trn_best_text
@done:
  rts
trn_best_text:
  lda #(st_best-trn_grad)
  jsr trn_short_text
  jmp trn_print_best


trn_result_tick:
  ; An action on either pad takes priority over browsing the review.
  jsr result_action
  bcc @directions
  bpl :+
  jmp trn_picker_enter
:
  beq @advance
  jmp trn_launch_play
@advance:
  lda trn_path_step
  beq :+
  cmp #5
  bcs @finished
  lda trn_path_pos
  adc #PATH_COUNT
  jmp trn_path_load
:
  inc exp_lesson
  lda exp_lesson
  cmp #TRN_LESSONS
  bcc @next_coach
  lda #0
  sta exp_lesson
@finished:
  jmp trn_picker_enter
@next_coach:
  jmp trn_coach_enter
@directions:
  lda exp_arm
  cmp #2
  beq @review
  lda padnew
  and #BTN_LEFT
  beq :+
  lda exp_arm
  cmp #3
  beq @leave
  lda exp_result
  cmp #2
  bne @ret
  lda #3                   ; advice with result controls
  sta exp_arm
  jmp trn_coach_draw
:
  ; A missed per-drop goal has a one-based entry in the lock history.
  lda padnew
  and #BTN_DOWN
  beq @overview
  lda first_miss
  bne @set
@overview:
  lda padnew
  and #BTN_UP
  beq :+
  lda exp_caps_used
  jmp @set
:
  lda padnew
  and #BTN_RIGHT
  beq @ret
  lda #0
  beq @set
@review:
  jsr review_step
  bcc @leave
  txa
@set:
  sta trn_step
  jmp trn_study
@leave:
  lda padnew
  and #BTN_LEFT
  beq @ret
  jmp trn_result_enter
@ret:
  rts

.segment "BANK1"

; -------------------------------------------------------------
;  Phase 2 Residency Lessons 1-85 Data (BANK1_RO)
; -------------------------------------------------------------
.segment "BANK1_RO"

b1_trn_attr:
  ; Keep every grade row white, including the first and last two.
  .byte $5A,$0A,$00,$00,$00,$F0,$AA,$AA

b1_coach_attr:
  .byte $5A,$AA,$00,$00,$FF,$55,$AA,$AA

; Last legal frame for the four, five and six second deadlines.
trn_limit_lo: .byte <240, <300, <360
trn_limit_hi: .byte >240, >300, >360
; The three low bits of trn_budgets select the instructor. Cards and player
; all use this single roster.
trn_inst_offset:
  .byte trn_grad-trn_grad, trn_monitr-trn_grad, trn_pill-trn_grad, trn_bandge-trn_grad
  .byte trn_petri-trn_grad

trn_stat_offset:
  .byte st_germs-trn_grad, st_waves-trn_grad, st_germs-trn_grad, st_germs-trn_grad
  .byte st_cells-trn_grad, st_sends-trn_grad, st_germs-trn_grad, st_relay-trn_grad
  .byte st_run-trn_grad, st_pulse-trn_grad, st_germs-trn_grad
; VS drops use bits 0-2 for column, 3-4 for color and 7 for
; another hit in this volley. Only lesson 31 needs four hits.
.macro volley c1, x1, c2, x2
  .byte $80+c1*8+x1, c2*8+x2
.endmacro
trn_hits:
  volley 2,1, 3,5
  volley 1,2, 3,6
  volley 2,3, 3,7
  .byte $80+1*8+1, $80+3*8+3
  volley 1,5, 2,7
  ; Each series has three slots. A zero pair ends it early.
  volley 2,2, 2,6
  volley 2,2, 3,6
  .byte 0,0
  volley 1,1, 1,5
  volley 1,1, 3,5
  .byte 0,0
  volley 3,1, 1,5
  volley 1,2, 3,6
  .byte 0,0
  volley 3,2, 3,6
  volley 2,1, 2,5
  volley 1,2, 3,6
  ; Final Shift rebuilds the two lanes after alternating attacks.
  volley 3,4, 1,5
  volley 3,6, 2,7
  volley 1,4, 2,5

trn_page_offset:
  .byte str_trn_sub-trn_grad, str_trn_sub-trn_grad, str_fellow-trn_grad, str_chief-trn_grad
  .byte str_call-trn_grad, str_link-trn_grad, str_long-trn_grad, str_pulse-trn_grad
  .byte str_overtime-trn_grad, str_zero-trn_grad, str_finals-trn_grad

; --- Verified Solvable Lesson Boards & Fixed Capsule Queues ---

.include "lesson_boards.inc"
