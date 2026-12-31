; =====================================================================
;  Case Files: Puzzle Mode Engine & UI (252 Verified Puzzles + Random + Daily Dose)
;  Lives in BANK2 / BANK2_RO alongside scoring.inc and puzzle_data.inc.
; =====================================================================
.segment "BANK2"

; Volatile per-case hint state, outside the graduation cutscene work area.
; Puzzles stop at five drops. The seventh Training snapshot is idle.
hint_entry  = TRN_LAST
hint_row    = TRN_LAST+5
hint_high   = $7848     ; orientation of the fifth lock
hint_target = $7852     ; five anchor cells, high bit for a blocked drop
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
  ; Reject other bands before testing Daily category uniqueness.
  ldy puz_filter
  beq @accept
  pha
@bucket:
  cmp #18
  bcc @difficulty
  sbc #18
  bcs @bucket
@difficulty:
  cmp #6
  bcc @test
  sbc #6
  dey
  bne @difficulty
@test:
  pla
  cpy #1
  bne puz_pick_random
@accept:
  rts

; A = category. Return the group of six for the selected tier.
puz_bucket:
  asl
  adc exp_puz_cat
  adc exp_puz_diff
  rts

; A = group, Y = index within group. A negative goal points to
; six individual rules instead. Return the actual table index in X.
puz_rules:
  tax
  lda puz_goals,x
  bpl @done
  and #127
  sty exp_tmp0
  clc
  adc exp_tmp0
  tax
@done:
  rts

; Compute exp_puz_idx from (exp_puz_cat, exp_puz_diff, exp_puz_sub) when cat < PUZ_RANDOM:
;   idx = (cat * 3 + diff) * 6 + sub = cat * 18 + diff * 6 + sub
puz_calc_idx:
  lda exp_puz_cat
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
  lda #SV_PUZ_BASE
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  lda (exp_ui_ptr),y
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
  lda #SV_PUZ_BASE
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  ldy #0
@category:
  ldx #10                  ; ones digit for Easy, then Medium and Hard
@tier:
  lda #PUZ_PER_BUCKET
  sta exp_tmp0
@case:
  lda (exp_ui_ptr),y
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
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc @ordinary
  ldx #21
@totals:
  lda puz_totals,x
  sta mask1,x
  dex
  bpl @totals
  ldy puz_filter
  beq @done
  ldx @arrow-1,y
  lda #UI_ARROW
  sta mask1,x
  rts
@arrow: .byte 6,11,16
@ordinary:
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
  cmp #6
  bcc :+
@empty:
  lda #0
:
  tay
  lda b2_grade_chars,y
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
@done:
  rts
@label: .byte "GRADES:"

puz_picker_enter:
  jsr msr_reset
  lda #3
  sta mode
  lda #ESCR_PUZ_PICK
  sta exp_screen
  lda #0
  sta exp_arm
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
@wait:
  lda nmi_ready
  bne @wait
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
  lda #11
  jsr puz_clear_selector
  lda #14
  jsr puz_clear_selector
  lda #1
  pha
  jmp puz_picker_selectors

puz_draw_frame:
  jsr screen_off
  jsr hide_sprites
  jsr b2_load_ui_pal
  lda #<b2_puz_attr
  sta exp_ui_ptr
  lda #>b2_puz_attr
  sta exp_ui_ptr+1
  jsr b2_clear_nt
  jmp b2_draw_shell

puz_show_category:
  asl a
  asl a
  sta exp_tmp0             ; *4
  asl a                    ; *8
  clc
  adc exp_tmp0             ; *12
  tax
  ldy #12
@cn:
  lda puz_cat_names,x
  sta PPUDATA
  inx
  dey
  bne @cn
  rts

puz_show_difficulty:
  asl a
  asl a                    ; *4
  tax
  ldy #4
@dn:
  lda puz_diff_names,x
  sta PPUDATA
  inx
  dey
  bne @dn
  rts

puz_picker_draw:
  jsr puz_count_tiers
  jsr puz_grades
  jsr puz_draw_frame

  ; Banner (row 2)
  b2_text 2, 5, str_puz_title

  ; Subtitle (row 5)
  b2_text 5, 4, str_puz_sub

  lda #0
  pha
puz_picker_selectors:
  ; Row 8: CATEGORY selector
  ldx #0
  jsr puz_selector_label
  ; Category name (12 chars each)
  lda exp_puz_cat
  jsr puz_show_category

  ; Row 11: separate difficulty filter for Random and Daily
  ldx #1
  jsr puz_selector_label
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc @show_diff
  ldy puz_filter
  beq @mixed
  dey
  tya
  jmp @name
@mixed:
  lda #<str_puz_all
  sta exp_ui_ptr
  lda #>str_puz_all
  sta exp_ui_ptr+1
  jsr b2_puts
  jmp @row_case
@show_diff:
  lda exp_puz_diff
@name:
  jsr puz_show_difficulty
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc :+
  jmp @row_case
:
  jsr puz_bucket
  ldy exp_puz_sub
  jsr puz_rules
  ldy #0
@par_text:
  lda puz_par_label,y
  sta PPUDATA
  iny
  cpy #5
  bne @par_text
  lda puz_flags,x
  and #7
  clc
  adc #'0'
  sta PPUDATA
  lda puz_goals,x
  ldy puz_flags,x
  ldx #20
  cmp #OBJ_HOLD
  beq @send
  cmp #OBJ_COMBO_2L
  bne :+
  ldx #12
  cpy #96
  bcc @send
  ldx #16
  bne @send
:
  ldx #8
  cmp #OBJ_PULSE
  beq @send
  ldx #4
  cmp #OBJ_RELAY
  beq @send
  cmp #OBJ_SEND
  bne :+
  ldx #0
@send:
  lda @send_text,x
  sta PPUDATA
  inx
  txa
  and #3
  bne @send
  beq @row_case
@send_text: .byte " 2L+"," 2X+", " 1-2"," 2L "," 3L "," END"
:
  cmp #OBJ_CHAIN_2X
  bne @row_case
  lda #' '
  sta PPUDATA
  tya
  lsr
  lsr
  lsr
  lsr
  lsr
  ora #'0'
  sta PPUDATA
  lda #'X'
  sta PPUDATA

@row_case:
  ; Row 14: CASE # selector + solved/grade badge
  ldx #2
  jsr puz_selector_label
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  beq @case_rnd
  cmp #PUZ_DAILY
  beq @case_day
  lda exp_puz_sub
  clc
  adc #'1'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'6'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  lda #'N'
  sta PPUDATA
  ; The selected grade is already staged for row 16.
  lda exp_puz_idx
  clc
  adc #1
  jsr b2_put_count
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
  lda puz_filter
  beq :+
  lda #<str_filtered
  sta exp_ui_ptr
  lda #>str_filtered
  jmp @random
:
  lda #<str_puz_rnd_desc
  sta exp_ui_ptr
  lda #>str_puz_rnd_desc
@random:
  sta exp_ui_ptr+1
  jsr b2_puts
  jmp @info_card
@case_day:
  lda #<str_puz_day_desc
  sta exp_ui_ptr
  lda #>str_puz_day_desc
  sta exp_ui_ptr+1
  jsr b2_puts

@info_card:
  lda #16
  ldx #5
  jsr b2_set_rc
  ldx #0
@grades:
  lda mask1,x
  sta PPUDATA
  inx
  cpx #22
  bcc @grades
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
  jsr b2_divider

  ; Stats (rows 19..21)
  b2_text 19, 3, str_rec_solv
  ldy #SV_PUZ_SOLVED
  jsr b2_profile_byte
  jsr b2_put_count
  lda #'/'
  sta PPUDATA
  lda #PUZ_COUNT
  jsr b2_put_count
  lda #<str_rec_strk
  sta exp_ui_ptr
  lda #>str_rec_strk
  sta exp_ui_ptr+1
  jsr b2_puts
  ldy #SV_PUZ_STREAK
  jsr b2_profile_byte
  jsr b2_put_count

  b2_text 21, 3, str_rec_best
  ldy #SV_PUZ_BEST_STR
  jsr b2_profile_byte
  jsr b2_put_count
  lda #<str_rec_daily
  sta exp_ui_ptr
  lda #>str_rec_daily
  sta exp_ui_ptr+1
  jsr b2_puts
  ldy #SV_DAILY_BEST
  jsr b2_profile_byte
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'5'
  sta PPUDATA

  ; Divider row 24 + Footer rows 25..26
  lda #24
  jsr b2_divider

  b2_text 25, 3, str_puz_f1

  b2_text 26, 3, str_puz_f2

  ; professor tutor on the puzzle picker, beside the fixed-width category name
  lda #$F4
  ldx #216
  ldy #56
  jsr b2_draw_tutor
  jmp screen_on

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
  lda @offset,x
  tax
  ldy #11
@write:
  lda @labels,x
  sta PPUDATA
  inx
  dey
  bne @write
  rts
@address: .byte <(8*32+3), <(11*32+3), <(14*32+3)
@offset: .byte 0,11,22
@labels: .byte " CATEGORY: "," DIFF:     "," CASE:     "

puz_clear_selector:
  ldx #3
  jsr b2_set_rc
  lda #' '
.repeat 27
  sta PPUDATA
.endrepeat
  rts

; Ordinary SELECT wraps the whole file. From a filtered draw, visit
; six cases per category and skip the other two tiers. A zero group
; counter takes 256 decrements, longer than the complete file.
puz_next_open:
  jsr msr_reset
  lda #0
  sta exp_tmp5
  ldx exp_puz_idx
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc @all
  ldy puz_filter
  ldx @start,y
  cpy #0
  beq @all
  lda #PUZ_COUNT/3
  sta exp_tmp4
  bne @group
@start: .byte $ff,$ff,5,11
@all:
  lda #PUZ_COUNT
  sta exp_tmp4
  bne @find
@skip:
  txa
  clc
  adc #12
  tax
@group:
  lda #6
  sta exp_tmp5
@find:
  inx
  cpx #PUZ_COUNT
  bcc :+
  ldx #0
:
  txa
  jsr puz_get_solved_byte
  bpl @found
  dec exp_tmp4
  beq @done
  dec exp_tmp5
  beq @skip
  bne @find
@done:
  ; Keep the ordinary grade strip and the case label in sync. Only
  ; the draw screens have room to replace the entire row.
  jsr puz_grades
  ldy #0
  lda exp_puz_cat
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
  ldx #0
@copy:
  lda @complete,y
  sta mask1,x
  iny
  inx
  cpx #10
  bcc @copy
  jmp puz_refresh_staged
@complete: .byte "ALL SOLVED","TIER CLEAR"
@found:
  stx exp_puz_idx
  jsr puz_split_case
  stx exp_puz_cat
  sty exp_puz_diff
  sta exp_puz_sub
  lda #2
  sta exp_cursor
  lda #9
  jsr audio_sfx
  jmp puz_picker_refresh

; X category, Y difficulty, A case within the six-case group.
; In draw modes the picker still points at Random or Daily.
puz_split_case:
  lda exp_puz_idx
  ldx #0
@cat:
  cmp #18
  bcc @diff
  sbc #18
  inx
  bne @cat
@diff:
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
  ; Random and Daily show a description in place of the CASE control.
  ldx #3
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc :+
  dex
:
  stx exp_tmp6
  lda padnew
  and #BTN_SELECT
  beq :+
  jmp puz_next_open
:
  jsr msr_tick
  lda #0
  sta exp_dirty
  lda padnew
  and #BTN_DOWN
  beq @nup
  inc exp_cursor
  lda exp_cursor
  cmp exp_tmp6
  bcc @cd
  lda #0
  sta exp_cursor
@cd:
  lda #9
  jsr audio_sfx
  lda #1
  sta exp_dirty
@nup:
  lda padnew
  and #BTN_UP
  beq @nlr
  lda exp_cursor
  bne @cu
  lda exp_tmp6
  sta exp_cursor
@cu:
  dec exp_cursor
  lda #9
  jsr audio_sfx
  lda #1
  sta exp_dirty
@nlr:
  lda padnew
  and #(BTN_LEFT|BTN_RIGHT)
  beq @chk_draw
  jsr puz_adjust
@chk_draw:
  lda exp_dirty
  beq @chk_btn
  jsr puz_calc_idx
  jmp puz_picker_refresh
@chk_btn:
  lda padnew
  and #BTN_B
  beq @nstart
  lda #11
  jsr audio_sfx
  lda #ESCR_NONE
  sta exp_screen
  jmp call_enter_menu
@nstart:
  lda padnew
  and #(BTN_START|BTN_A)
  bne :+
  rts
:
  lda #11
  jsr audio_sfx
  lda #0
  sta exp_retries
  lda exp_puz_cat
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
  ; Draw without replacement by category. Retain draw order so a
  ; run can start with any specialty. Categories 9 to 14 use a second mask.
  sta exp_tmp2
  sta exp_tmp3
  ldx #0
@draw:
  jsr puz_pick_random
  sta exp_puz_list,x
  ldy #0
@category:
  cmp #18
  bcc @check
  sbc #18
  iny
  bne @category
@check:
  cpy #8
  bcc @low
  lda puz_cat_bits-8,y
  and exp_tmp3
  bne @draw
  lda puz_cat_bits-8,y
  ora exp_tmp3
  sta exp_tmp3
  bne @accepted
@low:
  lda puz_cat_bits,y
  and exp_tmp2
  bne @draw
  lda puz_cat_bits,y
  ora exp_tmp2
  sta exp_tmp2
@accepted:
  inx
  cpx #5
  bne @draw
  lda exp_puz_list
  sta exp_puz_idx
  jmp puz_launch_play

; Cursor rows select category, difficulty, or case. Draw modes
; substitute their four-way filter for the ordinary difficulty.
puz_adjust:
  ldy exp_cursor
  cpy #1
  bne :+
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcc :+
  ldy #3
:
  ldx @field,y
  lda padnew
  and #BTN_RIGHT
  beq @left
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
  lda #10
  jsr msr_sfx
  lda #1
  sta exp_dirty
  rts
@field: .byte 0, exp_puz_diff-exp_puz_cat, exp_puz_sub-exp_puz_cat, puz_filter-exp_puz_cat
@limit: .byte PUZ_DAILY+1, 3, PUZ_PER_BUCKET, 4

puz_launch_play:
  lda #EXP_PUZZLE
  sta exp_mode
  lda #ESCR_NONE
  sta exp_screen
  lda #0
  sta game_mode
  sta vs_mode
  sta layout
  sta attract
  sta paused
  sta P1::cpu
  sta P2::cpu
  sta P1::score
  sta P1::score+1
  sta P1::score+2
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
; Adjacent records are shorter than a page. Each low-byte wrap
; advances the page. Only the untimed loader walks this table.
; An odd case can borrow the preceding route. In that case point to
; the preceding header and remember the offset to our own board.
puz_pointer:
  lda #0
  sta exp_tmp4
  txa
  lsr
  bcc @base
  and #7
  tay
  txa
  lsr
  lsr
  lsr
  lsr
  tax
  lda puz_shared,x
  ldx exp_puz_idx
  and puz_cat_bits,y
  beq @base
  lda puz_ptr_lo,x
  sec
  sbc puz_ptr_lo-1,x
  sta exp_tmp4
  dex
@base:
  lda #>puz_rec_0
  sta exp_ui_ptr+1
  lda puz_ptr_lo,x
  sta exp_ui_ptr
@walk:
  cpx #0
  beq @done
  dex
  lda puz_ptr_lo+1,x
  cmp puz_ptr_lo,x
  bcs @walk
  inc exp_ui_ptr+1
  bne @walk
@done:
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
  and #1
  bne :+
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
puz_unpack_flags:
  pha
  and #7
  sta exp_caps_par
  pla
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
  rts

apply_preset_b2:
  lda exp_mode
  cmp #EXP_TRAINING
  bne @case
  ldx exp_lesson
  cpx #TRN_LESSONS
  bcc :+
  ldx #0
  stx exp_lesson
:
  lda trn_rec_lo,x
  sta exp_ui_ptr
  lda trn_rec_lo+1,x
  sec
  sbc exp_ui_ptr
  sta exp_tmp0
  lda #>trn_rec_0
  sta exp_ui_ptr+1
@walk:
  cpx #0
  beq @header
  dex
  lda trn_rec_lo+1,x
  cmp trn_rec_lo,x
  bcs @walk
  inc exp_ui_ptr+1
  bne @walk
@case:
  ldx exp_puz_idx
  cpx #PUZ_COUNT
  bcc @ok
  ldx #0
  stx exp_puz_idx
@ok:
  jsr puz_pointer
  ; Daily and Random have no individual category selected.
  lda exp_puz_idx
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
  lda puz_goals,x
  sta exp_obj_type
  lda puz_flags,x
  jsr puz_unpack_flags
  ldy #0
  sty hint_turn
  sty hint_high
  lda exp_caps_par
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
  beq @queue
@turns:
  lda (exp_ui_ptr),y
  sta hint_turns
  iny
  lda exp_caps_par
  cmp #5
  bne @queue
  lda (exp_ui_ptr),y
  sta hint_high
  iny
  bne @queue
@header:
  stx exp_tmp4             ; X reached zero, no shared route
  lda exp_lesson
  lsr
  tax
  lda trn_goals_packed,x
  bcc :+
  lsr
  lsr
  lsr
  lsr
:
  and #15
  sta exp_obj_type
  ldy #0
  lda (exp_ui_ptr),y
  jsr puz_unpack_flags
  iny
@queue:
  ; Clear board1 & mask1
  ldx #0
  txa
@cb:
  sta board1,x
  sta mask1,x
  inx
  bpl @cb

  ; Fill pills[1..par+1] with puzzle queue (repeat last for remaining slots)
  lda exp_caps_par
  clc
  adc #1
  sta exp_tmp1             ; qlen = par + 1
  ldx #1
@ql:
  lda (exp_ui_ptr),y
  iny
  sta exp_tmp2
  and #$0F
  sta pills,x
  inx
  dec exp_tmp1
  beq @last
  lda exp_tmp2
  lsr
  lsr
  lsr
  lsr
  sta pills,x
  inx
  dec exp_tmp1
  bne @ql
@last:
  ; The shared queue advances each color once, including NEXT.
  sty exp_tmp3
  ldy exp_tmp4
  beq @unchanged
  stx exp_tmp2
@rotate:
  dex
  ldy pills,x
  lda @color,y
  sta pills,x
  cpx #1
  bne @rotate
  ldx exp_tmp2
  lda pills-1,x
@unchanged:
  ldy exp_tmp3
  sta exp_tmp2
  ; Fill rest of pills[x..127] with last pill ID
@qfill:
  lda exp_tmp2
  sta pills,x
  inx
  bpl @qfill
  lda #1
  sta P1::pidx
  lda pills+1
  sta P1::cur_id
  lda pills+2
  sta P1::nxt_id

  lda exp_mode
  cmp #EXP_TRAINING
  bne @puzzle
  lda exp_tmp0
  bne @cells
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
  sta hint_entry,x
@advance:
  inx
  cpx exp_caps_par
  bcc @cue
  ; Adjacent records are less than 256 bytes apart, including
  ; the final record and its sentinel. Low-byte subtraction suffices.
  ldx exp_puz_idx
  lda puz_ptr_lo+1,x
  sec
  sbc exp_ui_ptr
@cells:
  sta exp_tmp0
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
  sty exp_tmp1
@cl:
  lda mask2,y
  iny
  cmp #48
  bcc @single_tag
  ; Links have four positions. Recover the original type index 6..23
  ; and map the two high position codes to absolute and floor.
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
  ora #4
  bne @far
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
@far:
  cmp #6
  beq @absolute
  ; The next floor, one cell above it, or one column farther.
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
  ldx exp_tmp2
@single:
  lda puz_cell_value,x
  ldx exp_tmp3
@write:
  sta board1,x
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
  ldx #127
@copy:
  lda board1,x
  sta mask2,x
  dex
  bpl @copy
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
  ldx #127
@save:
  lda board1,x
  sta mask2,x
  dex
  bpl @save
@normal:
  lda exp_lesson
  jmp @number
:
  lda exp_puz_idx
@number:
  clc
  adc #1
  sta P1::level            ; one-based case or drill number
  lda #0
  sta exp_caps_used
  sta exp_max_chain
  sta exp_max_lines
  sta exp_cur_waves
  sta exp_cur_lines
  sta exp_lock_flag
  sta exp_result
  sta exp_successes
  jmp puz_tutor_tutor_install
@offset: .byte 16, 1, 0, 0
@color: .byte 4,5,3,7,8,6,1,2,0

; -------------------------------------------------------------
;  Live Objective Evaluator (called from game_tick when lock finishes)
; -------------------------------------------------------------
puz_eval_lock:
  ; Update max_chain & max_lines from this lock
  lda exp_cur_waves
  cmp exp_max_chain
  bcc @nc
  sta exp_max_chain
@nc:
  lda exp_obj_type
  cmp #OBJ_PULSE
  bne :+
  lda exp_caps_used
  and #1
  clc
  adc #1
  cmp exp_cur_waves
  beq @hit
  bne @nohit
:
  cmp #OBJ_RELAY
  bne @lines
  lda exp_cur_waves
  jmp @credit
@lines:
  lda exp_cur_lines
@credit:
  cmp #2
  bcc @nohit
@hit:
  inc exp_successes
@nohit:
  lda exp_cur_lines
  cmp exp_max_lines
  bcc @nl
  sta exp_max_lines
@nl:
  lda #0
  sta exp_cur_waves
  sta exp_cur_lines
  sta exp_lock_flag
  lda P1::state
  cmp #ST_LOSE
  bne :+
  jmp @failed              ; blocked spawn is not another lock
:
  jsr puz_track_route
  inc exp_caps_used

  ; A clearing lock in Hold Fire must finish every germ, even if
  ; the matched cells were all loose halves.
  lda P1::vcount
  beq :+
  lda exp_obj_type
  cmp #OBJ_HOLD
  bne @pending
  lda exp_max_lines
  bne @early
@pending:
  jmp @not_met
@early:
  jmp @failed
:
  lda exp_obj_type
  cmp #OBJ_EMPTY
  bne @other_goal
  ldx #127
@empty:
  lda board1,x
  bne @debris
  dex
  bpl @empty
  jmp @passed
@debris:
  jmp @failed
@other_goal:
  cmp #OBJ_PULSE
  beq @multi
  cmp #OBJ_RELAY
  beq @multi
  cmp #OBJ_SEND
  bne :+
@multi:
  lda exp_successes
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
:
  cmp #OBJ_CHAIN_2X
  bne @chk_combo
  lda exp_max_chain
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
@chk_combo:
  cmp #OBJ_COMBO_2L
  bne @chk_neck
  lda exp_max_lines
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
@chk_neck:
  cmp #OBJ_NECK_CLR
  bne @passed
  ; Verify rows 0..3 cols 3..4 are all empty
  jsr neck_occupied
  bne @not_met
@passed:
  lda #1
  sta exp_result
  lda exp_retries
  bne @ga
  lda #GR_S
  jmp @sg
@ga:
  lda #GR_A
@sg:
  sta exp_grade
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
  ; Out of moves or topped out?
  lda P1::state
  cmp #ST_WIN              ; no germs left to continue a missed objective
  beq @failed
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
puz_result_enter:
  lda #3
  sta mode
  lda #ESCR_PUZ_RES
  sta exp_screen
  lda #0
  sta exp_arm
  jmp puz_result_draw

puz_result_draw:
  jsr puz_draw_frame

  lda exp_result
  cmp #1
  bne :+
  b2_text 2, 7, str_puz_pass
  jmp :++
:
  b2_text 2, 7, str_puz_fail
:

  ; Case # & Capsules used / Par (row 7)
  b2_text 7, 5, str_puz_rcase
  lda exp_puz_idx
  clc
  adc #1
  jsr b2_put_count

  lda #8
  ldx #5
  jsr b2_set_rc
  jsr puz_split_case
  tya
  pha
  txa
  jsr puz_show_category
  lda #' '
  sta PPUDATA
  pla
  jsr puz_show_difficulty

  b2_text 10, 5, str_puz_rcaps
  lda exp_caps_used
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda exp_caps_par
  clc
  adc #'0'
  sta PPUDATA

  ; Show the actual goal even on a missed all-germ clear.
  lda exp_obj_type
  cmp #OBJ_HOLD
  bne :+
  lda P1::vcount
  beq @hold_done
  lda exp_max_lines
  beq @hold_done
  b2_text 11, 5, str_early
@hold_done:
  jmp @grade
:
  cmp #OBJ_COMBO_2L
  bne :+
  lda #<str_puz_lines
  sta exp_ui_ptr
  lda #>str_puz_lines
  sta exp_ui_ptr+1
  lda exp_max_lines
  jmp @progress
:
  cmp #OBJ_CHAIN_2X
  beq @chain
  cmp #OBJ_EMPTY
  bne :+
  lda #<str_remain
  sta exp_ui_ptr
  lda #>str_remain
  sta exp_ui_ptr+1
  ldx #127
  ldy #0
@count_cells:
  lda board1,x
  beq @next_cell
  iny
@next_cell:
  dex
  bpl @count_cells
  tya
  jmp @progress
:
  cmp #OBJ_PULSE
  bne :+
  lda #<str_beat
  sta exp_ui_ptr
  lda #>str_beat
  jmp @total
:
  cmp #OBJ_RELAY
  bne :+
  lda #<str_relay
  sta exp_ui_ptr
  lda #>str_relay
  jmp @total
:
  cmp #OBJ_SEND
  bne @grade
  lda #<str_puz_attacks
  sta exp_ui_ptr
  lda #>str_puz_attacks
@total:
  sta exp_ui_ptr+1
  lda exp_successes
  jmp @progress
@chain:
  lda #<str_puz_chain
  sta exp_ui_ptr
  lda #>str_puz_chain
  sta exp_ui_ptr+1
  lda exp_max_chain
@progress:
  pha
  lda #11
  ldx #5
  jsr b2_set_rc
  jsr b2_puts
  pla
  jsr b2_put_count
  lda #'/'
  sta PPUDATA
  lda exp_obj_param
  jsr b2_put2d
@grade:
  ; A line or chain target can be met while the case still fails.
  lda P1::vcount
  beq :+
  b2_text 12, 5, str_puz_left
  lda P1::vcount
  jsr b2_put2d
:
  ; Grade (row 13)
  b2_text 13, 5, str_puz_rgrade
  lda exp_grade
  jsr b2_put_grade

  ; Streak (row 16)
  b2_text 16, 5, str_puz_rstrk
  ldy #SV_PUZ_STREAK
  jsr b2_profile_byte
  jsr b2_put_count

  lda exp_arm
  cmp #2
  bne :+
  b2_text 18, 5, str_side
  jmp :++
:
  b2_text 18, 5, str_case_review
:
  jsr puz_hint

  ; Daily Dose status if active (row 19)
  lda exp_in_daily
  beq @foot
  b2_text 19, 5, str_puz_rdaily
  lda exp_daily_ok
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'5'
  sta PPUDATA

@foot:
  lda #23
  jsr b2_divider

  lda exp_result
  cmp #1
  beq :+
  b2_text 25, 4, str_puz_rf1
  jmp @footer
:
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bcs @draw
  lda exp_puz_sub
  cmp #PUZ_PER_BUCKET-1
  bne @next
  b2_text 25, 4, str_group_wrap
  jmp @footer
@draw:
  lda exp_in_daily
  beq @next
  lda exp_daily_step
  cmp #4
  bne @next
  b2_text 25, 4, str_daily_done
  jmp @footer
@next:
  b2_text 25, 4, str_puz_rp1
@footer:
  b2_text 26, 4, str_puz_rp2

  ; professor tutor on the puzzle result card: cheering when solved
  lda #$F4
  ldx exp_result
  cpx #1
  bne :+
  lda #$FA
:
  ldx #208
  ldy #72
  jsr b2_draw_tutor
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

; FROM denotes the landing row. C and R give an earlier tap position.
puz_tuck_cue:
  lda #20
  ldx #4
  jsr b2_set_rc
  ldx hint_turn
  lda hint_row,x
  bne @earlier
  lda #<str_entry
  sta exp_ui_ptr
  lda #>str_entry
  sta exp_ui_ptr+1
  jsr b2_puts
  jsr @column
  jmp @suffix
@earlier:
  lda #'C'
  sta PPUDATA
  jsr @column
  lda #' '
  sta PPUDATA
  lda #'R'
  sta PPUDATA
  ldx hint_turn
  lda hint_row,x
  jsr b2_put2d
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
  jsr b2_puts
  inx
  lda puz_steps-1,x
  bpl @word
  rts
@column:
  ldx hint_turn
  lda hint_entry,x
  and #7
  clc
  adc #'1'
  sta PPUDATA
  rts
str_entry: .byte "FROM ",0

puz_hint:
  lda exp_result
  cmp #2
  bne @ret
  lda #21
  ldx #4
  jsr b2_set_rc
  lda exp_arm
  cmp #2
  beq @show
  ldx #0
  jmp @word
@ret:
  rts
@show:
  ldx #1
  jsr @word
  ldy hint_turn
  tya
  clc
  adc #'1'
  sta PPUDATA
  ldx #2
  jsr @word
  ldy hint_turn
  lda hint_target,y
  and #7
  clc
  adc #'1'
  sta PPUDATA
  ldx #3
  jsr @word
  ldy hint_turn
  lda hint_target,y
  and #$7F
  lsr
  lsr
  lsr
  clc
  adc #1
  jsr b2_put2d
  ldy hint_turn
  lda hint_target,y
  bpl :+
  ldx #4
  jsr @word
  jsr puz_tuck_cue
:
  lda #22
  ldx #4
  jsr b2_set_rc
  ldx hint_turn
  ldy pills+1,x
  lda pill_a,y
  ldx pill_b,y
  pha
  lda hint_turns
  and #3
  beq @normal
  cmp #3
  beq @normal
  stx exp_tmp3
  pla
  tax
  lda exp_tmp3
  pha
@normal:
  stx exp_tmp3
  pla
  tax
  jsr @color
  lda hint_turns
  and #1
  clc
  adc #5
  tax
  jsr @word
  ldx exp_tmp3
@color:
  txa
  clc
  adc #6
  tax
@word:
  lda @lo,x
  sta exp_ui_ptr
  lda @hi,x
  sta exp_ui_ptr+1
  jmp b2_puts
@lo: .byte <@ask,<@move,<@col,<@row,<@tuck,<@flat,<@up,<@r,<@y,<@b
@hi: .byte >@ask,>@move,>@col,>@row,>@tuck,>@flat,>@up,>@r,>@y,>@b
@ask:  .byte "RIGHT: SHOW MOVE HINT",0
@move: .byte "MOVE ",0
@col:  .byte " COL ",0
@row:  .byte " ROW ",0
@tuck: .byte " TUCK",0
@flat: .byte " LEFT OF ",0
@up:   .byte " OVER ",0
@r:    .byte "RED",0
@y:    .byte "YELLOW",0
@b:    .byte "BLUE",0

; Replay only the coach lock at the first deviation. Puzzle drops
; have no incoming junk, so the previous resolved snapshot is exact.
puz_compare:
  ldx hint_turn
  lda #128
  sta exp_ui_ptr
  lda #>mask2
  cpx #0
  beq :+
  txa
  clc
  adc #>TRN_HISTORY-1
:
  sta exp_ui_ptr+1
  ldy #127
@copy:
  lda (exp_ui_ptr),y
  sta mask1,y
  dey
  bpl @copy
  lda hint_target,x
  and #127
  tay
  lda hint_turns
  and #3
  sta exp_tmp0
  lda pills+1,x
  tax
  lda pill_a,x
  pha
  lda pill_b,x
  ldx exp_tmp0
  cpx #2
  bcc :+
  tax
  pla
  sta exp_tmp1
  txa
  pha
  lda exp_tmp1
:
  lsr exp_tmp0
  bcs @up
  ora #$30
  sta mask1+1,y
  pla
  ora #$40
  bne @anchor
@up:
  ora #$20
  sta mask1-8,y
  pla
  ora #$10
@anchor:
  sta mask1,y
  lda hint_turn
  ora #$80
  clc
  adc #1
  sta trn_step
  jmp call_case_review

puz_result_tick:
  lda exp_arm
  cmp #3
  bcs @review
  lda padnew
  and #BTN_LEFT
  beq @hint
  lda #0
  sta trn_step
  jmp call_case_review
@review:
  lda padnew
  and #BTN_LEFT
  bne @score
  lda padnew
  and #BTN_DOWN
  beq @up
  lda trn_step
  cmp exp_caps_used
  bcc @advance
  lda #0
  beq @set
@advance:
  inc trn_step
  jmp call_case_review
@up:
  lda padnew
  and #BTN_UP
  beq @hint
  lda trn_step
  beq @last
  dec trn_step
  jmp call_case_review
@last:
  lda exp_caps_used
@set:
  sta trn_step
  jmp call_case_review
@score:
  jmp puz_result_enter
@hint:
  lda exp_result
  cmp #2
  bne @buttons
  lda padnew
  and #BTN_RIGHT
  beq @buttons
  lda exp_arm
  cmp #2
  bne :+
  jmp puz_compare
:
  lda #2
  sta exp_arm
  jmp puz_result_draw
@buttons:
  lda padnew
  and #BTN_B
  beq @nsel
  lda #11
  jsr audio_sfx
  jmp puz_picker_enter
@nsel:
  lda padnew
  and #BTN_SELECT
  beq @ngo
  lda #1
  sta exp_retries
  lda #11
  jsr audio_sfx
  jmp puz_launch_play
@ngo:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  lda exp_result
  cmp #1
  bne @retry
  ; Passed -> advance to next puzzle (or next Daily Dose step)
  lda #0
  sta exp_retries
  lda exp_in_daily
  beq @next_norm
  inc exp_daily_step
  lda exp_daily_step
  cmp #5
  bcc @day_go
  jmp puz_picker_enter     ; finished all 5 Daily Dose cases!
@day_go:
  tax
  lda exp_puz_list,x
  sta exp_puz_idx
  jmp puz_launch_play
@next_norm:
  lda exp_puz_cat
  cmp #PUZ_RANDOM
  bne @inc_sub
  ; NEXT advances to another case. SELECT keeps the current one.
@different:
  jsr puz_pick_random
  cmp exp_puz_idx
  beq @different
  sta exp_puz_idx
  jmp puz_launch_play
@inc_sub:
  inc exp_puz_sub
  lda exp_puz_sub
  cmp #PUZ_PER_BUCKET
  bcc @ns_ok
  lda #0
  sta exp_puz_sub
@ns_ok:
  jsr puz_calc_idx
  jmp puz_launch_play
@retry:
  lda #1
  sta exp_retries
  jmp puz_launch_play
@ret:
  rts

.segment "BANK2"
draw_tutor b2_draw_tutor, 0
.include "tutor_b2.inc"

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
puz_cat_bits: .byte 1, 2, 4, 8, 16, 32, 64, 128
puz_cat_names:
  .byte "1-MOVE CLEAR"
  .byte "2-MOVE COMBO"
  .byte "CHAIN SETUP "
  .byte "TUCK & SLIDE"
  .byte "NECK ESCAPE "
  .byte "DEEP DIG    "
  .byte "CASCADE LAB "
  .byte "CROSS FIRE  "
  .byte "LINK BREAK  "
  .byte "CHAIN RELAY "
  .byte "PULSE CHECK "
  .byte "CLEAN SWEEP "
  .byte "TRIPLE PLAY "
  .byte "HOLD FIRE   "
  .byte "RANDOM CASE "
  .byte "DAILY DOSE 5"

puz_par_label: .byte " PAR "
puz_diff_names:
  .byte "EASY"
  .byte "MED "
  .byte "HARD"

str_puz_title:    .byte "CASE FILES - PUZZLES",0
str_puz_sub:      .byte "SOLVE WITHIN PAR CAPSULES",0
str_puz_all:      .byte "MIXED",0
str_early:        .byte "CLEARED TOO SOON",0
str_filtered:     .byte "RANDOM / 84",0
str_puz_rnd_desc: .byte "RANDOM / 252",0
str_puz_day_desc: .byte "5-CASE GAUNTLET",0
str_puz_f1:       .byte "A/START: PLAY   B: MENU",0
str_puz_f2:       .byte "SELECT: NEXT UNSOLVED",0
str_puz_pass:     .byte "CASE SOLVED!",0
str_puz_fail:     .byte "CASE MISSED",0
str_remain:       .byte "CELLS LEFT:   ",0
str_beat:         .byte "ON BEAT:      ",0
str_relay:        .byte "CASCADES:     ",0
str_puz_attacks:  .byte "ATTACKS:      ",0
str_puz_left:     .byte "GERMS LEFT:   ",0
str_puz_lines:    .byte "BEST LINES:   ",0
str_puz_chain:    .byte "BEST CHAIN:   ",0
str_side: .byte "RIGHT: COMPARE",0
str_case_review: .byte "LEFT: REVIEW DROPS",0
str_puz_rcase:    .byte "CASE NUMBER:  N",0
str_puz_rcaps:    .byte "CAPSULES:     ",0
str_puz_rgrade:   .byte "GRADE:        ",0
str_puz_rstrk:    .byte "STREAK:       ",0
str_puz_rdaily:   .byte "DAILY SCORE:  ",0
str_daily_done:   .byte "A/START: END DAILY DOSE",0
str_group_wrap:   .byte "A/START: CASE 1/6",0
str_puz_rp1:      .byte "A/START: NEXT CASE",0
str_puz_rf1:      .byte "A/START: RETRY CASE",0
str_puz_rp2:      .byte "SELECT: RETRY   B: LIST",0
