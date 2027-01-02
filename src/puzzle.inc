; =====================================================================
;  Case Files: Puzzle Mode Engine & UI (774 Verified Puzzles + Random + Daily Dose)
;  Lives in BANK2 / BANK2_RO alongside scoring.inc and puzzle_data.inc.
; =====================================================================
.segment "BANK2"

; Volatile per-case hint state, outside the graduation cutscene work area.
; The final fifteen bytes of the idle player hold the five coach poses.
hint_entry  = PRESET_WORK+48
hint_row    = PRESET_WORK+48+5
hint_prep   = PRESET_WORK+48+10
hint_high   = $7848     ; orientation of the fifth lock
hint_turns  = $784C     ; remaining orientations packed low bits first
hint_turn   = $784D     ; number of consecutive placements matching the route

puz_filter  = $7849     ; mixed, easy, medium, hard
PUZ_RANDOM = 14
PUZ_DAILY = PUZ_RANDOM + 1
.assert PUZ_COUNT = PUZ_RANDOM * 18, error, "Case category count"


; -------------------------------------------------------------
;  16-bit Xorshift RNG for Puzzle Selection (independent of game RNG)
; -------------------------------------------------------------
puz_rng_step:
  lda exp_puz_rng
  ora exp_puz_rng+1
  bne @nz
  lda nmi_count
  eor #$A5
  ora #1
  sta exp_puz_rng
  lda gframe
  eor #$5A
  sta exp_puz_rng+1
@nz:
  ; x ^= x << 7. The low bit of the old high byte must cross
  ; into bit 7 of the high-byte mask. Also update bit 7 of low.
  lda exp_puz_rng+1
  lsr
  lda exp_puz_rng
  ror
  eor exp_puz_rng+1
  sta exp_puz_rng+1
  bcc :+
  lda exp_puz_rng
  eor #$80
  sta exp_puz_rng
:
  ; x ^= x >> 9, then x ^= x << 8
  lda exp_puz_rng+1
  lsr
  eor exp_puz_rng
  sta exp_puz_rng
  eor exp_puz_rng+1
  sta exp_puz_rng+1
  rts

; One full 252-case bucket fits in a byte. Reject the partial tail.
.assert PUZ_COUNT >= 128, error, "Random draw expects one full bucket"
puz_pick_random:
  jsr puz_rng_step
  cmp #PUZ_COUNT
  bcs puz_pick_random
  ; Split once for both the tier filter and Daily category checks.
  ; Leave X as the category and return the draw in A.
  jsr puz_split_id
  lda puz_filter
  beq @accept
  iny
  cpy puz_filter
  bne puz_pick_random
@accept:
  lda exp_puz_rng+1
  rts

; A = category. Return the group of six for the selected tier.
puz_kind:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc :+
  lda #0
:
  rts
puz_bucket:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc :+
  lda exp_puz_idx
  jsr field_category
  lda @base,x
  clc
  adc exp_puz_diff
  rts
@base:
  .repeat FIELD_COUNT/FIELD_SET, i
    .byte i*3
  .endrepeat
field_category:
  ldx #0
@next:
  cmp #FIELD_SET
  bcc @done
  sbc #FIELD_SET
  inx
  bne @next
@done:
  rts
:
  clc
  asl
  adc exp_puz_cat
  adc exp_puz_diff
  rts

; A = group, Y = index within group. A negative goal points to
; six individual rules instead. Return the goal in A. Keep the rule
; index in X and exp_tmp7 for puz_pointer and the staged caption.
puz_rules:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc :+
@tier:
  cmp #3
  bcc @rule
  sbc #3
  bcs @tier
@rule:
  clc
  adc #60
:
  tax
  lda puz_goals,x
  bpl @done
  and #127
  sty exp_tmp0
  clc
  adc exp_tmp0
  tax
  lda puz_goals,x
@done:
  stx exp_tmp7
  rts

; Compute exp_puz_idx from (exp_puz_cat, exp_puz_diff, exp_puz_sub) when cat < PUZ_RANDOM:
;   idx = (cat * 3 + diff) * 6 + sub = cat * 18 + diff * 6 + sub
puz_calc_idx:
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcs @ret
  jsr puz_bucket
  asl
  sta exp_tmp0
  asl
  adc exp_tmp0
  adc exp_puz_sub
  sta exp_puz_idx
@ret:
  rts

; Read solved byte for puzzle A (0..251) from active SRAM slot -> A
puz_get_solved_byte:
  .assert <SRAM_SLOT_A = 0 .and <SRAM_SLOT_B = 0, error, "puzzle save alignment"
  tay
puz_grade_at_y:
  bit sram_status
  bmi :+
  lda #0
  rts
:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc puz_classic_grade
  jsr packed_case
  bcc :+
  jmp packed_grade
:
  lda sram_slot_ptr+1
  jsr field_grade_ptr
  lda sram_active_version
  cmp #SRAM_FLIP
  lda (exp_ui_ptr),y
  bcs compact_mark
  and #$87
  rts
field_grade_ptr:
  cpy #FIELD_SET
  bcc @first
  adc #>LATE_GRADES-1
  sta exp_ui_ptr+1
  lda puz_page
  beq :+
  lda #FIELD_SET
:
  clc
  adc #<LATE_GRADES-FIELD_SET
  sta exp_ui_ptr
  rts
@first:
  jsr field_page
  sta exp_ui_ptr+1
  lda #FIELD_GRADE
  sta exp_ui_ptr
  rts
field_page:
  clc
  adc #3
  pha
  lda puz_page
  beq :+
  pla
  clc
  adc #4
  rts
:
  pla
  rts
puz_classic_grade:
  lda #SV_PUZ_BASE
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  clc
  adc puz_page
  sta exp_ui_ptr+1
classic_read:
  lda sram_active_version
  cmp #SRAM_COMPACT
  lda (exp_ui_ptr),y
  bcs compact_mark
  rts
compact_mark:
  and #7
  beq @done
  cmp #7
  bcc :+
  lda #0
:
  ora #$80
@done:
  rts

; -------------------------------------------------------------
;  Case Files Selector Screen (ESCR_PUZ_PICK)
; -------------------------------------------------------------
; Stage the six grades before requesting a refresh. The solo match
; mask is idle on the picker and cleared when the next case loads.
; Cache the draw-mode row on entry, while the solo match mask is idle.
; A six-case group contributes to one tier. Count directly in decimal
; so changing filters never scans SRAM during a selector refresh.
puz_totals = mask1+22
puz_count_tiers:
  ldx #21
@copy:
  lda @label,x
  sta puz_totals,x
  dex
  bpl @copy
  ldy #0
  bit sram_status
  bmi :+
  rts
:
  jsr puz_classic_grade  ; initialize pointer and Y for the whole scan
@category:
  ldx #10                  ; ones digit for Easy, then Medium and Hard
@tier:
  lda #PUZ_PER_BUCKET
  sta exp_tmp0
@case:
  jsr classic_read
  bpl @next
  inc puz_totals,x
  lda puz_totals,x
  cmp #'9'+1
  bcc @next
  lda #'0'
  sta puz_totals,x
  inc puz_totals-1,x
@next:
  iny
  dec exp_tmp0
  bne @case
  txa
  clc
  adc #5
  tax
  cpx #21
  bcc @tier
  cpy #PUZ_COUNT
  bcc @category
  rts
@label: .byte "SOLVED E:00 M:00 H:00 "

puz_grades:
  jsr puz_stage_labels
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc @ordinary
  ldx #21
@totals:
  lda puz_totals,x
  sta mask1,x
  dex
  bpl @totals
  ldy puz_filter
  bne :+
  rts
:
  ldx @arrow-1,y
  lda #UI_ARROW
  sta mask1,x
  rts
@arrow: .byte 6,11,16
@ordinary:
  jsr puz_grade_strip
  jmp puz_picker_best
puz_grade_strip:
  ldx #21
  lda #' '
@blank:
  sta mask1,x
  dex
  bpl @blank
  ldx #6
@caption:
  lda @label,x
  sta mask1,x
  dex
  bpl @caption
  lda exp_puz_idx
  sec
  sbc exp_puz_sub
  ldx #11
@slot:
  pha
  jsr puz_get_solved_byte
  bpl @empty
  and #7
  cmp #7
  bcc :+
@empty:
  ; Y is the case ID on an unsolved entry. Solved grades take priority.
  jsr puz_high
  cmp #1
  bne @new
  lda #'!'
  bne @put
@new:
  lda #0
:
  tay
  lda ui_grade_chars,y
@put:
  sta mask1,x
  pla
  clc
  adc #1
  inx
  inx
  cpx #23
  bcc @slot
  lda exp_puz_sub
  asl
  tax
  lda #UI_ARROW
  sta mask1+10,x
  rts
@label: .byte "GRADES:"

puz_picker_best:
  jsr puz_read_best
  bcc @done
  jsr puz_format_best
  lda #'P'
  sta mask1
  lda #'B'
  sta mask1+1
  lda #' '
  sta mask1+2
  ldx #6
@time:
  lda digits,x
  sta mask1+3,x
  dex
  bpl @time
@done:
  rts

; Reopening from setup selects the actual case, even after a draw.
; Returning from pause or a result keeps the current draw controls.
puz_last:
  ldy #SV_FIELD_LAST
  jsr b2_profile_byte
  tax
  dex
  cpx #FIELD_COUNT
  bcc @ordinary
  cpx #255
  beq @ordinary
  txa
  sec
  sbc #FIELD_COUNT-PUZ_PLUS
  pha
  ldy #SV_LAST_PUZZLE
  jsr b2_profile_byte
  tay
  pla
  pha
  tax
  tya
  jsr plus_decode
  tax
  dex
  pla
  tay
  cpx #PLUS_END
  rts
@ordinary:
  bcs :+
  ldy #PUZ_FIELD
  rts
:
  ldy #SV_LAST_PUZZLE
  jsr b2_profile_byte
  tax
  dex
  ldy #0
  cpx #PUZ_COUNT
  rts

puz_attempt_page:
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc puz_classic_attempt
  cpy #FIELD_SET
  bcc @first
  tya
  clc
  adc #<LATE_HIGH-FIELD_SET
  tay
  lda puz_page
  beq :+
  lda #>LATE_STILL_HIGH
  bne @page
:
  lda #>LATE_HIGH
@page:
  adc #0
  rts
@first:
  tya
  clc
  adc #FIELD_HIGH
  tay
  lda #0
  jmp field_page
puz_classic_attempt:
  lda puz_page
  beq :+
  lda #STILL_TRIED
  rts
:
  lda #SV_TRIED_PAGE
  rts

puz_load_fall:
  bit sram_status
  bmi :+
  lda puz_page               ; session setting when saving is disabled
  jmp @validate
:
  ldy #SV_FALL
  jsr b2_profile_byte
@validate:
  cmp #STILL_PAGE
  beq :+
  lda #0
:
  sta puz_page
  rts

puz_picker_enter:
  jsr puz_load_fall
  lda exp_mode
  bne :+
  jsr puz_last
  bcs :+
  jsr puz_choose_case
:
  jsr msr_reset
  ldx #ESCR_PUZ_PICK
  jsr ui_enter_card
  sta exp_cursor
  sta exp_in_daily
  jsr puz_calc_idx
  jmp puz_picker_draw

; Update only the three selector rows at the beginning of the next NMI,
; before audio processing consumes the VBlank.
puz_picker_refresh:
  jsr puz_grades
puz_refresh_staged:
  ; Stay in bank 2 until NMI has drawn the update.
  lda #4
  sta nmi_ready
  ; A full wrap and a late match can cross a frame before staging
  ; completes. Capture the next tap with SELECT still in padprev.
  ; If NMI already drew the rows, use the ordinary poll below.
  ldx #0
  lda padnew
  and #BTN_SELECT
  beq @wait
  lda nmi_count
  cmp exp_dirty
  beq @wait
  lda nmi_ready
  beq @resume
  jsr read_pads
  ldx padnew
@wait:
  lda nmi_ready
  bne @wait
  cpx #0
  beq @resume
  ; NMI preserves X. Reuse the current dispatch stack without
  ; polling the captured edge a second time or growing the stack.
  jmp puz_picker_tick
@resume:
  ; puz_picker_tick tail-jumps here from call_exp_ui_tick.
  ; Discard those two return addresses and poll the frame that just began.
  pla
  pla
  pla
  pla
  jmp puz_refresh_resume

puz_nmi_refresh:
  lda #0
  sta PPUMASK
  ldy #11
  ldx #<(11*32+19)
  jsr puz_clear_selector
  ldy #4
  ldx #<(14*32+26)
  jsr puz_clear_selector
  lda #1
  pha
  jmp puz_picker_selectors

puz_draw_frame:
  ldx #<b2_puz_attr
  ldy #>b2_puz_attr
  jmp ui_card

; Decode the category and rule before VBlank. The grades occupy the
; first 22 bytes and the draw totals the next 22. Save the release guard.
PUZ_CATEGORY_POS = puz_totals + 22 - mask1
PUZ_RULE_POS = PUZ_CATEGORY_POS + 12
puz_stage_labels:
  lda exp_arm
  pha
  lda #$80
  sta exp_arm
  lda #PUZ_CATEGORY_POS
  sta exp_tmp6
  ldx exp_puz_cat
  jsr puz_label
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc @ordinary
  ldx #OBJ_TIME
  cmp #PUZ_DAILY
  bne @caption
  ldx #OBJ_RUN
  bne @caption
@ordinary:
  jsr puz_bucket
  ldy exp_puz_sub
  jsr puz_rules
  tax
@caption:
  lda puz_text_offsets+16,x
  jsr puz_text
  pla
  sta exp_arm

; Stage all playable capsules, never the extra preview beyond par.
; Random and Daily stay blank until their draw. Share the live decoder
; so a borrowed queue gets exactly the same color rotation.
puz_plan = mask1+PUZ_RULE_POS+18
  ldx #18
  lda #' '
@blank:
  sta puz_plan,x
  dex
  bpl @blank
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcs @done
  ldx #3
@title:
  lda @plan,x
  sta puz_plan,x
  dex
  bpl @title
  jsr puz_pointer
  sta exp_tmp5
  jsr puz_unpack_queue
  ldx #0
  ldy #0
@pill:
  tya
  pha
  lda pills+1,y
  tay
  lda pill_a,y
  ora #$E4
  sta puz_plan+5,x
  lda pill_b,y
  ora #$E8
  sta puz_plan+6,x
  inx
  inx
  inx
  pla
  tay
  iny
  cpy exp_tmp5
  bcc @pill
@done:
  rts
@plan: .byte "PLAN"
; The tutor palette is already loaded. Borrow its HUD tail for two
; lines above the neck. The first command length (2) flags the resume
; transfer to NMI. Restore both pattern and palette on the first frame.
puz_pause_plan:
  ldy #27
  lda paused
  beq :+
  ldy #55
:
  ldx #27
@copy:
  lda @rows,y
  sta hudbuf+51,x
  dey
  dex
  bpl @copy
  lda paused
  beq @done
  ; locked advances before the clear animation, caps_used after it.
  ldx P1::locked
  ldy #0
@next:
  cpx exp_caps_par
  bcs @done
  tya
  pha
  lda @slots,y
  tay
  txa
  pha
  lda pills+1,x
  tax
  lda pill_a,x
  ora #$84
  sta hudbuf+51,y
  lda pill_b,x
  ora #$88
  sta hudbuf+52,y
  pla
  tax
  inx
  pla
  tay
  iny
  bne @next
@done:
  rts
@slots: .byte 11,14,19,22,25
@rows:
  .byte 2,$23,$CB,$AA,$AA
  .byte 8,$20,$8C,$B0,$B1,$B0,$B1,$B0,$B1,$B0,$B1
  .byte 8,$20,$AC,$B2,$B3,$B2,$B3,$B2,$B3,$B2,$B3,0
  .byte 2,$23,$CB,$A0,$A0
  .byte 8,$20,$8C,$26,$27,$2A,"     "
  .byte 8,$20,$AC,"        ",0
  .assert *-@rows = 56, error, "pause plan HUD size"

field_label_index:
  jsr field_category
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc :+
  txa
  clc
  adc #PLUS_BIAS/FIELD_SET
  ldx exp_puz_cat
  cpx #PUZ_RELAY
  bcc @set
  beq @relay
  adc #(2*FIELD_COUNT-SLOT_FIRST)/FIELD_SET-1
  bne @set
@relay:
  adc #RELAY_COUNT/FIELD_SET-1
@set:
  tax
:
  rts

puz_label:
  cpx #PUZ_FIELD
  bcs :+
  jmp @classic
:
  lda exp_puz_idx
  jsr field_label_index
  ; Three five-bit letters per word. Only the low five bits of
  ; A..Z and space are stored. Emit the full fixed-width name.
  txa
  pha
  asl
  asl
  asl
  ldy #0
  bcc :+
  iny
  clc
:
  adc #<@names
  sta exp_ui_ptr
  tya
  adc #>@names
  sta exp_ui_ptr+1
  ldy #0
@triple:
  lda (exp_ui_ptr),y
  and #31
  jsr @letter
  lda (exp_ui_ptr),y
  lsr
  lsr
  lsr
  lsr
  lsr
  sta tmp0
  iny
  lda (exp_ui_ptr),y
  and #3
  asl
  asl
  asl
  ora tmp0
  jsr @letter
  lda (exp_ui_ptr),y
  lsr
  lsr
  jsr @letter
  iny
  cpy #8
  bne @triple
  pla
  tax
  rts
@letter:
  bne :+
  lda #' '
  jmp b2_emit
:
  ora #$40
  jmp b2_emit
.macro file_name title
  .assert .strlen(title)=12, error, "category label width"
  .repeat 4,i
    .word (.strat(title,3*i) & 31) | ((.strat(title,3*i+1) & 31)<<5) | ((.strat(title,3*i+2) & 31)<<10)
  .endrepeat
.endmacro
@names:
  file_name "FAULT LINES "
  file_name "LATE BLOOM  "
  file_name "PINCH POINT "
  file_name "FORKED PATH "
  file_name "SPLIT SHIFT "
  file_name "HIGH WIRE   "
  file_name "SIDE DOOR   "
  file_name "DOUBLE ECHO "
  file_name "LONG FUSE   "
  file_name "ANCHOR POINT"
  file_name "CROSS TALK  "
  file_name "WIDE OPEN   "
  file_name "TRADE PLACES"
  file_name "CHANGE PACE "
  file_name "NEW ANGLES  "
  file_name "FALSE LEADS "
  file_name "TWO FINISHES"
  file_name "HIGH AND LOW"
  file_name "THREE WAYS  "
  file_name "COLOR FLIP  "
  file_name "LONG REACH  "
  file_name "LATE TURN   "
  file_name "TRIAGE      "
  file_name "BIG FINISH  "
  file_name "SPARE PARTS "
  file_name "LAST COLOR  "
  file_name "RIGHT ANGLE "
  file_name "SECOND WAVE "
  file_name "CHAIN TIMING"
  file_name "TWIN FINISH "
  file_name "DEEP CHOICE "
  file_name "EITHER HALF "
  file_name "SAME LANDING"
  file_name "SPLIT LEVELS"
  file_name "ONE OR BOTH "
  file_name "PEAK SHIFT  "
  file_name "SWAP SIDES  "
  file_name "LONG LINES  "
  file_name "CUT LOOSE   "
  file_name "FIRST FLASH "
  file_name "TWO AT ONCE "
  file_name "LAST FLASH  "
  file_name "COLOR SWEEP "
  file_name "DIG OR SKIM "
  file_name "MAKE ROOM   "
  file_name "HANG TIME   "
  file_name "BACK AGAIN  "
  .delmacro file_name
  .assert *-@names = 8*(EXPANSION_COUNT/FIELD_SET), error, "category count"
  .assert *-@names <= 512, error, "category offset overflow"
@classic:
  lda puz_text_offsets,x
puz_text:
  clc
  adc #<picker_category_0
  sta exp_ui_ptr
  lda #>picker_category_0
  adc #0
  sta exp_ui_ptr+1
  jmp b2_puts

; The pause chart and result use the drawn case, even in Random or Daily.
puz_chart_line:
  jsr puz_split_case
  tya
  pha
  jsr puz_label
  lda #' '
  jsr b2_emit
  pla
  asl
  asl
  tay
@tier:
  lda puz_diff_names,y
  jsr b2_emit
  iny
  tya
  and #3
  bne @tier
  rts

; The four staged rows always have fixed source addresses and lengths.
; Absolute reads keep the end of a selector redraw clear of the next
; scanline even with a three-digit case number and a full goal suffix.
.macro puz_upload_row source, length
  .repeat length, i
    lda source+i
    sta PPUDATA
  .endrepeat
.endmacro

puz_picker_draw:
  jsr puz_count_tiers
  jsr puz_grades
  jsr puz_draw_frame

  ; Banner (row 2)
  b2_text 2, 5, str_puz_title
  b2_text 6, 3, str_goal_tag
  lda puz_page
  bne @still
  b2_text 4, 4, str_fall_normal
  b2_text 18, 4, str_fall_help
  b2_text 19, 4, str_move_cost
  jsr ui_strip
  .byte $E0, $2A,$5A,$1A,$0A,$0A,$0A,$0A,$8A
  ldy #0
  beq @highlight
@still:
  b2_text 4, 4, str_fall_still
  b2_text 18, 2, str_fall_keys
  b2_text 19, 2, str_still_move
  jsr ui_strip
  .byte $E0, $6A,$1A,$0A,$0A,$0A,$4A,$1A,$8A
  ldy #8
@highlight:
  ; Highlight START and the selected fall choice. Keep the goal
  ; visually separate on the next attribute row.
  ui_position 30, 8
  ldx #8
@colors:
  lda @attributes,y
  sta PPUDATA
  iny
  dex
  bne @colors
  beq @ready
@attributes:
  .byte $6A,$55,$01,$04,$05,$05,$0A,$8A
  .byte $6A,$55,$01,$00,$0A,$06,$05,$85
@ready:

  lda #0
  pha
puz_picker_selectors:
  ; Row 8: CATEGORY selector
  ldx #0
  jsr puz_selector_label
  ; Category name (12 chars each)
  puz_upload_row mask1+PUZ_CATEGORY_POS, 12

  ; Row 11: separate difficulty filter for Random and Daily
  ldx #1
  jsr puz_selector_label
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc @show_diff
  ldy puz_filter
  beq @mixed
  dey
  tya
  jmp @name
@mixed:
  ldx #str_puz_all-puz_values
  ldy #5
  jsr puz_write_value
  jmp @row_case
@show_diff:
  lda exp_puz_diff
@name:
  asl
  asl
  tax
  ldy #4
  jsr puz_write_value
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcs @row_case
  ldx #puz_par_label-puz_values
  ldy #5
  jsr puz_write_value
  ldx exp_tmp7
  lda puz_flags,x
  and #7
  ora #'0'
  sta PPUDATA
  ldy puz_goals,x
  beq @row_case            ; plain germ clear
  cpy #OBJ_PULSE
  bne :+
  lda #' '
  sta PPUDATA
  lda puz_flags,x
  and #7
  jsr pulse_total
  ora #'0'
  sta PPUDATA
  lda #'L'
  sta PPUDATA
  jmp @row_case
:
  cpy #OBJ_NECK_CLR
  bcs @fixed
  ; Chains and combos both display their actual target.
  lda #' '
  sta PPUDATA
  lda puz_flags,x
  .repeat 5
    lsr
  .endrepeat
  ora #'0'
  sta PPUDATA
  lda @unit-1,y
  sta PPUDATA
  jmp @row_case
@fixed:
  ldx @tag-OBJ_NECK_CLR,y
  ldy #5
  jsr puz_write_value
  beq @row_case            ; Y exhausted
@unit: .byte "XL"
; Indexed by objective 3..10. Timed and per-drop goals are Training only.
@tag:
  .byte puz_tags-puz_values, puz_tags+5-puz_values, puz_tags+10-puz_values, 0
  .byte puz_tags+15-puz_values, 0, 0, puz_tags+20-puz_values

@row_case:
  ; Row 14: CASE # selector + solved/grade badge
  ldx #2
  jsr puz_selector_label
  jsr puz_kind
  cmp #PUZ_RANDOM
  beq @case_rnd
  cmp #PUZ_DAILY
  beq @case_day
  lda exp_puz_sub
  clc
  adc #1
  ldx #'6'
  jsr ui_ratio
  lda #' '
  sta PPUDATA
  lda #'#'
  sta PPUDATA
  ; The selected grade is already staged for row 16.
  jsr ui_case_number
  lda #' '
  sta PPUDATA
  lda #'('
  sta PPUDATA
  lda exp_puz_sub
  asl
  tax
  lda mask1+11,x
  sta PPUDATA
  lda #')'
  sta PPUDATA
  jmp @info_card
@case_rnd:
  ldx #str_filtered-puz_values
  ldy #11
  lda puz_filter
  bne @draw_value
  ldx #str_puz_rnd_desc-puz_values
  iny
  bne @draw_value
@case_day:
  ldx #str_puz_day_desc-puz_values
  ldy #15
@draw_value:
  jsr puz_write_value

@info_card:
  ; Rows 6 and 16 are always fully replaced. Index by the actual
  ; objective, since a change of case alone can change the rule.
  ui_position 6, 9
  puz_upload_row mask1+PUZ_RULE_POS, 18
  ui_position 16, 5
  puz_upload_row mask1, 22
  ui_position 23, 5
  puz_upload_row puz_plan, 19
  pla
  beq @full_info
  bit PPUSTATUS
  lda #0
  sta PPUSCROLL
  sta PPUSCROLL
  lda #%00011110
  sta PPUMASK
  rts
@full_info:
  ; Divider row 17
  lda #17
  jsr ui_divider

  ; Separate the controls from the two progress rows.
  b2_text 20, 3, str_rec_solv
  jsr b2_solved_streak

  b2_text 21, 3, str_rec_best
  jsr b2_best_daily

  ; Divider row 24 + Footer rows 25 and 27
  lda #24
  jsr ui_divider

  b2_text 25, 3, str_puz_f1

  b2_text 27, 3, str_puz_f2
  ; Keys occupy their own two-column blocks in the footer.
  jsr ui_strip
  .byte $F0, $66,$10,$04,$50,$55,$15,$00,$88
  jsr ui_strip
  .byte $D0, $AA,$AA,$AA,$22,$00,$00,$00,$88
  jsr ui_strip
  .byte $D8, $A2,$A0,$A0,$20,$00,$00,$00,$88


  ; professor tutor on the puzzle picker, beside the fixed-width category name
  lda #$F4
  ldx #216
  ldy #56
  jsr call_card_tutor
  ; Reserve background palette 3 for the queue icons on this card.
  jsr ui_strip
  .byte $E8, $AA,$5A,$DA,$FA,$FA,$FA,$AA,$AA
  jsr prepare_card
  lda #$3F
  sta PPUADDR
  lda #12
  sta PPUADDR
  ldx #0
@palette:
  lda palette,x
  sta PPUDATA
  inx
  cpx #4
  bcc @palette
  jmp show_prepared_card

puz_write_value:
  lda puz_values,x
  sta PPUDATA
  inx
  dey
  bne puz_write_value
  rts

; All three selectors start at column 3 on the same nametable page.
puz_selector_label:
  lda #$21
  sta PPUADDR
  lda @address,x
  sta PPUADDR
  lda #' '
  cpx exp_cursor
  bne :+
  lda #UI_ARROW
:
  sta PPUDATA
  ; The full draw installs the eleven fixed characters. On a cursor
  ; refresh skip straight to the value, leaving time to restore rendering
  ; before the pre-render scanline even on three-digit cases.
  lda nmi_ready
  beq @label
  lda #$21
  sta PPUADDR
  lda @address,x
  clc
  adc #12
  sta PPUADDR
  rts
@label:
  lda @offset,x
  tax
  ldy #11
  jmp puz_write_value
@address: .byte <(8*32+3), <(11*32+3), <(14*32+3)
@offset:
  .repeat 3, row
    .byte puz_fields-puz_values + row*11
  .endrepeat

; The shortest values are four tiles for the tier and eleven for the case.
; Clear only the suffix that may survive a change of category.
puz_clear_selector:
  lda #$21
  sta PPUADDR
  stx PPUADDR
  lda #' '
@blank:
  sta PPUDATA
  dey
  bne @blank
  rts

; Ordinary SELECT wraps the whole file. From a filtered draw, visit
; six cases per category and skip the other pages tiers.
puz_next_open:
  lda pad1
  ora pad2
  and #$0F
  cmp #BTN_LEFT
  bne puz_search_open
puz_toggle_fall:
  jsr msr_reset
  lda sram_status
  bmi :+
  lda puz_page
  eor #STILL_PAGE
  sta puz_page
  jmp @refresh
:
  jsr b2_begin_save
  ldy #SV_FALL
  lda puz_page
  eor #STILL_PAGE
  jsr v10_store
  sta puz_page
  jsr sram_commit_save
@refresh:
  lda #0
  sta exp_arm
  jmp puz_picker_draw
puz_search_open:
  ; The scroll dirty flag is idle throughout a SELECT search.
  lda nmi_count
  sta exp_dirty
  jsr msr_reset
  ; Allow DOWN to be held before SELECT. Conflicting directions
  ; leave SELECT on its usual unsolved search.
  lda pad1
  ora pad2
  and #(BTN_UP|BTN_DOWN)
  cmp #BTN_UP
  bne @filter
  jsr puz_last
  bcc @found
  rts
@filter:
  cmp #BTN_DOWN
  beq :+
  lda #0
:
  jsr puz_find_in_filter
  bcs @found
  ; Keep the ordinary grade strip and the case label in sync. Only
  ; the draw screens have room to replace the entire row.
  lda exp_tmp5
  pha
  ; An exhausted search leaves the category, case and PLAN unchanged.
  ; Only redraw the six marks. The notice replaces the PB entirely.
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc :+
  jsr puz_grade_strip
  ldy #0
  beq @message
:
  jsr puz_grades
  ldy #0
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc @message
  ldx #21
  lda #' '
@blank:
  sta mask1,x
  dex
  bpl @blank
  lda puz_filter
  beq @message
  ldy #10
@message:
  pla
  beq :+
  ldy #20
:
  ldx #0
@copy:
  lda @complete,y
  sta mask1,x
  iny
  inx
  cpx #10
  bcc @copy
  jmp puz_refresh_staged
@complete: .byte "ALL SOLVED","TIER CLEAR","NONE D-A  "
@found:
  jsr puz_choose_case
  lda #2
  sta exp_cursor
  ; A fresh confirmation applies to the case the search found.
  ; A full tier still gets its notice and never starts a draw.
  lda padnew
  and #(BTN_START|BTN_A)
  beq :+
  jmp puz_play_selected
:
  lda #9
  jsr audio_sfx
  jmp puz_picker_refresh

; Search without changing the selected case. Win cards can preview
; the same destination as RIGHT. Return X and carry set on success.
puz_result_open:
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc puz_find_open
  clc
  rts
puz_find_improvement:
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc :+
  clc
  rts
:
  ldy exp_puz_idx
  ldx #$ff
  stx exp_tmp5             ; solved below S, exclude current case
  lda #PUZ_COUNT-1
  bne puz_search

puz_find_open:
  lda #0
puz_find_in_filter:
  sta exp_tmp5             ; zero for unsolved, nonzero for grades D through A
  ldy exp_puz_idx
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcc @all
  ldx puz_filter
  ldy @start,x
  txa
  beq @all
  ldx #PUZ_PER_BUCKET
  lda #PUZ_COUNT/3
  bne puz_search
@start: .byte $ff,$ff,5,11
@all:
  ldx #$ff                 ; never reaches zero in one pass
  lda #PUZ_COUNT

; Read the active slot pointer once. Y walks its contiguous grade bytes.
; X counts down a filtered group, or starts above the full case count.
puz_search:
  bit sram_status
  bmi @profile
  ; Every entry is new. Do not dereference a missing slot even for
  ; the full-page shortcut or the destination on a result card.
  lda exp_tmp5
  bne puz_search_empty
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcs puz_search_pages
  iny
  cpy #PUZ_COUNT
  bcc puz_search_found
  ldy #0
  beq puz_search_found
@profile:
  sta exp_tmp4
  ; Keep the 251-entry scan in one frame even on the last match.
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc @classic
  jmp puz_search_pages
@classic:
  jsr puz_classic_grade
@find:
  iny
  cpy #PUZ_COUNT
  bcc :+
  ldy #0
:
  lda exp_tmp5
  bne @grade
  jsr classic_read
  bpl @direct
  bmi @skip
@grade:
  jsr classic_read
  bpl @skip
  and #7
  beq @skip
  cmp #GR_S
  bcc @direct
@skip:
  dex
  bne @next
  tya
  clc
  adc #12
  tay
  ldx #PUZ_PER_BUCKET
@next:
  dec exp_tmp4
  bne @find
  beq puz_search_empty
@direct:
  jmp puz_search_found
puz_search_empty:
  clc
  rts
puz_search_found:
  tya
  tax
  ldy exp_puz_cat
  sec
  rts

; Finish the active page, search the other pages in display order,
; then wrap to the prefix. Restore the original page for result previews.
puz_search_pages:
  pha
  iny
  lda #FIELD_COUNT-1
  sec
  sbc exp_puz_idx
  beq @other
  jsr puz_search_run
  bcs @restore
@other:
  jsr @nextPage
  bcs @restore
  jsr @nextPage
  bcs @restore
  jsr @nextPage
  bcs @restore
  pla
  sta exp_puz_cat
  jsr @range
  tya
  eor #$ff
  sec
  adc exp_puz_idx
  ldx exp_tmp5
  bne :+
  clc
  adc #1
:
  cmp #0
  bne puz_search_run
  clc
  rts
@restore:
  pla
  sta exp_puz_cat
  rts
@nextPage:
  inc exp_puz_cat
  lda exp_puz_cat
  cmp #PUZ_SLOT+1
  bcc :+
  lda #PUZ_FIELD
  sta exp_puz_cat
:
  jsr @range
  jmp puz_search_run
@range:
  cmp #PUZ_SLOT
  bcc :+
  ldy #SLOT_FIRST
  lda #SLOT_COUNT
  rts
:
  ldy #0
  lda #FIELD_COUNT
  rts

; The caller bounds each run to the current page. Only the
; grade block boundary needs a fresh pointer within that page.
; Clip each contiguous grade block to the requested end once. Avoid a
; second compare on every case so even a full wrap fits one input frame.
; Keep the block end in zero page and skip unsolved entries first.
.macro clip_block
  cpx exp_tmp4
  bcc :+
  ldx exp_tmp4
:
  stx tmp5
.endmacro
.macro next_ext loop
  iny
  cpy tmp5
  bne loop
  cpy exp_tmp4
  bne :+
  clc
  rts
:
  jmp puz_scan_extension
.endmacro
puz_search_run:
  bit sram_status
  bmi :+
  jmp puz_search_found
:
  sta exp_tmp4
  tya
  clc
  adc exp_tmp4
  sta exp_tmp4
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc puz_scan_segment
  jmp puz_scan_extension
puz_scan_segment:
  cpy #FIELD_COUNT
  bcc :+
  ldy #0
:
  cpy #PACK_START
  bcc puz_scan_plain
  cpy #CROSS_START
  bcc :+
  jmp puz_scan_cross
:
  ; Resolve the storage base once per contiguous run. This keeps
  ; wraparound searches with a long PB inside one controller frame.
  jsr packed_active
  ldx #0
  tya
puz_scan_boundary:
  cmp puz_scan_end,x
  bcc :+
  inx
  bne puz_scan_boundary
:
  lda puz_scan_end,x
  tax
  clip_block
  ldx exp_tmp5
  bne puz_scan_read
puz_scan_open:
  lda (exp_ui_ptr),y
  and #$38
  beq puz_scan_direct
  iny
  cpy tmp5
  bcc puz_scan_open
  cpy exp_tmp4
  beq puz_scan_none
  jmp puz_scan_segment
puz_scan_read:
  lda (exp_ui_ptr),y
  and #$38
  cmp #GR_S*8
  bcs puz_scan_skip
  cmp #1
  bcs puz_scan_direct
puz_scan_skip:
  iny
  cpy tmp5
  bcc puz_scan_read
  cpy exp_tmp4
  beq puz_scan_none
  jmp puz_scan_segment
puz_scan_none:
  clc
  rts
puz_scan_direct:
  jmp puz_search_found
puz_scan_plain:
  lda sram_slot_ptr+1
  jsr field_grade_ptr
  ldx #FIELD_SET
  cpy #FIELD_SET
  bcc :+
  ldx #PACK_START
:
  clip_block
  ldx exp_tmp5
  bne puz_scan_plainRead
  lda #$80
  ldx sram_active_version
  cpx #SRAM_FLIP
  bcc :+
  lda #7
:
  sta exp_tmp1
puz_scan_openPlain:
  lda (exp_ui_ptr),y
  and exp_tmp1
  beq puz_scan_direct
  iny
  cpy tmp5
  bcc puz_scan_openPlain
  cpy exp_tmp4
  beq puz_scan_none
  jmp puz_scan_segment
puz_scan_plainRead:
  lda (exp_ui_ptr),y
  and #7
  cmp #GR_S
  bcs puz_scan_next
  cmp #1
  bcs puz_scan_direct
puz_scan_next:
  iny
  cpy tmp5
  bcc puz_scan_plainRead
  cpy exp_tmp4
  beq puz_scan_empty
  jmp puz_scan_segment
puz_scan_cross:
  jsr is_extension
  bcs puz_scan_extension
  ; The first 16 Cross Talk grades occupy successive four-byte
  ; Training records. Walk those directly so a full IMPROVE search
  ; leaves enough time to draw the PB before the next controller poll.
  jsr puz_cross_run
  bcs puz_scan_found
  cpy exp_tmp4
  beq puz_scan_empty
  ; Cross Talk stores the solved bit in the last of three bytes.
  ; Check that byte alone for NEW. Only reconstruct grades for IMPROVE.
puz_scan_crossRead:
  lda sram_slot_ptr+1
  jsr cross_grade_ptr
  cpy #CROSS_LAST
  beq puz_scan_last
  lda exp_tmp5
  bne puz_scan_decode
  iny
  iny
  lda (exp_ui_ptr),y
  dey
  dey
  and #8
  beq puz_scan_found
  bne puz_scan_skipCross
puz_scan_decode:
  jsr cross_get
  jmp puz_scan_compare
puz_scan_last:
  lda (exp_ui_ptr),y
  and #$78
  lsr
  lsr
  lsr
  ldx exp_tmp5
  bne puz_scan_compare
  cmp #8
  bcc puz_scan_found
  bcs puz_scan_skipCross
puz_scan_compare:
  cmp #9
  bcc puz_scan_skipCross
  cmp #8+GR_S
  bcc puz_scan_found
puz_scan_skipCross:
  iny
  cpy exp_tmp4
  beq puz_scan_empty
  cpy #EXT_START
  bcc puz_scan_crossRead
  bcs puz_scan_extension
puz_scan_found:
  jmp puz_search_found
puz_scan_empty:
  clc
  rts
; The v2 grades are contiguous, with one nibble per fall setting.
; Resolve the active slot once, including the blank view for legacy
; saves. A full wrap with a long best time must leave the next tap live.
puz_scan_extension:
  ; A v10 profile has every extension grade block. Older profiles
  ; still need the blank view for cases outside their saved range.
  lda sram_active_version
  cmp #10
  bcc @legacy
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc @earlier
  beq :+
  cmp #PUZ_SLOT
  bcc @relay
  cpy #SLOT_FIRST+FIELD_SET
  bcc @relay
  lda sram_active_version
  cmp #WIDE_VER
  bcc @legacy
  bcs @journal
@relay:
  cpy #MAPPED_FIRST
  bcc @journal
  lda sram_active_version
  cmp #POOL_VER
  bcc @legacy
  bcs @journal
:
  cpy #SALVAGE_FIRST
  bcc @earlier
@journal:
  jmp puz_scan_journal
@earlier:
  jsr ext_active
  jmp @bound
@legacy:
  jsr packed_active
@bound:
  ; Compare just the next boundary while scanning. The original
  ; expansion stays contiguous all the way to the end of its page.
  ldx #FIELD_COUNT
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc puz_scan_boundarySet
  cpy #GRAVITY_FIRST
  bcs puz_scan_boundarySet
  ldx #GRAVITY_FIRST
  cpy #AXIS_FIRST
  bcs puz_scan_boundarySet
  ldx #AXIS_FIRST
  cpy #COLOR_FIRST
  bcs puz_scan_boundarySet
  ldx #COLOR_FIRST
  cpy #SALVAGE_FIRST
  bcs puz_scan_boundarySet
  ldx #SALVAGE_FIRST
  cpy #SWEEP_FIRST
  bcs puz_scan_boundarySet
  ldx #SWEEP_FIRST
  cpy #TRIAGE_FIRST
  bcs puz_scan_boundarySet
  ldx #TRIAGE_FIRST
  cpy #TURN_FIRST
  bcs puz_scan_boundarySet
  ldx #TURN_FIRST
  cpy #SPAN_FIRST
  bcs puz_scan_boundarySet
  ldx #SPAN_FIRST
  cpy #FLIP_FIRST
  bcs puz_scan_boundarySet
  ldx #FLIP_FIRST
  cpy #THREE_FIRST
  bcs puz_scan_boundarySet
  ldx #THREE_FIRST
  cpy #MORE_FIRST
  bcs puz_scan_boundarySet
  ldx #MORE_FIRST
  cpy #END_FIRST
  bcs puz_scan_boundarySet
  ldx #END_FIRST
puz_scan_boundarySet:
  clip_block
  ; Pick the comparison once per block. The high nibble can be
  ; compared in place. A full search must not eat the next START.
  ldx exp_tmp5
  lda puz_page
  bne puz_scan_high
  cpx #0
  bne puz_scan_lowBetter
puz_scan_lowNew:
  lda (exp_ui_ptr),y
  and #7
  bne :+
  jmp puz_search_found
:
  next_ext puz_scan_lowNew
  ; Branch into a group of four at (start - end) mod 4.
  ; Only test the boundary once per group. Handle short clipped
  ; runs without reading any grade from the following file.
.macro improve mask, cutoff
  .local first, second, third, fourth, match
  tya
  sec
  sbc tmp5
  and #3
  beq first
  cmp #2
  bcc second
  beq third
  bcs fourth
match:
  jmp puz_search_found
first:
  .repeat 4, n
    .if n = 1
second:
    .elseif n = 2
third:
    .elseif n = 3
fourth:
    .endif
    lda (exp_ui_ptr),y
    and #mask
    beq :+
    cmp #cutoff
    bcc match
:
    iny
  .endrepeat
  cpy tmp5
  bne first
  cpy exp_tmp4
  bne :+
  clc
  rts
:
  jmp puz_scan_extension
.endmacro
puz_scan_lowBetter:
  improve 7, GR_S
puz_scan_high:
  cpx #0
  bne puz_scan_highBetter
puz_scan_highNew:
  lda (exp_ui_ptr),y
  and #$70
  bne :+
  jmp puz_search_found
:
  next_ext puz_scan_highNew
puz_scan_highBetter:
  improve $70, GR_S*16
.delmacro improve
.delmacro clip_block
; Two consecutive cases always share a file. Resolve the logical
; number once per 18 grades even on a full-catalog wrap.
journal_number:
  ; Four cases per table byte. Only groups straddling an 18-case
  ; boundary increment for the second pair (bit 7).
  tya
  lsr
  lsr
  tax
  lda journal_numbers,x
  bcc :+
  cmp #$80
:
  and #$7F
  adc #0
  ldx exp_puz_cat
  cpx #PUZ_RELAY
  bcc @plus
  beq :+
  adc #18-SLOT_FIRST/FIELD_SET-1
  tax
  rts
:
  adc #3
  tax
  rts
@plus:
  sbc #SALVAGE_FIRST/FIELD_SET-1
  tax
  rts
journal_numbers:
  .repeat FIELD_COUNT/4,i
    .byte (4*i)/FIELD_SET + (((4*i) .mod FIELD_SET)=16)*128
  .endrepeat
puz_scan_journal:
  lda sram_active
  lsr
  lda #0
  ror
  sta exp_ui_ptr
  lda sram_active_version
  cmp #POOL_VER
  bcc @flat
  jsr mapped_file
  lda exp_ui_ptr
  sec
  sbc journal_base,x
  sta exp_ui_ptr
  bcs @end
  dec exp_ui_ptr+1
  jmp @end
@flat:
  jsr journal_number
  txa
  asl
  ora sram_active
  tax
  lda scan_journal_lo,x
  sta exp_ui_ptr
  lda scan_journal_hi,x
  sta exp_ui_ptr+1
  txa
  lsr
  tax
@end:
  lda journal_base,x
  clc
  adc #18
  tax
  jmp puz_scan_boundarySet
.macro journal_rows high
  .local base
  .repeat 12, i
    .if i < 4
      base .set SALVAGE_FIRST+i*FIELD_SET
    .else
      base .set RELAY_FIRST+(i-4)*FIELD_SET
    .endif
    .if high
      .byte >(SV10_FIRST+90*i-base), >(SV10_SECOND+90*i-base)
    .else
      .byte <(SV10_FIRST+90*i-base), <(SV10_SECOND+90*i-base)
    .endif
  .endrepeat
.endmacro
scan_journal_lo: journal_rows 0
scan_journal_hi: journal_rows 1
.delmacro journal_rows

.delmacro next_ext
puz_scan_end: .byte FORK_START,SPLIT_START,SHARED_START,FLAG_START,CROSS_START

puz_choose_case:
  sty exp_puz_cat
  stx exp_puz_idx
  jsr puz_split_case
  stx exp_puz_cat
  sty exp_puz_diff
  sta exp_puz_sub
  sec
  rts

; X category, Y difficulty, A case within the six-case group.
; In draw modes the picker still points at Random or Daily.
puz_split_case:
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc :+
  lda exp_puz_idx
  jsr field_category
  ldx exp_puz_cat
  jmp puz_split_tier
:
  lda exp_puz_idx
puz_split_id:
  ldx #0
@cat:
  cmp #18
  bcc puz_split_tier
  sbc #18
  inx
  bne @cat
puz_split_tier:
  ldy #0
@bucket:
  cmp #6
  bcc @case
  sbc #6
  iny
  bne @bucket
@case:
  rts

puz_picker_tick:
  ; Cancel before edits from either port can change the remembered selection.
  bit padnew
  bvc :+
  jmp call_enter_menu
:
  lda padnew
  and #BTN_SELECT
  beq :+
  jmp puz_next_open
:
  ; Plain START changes FALL. A plays. A held direction still
  ; permits the scroll-and-start shortcut on either controller.
  lda padnew
  cmp #BTN_START
  bne :+
  lda pad1
  ora pad2
  and #$0F
  bne :+
  ; A quick START on the release of SELECT confirms the search.
  lda padprev
  ora padprev2
  and #BTN_SELECT
  bne :+
  jmp puz_toggle_fall
:
  jsr call_msr_tick
  lda #0
  sta exp_dirty
  ; Diagonals edit the newly selected row.
  lda padnew
  and #(BTN_DOWN|BTN_UP)
  beq @nlr
  ldy #4
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcs :+
  cpx #PUZ_RANDOM
  bcc :+
  iny                      ; Random and Daily have no CASE row
:
  cmp #BTN_UP
  jsr puz_adjust
@nlr:
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT)
  beq @chk_draw
  ldy exp_cursor
  cpy #1
  bne :+
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcs :+
  cpx #PUZ_RANDOM
  bcc :+
  ldy #3                   ; draw filter replaces difficulty
:
  cmp #BTN_LEFT
  jsr puz_adjust
@chk_draw:
  ; Apply the edit before launching. Redrawing first would consume a
  ; simultaneous Start/A edge and make the player press it again.
  lda padnew
  and #(BTN_START|BTN_A)
  bne puz_play_selected
  lda exp_dirty
  beq @ret
  jsr puz_calc_idx
  jmp puz_picker_refresh
@ret:
  rts
puz_play_selected:
  lda #11
  jsr audio_sfx
  lda #0
  sta exp_retries
  jsr puz_kind
  cmp #PUZ_RANDOM
  beq @launch_rnd
  cmp #PUZ_DAILY
  beq @launch_day
  lda #0
  sta exp_in_daily
  jsr puz_calc_idx
  jmp puz_launch_play
@launch_rnd:
  lda #0
  sta exp_in_daily
  jsr puz_pick_random
  sta exp_puz_idx
  jmp puz_launch_play
@launch_day:
  lda #1
  sta exp_in_daily
  lda #0
  sta exp_daily_step
  sta exp_daily_ok
  ; Keep the five accepted categories in exp_tmp0..4 while drawing.
  ; Reject repeats without disturbing the order of the saved case IDs.
  sta exp_tmp5
@draw:
  jsr puz_pick_random
  ldy exp_tmp5
  sta exp_puz_list,y
  txa
  sta exp_tmp0,y
@check:
  dey
  bmi @accepted
  cmp exp_tmp0,y
  beq @draw
  bne @check
@accepted:
  inc exp_tmp5
  ldy exp_tmp5
  cpy #5
  bne @draw
  lda exp_puz_list
  sta exp_puz_idx
  jmp puz_launch_play

; Y selects field and modulus. Carry set for Up or Left.
puz_adjust:
  ; Browse the numbered files between HOLD
  ; FIRE and RANDOM so the left shortcut still opens DAILY.
  php
  cpy #0
  beq :+
  jmp @normal
:
  ; Walk the visible order. RANDOM and DAILY keep their two
  ; original save IDs, but follow all the numbered categories.
  ldx exp_puz_cat
  cpx #PUZ_RANDOM
  bcc @move
  cpx #PUZ_FIELD
  bcc @draw
  lda exp_puz_idx
  jsr field_label_index
  txa
  clc
  adc #PUZ_RANDOM
  tax
  bne @move
@draw:
  txa
  adc #EXPANSION_COUNT/FIELD_SET
  tax
@move:
  plp
  bcs @prev
  inx
  cpx #PUZ_FIELD+EXPANSION_COUNT/FIELD_SET
  bcc @cat
  ldx #0
  beq @cat
@prev:
  dex
  bpl @cat
  ldx #PUZ_DAILY+EXPANSION_COUNT/FIELD_SET
@cat:
  txa
  cmp #PUZ_RANDOM
  bcc @original
  cmp #PUZ_RANDOM+EXPANSION_COUNT/FIELD_SET
  bcc @numbered
  sbc #EXPANSION_COUNT/FIELD_SET
  bcs @original
@numbered:
  ; Convert the displayed file number to a page and local first
  ; case. Full pages share offsets. The partial page starts high.
  sec
  sbc #PUZ_RANDOM
  ldx #PUZ_FIELD
@page:
  cmp #FIELD_COUNT/FIELD_SET
  bcc @local
  sbc #FIELD_COUNT/FIELD_SET
  inx
  bne @page
@local:
  asl
  sta exp_puz_idx
  asl
  asl
  asl
  adc exp_puz_idx
  cpx #PUZ_SLOT
  bcc :+
  adc #SLOT_FIRST-1
:
  sta exp_puz_idx
  txa
@original:
  sta exp_puz_cat
  jmp @ok
@normal:
  plp
  ldx @field,y
  bcs @left
  inc exp_puz_cat,x
  lda exp_puz_cat,x
  cmp @limit,y
  bcc @ok
  lda #0
  sta exp_puz_cat,x
  beq @ok
@left:
  lda exp_puz_cat,x
  bne :+
  lda @limit,y
  sta exp_puz_cat,x
:
  dec exp_puz_cat,x
@ok:
  inc exp_dirty
  lda #10
  cpy #4
  bcc :+
  lda #9
:
  jmp msr_sfx
@field:
  .byte 0, exp_puz_diff-exp_puz_cat, exp_puz_sub-exp_puz_cat, puz_filter-exp_puz_cat
  .byte exp_cursor-exp_puz_cat, exp_cursor-exp_puz_cat
@limit: .byte PUZ_DAILY+1, 3, PUZ_PER_BUCKET, 4, 3, 2

; Commit on launch so quitting or powering off mid-attempt works.
; Replaying the same case needs no new slot generation.
puz_bookmark:
  lda sram_status
  bmi :+
  rts
:
  jsr puz_last
  cpy #PUZ_FIELD
  bcs @field
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcs @save
  bne @compare
@field:
  cpy exp_puz_cat
  bne @save
@compare:
  cpx exp_puz_idx
  bne @save
  ldy exp_puz_idx
  jsr puz_high
  bne @done
@save:
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc :+
  bne @promote
  lda exp_puz_idx
  cmp #SALVAGE_FIRST
  bcc :+
@promote:
  ldy #4
  ldx #PROMOTE_VECTOR
  jsr bank_call_y
:
  jsr b2_begin_save
  ldy #SV_FIELD_LAST
  lda #0
  jsr v10_store
  lda exp_puz_cat
  cmp #PUZ_PLUS
  bcc @oldPage
  clc
  adc #PLUS_MARK-PUZ_PLUS
  jsr v10_store
  bne @last
@oldPage:
  cmp #PUZ_FIELD
  bcs :+
@last:
  ldy #SV_LAST_PUZZLE
:
  jsr saved_case
  jsr v10_store
  ldy exp_puz_idx
  jsr packed_case
  bcc @old
  jsr split_or_plus
  bcc :+
  jmp split_attempt
:
  jsr packed_target
  jsr packed_step
  jsr packed_byte
  bne @commit
  ldy exp_puz_idx
  jsr packed_step
  lda #1
  jsr packed_store
@commit:
  jmp sram_commit_save
@old:
  jsr puz_attempt_page
  clc
  adc sram_target_ptr+1
  sta exp_ui_ptr+1
  lda (exp_ui_ptr),y
  bne :+
  lda #1
  jsr v10_store
:
  jmp sram_commit_save
@done:
  rts

puz_launch_play:
  jsr puz_bookmark
  lda #EXP_PUZZLE
  sta exp_mode
  lda cfg_char1
  cmp #NCHARS
  bcc @chok
  jsr cpu_pick_rand        ; RANDOM character: roll a real mascot for the puzzle
@chok:
  sta P1::avatar
  jmp call_start_round_b0

; -------------------------------------------------------------
;  Preset Board & Queue Loader (called from start_round via trampoline)
; -------------------------------------------------------------
; Stage one expansion record while its pointer table is mapped.
; Each page has a fixed-bank vector, with X local to that page.
.macro stage_record lo_table, hi_table, sizes
  lda lo_table,x
  sta exp_ui_ptr
  lda hi_table,x
  sta exp_ui_ptr+1
  lda sizes,x
  sta exp_tmp0
  lda #0
  sta exp_tmp4
  ldy exp_tmp0
@copy:
  dey
  lda (exp_ui_ptr),y
  sta board2,y
  cpy #0
  bne @copy
  rts
.endmacro

.segment "BANK8"
slot_fetch:
  lda exp_puz_idx
  sec
  sbc #SLOT_FIRST
  tax
  stage_record slot_lo, slot_hi, slot_size

.segment "BANK7"
relay_fetch:
  lda exp_puz_idx
  sec
  sbc #RELAY_FIRST
  tax
  stage_record relay_lo, relay_hi, relay_size

.segment "BANK6"
plus_fetch:
  lda exp_puz_idx
  sec
  sbc #PLUS_FIRST
  tax
  stage_record plus_lo, plus_hi, plus_size

.segment "BANK5"
field_fetch:
  ldx exp_puz_idx
  stage_record field_lo, field_hi, field_size
.delmacro stage_record

; Index pairs of cases by combined length. The first length is
; floor(span/2) plus a signed adjustment stored with a bias of eight.
; Return the record end in exp_tmp0 and the shared header skip in
; exp_tmp4. Only this untimed loader walks the preceding spans.
.segment "BANK3"
puz_fetch:
  lda #<puz_rec_0
  sta exp_ui_ptr
  lda #>puz_rec_0
  sta exp_ui_ptr+1
  lda exp_puz_idx
  lsr
  tax
  lsr
  tay
  lda puz_splits,y
  bcc :+
  lsr
  lsr
  lsr
  lsr
:
  and #15
  sta exp_tmp4
  lda puz_spans,x
  and #127
  sta exp_tmp0
  lsr
  clc
  adc exp_tmp4
  sec
  sbc #8
  ldy #0
  sty exp_tmp4
  tay
  lda exp_puz_idx
  lsr
  tya
  bcs @second
  sta exp_tmp0
  bcc @walk
@second:
  ldy puz_spans,x
  bpl @own
  ; Both cases read the first header. Skip the first grid after
  ; reflecting the route, then decode through the end of the pair.
  sta exp_tmp4
  bcs @walk
@own:
  sta exp_tmp1
  lda exp_tmp0
  sbc exp_tmp1              ; carry set by odd index
  sta exp_tmp0
  lda exp_tmp1
  bne @add
@walk:
  dex
  bmi @done
  lda puz_spans,x
  and #127
@add:
  clc
  adc exp_ui_ptr
  sta exp_ui_ptr
  bcc @walk
  inc exp_ui_ptr+1
  bne @walk
@done:
  ; Stage the selected record, including both grids for shared routes.
  ; Each pair spans at most 127 bytes. Player two is idle in Case Files.
  ldy exp_tmp0
@copy:
  dey
  lda (exp_ui_ptr),y
  sta board2,y
  cpy #0
  bne @copy
  rts

.segment "BANK2"
puz_pointer:
  ldy #3
  ldx #CASE_DATA_VECTOR
  lda exp_puz_cat
  cmp #PUZ_FIELD
  bcc :+
  beq @field
  cmp #PUZ_RELAY
  bcc @plus
  beq @relay
  ldy #8
  ldx #SLOT_FETCH_VECTOR
  bne :+
@relay:
  ldy #7
  ldx #RELAY_FETCH_VECTOR
  bne :+
@plus:
  ldy #6
  ldx #PLUS_FETCH_VECTOR
  bne :+
@field:
  ldy #5
  ldx #FIELD_FETCH_VECTOR
:
  jsr bank_call_y
  lda #<board2
  sta exp_ui_ptr
  lda #>board2
  sta exp_ui_ptr+1
; The selector and live loader must agree on the start of the queue.
; Return par in A. Y skips zero, one or two turn bytes.
; For par two the turns occupy the top of the preview byte instead.
  ldx exp_tmp7
  lda puz_flags,x
  and #7
  tax
  ldy #0
  sty hint_high
  cmp #2
  bne @turns
  iny
  lda (exp_ui_ptr),y
  lsr
  lsr
  lsr
  lsr
  sta hint_turns
  dey
  beq @ready
@turns:
  lda (exp_ui_ptr),y
  sta hint_turns
  iny
  cpx #5
  bne @ready
  lda (exp_ui_ptr),y
  sta hint_high
  iny
@ready:
  txa
  rts

; Reflect the recorded anchor about the bottle center. A vertical
; anchor maps to 7-x, the left end of a flat capsule maps to 6-x.
; Flat orientations swap 0/2. Vertical ones keep their order.
puz_reflect_route:
  lda hint_turns
  sta exp_tmp3
  and #$55
  asl
  eor #$AA
  eor hint_turns
  sta hint_turns
  ldx #0
@anchor:
  cpx #4
  bne :+
  lda hint_high
  sta exp_tmp3
  lsr
  bcs :+
  lda hint_high
  eor #2
  sta hint_high
:
  lda hint_target,x
  eor #7
  lsr exp_tmp3
  sbc #0
  sta hint_target,x
  lsr exp_tmp3
  inx
  cpx exp_caps_par
  bne @anchor
  ldy exp_tmp4
  rts

; Codes $80..$FF expand to pairs of earlier symbols (bounded at build time).
puz_expand:
  cmp #$80
  bcc @literal
  asl
  sty exp_tmp3
  tay
  lda puz_pairs+1,y
  pha
  lda puz_pairs,y
  ldy exp_tmp3
  jsr puz_expand
  pla
  jmp puz_expand
@literal:
  sta mask2,x
  inx
  rts

.assert SV_PUZ_BASE + PUZ_COUNT <= $1C0, error, "case table overlaps grades"
apply_preset_b2:
  lda exp_mode
  cmp #EXP_TRAINING
  bne @case
  ldx exp_lesson
  lda trn_length,x
  sta exp_tmp0
  lda #<trn_rec_0
  sta exp_ui_ptr
  lda #>trn_rec_0
  sta exp_ui_ptr+1
@walk:
  dex
  bmi @header
  lda trn_length,x
  clc
  adc exp_ui_ptr
  sta exp_ui_ptr
  bcc @walk
  inc exp_ui_ptr+1
  bne @walk
@case:
  ldx exp_puz_idx
  cpx #PUZ_COUNT
  bcc @ok
  ldx #0
  stx exp_puz_idx
@ok:
  ; Daily and Random have no individual category selected.
  txa
  ldx #$FF
  sec
@divide:
  inx
  sbc #6
  bcs @divide
  adc #6
  tay
  txa
  jsr puz_rules
  sta exp_obj_type
  lda puz_flags,x
  lsr
  lsr
  lsr
  pha
  and #3
  sta P1::speed
  pla
  lsr
  lsr
  sta exp_obj_param
  jsr puz_pointer
  sta exp_caps_par
  bne @queue               ; par is always positive
@header:
  ldy #0
  sty exp_tmp4             ; no shared route
  ; Bank 1 already set the rule and budget. SELECT during play
  ; reloads the same board and keeps those fields.
@queue:
  ; Clear board1 & mask1
  ldx #0
  txa
@cb:
  sta board1,x
  sta mask1,x
  inx
  bpl @cb

  lda exp_caps_par
  jsr puz_unpack_queue
  ; Fill rest of pills[x..127] with last pill ID
@qfill:
  sta pills,x
  inx
  bpl @qfill
  lda #1
  sta P1::pidx
  lda pills+1
  sta P1::cur_id
  sta P1::nxt_id

  lda exp_mode
  cmp #EXP_TRAINING
  beq @cells
@puzzle:
  ldx #0
@anchors:
  lda (exp_ui_ptr),y
  sta hint_target,x
  iny
  inx
  cpx exp_caps_par
  bne @anchors
  lda exp_tmp4
  beq :+
  jsr puz_reflect_route
:
  ; Even a shared route has its own entry instructions. A prefix
  ; $F0..$FE identifies an earlier turn, before the actual landing.
  ldx #0
@cue:
  lda #0
  sta hint_prep,x
  lda hint_target,x
  bpl @advance
  lda #0
  sta hint_row,x
  lda (exp_ui_ptr),y
  iny
  cmp #$F0
  bcc :+
  sbc #$EF
  sta hint_row,x
  lda (exp_ui_ptr),y
  iny
:
  ; An optional $A0..$EF selects an approach before the landing cue.
  cmp #$A0
  bcc :+
  sta hint_prep,x
  lda (exp_ui_ptr),y
  iny
:
  sta hint_entry,x
@advance:
  inx
  cpx exp_caps_par
  bcc @cue
@cells:
  ; Expand the board into the idle second match mask. Coach review
  ; replaces this scratch with the full opening after decoding.
  ldx #0
@packed:
  lda (exp_ui_ptr),y
  iny
  jsr puz_expand
  cpy exp_tmp0
  bne @packed
  stx exp_tmp0
  ldy #0
  sty P1::vcount
  sty exp_cells
  sty exp_tmp1
@cl:
  lda mask2,y
  iny
  cmp #48
  bcc @single_tag
  cmp #120
  bcc :+
  ; A single two columns beyond the next floor. Reuse the offset
  ; slot normally bypassed for absolute coordinates.
  sbc #120
  tax
  lda #6
  bne @floor
:
  ; Both links use 0/1 for short skips and 2 for absolute.
  ; Code 3 skips two cells horizontally or seeks the next floor
  ; for an upright link. X holds the type index 6..23.
  pha
  lsr
  lsr
  sec
  sbc #6
  tax
  pla
  and #3
  cmp #2
  bcc @near
  beq @absolute
  cpx #15
  bcs :+
  lda #2
  bcc @near
:
  lda #7
  bne @floor
@single_tag:
  pha
  lsr
  lsr
  lsr
  tax
  pla
  and #7
  cmp #4
  bcc @near
  cmp #6
  beq @absolute
@floor:
  stx exp_tmp2
  tax
  lda exp_tmp1
  clc
  adc #15
  and #$F0
  adc @offset-4,x
  ldx exp_tmp2
  bcc @place              ; floor + offset is always below 128
@absolute:
  lda mask2,y
  iny
  jmp @place
@near:
  adc exp_tmp1
@place:
  ; Stream offset = 16*column + height from floor. Map to board1.
  sta exp_tmp1
  lsr
  lsr
  lsr
  lsr
  sta exp_tmp3
  lda exp_tmp1
  and #15
  eor #15
  asl
  asl
  asl
  ora exp_tmp3
  sta exp_tmp3
  cpx #6
  bcc @single
  stx exp_tmp2
  lda puz_partner-6,x
  cpx #15
  ldx exp_tmp3
  bcs @vertical
  sta board1+1,x
  jmp @origin
@vertical:
  sta board1-8,x
@origin:
  inc exp_cells           ; linked partner
  ldx exp_tmp2
@single:
  lda puz_cell_value,x
  ldx exp_tmp3
@write:
  sta board1,x
  inc exp_cells
  and #4
  beq :+
  inc P1::vcount
:
  inc exp_tmp1
  cpy exp_tmp0
  beq :+
  jmp @cl
:
  ; Solo presets leave P2's match mask idle. Keep the opening
  ; position there for the side-by-side review after a miss.
  jsr puz_snapshot
  lda exp_mode
  cmp #EXP_TRAINING
  bne :+
  lda trn_mirror
  beq @normal
  ; Reflect from the untouched opening. Swap only left/right links.
  ldx #127
@flip:
  txa
  eor #7
  tay
  lda mask2,y
  cmp #$30
  bcc @store
  eor #$70
@store:
  sta board1,x
  dex
  bpl @flip
  ; Keep the reflected opening for review.
  jsr puz_snapshot
@normal:
  lda exp_lesson
  jmp @number
:
  lda exp_puz_idx
  ldx exp_puz_cat
  cpx #PUZ_FIELD
  bcc @number
  beq :+
  cpx #PUZ_RELAY
  bcc @plus
  beq @relay
  adc #<(7-SLOT_FIRST)
  jmp @number
@relay:
  ; Case 901 starts a fresh hundreds base for the live HUD.
  cmp #MAPPED_FIRST
  bcc @before901
  sbc #MAPPED_FIRST
  jmp @number
@before901:
  adc #56-RELAY_FIRST
  jmp @number
@plus:
  ; Reduce the 700s before the one-based increment can wrap at 756.
  cmp #195
  bcc @lower
  sbc #196
  jmp @number
@lower:
  adc #4
  jmp @number
:
  ; The live NORMAL HUD streams only the last two digits.
  ; The preset screen writes the hundreds digit once.
  cmp #147                 ; case 400 and later need a new hundreds base
  bcc :+
  sbc #148
  jmp @number
:
  adc #52
@number:
  clc
  adc #1
  sta P1::level            ; one-based case or drill number
  lda #0
  sta exp_caps_used
  sta review_final
  sta exp_max_chain
  sta exp_max_lines
  sta exp_cur_waves
  sta exp_cur_lines
  sta exp_lock_flag
  sta exp_result
  sta exp_successes
  sta hint_turn
  sta first_miss
  sta puz_pauses
  sta puz_moves
  rts
@offset: .byte 16, 1, 32, 0

puz_snapshot:
  ldx #127
@save:
  lda board1,x
  sta mask2,x
  dex
  bpl @save
  rts

; A = par, Y = first packed pair. Return X after the preview,
; Y at the following data, A = last pill. Also used while browsing.
puz_unpack_queue:
  sta exp_tmp1             ; remaining pills minus one, counting NEXT
  ldx #1
@pair:
  lda (exp_ui_ptr),y
  and #$0F
  jsr @emit
  bmi @odd
  lda (exp_ui_ptr),y
  lsr
  lsr
  lsr
  lsr
  iny
  jsr @emit
  bpl @pair
  rts
@odd:
  iny                      ; high nibble may hold turns, not a pill
  rts
@emit:
  sty exp_tmp3
  ldy exp_tmp4
  beq :+
  tay
  lda @color,y             ; shared route rotates both colors
:
  ldy exp_tmp3
  sta pills,x
  inx
  dec exp_tmp1             ; return N set after the preview
  rts
@color: .byte 4,5,3,7,8,6,1,2,0

; -------------------------------------------------------------
;  Live Objective Evaluator (called from game_tick when lock finishes)
; -------------------------------------------------------------
puz_eval_lock:
  ; record_drop in Bank 1 has counted this lock and saved its stats.
  lda #0
  sta exp_lock_flag
  lda P1::state
  cmp #ST_LOSE
  bne :+
  jmp @failed              ; blocked spawn is not another lock
:
  jsr puz_track_route
  inc exp_caps_used

  jsr preset_goal
  bmi @failed
  beq @not_met
  jsr preset_pass
  jsr puzzle_cost
  ; X is the base grade. Six points crosses the first boundary,
  ; then another ten per grade. A solve is always worth at least D.
@deduct:
  cmp #6
  bcc @graded
  cpx #GR_D
  beq @graded
  dex
  sec
  sbc #10
  bcs @deduct
@graded:
  cpx #GR_S
  bne :+
  lda trn_best
  cmp gframe
  lda trn_best+1
  sbc gframe+1
  bcc :+
  inx
:
  stx exp_grade
  lda exp_in_daily
  beq @nod
  ; SELECT can replay a solved case. Credit each step only once.
  lda exp_daily_step
  clc
  adc #1
  sta exp_daily_ok
@nod:
  lda #1
  jsr exp_save_puzzle_b2
  lda #4                   ; Stage Clear jingle
  jsr audio_song
  jmp puz_result_enter

@not_met:
  lda exp_caps_used
  cmp exp_caps_par
  bcc @keep_playing
@failed:
  lda #2
  sta exp_result
  lda #0
  sta exp_grade
  lda #0
  jsr exp_save_puzzle_b2   ; resets current streak
  lda #5                   ; Fail jingle
  jsr audio_song
  jmp puz_result_enter
@keep_playing:
  rts

; -------------------------------------------------------------
;  Puzzle Result Card (ESCR_PUZ_RES)
; -------------------------------------------------------------
puz_stat:
  .byte 0, str_puz_chain-str_rec_empty, str_puz_lines-str_rec_empty
  .byte str_case_blocked-str_rec_empty, str_remain-str_rec_empty
  .byte str_puz_attacks-str_rec_empty, 0, str_relay-str_rec_empty, 0, str_beat-str_rec_empty
  .assert *-puz_stat = OBJ_HOLD, error, "puzzle stat table"

puz_result_enter:
  ldx #ESCR_PUZ_RES
  jsr ui_enter_card

puz_result_draw:
  jsr puz_draw_frame

  lda exp_result
  cmp #1
  bne :+
  b2_text 2, 7, str_puz_pass
  jmp :++
:
  jsr preset_spawn_blocked
  bcs :+
  lda P1::vcount
  bne @miss
  b2_text 2, 7, str_goal_short
  jmp :+
@miss:
  b2_text 2, 7, str_puz_fail
:

  lda puz_page
  beq :+
  b2_text 3, 7, str_still_grade
:
  jsr puz_result_clock
  ; Case # & Capsules used / Par (row 7)
  b2_text 7, 5, str_puz_rcase
  jsr ui_case_number

  ui_position 8, 5
  jsr puz_chart_line

  b2_text 10, 5, str_puz_rcaps
  jsr preset_put_caps

  ; Keep the last drop visible on clears without a secondary goal.
  lda exp_obj_type
  beq puz_last_drop
  cmp #OBJ_HOLD
  bne :+
  lda exp_caps_used
  cmp exp_caps_par
  bcc puz_before_par
puz_last_drop:
  jsr ui_last_drop
  jmp puz_result_grade
puz_before_par:
  lda P1::vcount
  beq puz_hold_done
  lda exp_max_lines
  beq puz_hold_done
  b2_text 11, 5, str_early
puz_hold_done:
  jmp puz_result_grade
:
  ; Index the same rule used during play. A zero offset means the
  ; germ count alone describes this result.
  tax
  lda puz_stat,x
  beq puz_result_grade
  jsr b2_short_pointer
  lda exp_obj_type
  jsr preset_measure
  pha
  ui_position 11, 5
  jsr b2_puts
  pla
  jsr ui_progress
puz_result_grade:
  ; A line or chain target can be met while the case still fails.
  lda P1::vcount
  bne :+
  lda exp_result
  cmp #2
  bne :++
  b2_text 12, 5, str_case_cleared
  jmp :++
:
  b2_text 12, 5, str_puz_left
  lda P1::vcount
  jsr ui_put2d
:
  lda puz_pauses
  ora puz_moves
  beq :+
  ui_position 15, 3
  jsr puzzle_receipt
:
  bit sram_status
  bmi :+
  b2_text 16, 5, record_offline
  jmp :++
:
  b2_text 16, 5, str_puz_rstrk
  jsr b2_put_streak
:

  ; As on the Training result, leave both review shortcuts visible
  ; while the hint replaces the prompt with its comparison control.
  b2_text 5, 5, str_case_review
  lda exp_arm
  cmp #2
  bne :+
  jsr ui_strip
  .byte $E0, $2E,$5F,$1F,$0F,$0F,$0F,$0F,$8B
  b2_text 18, 5, str_side
:
  jsr puz_hint

  ; Leave row 19 for the approach to a sheltered entry.
  lda exp_in_daily
  beq @foot
  b2_text 17, 5, str_puz_rdaily
  lda exp_daily_ok
  jsr ui_fifths

@foot:
  lda #23
  jsr ui_divider

  lda exp_result
  cmp #1
  beq :+
  b2_text 25, 4, str_puz_rf1
  jmp @footer
:
  jsr puz_kind
  cmp #PUZ_RANDOM
  bcs @draw
  lda exp_puz_sub
  cmp #PUZ_PER_BUCKET-1
  bne @next
  b2_text 25, 4, str_group_wrap
  jmp @numbered
@draw:
  lda exp_in_daily
  beq @next
  lda exp_daily_step
  cmp #4
  bne @next
  sta review_final
  b2_text 25, 4, str_daily_done
  jmp @footer
@next:
  b2_text 25, 4, str_puz_rp1
  jsr puz_kind
  cmp #PUZ_RANDOM
  beq @footer              ; a fresh draw waits for confirmation
@numbered:
  jsr ui_space
  lda #'#'
  sta PPUDATA
  jsr puz_following
  jsr ui_numbered_case
@footer:
  b2_text 26, 4, str_puz_rp2
  jsr ui_strip
  .byte $F0, $22,$55,$15,$00,$00,$10,$00,$88
  jsr ui_strip
  .byte $C8, $A2,$A5,$A1,$A0,$A5,$A0,$A0,$A8

  lda exp_puz_idx
  jsr puz_get_solved_byte
  bmi :+
  lda #0
:
  and #7
  jsr call_result_tutor
  jmp screen_on

; Follow one verified solution until the first different lock. The hint
; applies to the same board the player encountered at that point. A flip
; of a single-color capsule is equivalent, even when its top is clipped.
puz_track_route:
  ldx exp_caps_used
  cpx hint_turn
  bne @ret
  lda P1::py
  asl
  asl
  asl
  ora P1::px
  eor hint_target,x
  and #$7F
  bne @ret
  lda P1::po
  eor hint_turns
  and #3
  beq @same
  cmp #2
  bne @ret
  ldy pills+1,x
  lda pill_a,y
  cmp pill_b,y
  bne @ret
@same:
  inc hint_turn
  lsr hint_high
  ror hint_turns
  lsr hint_high
  ror hint_turns
@ret:
  rts

; A few tucks need a second instruction to reach the entry itself.
; The index includes the $A0 cue bias. Each tap packs a one-based
; row and a two-bit button. The last tap has its sign bit set.
CUE_LEFT  = $9C
CUE_RIGHT = $9D
CUE_A     = $9E
CUE_B     = $9F
puz_approach:
  ldx hint_turn
  ldy hint_prep,x
  bne :+
  sec                       ; no approach, show the destination instead
  rts
:
  lda #0
  sta exp_tmp3
@tap:
  lda puz_prep-$A0,y
  and #$7C
  cmp exp_tmp3
  beq @key
  ldx exp_tmp3
  sta exp_tmp3
  beq @row
  jsr ui_space
@row:
  lda #'R'
  sta PPUDATA
  lda exp_tmp3
  lsr
  lsr
  jsr ui_put2d
  lda #':'
  sta PPUDATA
@key:
  lda puz_prep-$A0,y
  and #3
  tax
  lda @keys,x
  sta PPUDATA
  iny
  lda puz_prep-$A1,y
  bpl @tap
  clc
  rts
@keys: .byte CUE_LEFT,CUE_RIGHT,CUE_A,CUE_B

; FROM denotes the landing row. C and R give an earlier tap position.
; On the comparison screen, keep the case ID between the board
; titles and the controls below the bottles. Give any setup taps
; the top line. The middle column already gives both coordinates.
puz_compare_cue:
  ui_position 4, 14
  lda #'#'
  sta PPUDATA
  jsr ui_case_number
  ui_position 2, 4
  jsr puz_approach
  bcc :+
  jsr puz_hint_location
:
  ui_position 25, 4
puz_move_cue:
  ldx hint_turn
  lda hint_target,x
  bmi @tuck
  ; Turn at spawn, shift, then drop. A double needs no flat swap.
  lda hint_turns
  and #3
  beq @shift
  cmp #2
  bcc @turn_b
  bne @turn_a
  ldy pills+1,x
  lda pill_a,y
  cmp pill_b,y
  beq @shift
  lda #CUE_A
  jsr @key
@turn_a:
  lda #CUE_A
  bne @turn
@turn_b:
  lda #CUE_B
@turn:
  jsr @key
@shift:
  lda hint_target,x
  and #7
  tax
@move:
  cpx #3
  beq @drop
  bcs @right
  inx
  lda #CUE_LEFT
  bne @print
@right:
  dex
  lda #CUE_RIGHT
@print:
  jsr @key
  jmp @move
@key:
  jmp ui_put_spaced
@drop:
  ldx #0
:
  lda @down,x
  sta PPUDATA
  inx
  cpx #4
  bne :-
  rts
@down: .byte "DROP"
@tuck:
  lda hint_row,x
  bne @earlier
  lda #(str_entry-str_rec_empty)
  jsr b2_short_text
  jsr @column
  jmp @suffix
@earlier:
  lda #'C'
  sta PPUDATA
  jsr @column
  jsr ui_space
  lda #'R'
  sta PPUDATA
  ldx hint_turn
  lda hint_row,x
  jsr ui_put2d
@suffix:
  ldx hint_turn
  lda hint_entry,x
  lsr
  lsr
  lsr
  tax
  lda puz_ends,x
  tax
@word:
  lda puz_steps,x
  and #$7F
  clc
  adc #<puz_words
  sta exp_ui_ptr
  lda #>puz_words
  adc #0
  sta exp_ui_ptr+1
  ; Each literal begins with a space. Preserve FLAT and TAP. The
  ; first token in all other literals is a turn or direction.
  ldy #1
  lda (exp_ui_ptr),y
  cmp #'F'
  beq @flat
  cmp #'L'
  beq @left
  cmp #'R'
  beq @rightkey
  clc
  adc #(CUE_A-'A')
  jsr @button
@rest:
  iny
  lda (exp_ui_ptr),y
  beq @next
  sta PPUDATA
  jmp @rest
@flat:
  jsr b2_puts
  jmp @next
@left:
  lda #CUE_LEFT
  bne @direction
@rightkey:
  lda #CUE_RIGHT
@direction:
  jsr @button
@next:
  inx
  lda puz_steps-1,x
  bpl @word
  rts
@button:
  pha
  jsr ui_space
  pla
  sta PPUDATA
  rts
@column:
  ldx hint_turn
  lda hint_entry,x
puz_column_digit:
  and #7
puz_one_based:
  clc
  adc #'1'
  sta PPUDATA
  rts

puz_hint:
  lda exp_result
  cmp #2
  beq puz_miss_hint
  jsr puz_find_improvement
  bcc :+
  jsr puz_hint_page
  txa
  pha
  jsr ui_strip
  .byte $E0, $2E,$5F,$1F,$0F,$0F,$0F,$0F,$8B
  b2_text 19, 5, str_improve_case
  pla
  jsr ui_numbered_case
  jsr puz_hint_restore
:
  jsr puz_result_open
  bcs :+
  rts
:
  jsr puz_hint_page
  txa
  pha
  jsr ui_strip
  .byte $E8, $22,$05,$01,$00,$00,$00,$00,$88
  b2_text 21, 5, str_next_open
  pla
  jsr ui_numbered_case
puz_hint_restore:
  lda exp_tmp7
  sta exp_puz_cat
  rts
puz_hint_page:
  lda exp_puz_cat
  sta exp_tmp7
  sty exp_puz_cat
  rts
puz_miss_hint:
  lda exp_arm
  cmp #2
  beq :+
  jsr ui_strip
  .byte $E8, $22,$05,$01,$00,$00,$00,$00,$88
:
  ui_position 21, 4
  lda exp_arm
  cmp #2
  beq @show
  ldx #0
  jmp puz_hint_word
@show:
  jsr puz_hint_location
  ui_position 19, 4
  jsr puz_approach
  ui_position 20, 4
  jsr puz_move_cue
  ui_position 22, 4
  jsr puz_hint_colors
  sta exp_tmp3
  jsr @color
  lda hint_turns
  and #1
  clc
  adc #5
  tax
  jsr puz_hint_word
  ldx exp_tmp3
@color:
  txa
  clc
  adc #6
  tax
  jmp puz_hint_word
puz_hint_location:
  ldx #1
  jsr puz_hint_word
  lda hint_turn
  jsr puz_one_based
  ldx #2
  jsr puz_hint_word
  ldy hint_turn
  lda hint_target,y
  jsr puz_column_digit
  ldx #3
  jsr puz_hint_word
  ldy hint_turn
  lda hint_target,y
  and #$7F
  lsr
  lsr
  lsr
  clc
  adc #1
  jsr ui_put2d
  ldy hint_turn
  lda hint_target,y
  bmi :+
  rts
:
  ldx #4
puz_hint_word:
  lda @words,x
  jmp b2_short_text
@words:
  .byte str_hint_ask-str_rec_empty, str_hint_move-str_rec_empty
  .byte str_hint_col-str_rec_empty, str_hint_row-str_rec_empty
  .byte str_hint_tuck-str_rec_empty, str_hint_flat-str_rec_empty
  .byte str_hint_up-str_rec_empty, str_hint_r-str_rec_empty
  .byte str_hint_y-str_rec_empty, str_hint_b-str_rec_empty

; Both hints read left to right or top to bottom. X is the first
; color and A the second. Orientations 1 and 2 reverse the pair.
; Return the column/row index in Y and vertical orientation in carry.
puz_hint_colors:
  ldx hint_turn
  ldy pills+1,x
  lda hint_target,x
  and #127
  sta exp_tmp0
  lda hint_turns
  lsr
  eor hint_turns           ; low bit = orientation bits differ
  and #1
  beq @forward
  ldx pill_b,y
  lda pill_a,y
  bne @position
@forward:
  ldx pill_a,y
  lda pill_b,y
@position:
  ldy exp_tmp0
  rts

; Replay only the coach lock at the first deviation. Puzzle drops
; have no incoming junk, so the previous resolved snapshot is exact.
puz_compare:
  ldy #4
  ldx #REVIEW_READ_COMPARE_VECTOR
  jsr bank_call_y
  ldy #127
@copy:
  lda (exp_ui_ptr),y
  sta mask1,y
  dey
  bpl @copy
  jsr puz_hint_colors
  bcs @up
  ora #$30
  sta mask1+1,y
  txa
  ora #$40
  bne @anchor
@up:
  ora #$10
  sta mask1,y
  txa
  ora #$20
  sta mask1-8,y
  bne @step
@anchor:
  sta mask1,y
@step:
  lda hint_turn
  ora #$80
  clc
  adc #1
  sta trn_step
  jmp call_case_review

; Preview and launch share this lookup for numbered and Daily wins.
; A is the case ID and X the next subcase or Daily step. The last
; Daily card exits to the picker before reaching this lookup.
puz_following:
  lda exp_in_daily
  beq @ordinary
  ldx exp_daily_step
  inx
  lda exp_puz_list,x
  rts
@ordinary:
  ldx exp_puz_sub
  inx
  cpx #PUZ_PER_BUCKET
  lda exp_puz_idx
  bcs @wrap
  adc #1
  rts
@wrap:
  ldx #0
  sbc #PUZ_PER_BUCKET-1
  rts

puz_result_tick:
  ; An action on either pad takes priority over browsing the review.
  jsr result_action
  bcc @directions
  bpl :+
  jmp puz_picker_enter
:
  beq @advance
  jmp puz_launch_play
@advance:
  lda exp_in_daily
  beq @next_norm
  lda exp_daily_step
  cmp #4
  bcc @day_go
  jmp puz_picker_enter
@day_go:
  jsr puz_following
  stx exp_daily_step
  jmp @play
@next_norm:
  jsr puz_kind
  cmp #PUZ_RANDOM
  bne @inc_sub
  ; NEXT advances to another case. SELECT keeps the current one.
@different:
  jsr puz_pick_random
  cmp exp_puz_idx
  beq @different
  jmp @play
@inc_sub:
  jsr puz_following
  stx exp_puz_sub
@play:
  sta exp_puz_idx
  jmp puz_launch_play
@directions:
  lda exp_arm
  cmp #3
  bcs @review
  lda padnew
  and #BTN_DOWN
  beq :+
  ldx first_miss
  bne @go
  lda exp_result
  cmp #1
  bne :+
  jsr puz_find_improvement
  bcc :+
  jsr puz_choose_case
  jmp @launch
:
  ldx #0
  lda padnew
  and #BTN_LEFT
  bne @go
  lda padnew
  and #BTN_UP
  beq @hint
  ldx exp_caps_used
  jmp @go
@review:
  lda padnew
  and #BTN_LEFT
  bne @score
  jsr review_step
  bcc @hint
@go:
  stx trn_step
  jmp call_case_review
@score:
  jmp puz_result_enter
@hint:
  lda padnew
  and #BTN_RIGHT
  beq @ret
  lda exp_result
  cmp #2
  beq @miss
  lda exp_arm
  cmp #3
  bcs @ret
  jsr puz_result_open
  bcc @ret
  jsr puz_choose_case
@launch:
  lda #0
  sta exp_retries
  lda #11
  jsr audio_sfx
  jmp puz_launch_play
@miss:
  lda exp_arm
  cmp #2
  bcc @reveal
  beq @compare
  ; Toggle just the second bottle at the first off-route drop.
  ldx hint_turn
  inx
  cpx trn_step
  bne @reveal
  cmp #4
  beq @go
@compare:
  jmp puz_compare
@reveal:
  lda #2
  sta exp_arm
  jmp puz_result_draw
@ret:
  rts

.segment "BANK2"

.segment "BANK2_RO"

b2_puz_attr:
  .byte $5A,$AA,$00,$00,$FF,$55,$AA,$AA

; Indexed by packed group and color. Group 0 is loose, group 1 a
; germ, then the bottom, top, right and left halves of linked capsules.
puz_cell_value:
  .byte 1,2,3,5,6,7
  .repeat 9, pid
    .byte $41 + pid / 3
  .endrepeat
  .repeat 9, pid
    .byte $11 + pid / 3
  .endrepeat
puz_partner:
  .repeat 9, pid
    .byte $31 + pid .mod 3
  .endrepeat
  .repeat 9, pid
    .byte $21 + pid .mod 3
  .endrepeat
puz_values:
puz_diff_names:
  .byte "EASY"
  .byte "MED "
  .byte "HARD"
puz_fields:
  .byte " CATEGORY: "," DIFF:     "," CASE:     "
puz_tags:
  .byte " NECK"," 0PCS"," 2L+ "," 2X+ "," END "
puz_par_label:    .byte " PAR "
str_puz_all:      .byte "MIXED"
str_filtered:     .byte "RANDOM / 84"
str_puz_rnd_desc: .byte "RANDOM / 252"
str_puz_day_desc: .byte "5-CASE GAUNTLET"

; The draw captions reuse the two objectives exclusive to Training.
puz_text_offsets:
  .repeat 16, i
    .byte .ident(.sprintf("picker_category_%d", i))-picker_category_0
  .endrepeat
  .repeat 11, i
    .byte .ident(.sprintf("picker_caption_%d", i))-picker_category_0
  .endrepeat

.segment "CODE"
puz_cross_run:
  cpy #CROSS_START+TRN_FIRST_PAGE
  bcs @end
  lda sram_slot_ptr+1
  ldx puz_page
  beq :+
  adc #TRN_MIRROR_PAGE       ; carry clear
:
  sta exp_ui_ptr+1
  lda #SV_TRN_BASE+1
  sta exp_ui_ptr
  tya
  tax
  sec
  sbc #CROSS_START
  asl
  asl
  tay
@loop:
  lda exp_tmp5
  bne @better
  iny
  iny
  lda (exp_ui_ptr),y
  and #8
  beq @match
  bne @next
@better:
  jsr cross_get
  iny
  iny
  cmp #9
  bcc @next
  cmp #8+GR_S
  bcc @match
@next:
  iny
  iny
  inx
  cpx exp_tmp4
  beq @done
  cpx #CROSS_START+TRN_FIRST_PAGE
  bcc @loop
@done:
  txa
  tay
@end:
  clc
  rts
@match:
  txa
  tay
  sec
  rts
.segment "BANK2"
