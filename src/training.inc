; =====================================================================
;  Med School Residency: Training / Story Mode (Phase 2, Lessons 1-32)
;  Lives in BANK1 / BANK1_RO alongside pause commentary.
; =====================================================================
.segment "BANK1"

; -------------------------------------------------------------
;  Bank 1 Pattern Table 1 UI Helpers (compact, mirrors Bank 2)
; -------------------------------------------------------------
; draw_nt leaves ptr just past the compressed stream. Only patch the
; solo playfield, never the menu, title or a versus board. These labels
; live in the static left panel and cost no additional vblank writes.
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
  lda #4
  ldx #2
  jsr b1_set_rc
  ldx #0
  lda exp_mode
  cmp #EXP_TRAINING
  beq :+
  ldx #5
:
  ldy #5
@title:
  lda @titles,x
  sta PPUDATA
  inx
  dey
  bne @title
  lda P1::level
  cmp #100
  bcc @par
  lda #5
  ldx #2
  jsr b1_set_rc
  lda #'1'
  sta PPUDATA
@par:
  lda #16
  ldx #2
  jsr b1_set_rc
  lda #'P'
  sta PPUDATA
  lda #'A'
  sta PPUDATA
  lda #'R'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  lda exp_caps_par
  clc
  adc #'0'
  sta PPUDATA
  lda exp_obj_type
  cmp #OBJ_SEND
  bne :+
  lda #18
  ldx #2
  jsr b1_set_rc
  lda #<@attack
  sta exp_ui_ptr
  lda #>@attack
  sta exp_ui_ptr+1
  jmp b1_puts
@attack: .byte "2L/DROP",0
:
  cmp #OBJ_CHAIN_2X
  beq @goal
  cmp #OBJ_TIME
  bne @done
@goal:
  lda #18
  ldx #2
  jsr b1_set_rc
  lda exp_obj_param
  clc
  adc #'0'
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
@titles: .byte "DRILL","CASE "
@goals:  .byte "X CHAIN","S LIMIT"

b1_load_ui_pal:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldx #0
@l:
  lda b1_ui_palette,x
  sta PPUDATA
  inx
  cpx #32
  bne @l
  rts

b1_clear_nt:
  bit PPUSTATUS
  lda #$20
  sta PPUADDR
  lda #0
  sta PPUADDR
  ldx #0
  lda #' '
@c1:
  sta PPUDATA
  sta PPUDATA
  sta PPUDATA
  inx
  bne @c1
@c2:
  sta PPUDATA
  inx
  cpx #192
  bne @c2
  ldy #0
@at:
  lda (exp_ui_ptr),y
  sta PPUDATA
  iny
  cpy #64
  bne @at
  rts

b1_set_rc:
  stx exp_tmp0
  sta exp_tmp1
  lda #0
  sta exp_tmp2
  lda exp_tmp1
  asl a
  asl a
  asl a
  asl a
  rol exp_tmp2
  asl a
  rol exp_tmp2
  ora exp_tmp0
  pha
  lda exp_tmp2
  clc
  adc #$20
  sta PPUADDR
  pla
  sta PPUADDR
  rts

b1_puts:
  ldy #0
@l:
  lda (exp_ui_ptr),y
  beq @d
  sta PPUDATA
  iny
  bne @l
@d:
  rts

b1_hline:
  stx exp_tmp4
  sty exp_tmp5
  ldx #1
  jsr b1_set_rc
  lda exp_tmp4
  sta PPUDATA
  lda exp_tmp3
  ldx #28
@f:
  sta PPUDATA
  dex
  bne @f
  lda exp_tmp5
  sta PPUDATA
  rts

b1_vbars:
  sta exp_tmp6
  stx exp_tmp7
@r:
  lda exp_tmp6
  ldx #1
  jsr b1_set_rc
  lda #UI_V
  sta PPUDATA
  lda exp_tmp6
  ldx #30
  jsr b1_set_rc
  lda #UI_V
  sta PPUDATA
  inc exp_tmp6
  lda exp_tmp6
  cmp exp_tmp7
  bcc @r
  beq @r
  rts

b1_draw_shell:
  lda #UI_H
  sta exp_tmp3
  lda #1
  ldx #UI_TL
  ldy #UI_TR
  jsr b1_hline
  lda #2
  ldx #27
  jsr b1_vbars
  lda #UI_H
  sta exp_tmp3
  lda #3
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline
  lda #UI_H
  sta exp_tmp3
  lda #28
  ldx #UI_BL
  ldy #UI_BR
  jsr b1_hline
  rts

b1_put_grade:
  cmp #6
  bcc @ok
  lda #0
@ok:
  tax
  lda b1_grade_chars,x
  sta PPUDATA
  rts

; -------------------------------------------------------------
;  Residency Lesson Picker (ESCR_TRN_PICK)
; -------------------------------------------------------------
trn_number:
  tax
  lda trn_tens,x
  sta PPUDATA
  lda trn_units,x
  sta PPUDATA
  rts
trn_tens:  .byte "00000000011111111112222222222333"
trn_units: .byte "12345678901234567890123456789012"

trn_picker_enter:
  lda #3
  sta mode
  lda #ESCR_TRN_PICK
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_picker_draw

trn_picker_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_trn_attr
  sta exp_ui_ptr
  lda #>b1_trn_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  ; Gold Banner (row 2)
  lda #2
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_title
  sta exp_ui_ptr
  lda #>str_trn_title
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Curriculum header (row 5)
  lda #5
  ldx #3
  jsr b1_set_rc
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @basic
  cmp #TRN_CHIEF
  bcc :+
  lda #<str_chief
  sta exp_ui_ptr
  lda #>str_chief
  jmp @subtitle
:
  lda #<str_fellow
  sta exp_ui_ptr
  lda #>str_fellow
  jmp @subtitle
@basic:
  lda #<str_trn_sub
  sta exp_ui_ptr
  lda #>str_trn_sub
@subtitle:
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Lesson rows (rows 6..21, one per lesson)
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcs :+
  lda #0
:
  and #$18
  sta exp_tmp7
  sta exp_tmp6
@lrow:
  ; row = 6 + lesson within page
  lda exp_tmp6
  sec
  sbc exp_tmp7
  clc
  adc #6
  ldx #3
  jsr b1_set_rc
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
  jsr trn_number
  lda #'.'
  sta PPUDATA
  lda #' '
  sta PPUDATA
  ; Lesson name (up to 17 characters)
  ldx exp_tmp6
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Advanced records are one page above the linear offset.
  lda exp_tmp6
  sec
  sbc exp_tmp7
  clc
  adc #6
  ldx #25
  jsr b1_set_rc
  lda #'('
  sta PPUDATA
  lda sram_slot_ptr
  sta exp_ui_ptr
  lda sram_slot_ptr+1
  sta exp_ui_ptr+1
  lda exp_tmp6
  cmp #TRN_FIRST_PAGE
  bcc :+
  inc exp_ui_ptr+1
:
  asl a
  asl a
  clc
  adc #(SV_TRN_BASE+1)
  tay
  lda (exp_ui_ptr),y
  jsr b1_put_grade
  lda #')'
  sta PPUDATA


  inc exp_tmp6
  lda exp_tmp6
  cmp #TRN_FIRST_PAGE
  beq @lrow_done
  cmp #TRN_CHIEF
  beq :+
  cmp #TRN_LESSONS
  bne @more_rows
:
  ; Show the selected advanced objective below the shorter list.
  lda #16
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  lda #19
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_par
  sta exp_ui_ptr
  lda #>str_coach_par
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_draw_par
  jmp @lrow_done
@more_rows:
  jmp @lrow
@lrow_done:

  ; Selected lesson instructor (row 22)
  lda #22
  ldx #4
  jsr b1_set_rc
  lda #<str_trn_coach
  sta exp_ui_ptr
  lda #>str_trn_coach
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  lda trn_inst_lo,x
  sta exp_ui_ptr
  lda trn_inst_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Divider row 23 + Footer
  lda #UI_H
  sta exp_tmp3
  lda #23
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #25
  ldx #3
  jsr b1_set_rc
  lda #<str_trn_f1
  sta exp_ui_ptr
  lda #>str_trn_f1
  sta exp_ui_ptr+1
  jsr b1_puts

  lda #26
  ldx #3
  jsr b1_set_rc
  lda #<str_trn_f2
  sta exp_ui_ptr
  lda #>str_trn_f2
  sta exp_ui_ptr+1
  jsr b1_puts

  jmp screen_on

trn_picker_tick:
  lda exp_arm
  bne @armed
  lda pad1
  ora pad2
  and #(BTN_START|BTN_A|BTN_B)
  bne @wait
  lda #1
  sta exp_arm
@wait:
  rts
@armed:
  lda padnew
  and #BTN_SELECT
  beq @vertical
  lda exp_lesson
  cmp #TRN_FIRST_PAGE
  bcc @fellow
  cmp #TRN_CHIEF
  lda #TRN_CHIEF
  bcc :+
  lda #0
  beq :+
@fellow:
  lda #TRN_FIRST_PAGE
:
  sta exp_lesson
  jmp @rd
@vertical:
  lda padnew
  and #BTN_DOWN
  beq @nup
  inc exp_lesson
  lda exp_lesson
  cmp #TRN_LESSONS
  bcc @rd
  lda #0
  sta exp_lesson
@rd:
  lda #9
  jsr audio_sfx
  jmp trn_picker_draw
@nup:
  lda padnew
  and #BTN_UP
  beq @nb
  lda exp_lesson
  bne @du
  lda #TRN_LESSONS
  sta exp_lesson
@du:
  dec exp_lesson
  lda #9
  jsr audio_sfx
  jmp trn_picker_draw
@nb:
  lda padnew
  and #BTN_B
  beq @ngo
  lda #11
  jsr audio_sfx
  lda #ESCR_NONE
  sta exp_screen
  jmp call_enter_menu
@ngo:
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
trn_coach_enter:
  lda #3
  sta mode
  lda #ESCR_TRN_COACH
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_coach_draw

trn_coach_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_coach_attr
  sta exp_ui_ptr
  lda #>b1_coach_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  ; Gold Banner (row 2): LESSON X - BRIEFING
  lda #2
  ldx #5
  jsr b1_set_rc
  lda #<str_coach_hdr
  sta exp_ui_ptr
  lda #>str_coach_hdr
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_lesson
  jsr trn_number
  lda #<str_coach_hdr2
  sta exp_ui_ptr
  lda #>str_coach_hdr2
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Lesson title (row 5)
  lda #5
  ldx #4
  jsr b1_set_rc
  ldx exp_lesson
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Instructor role line (row 7)
  lda #7
  ldx #4
  jsr b1_set_rc
  ldx exp_lesson
  lda trn_inst_lo,x
  sta exp_ui_ptr
  lda trn_inst_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Divider row 9
  lda #UI_H
  sta exp_tmp3
  lda #9
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  ; 3-line Coach Tip (rows 11, 13, 15)
  ldx exp_lesson
  lda trn_tip1_lo,x
  sta exp_ui_ptr
  lda trn_tip1_hi,x
  sta exp_ui_ptr+1
  lda #11
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

  ldx exp_lesson
  lda trn_tip2_lo,x
  sta exp_ui_ptr
  lda trn_tip2_hi,x
  sta exp_ui_ptr+1
  lda #13
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

  ldx exp_lesson
  lda trn_tip3_lo,x
  sta exp_ui_ptr
  lda trn_tip3_hi,x
  sta exp_ui_ptr+1
  lda #15
  ldx #3
  jsr b1_set_rc
  jsr b1_puts

  ; Divider row 18
  lda #UI_H
  sta exp_tmp3
  lda #18
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  ; Objective & Par (rows 20, 22)
  lda #20
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  lda #22
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_par
  sta exp_ui_ptr
  lda #>str_coach_par
  sta exp_ui_ptr+1
  jsr b1_puts
  jsr trn_draw_par

  ; Footer (row 26)
  lda #UI_H
  sta exp_tmp3
  lda #24
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #26
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_foot
  sta exp_ui_ptr
  lda #>str_coach_foot
  sta exp_ui_ptr+1
  jsr b1_puts

  ; professor tutor beside the lesson briefing header (idle / talking)
  lda #208
  sta trn_tutor_tutor_ux
  lda #36
  sta trn_tutor_tutor_uy
  lda #0
  jsr trn_tutor_tutor_ui_draw
  jmp screen_on

trn_draw_par:
  ldx exp_lesson
  lda trn_rec_lo,x
  sta exp_ui_ptr
  lda trn_rec_hi,x
  sta exp_ui_ptr+1
  ldy #1                   ; par_caps
  lda (exp_ui_ptr),y
  clc
  adc #'0'
  sta PPUDATA
  lda #<str_coach_caps
  sta exp_ui_ptr
  lda #>str_coach_caps
  sta exp_ui_ptr+1
  jsr b1_puts

  rts

trn_coach_tick:
  lda exp_arm
  bne @armed
  lda pad1
  ora pad2
  and #(BTN_START|BTN_A|BTN_B)
  bne @wait
  lda #1
  sta exp_arm
@wait:
  rts
@armed:
  lda padnew
  and #BTN_B
  beq @ngo
  lda #11
  jsr audio_sfx
  jmp trn_picker_enter
@ngo:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ret:
  rts

trn_launch_play:
  lda #EXP_TRAINING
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
  ldx exp_lesson
  lda trn_mascot_id,x
  sta P1::avatar
  jmp call_start_round_b0

; -------------------------------------------------------------
;  Training Preset Board & Fixed Queue Loader
; -------------------------------------------------------------
trn_apply_preset:
  ldx exp_lesson
  cpx #TRN_LESSONS
  bcc @ok
  ldx #0
  stx exp_lesson
@ok:
  lda trn_rec_lo,x
  sta exp_ui_ptr
  lda trn_rec_hi,x
  sta exp_ui_ptr+1
  ; Record format matches puzzle records:
  ; [flags, par_caps, obj_type, obj_param, speed, ncells, q[par+1], cells[ncells*2]]
  ldy #1
  lda (exp_ui_ptr),y
  sta exp_caps_par
  iny
  lda (exp_ui_ptr),y
  sta exp_obj_type
  iny
  lda (exp_ui_ptr),y
  sta exp_obj_param
  iny
  lda (exp_ui_ptr),y
  sta P1::speed
  iny
  lda (exp_ui_ptr),y
  sta exp_tmp0             ; ncells
  iny                      ; Y = 6

  ; Clear board1 & mask1
  ldx #0
  txa
@cb:
  sta board1,x
  sta mask1,x
  inx
  bpl @cb

  ; Fill pills[1..par+1]
  lda exp_caps_par
  clc
  adc #1
  sta exp_tmp1
  ldx #1
@ql:
  lda (exp_ui_ptr),y
  sta pills,x
  sta exp_tmp2
  iny
  inx
  dec exp_tmp1
  bne @ql
@qf:
  lda exp_tmp2
  sta pills,x
  inx
  bpl @qf
  lda #1
  sta P1::pidx
  lda pills+1
  sta P1::cur_id
  lda pills+2
  sta P1::nxt_id

  ; Load sparse cells
  lda #0
  sta P1::vcount
  lda exp_tmp0
  beq @dc
@cl:
  lda (exp_ui_ptr),y
  tax
  iny
  lda (exp_ui_ptr),y
  sta board1,x
  and #$04
  beq @nv
  inc P1::vcount
@nv:
  iny
  dec exp_tmp0
  bne @cl
@dc:
  lda exp_lesson
  clc
  adc #1
  sta P1::level
  lda #0
  sta exp_caps_used
  sta exp_successes
  sta exp_max_chain
  sta exp_max_lines
  sta exp_cur_waves
  sta exp_cur_lines
  sta exp_lock_flag
  sta exp_result
  jsr trn_tutor_tutor_install
  rts

; -------------------------------------------------------------
;  Live Training Objective Evaluator
; -------------------------------------------------------------
trn_eval_lock:
  ; An incoming volley can finish the board without another capsule.
  lda exp_lock_flag
  bne :+
  jmp @germs
:
  ; Count qualifying locks, not lines within a single attack.
  lda exp_obj_type
  cmp #OBJ_RUN
  bne :+
  lda exp_cur_lines
  beq @track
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
  bcc @track
@credit:
  inc exp_successes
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
  sta exp_lock_flag
  inc exp_caps_used

  lda exp_obj_type
  cmp #OBJ_TIME
  bne @germs
  ; Active frame counter resets on launch, freezes on pause.
  ldx exp_obj_param
  lda gframe+1
  cmp trn_limit_hi,x
  bcc @germs
  bne @expired
  lda gframe
  cmp trn_limit_lo,x
  bcc @germs
@expired:
  jmp @failed
@germs:
  lda P1::state
  cmp #ST_LOSE
  beq @expired
  lda P1::vcount
  beq :+
  jmp @not_met
:
  lda exp_obj_type
  cmp #OBJ_RUN
  beq @count
  cmp #OBJ_SEND
  beq @count
  cmp #OBJ_RELAY
  bne @empty
@count:
  lda exp_successes
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
@empty:
  cmp #OBJ_EMPTY
  bne @chain
  ldx #127
@scan:
  lda board1,x
  bne @not_met
  dex
  bpl @scan
  jmp @passed
@chain:
  cmp #OBJ_CHAIN_2X
  bne @chk_neck
  lda exp_max_chain
  cmp exp_obj_param
  bcc @not_met
  jmp @passed
@chk_neck:
  cmp #OBJ_NECK_CLR
  bne @passed
  lda board1+3
  ora board1+4
  ora board1+11
  ora board1+12
  ora board1+19
  ora board1+20
  ora board1+27
  ora board1+28
  bne @not_met
@passed:
  lda #1
  sta exp_result
  lda exp_retries
  bne @ga
  lda #GR_S
  sta exp_grade
  lda #3
  sta exp_stars
  jmp @save
@ga:
  lda #GR_A
  sta exp_grade
  lda #2
  sta exp_stars
@save:
  jsr call_save_training_b2
  lda #4
  jsr audio_song
  jmp trn_result_enter

@not_met:
  lda P1::state
  cmp #ST_WIN
  beq @failed
  ; Let the first volley settle even at par (Free Finish).
  cmp #ST_SPAWN
  bne @par
  lda exp_caps_used
  cmp #1
  bne @par
  lda exp_lesson
  sec
  sbc #27
  cmp #4
  bcs @par
  asl
  asl
  tay
  ldx #0
@queue:
  lda trn_hits,y
  beq @ready
  pha
  and #7
  sta gq_col,x
  pla
  lsr
  lsr
  lsr
  sta gq_clr,x
  iny
  inx
  cpx #4
  bne @queue
@ready:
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

; -------------------------------------------------------------
;  Training Result Card (ESCR_TRN_RES)
; -------------------------------------------------------------
trn_result_enter:
  lda #3
  sta mode
  lda #ESCR_TRN_RES
  sta exp_screen
  lda #0
  sta exp_arm
  jmp trn_result_draw

trn_result_draw:
  jsr screen_off
  jsr hide_sprites
  jsr b1_load_ui_pal
  lda #<b1_coach_attr
  sta exp_ui_ptr
  lda #>b1_coach_attr
  sta exp_ui_ptr+1
  jsr b1_clear_nt
  jsr b1_draw_shell

  lda #2
  ldx #6
  jsr b1_set_rc
  lda exp_result
  cmp #1
  bne @ft
  lda #<str_trn_pass
  sta exp_ui_ptr
  lda #>str_trn_pass
  sta exp_ui_ptr+1
  jmp @pt
@ft:
  lda #<str_trn_fail
  sta exp_ui_ptr
  lda #>str_trn_fail
  sta exp_ui_ptr+1
@pt:
  jsr b1_puts

  ; Lesson name (row 7)
  lda #7
  ldx #5
  jsr b1_set_rc
  ldx exp_lesson
  lda trn_name_lo,x
  sta exp_ui_ptr
  lda trn_name_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts

  ; Capsules used / Par (row 10)
  lda #10
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rcaps
  sta exp_ui_ptr
  lda #>str_trn_rcaps
  sta exp_ui_ptr+1
  jsr b1_puts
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

  ; Grade & Stars (row 13 & 16)
  lda #13
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rgrade
  sta exp_ui_ptr
  lda #>str_trn_rgrade
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_grade
  jsr b1_put_grade

  lda #16
  ldx #5
  jsr b1_set_rc
  lda #<str_trn_rstars
  sta exp_ui_ptr
  lda #>str_trn_rstars
  sta exp_ui_ptr+1
  jsr b1_puts
  lda exp_stars
  clc
  adc #'0'
  sta PPUDATA
  lda #'/'
  sta PPUDATA
  lda #'3'
  sta PPUDATA
  jsr trn_feedback

  lda #UI_H
  sta exp_tmp3
  lda #23
  ldx #UI_ML
  ldy #UI_MR
  jsr b1_hline

  lda #25
  ldx #4
  jsr b1_set_rc
  lda exp_result
  cmp #1
  bne @ff
  lda #<str_trn_rp1
  sta exp_ui_ptr
  lda #>str_trn_rp1
  sta exp_ui_ptr+1
  jmp @pf
@ff:
  lda #<str_trn_rf1
  sta exp_ui_ptr
  lda #>str_trn_rf1
  sta exp_ui_ptr+1
@pf:
  jsr b1_puts

  lda #26
  ldx #4
  jsr b1_set_rc
  lda #<str_trn_rp2
  sta exp_ui_ptr
  lda #>str_trn_rp2
  sta exp_ui_ptr+1
  jsr b1_puts

  ; professor tutor on the result card: cheering on a pass, thoughtful on a fail
  lda #208
  sta trn_tutor_tutor_ux
  lda #72
  sta trn_tutor_tutor_uy
  lda #0
  ldx exp_result
  cpx #1
  bne @tutor_fail
  lda #1
@tutor_fail:
  jsr trn_tutor_tutor_ui_draw
  jmp screen_on

; Keep the objective visible on the result screen. Report what
; actually happened, including zero-germ failures.
trn_feedback:
  lda #19
  ldx #3
  jsr b1_set_rc
  lda #<str_coach_obj
  sta exp_ui_ptr
  lda #>str_coach_obj
  sta exp_ui_ptr+1
  jsr b1_puts
  ldx exp_lesson
  lda trn_obj_lo,x
  sta exp_ui_ptr
  lda trn_obj_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  lda #21
  ldx #3
  jsr b1_set_rc
  ldx exp_obj_type
  lda trn_stat_lo,x
  sta exp_ui_ptr
  lda trn_stat_hi,x
  sta exp_ui_ptr+1
  jsr b1_puts
  cpx #OBJ_TIME
  beq @time
  cpx #OBJ_EMPTY
  beq @debris
  cpx #OBJ_RUN
  beq @count
  cpx #OBJ_RELAY
  beq @count
  cpx #OBJ_SEND
  beq @count
  cpx #OBJ_CHAIN_2X
  bne @germs
  lda exp_max_chain
  jmp trn_put_number
@germs:
  lda P1::vcount
  jmp trn_put_number
@count:
  lda exp_successes
  jmp trn_put_number
@debris:
  lda #0
  ldx #127
@cell:
  ldy board1,x
  beq :+
  clc
  adc #1
:
  dex
  bpl @cell
  jmp trn_put_number
@time:
  ; Divide active frames by 60. Round the fractional part to
  ; hundredths so even one frame over the limit is visible.
  lda gframe+1
  sta exp_tmp1
  lda gframe
  ldx #0
@sec:
  ldy exp_tmp1
  bne @sub
  cmp #60
  bcc @frac
@sub:
  sec
  sbc #60
  bcs :+
  dec exp_tmp1
:
  inx
  jmp @sec
@frac:
  sta exp_tmp0
  txa
  jsr trn_put_number
  lda #'.'
  sta PPUDATA
  ; hundredths = frames + floor((2 * frames + 1) / 3)
  lda exp_tmp0
  asl
  clc
  adc #1
  ldx exp_tmp0
@third:
  cmp #3
  bcc @decimal
  sbc #3
  inx
  jmp @third
@decimal:
  txa
  jsr trn_put_number
  lda #'S'
  sta PPUDATA
  rts

trn_put_number:
  ldx #'0'
@tens:
  cmp #10
  bcc @units
  sbc #10
  inx
  jmp @tens
@units:
  stx PPUDATA
  clc
  adc #'0'
  sta PPUDATA
  rts

trn_result_tick:
  lda exp_arm
  bne @armed
  lda pad1
  ora pad2
  and #(BTN_START|BTN_A|BTN_B|BTN_SELECT)
  bne @wait
  lda #1
  sta exp_arm
@wait:
  rts
@armed:
  lda padnew
  and #BTN_B
  beq @nsel
  lda #11
  jsr audio_sfx
  jmp trn_picker_enter
@nsel:
  lda padnew
  and #BTN_SELECT
  beq @ngo
  lda #1
  sta exp_retries
  lda #11
  jsr audio_sfx
  jmp trn_launch_play
@ngo:
  lda padnew
  and #(BTN_START|BTN_A)
  beq @ret
  lda #11
  jsr audio_sfx
  lda exp_result
  cmp #1
  bne @retry
  lda #0
  sta exp_retries
  inc exp_lesson
  lda exp_lesson
  cmp #TRN_LESSONS
  bcc @next_coach
  lda #0
  sta exp_lesson
  jmp trn_picker_enter
@next_coach:
  jmp trn_coach_enter
@retry:
  lda #1
  sta exp_retries
  jmp trn_launch_play
@ret:
  rts

.segment "BANK1"
.include "tutor_b1.inc"

; -------------------------------------------------------------
;  Phase 2 Residency Lessons 1-32 Data (BANK1_RO)
; -------------------------------------------------------------
.segment "BANK1_RO"

b1_ui_palette:
  .byte $0F, $30, $28, $30
  .byte $0F, $28, $30, $28
  .byte $0F, $2C, $30, $2C
  .byte $0F, $2A, $30, $2A
  .byte $0F, $16, $28, $30
  .byte $0F, $12, $2C, $30
  .byte $0F, $1A, $2A, $30
  .byte $0F, $16, $28, $21

b1_trn_attr:
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

b1_coach_attr:
  .byte $5A,$5A,$5A,$5A,$5A,$5A,$5A,$5A
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $00,$00,$00,$00,$00,$00,$00,$00
  .byte $FF,$FF,$FF,$FF,$FF,$FF,$FF,$FF
  .byte $55,$55,$55,$55,$55,$55,$55,$55
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
  .byte $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA

b1_grade_chars: .byte '-', 'D', 'C', 'B', 'A', 'S'
; Mascot avatar IDs: 0=GRAD, 1=PILL, 2=MONITR, 3=BANDGE, 4=PETRI
; First frame past each whole-second limit (NTSC).
trn_limit_lo:
.repeat 7, secno
  .byte <(60*secno+1)
.endrepeat
trn_limit_hi:
.repeat 7, secno
  .byte >(60*secno+1)
.endrepeat
trn_mascot_id:  .byte 0, 3, 1, 2, 2, 4, 0, 1, 3, 1, 2, 2, 3, 3, 3, 0, 0, 4, 3, 2, 2, 1, 3, 0, 1, 4, 3, 4, 0, 2, 4, 0

trn_name_lo: .byte <trn_n0, <trn_n1, <trn_n2, <trn_n3, <trn_n4, <trn_n5, <trn_n6, <trn_n7, <trn_n8, <trn_n9, <trn_n10, <trn_n11, <trn_n12, <trn_n13, <trn_n14, <trn_n15
  .byte <trn_n16, <trn_n17, <trn_n18, <trn_n19, <trn_n20, <trn_n21, <trn_n22, <trn_n23
  .byte <trn_n24, <trn_n25, <trn_n26, <trn_n27, <trn_n28, <trn_n29, <trn_n30, <trn_n31
trn_name_hi: .byte >trn_n0, >trn_n1, >trn_n2, >trn_n3, >trn_n4, >trn_n5, >trn_n6, >trn_n7, >trn_n8, >trn_n9, >trn_n10, >trn_n11, >trn_n12, >trn_n13, >trn_n14, >trn_n15
  .byte >trn_n16, >trn_n17, >trn_n18, >trn_n19, >trn_n20, >trn_n21, >trn_n22, >trn_n23
  .byte >trn_n24, >trn_n25, >trn_n26, >trn_n27, >trn_n28, >trn_n29, >trn_n30, >trn_n31
trn_n0: .byte "ORIENTATION",0
trn_n1: .byte "ROTATION & TUCKS",0
trn_n2: .byte "COLOR PAIRS",0
trn_n3: .byte "HORIZONTAL CLEAR",0
trn_n4: .byte "VERTICAL DRILL",0
trn_n5: .byte "JUNK CAPSULE PARK",0
trn_n6: .byte "2X CHAIN REACTION",0
trn_n7: .byte "BUILD A 3X COMBO",0
trn_n8: .byte "NECK RESCUE",0

trn_inst_lo: .byte <trn_i0, <trn_i1, <trn_i2, <trn_i3, <trn_i4, <trn_i5, <trn_i6, <trn_i7, <trn_i8, <trn_i2, <trn_i4, <trn_i3, <trn_i1, <trn_i1, <trn_i1, <trn_i0
  .byte <trn_i0, <trn_i5, <trn_i1, <trn_i3, <trn_i3, <trn_i2, <trn_i1, <trn_i0
  .byte <trn_i2, <trn_i5, <trn_i1, <trn_i5, <trn_i0, <trn_i3, <trn_i5, <trn_i0
trn_inst_hi: .byte >trn_i0, >trn_i1, >trn_i2, >trn_i3, >trn_i4, >trn_i5, >trn_i6, >trn_i7, >trn_i8, >trn_i2, >trn_i4, >trn_i3, >trn_i1, >trn_i1, >trn_i1, >trn_i0
  .byte >trn_i0, >trn_i5, >trn_i1, >trn_i3, >trn_i3, >trn_i2, >trn_i1, >trn_i0
  .byte >trn_i2, >trn_i5, >trn_i1, >trn_i5, >trn_i0, >trn_i3, >trn_i5, >trn_i0
trn_i0: .byte "GRAD   - DIRECTOR",0
trn_i1: .byte "BANDGE - ER SPEC.",0
trn_i2: .byte "PILL   - TRIAGE",0
trn_i3: .byte "MONITR - FLOOR",0
trn_i4: .byte "MONITR - FLOOR",0
trn_i5: .byte "PETRI  - DISPOSAL",0
trn_i6: .byte "GRAD   - DIRECTOR",0
trn_i7: .byte "PILL   - TRIAGE",0
trn_i8: .byte "BANDGE - ER SPEC.",0

trn_tip1_lo: .byte <t1_0, <t1_1, <t1_2, <t1_3, <t1_4, <t1_5, <t1_6, <t1_7, <t1_8, <t1_9, <t1_10, <t1_11, <t1_12, <t1_13, <t1_14, <t1_15
  .byte <t1_16, <t1_17, <t1_18, <t1_19, <t1_20, <t1_21, <t1_22, <t1_23
  .byte <t1_24, <t1_25, <t1_26, <t1_27, <t1_28, <t1_29, <t1_30, <t1_31
trn_tip1_hi: .byte >t1_0, >t1_1, >t1_2, >t1_3, >t1_4, >t1_5, >t1_6, >t1_7, >t1_8, >t1_9, >t1_10, >t1_11, >t1_12, >t1_13, >t1_14, >t1_15
  .byte >t1_16, >t1_17, >t1_18, >t1_19, >t1_20, >t1_21, >t1_22, >t1_23
  .byte >t1_24, >t1_25, >t1_26, >t1_27, >t1_28, >t1_29, >t1_30, >t1_31
trn_tip2_lo: .byte <t2_0, <t2_1, <t2_2, <t2_3, <t2_4, <t2_5, <t2_6, <t2_7, <t2_8, <t2_9, <t2_10, <t2_11, <t2_12, <t2_13, <t2_14, <t2_15
  .byte <t2_16, <t2_17, <t2_18, <t2_19, <t2_20, <t2_21, <t2_22, <t2_23
  .byte <t2_24, <t2_25, <t2_26, <t2_27, <t2_28, <t2_29, <t2_30, <t2_31
trn_tip2_hi: .byte >t2_0, >t2_1, >t2_2, >t2_3, >t2_4, >t2_5, >t2_6, >t2_7, >t2_8, >t2_9, >t2_10, >t2_11, >t2_12, >t2_13, >t2_14, >t2_15
  .byte >t2_16, >t2_17, >t2_18, >t2_19, >t2_20, >t2_21, >t2_22, >t2_23
  .byte >t2_24, >t2_25, >t2_26, >t2_27, >t2_28, >t2_29, >t2_30, >t2_31
trn_tip3_lo: .byte <t3_0, <t3_1, <t3_2, <t3_3, <t3_4, <t3_5, <t3_6, <t3_7, <t3_8, <t3_9, <t3_10, <t3_11, <t3_12, <t3_13, <t3_14, <t3_15
  .byte <t3_16, <t3_17, <t3_18, <t3_19, <t3_20, <t3_21, <t3_22, <t3_23
  .byte <t3_24, <t3_25, <t3_26, <t3_27, <t3_28, <t3_29, <t3_30, <t3_31
trn_tip3_hi: .byte >t3_0, >t3_1, >t3_2, >t3_3, >t3_4, >t3_5, >t3_6, >t3_7, >t3_8, >t3_9, >t3_10, >t3_11, >t3_12, >t3_13, >t3_14, >t3_15
  .byte >t3_16, >t3_17, >t3_18, >t3_19, >t3_20, >t3_21, >t3_22, >t3_23
  .byte >t3_24, >t3_25, >t3_26, >t3_27, >t3_28, >t3_29, >t3_30, >t3_31

t1_0: .byte "MATCH 4 OF ONE COLOR IN",0
t2_0: .byte "A ROW OR COLUMN TO CLEAR",0
t3_0: .byte "THE RED AND YELLOW GERMS.",0

t1_1: .byte "DROP BESIDE THE OVERHANG",0
t2_1: .byte "AND SLIDE LEFT INTO THE",0
t3_1: .byte "BOTTOM POCKET TO CLEAR!",0

t1_2: .byte "KEEP COLORS SEPARATE SO",0
t2_2: .byte "YOU NEVER BURY A VIRUS.",0
t3_2: .byte "CLEAR BOTH COLUMNS CLEAN.",0

t1_3: .byte "LAY THE CAPSULE FLAT IN",0
t2_3: .byte "THE GAP. ONE FLAT DROP",0
t3_3: .byte "SHAVES BOTH SIDES AT ONCE.",0

t1_4: .byte "STAND THE CAPSULE UP AND",0
t2_4: .byte "DRILL STRAIGHT DOWN ONE",0
t3_4: .byte "COLUMN. NO HALF LEFT OVER.",0

t1_5: .byte "FIRST CAPSULE IS JUNK.",0
t2_5: .byte "PARK IT ON A SIDE WALL,",0
t3_5: .byte "NEVER ON THE VIRUS STACK.",0

t1_6: .byte "CLEAR COL 1 RED TO UNLINK",0
t2_6: .byte "THE YELLOW HALF. IT DROPS",0
t3_6: .byte "INTO A 2X GRAVITY CHAIN!",0

t1_7: .byte "STAGE RED-YELLOW BRIDGE",0
t2_7: .byte "AND THE BLUE OVERHANG.",0
t3_7: .byte "THEN TRIGGER A 3X CASCADE.",0

t1_8: .byte "THE BOTTLE NECK IS CHOKED!",0
t2_8: .byte "CLEAR COL 3 IMMEDIATELY",0
t3_8: .byte "TO REOPEN THE CENTER.",0

trn_obj_lo: .byte <to_0, <to_1, <to_2, <to_3, <to_4, <to_5, <to_6, <to_7, <to_8, <to_9, <to_10, <to_11, <to_12, <to_13, <to_14, <to_15
  .byte <to_16, <to_17, <to_18, <to_19, <to_20, <to_21, <to_22, <to_23
  .byte <to_24, <to_25, <to_26, <to_27, <to_28, <to_29, <to_30, <to_31
trn_obj_hi: .byte >to_0, >to_1, >to_2, >to_3, >to_4, >to_5, >to_6, >to_7, >to_8, >to_9, >to_10, >to_11, >to_12, >to_13, >to_14, >to_15
  .byte >to_16, >to_17, >to_18, >to_19, >to_20, >to_21, >to_22, >to_23
  .byte >to_24, >to_25, >to_26, >to_27, >to_28, >to_29, >to_30, >to_31
to_0: .byte "CLEAR BOTH VIRUSES",0
to_1: .byte "TUCK & CLEAR VIRUS",0
to_2: .byte "CLEAR BOTH COLUMNS",0
to_3: .byte "SHAVE THE WIDE ROW",0
to_4: .byte "DRILL ONE COLUMN",0
to_5: .byte "PARK JUNK, CLEAR",0
to_6: .byte "TRIGGER 2X CASCADE",0
to_7: .byte "BUILD A 3X CASCADE",0
to_8: .byte "CLEAR NECK & VIRUS",0

trn_stat_lo: .byte <st_germs,<st_waves,<st_germs,<st_germs,<st_cells,<st_sends,<st_time,<st_relay,<st_run
trn_stat_hi: .byte >st_germs,>st_waves,>st_germs,>st_germs,>st_cells,>st_sends,>st_time,>st_relay,>st_run
; VS patterns, packed color * 8 + column, zero padded
trn_hits:
  .byte 2*8+1,3*8+5,0,0
  .byte 1*8+2,3*8+6,0,0
  .byte 2*8+3,3*8+7,0,0
  .byte 1*8+1,3*8+3,1*8+5,2*8+7
st_run:   .byte "CLEARING DROPS: ",0
st_germs: .byte "GERMS LEFT: ",0
st_waves: .byte "BEST CHAIN: ",0
st_cells: .byte "CELLS LEFT: ",0
st_sends: .byte "ATTACKS: ",0
st_time:  .byte "TIME: ",0
st_relay: .byte "CASCADES: ",0

str_trn_title:  .byte "MED SCHOOL RESIDENCY",0
str_trn_sub:    .byte "RESIDENCY     LESSONS 1-16",0
str_chief:      .byte "CHIEF ROUNDS LESSONS 25-32",0
str_fellow:     .byte "FELLOWSHIP   LESSONS 17-24",0
str_trn_coach:  .byte "COACH: ",0
str_trn_f1:     .byte "A/START: BRIEFING  B: MENU",0
str_trn_f2:     .byte "SELECT: SWAP LESSON LISTS",0
str_coach_hdr:  .byte "LESSON ",0
str_coach_hdr2: .byte " - COACH CARD",0
str_coach_obj:  .byte "GOAL: ",0
str_coach_par:  .byte "PAR:  ",0
str_coach_caps: .byte " CAPSULE(S)",0
str_coach_foot: .byte "A/START: START   B: BACK",0
str_trn_pass:   .byte "LESSON COMPLETE!",0
str_trn_fail:   .byte "DRILL FAILED",0
str_trn_rcaps:  .byte "CAPSULES:  ",0
str_trn_rgrade: .byte "GRADE:     ",0
str_trn_rstars: .byte "STARS:     ",0
str_trn_rp1:    .byte "A/START: NEXT LESSON",0
str_trn_rf1:    .byte "A/START: RETRY DRILL",0
str_trn_rp2:    .byte "SELECT: RETRY   B: LIST",0

; --- Verified Solvable Lesson Boards & Fixed Capsule Queues ---
trn_rec_lo: .byte <trn_rec_0, <trn_rec_1, <trn_rec_2, <trn_rec_3, <trn_rec_4, <trn_rec_5, <trn_rec_6, <trn_rec_7, <trn_rec_8, <trn_rec_9, <trn_rec_10, <trn_rec_11, <trn_rec_12, <trn_rec_13, <trn_rec_14, <trn_rec_15
  .byte <trn_rec_16, <trn_rec_17, <trn_rec_18, <trn_rec_19, <trn_rec_20, <trn_rec_21, <trn_rec_22, <trn_rec_23
  .byte <trn_rec_24, <trn_rec_25, <trn_rec_26, <trn_rec_27, <trn_rec_28, <trn_rec_29, <trn_rec_30, <trn_rec_31
trn_rec_hi: .byte >trn_rec_0, >trn_rec_1, >trn_rec_2, >trn_rec_3, >trn_rec_4, >trn_rec_5, >trn_rec_6, >trn_rec_7, >trn_rec_8, >trn_rec_9, >trn_rec_10, >trn_rec_11, >trn_rec_12, >trn_rec_13, >trn_rec_14, >trn_rec_15
  .byte >trn_rec_16, >trn_rec_17, >trn_rec_18, >trn_rec_19, >trn_rec_20, >trn_rec_21, >trn_rec_22, >trn_rec_23
  .byte >trn_rec_24, >trn_rec_25, >trn_rec_26, >trn_rec_27, >trn_rec_28, >trn_rec_29, >trn_rec_30, >trn_rec_31

; Lesson 1: Orientation (par=2, OBJ_CLEAR_ALL, speed=LOW, 6 cells)
trn_rec_0:
  .byte $00, 2, OBJ_CLEAR_ALL, 0, 0, 6
  .byte 2, 5, 0
  .byte $7A, $05, $72, $01, $6A, $01
  .byte $7C, $06, $7D, $02, $7E, $02

; Lesson 2: Rotation & Tucks (par=1, OBJ_CLEAR_ALL, speed=LOW, 6 cells)
trn_rec_1:
  .byte $01, 1, OBJ_CLEAR_ALL, 0, 0, 6
  .byte 1, 8
  .byte $78, $05, $79, $01, $7A, $01
  .byte $72, $03, $6A, $43, $6B, $32

; Lesson 3: Color Separation & Pairs (par=2, OBJ_CLEAR_ALL, speed=LOW, 4 cells)
trn_rec_2:
  .byte $02, 2, OBJ_CLEAR_ALL, 0, 0, 4
  .byte 1, 1, 8
  .byte $7B, $05, $73, $01
  .byte $7C, $06, $74, $02

; Lesson 4: Horizontal Clear (par=1, OBJ_CLEAR_ALL)
;   Row 15 cols 0..2 red (virus col 0), cols 5..7 yellow (virus col 5), gap cols 3..4.
;   Cap 1: R-Y (id 1) laid flat o=0 at cols 3-4 completes both horizontal runs.
trn_rec_3:
  .byte $03, 1, OBJ_CLEAR_ALL, 0, 0, 6
  .byte 1, 0
  .byte $78, $05, $79, $01, $7A, $01
  .byte $7D, $06, $7E, $02, $7F, $02

; Lesson 5: Vertical Drill (par=1, OBJ_CLEAR_ALL)
;   Col 6 rows 15..14: red virus, red. Cap 1: R-R (id 0) stood upright in col 6.
;   A flat drop adds only one red to the column and leaves the other half beside it.
trn_rec_4:
  .byte $04, 1, OBJ_CLEAR_ALL, 0, 0, 2
  .byte 0, 0
  .byte $7E, $05, $76, $01

; Lesson 6: Junk Capsule Park (par=2, OBJ_CLEAR_ALL)
;   Col 4 rows 15..13: red virus, red, red. Cap 1: B-Y junk (id 5). Cap 2: R-R (id 0).
;   Park the junk on a side wall, then stand R-R in col 4. Junk on col 4 buries the stack.
trn_rec_5:
  .byte $05, 2, OBJ_CLEAR_ALL, 0, 0, 3
  .byte 5, 0, 0
  .byte $7C, $05, $74, $01, $6C, $01

; Lesson 7: 2x Chain Reaction (par=1, OBJ_CHAIN_2X, param 2)
trn_rec_6:
  .byte $06, 1, OBJ_CHAIN_2X, 2, 0, 7
  .byte 2, 5
  .byte $79, $05, $71, $01, $69, $41, $6A, $32
  .byte $7B, $06, $7C, $02, $7D, $02

; Lesson 8: Build a 3x Combo (par=3, OBJ_CHAIN_2X, param 3)
;   Col 1: red virus@15, red@14.
;   Row 15 cols 3..5: yellow virus, yellow, yellow. Col 5 rows 14..12 red filler.
;   Col 6: blue virus@15, blue@14, blue@13.
;   Cap 1 R-Y flat at (13,1) o=0: red on col 1, yellow overhangs col 2.
;   Cap 2 B-B flat at (11,5) o=0: blue on col 5, blue overhangs col 6.
;   Cap 3 R-R upright on col 1 clears red (wave 1), yellow falls to (15,2) and
;   clears the yellow row (wave 2), blue falls onto col 6 and clears blues (wave 3).
trn_rec_7:
  .byte $07, 3, OBJ_CHAIN_2X, 3, 0, 11
  .byte 1, 8, 0, 0
  .byte $79, $05, $71, $01
  .byte $7B, $06, $7C, $02, $7D, $02
  .byte $75, $01, $6D, $01, $65, $01
  .byte $7E, $07, $76, $03, $6E, $03

; Lesson 9: Neck Rescue (par=1, OBJ_NECK_CLR, speed=LOW, 13 cells)
trn_rec_8:
  .byte $08, 1, OBJ_NECK_CLR, 0, 0, 13
  .byte 1, 5
  .byte $7B, $02, $73, $03, $6B, $02, $63, $03, $5B, $02
  .byte $53, $03, $4B, $02, $43, $03, $3B, $02, $33, $03
  .byte $2B, $01, $23, $01, $1B, $05

; Lesson 10 - READ THE NEXT
trn_n9: .byte "READ THE NEXT",0
t1_9: .byte "NEXT IS DOUBLE RED.",0
t2_9: .byte "SAVE THE SHORT RED STACK.",0
t3_9: .byte "PAIR THE TALL TWO FIRST.",0
to_9: .byte "CLEAR ALL GERMS",0
trn_rec_9:
  .byte 9, 2, 0, 0, 1, 22
  .byte 1, 0, 5
  .byte $64, $02, $68, $01, $69, $01, $6A, $02, $6C, $01
  .byte $6F, $03, $70, $02, $71, $01, $72, $02, $73, $01
  .byte $74, $03, $75, $01, $76, $02, $77, $02, $78, $03
  .byte $79, $05, $7A, $06, $7B, $03, $7C, $02, $7D, $05
  .byte $7E, $03, $7F, $01

; Lesson 11 - BURIED RED
trn_n10: .byte "BURIED RED",0
t1_10: .byte "YELLOW JUNK COVERS RED.",0
t2_10: .byte "PEEL IT OFF WITH A PAIR.",0
t3_10: .byte "KEEP THE SHAFT OPEN.",0
to_10: .byte "CLEAR ALL GERMS",0
trn_rec_10:
  .byte 10, 2, 0, 0, 1, 25
  .byte 4, 2, 5
  .byte $5D, $02, $60, $01, $63, $03, $65, $02, $66, $02
  .byte $68, $03, $69, $02, $6B, $01, $6D, $01, $6E, $03
  .byte $70, $02, $71, $02, $73, $02, $74, $03, $75, $01
  .byte $76, $01, $77, $01, $78, $01, $79, $03, $7A, $01
  .byte $7B, $03, $7C, $02, $7D, $05, $7E, $03, $7F, $02

; Lesson 12 - VOLLEY CLEANUP
trn_n11: .byte "VOLLEY CLEANUP",0
t1_11: .byte "TWO COLORS LANDED ON TOP.",0
t2_11: .byte "LEVEL BOTH STACKS AT ONCE.",0
t3_11: .byte "THEN SPLIT THE BLUE PAIR.",0
to_11: .byte "CLEAR ALL GERMS",0
trn_rec_11:
  .byte 11, 2, 0, 0, 1, 29
  .byte 3, 8, 5
  .byte $52, $01, $53, $02, $5A, $01, $5B, $02, $60, $02
  .byte $62, $01, $63, $02, $65, $03, $68, $03, $6A, $03
  .byte $6B, $03, $6D, $01, $6F, $02, $70, $01, $71, $02
  .byte $72, $03, $73, $03, $74, $02, $75, $02, $76, $01
  .byte $77, $01, $78, $02, $79, $01, $7A, $07, $7B, $07
  .byte $7C, $01, $7D, $03, $7E, $02, $7F, $03

; Lesson 13 - UNDER THE LIP
trn_n12: .byte "UNDER THE LIP",0
t1_12: .byte "THE ROOF BLOCKS A DROP.",0
t2_12: .byte "DESCEND FLAT ON ITS RIGHT.",0
t3_12: .byte "RELEASE DOWN AND TAP LEFT.",0
to_12: .byte "CLEAR ALL GERMS",0
trn_rec_12:
  .byte 12, 1, 0, 0, 1, 13
  .byte 1, 5
  .byte $67, $02, $6A, $43, $6B, $32, $6E, $01, $6F, $03
  .byte $72, $03, $76, $02, $77, $01, $78, $05, $79, $01
  .byte $7A, $01, $7E, $03, $7F, $02

; Lesson 14 - FAST RETURN
trn_n13: .byte "FAST RETURN",0
t1_13: .byte "HI SPEED. DROP LEFT OF",0
t2_13: .byte "THE ROOF. LET GO OF DOWN",0
t3_13: .byte "AND SLIDE RIGHT AT FLOOR.",0
to_13: .byte "CLEAR ALL GERMS",0
trn_rec_13:
  .byte 13, 1, 0, 0, 2, 13
  .byte 7, 5
  .byte $60, $01, $68, $03, $69, $01, $6C, $43, $6D, $31
  .byte $70, $02, $71, $02, $75, $01, $78, $01, $79, $03
  .byte $7D, $02, $7E, $02, $7F, $06

; Lesson 15 - CRITICAL NECK
trn_n14: .byte "CRITICAL NECK",0
t1_14: .byte "THE CENTER CAN ONLY TAKE",0
t2_14: .byte "ONE MORE ROW. SHAVE RED",0
t3_14: .byte "BEFORE TREATING THE WALL.",0
to_14: .byte "CLEAR NECK & GERMS",0
trn_rec_14:
  .byte 14, 2, 3, 0, 2, 39
  .byte 1, 8, 5
  .byte $0B, $05, $13, $01, $1B, $01, $23, $03, $2B, $02
  .byte $33, $03, $3B, $02, $43, $03, $4B, $02, $53, $03
  .byte $58, $03, $5B, $02, $5D, $02, $60, $02, $61, $01
  .byte $63, $03, $64, $02, $65, $03, $68, $01, $69, $03
  .byte $6B, $02, $6C, $03, $6D, $02, $70, $02, $71, $02
  .byte $72, $02, $73, $03, $74, $02, $75, $01, $76, $03
  .byte $77, $03, $78, $03, $79, $01, $7A, $03, $7B, $02
  .byte $7C, $01, $7D, $03, $7E, $02, $7F, $07

; Lesson 16 - NIGHT SHIFT
trn_n15: .byte "NIGHT SHIFT",0
t1_15: .byte "CURE THE WALL FIRST.",0
t2_15: .byte "HANG BLUE OVER BLUE. LEAVE",0
t3_15: .byte "YELLOW ON THE RED FUSE.",0
to_15: .byte "CLEAR ALL WITH 3X",0
trn_rec_15:
  .byte 15, 4, 1, 3, 2, 18
  .byte 4, 3, 8, 0, 5
  .byte $5F, $02, $62, $01, $67, $03, $69, $03, $6A, $01
  .byte $6F, $01, $70, $02, $71, $03, $72, $01, $76, $01
  .byte $77, $02, $78, $06, $79, $07, $7A, $06, $7B, $02
  .byte $7C, $02, $7E, $05, $7F, $03


; Lesson 17 - CLEAN SWEEP
trn_n16: .byte "CLEAN SWEEP",0
t1_16: .byte "LOOSE BLUE HALVES COUNT.",0
t2_16: .byte "CLEAR RED AND YELLOW AS",0
t3_16: .byte "A PAIR. FINISH FLAT TOO.",0
to_16: .byte "EMPTY THE BOTTLE",0
trn_rec_16:
  .byte 16, 2, OBJ_EMPTY, 0, 1, 12
  .byte 1, 8, 5
  .byte $69, $01, $6A, $02, $6D, $03, $6E, $03, $71, $01
  .byte $72, $02, $75, $03, $76, $03, $79, $05, $7A, $06
  .byte $7D, $07, $7E, $03

; Lesson 18 - DOUBLE SEND
trn_n17: .byte "DOUBLE SEND",0
t1_17: .byte "TWO LINES IN ONE DROP",0
t2_17: .byte "MAKE A VS ATTACK. SEND",0
t3_17: .byte "TWO ATTACKS THIS TIME.",0
to_17: .byte "SEND TWO ATTACKS",0
trn_rec_17:
  .byte 17, 2, OBJ_SEND, 2, 1, 23
  .byte 3, 7, 5
  .byte $63, $01, $69, $01, $6A, $02, $6B, $03, $6D, $03
  .byte $6E, $02, $6F, $03, $70, $02, $71, $01, $72, $02
  .byte $73, $02, $74, $03, $75, $03, $76, $02, $77, $02
  .byte $78, $03, $79, $05, $7A, $02, $7B, $03, $7C, $02
  .byte $7D, $03, $7E, $06, $7F, $01

; Lesson 19 - BEAT THE CLOCK
trn_n18: .byte "BEAT THE CLOCK",0
t1_18: .byte "ROTATE EARLY AND USE DOWN.",0
t2_18: .byte "THE THROW AND THE CLEAR",0
t3_18: .byte "BOTH COST TIME.",0
to_18: .byte "CLEAR IN 4 SECONDS",0
trn_rec_18:
  .byte 18, 2, OBJ_TIME, 4, 1, 24
  .byte 0, 8, 5
  .byte $5C, $03, $61, $02, $64, $02, $66, $02, $69, $01
  .byte $6A, $03, $6C, $01, $6E, $03, $70, $01, $71, $02
  .byte $72, $01, $73, $03, $74, $02, $75, $02, $76, $01
  .byte $77, $03, $78, $05, $79, $03, $7A, $02, $7B, $01
  .byte $7C, $03, $7D, $03, $7E, $02, $7F, $07

; Lesson 20 - WALL KICK
trn_n19: .byte "WALL KICK",0
t1_19: .byte "GO UPRIGHT DOWN THE WALL.",0
t2_19: .byte "AT THE FLOOR ROTATE FLAT.",0
t3_19: .byte "THE WALL SHIFTS YOU LEFT.",0
to_19: .byte "CLEAR UNDER LIP",0
trn_rec_19:
  .byte 19, 1, OBJ_CLEAR_ALL, 0, 1, 17
  .byte 1, 5
  .byte $58, $02, $60, $03, $62, $02, $68, $02, $69, $03
  .byte $6A, $01, $70, $01, $71, $02, $72, $02, $75, $42
  .byte $76, $33, $78, $03, $79, $01, $7A, $03, $7B, $05
  .byte $7C, $01, $7D, $01

; Lesson 21 - TWIN TUCKS
trn_n20: .byte "TWIN TUCKS",0
t1_20: .byte "DROP FLAT DOWN THE CENTER.",0
t2_20: .byte "WAIT FOR THE FLOOR BEFORE",0
t3_20: .byte "SLIDING UNDER EACH ROOF.",0
to_20: .byte "CLEAR BOTH SIDES",0
trn_rec_20:
  .byte 20, 2, OBJ_CLEAR_ALL, 0, 2, 8
  .byte 0, 8, 5
  .byte $71, $42, $72, $33, $75, $41, $76, $32, $78, $05
  .byte $79, $01, $7E, $03, $7F, $07

; Lesson 22 - CHAIN RELAY
trn_n21: .byte "CHAIN RELAY",0
t1_21: .byte "ONE TOWER IN EACH PAIR",0
t2_21: .byte "IS TALLER. BREAK IT FIRST",0
t3_21: .byte "TO DROP ITS PARTNER.",0
to_21: .byte "TWO 2X CASCADES",0
trn_rec_21:
  .byte 21, 2, OBJ_RELAY, 2, 2, 25
  .byte 3, 5, 5
  .byte $61, $01, $63, $02, $66, $02, $69, $01, $6A, $02
  .byte $6B, $03, $6C, $03, $6D, $03, $6E, $02, $70, $01
  .byte $71, $05, $72, $02, $73, $01, $74, $02, $75, $03
  .byte $76, $06, $77, $01, $78, $03, $79, $03, $7A, $02
  .byte $7B, $02, $7C, $01, $7D, $03, $7E, $01, $7F, $03

; Lesson 23 - RAPID RESCUE
trn_n22: .byte "RAPID RESCUE",0
t1_22: .byte "STAND RED AT THE NECK.",0
t2_22: .byte "CLIP OFF THE TOP HALF.",0
t3_22: .byte "RACE TO BOTH WALLS.",0
to_22: .byte "CLEAR IN 6 SECONDS",0
trn_rec_22:
  .byte 22, 3, OBJ_TIME, 6, 2, 43
  .byte 1, 8, 4, 5
  .byte $0B, $05, $13, $01, $1B, $01, $23, $02, $2B, $03
  .byte $33, $02, $3B, $03, $43, $02, $4B, $03, $53, $02
  .byte $55, $01, $59, $03, $5A, $02, $5B, $03, $5D, $03
  .byte $61, $02, $62, $03, $63, $02, $64, $02, $65, $02
  .byte $66, $03, $69, $01, $6A, $01, $6B, $03, $6C, $03
  .byte $6D, $03, $6E, $02, $70, $02, $71, $02, $72, $03
  .byte $73, $02, $74, $02, $75, $01, $76, $01, $77, $03
  .byte $78, $06, $79, $03, $7A, $01, $7B, $03, $7C, $01
  .byte $7D, $03, $7E, $02, $7F, $07

; Lesson 24 - GRAND ROUNDS
trn_n23: .byte "GRAND ROUNDS",0
t1_23: .byte "UNCOVER RED. STACK BLUE",0
t2_23: .byte "ON YELLOW AND RED ON BLUE.",0
t3_23: .byte "SPLIT THE LAST PAIR LEFT.",0
to_23: .byte "BUILD A 4X CASCADE",0
trn_rec_23:
  .byte 23, 4, OBJ_CHAIN_2X, 4, 2, 35
  .byte 4, 8, 2, 1, 5
  .byte $40, $02, $48, $02, $50, $01, $58, $01, $60, $05
  .byte $62, $06, $63, $02, $64, $02, $65, $07, $66, $03
  .byte $67, $03, $68, $03, $69, $01, $6A, $03, $6B, $03
  .byte $6C, $03, $6D, $01, $6E, $03, $6F, $01, $70, $02
  .byte $71, $02, $72, $02, $73, $01, $74, $02, $75, $03
  .byte $76, $01, $77, $01, $78, $03, $79, $03, $7A, $01
  .byte $7B, $03, $7C, $01, $7D, $02, $7E, $02, $7F, $05


; Lesson 25 - NO DEAD DROPS
trn_n24: .byte "NO DEAD DROPS",0
t1_24: .byte "CLEAR ON EVERY DROP.",0
t2_24: .byte "USE THE SPARE REDS ON",0
t3_24: .byte "JUNK BEFORE THE GERMS.",0
to_24: .byte "3 CLEARING DROPS",0
trn_rec_24:
  .byte 24, 3, OBJ_RUN, 3, 1, 18
  .byte 0, 1, 8, 5
  .byte $6A, $01, $6C, $02, $70, $02, $71, $01, $72, $02
  .byte $73, $03, $74, $02, $75, $03, $76, $03, $77, $01
  .byte $78, $01, $79, $01, $7A, $03, $7B, $02, $7C, $06
  .byte $7D, $01, $7E, $07, $7F, $02

; Lesson 26 - TRIPLE OFFENSE
trn_n25: .byte "TRIPLE OFFENSE",0
t1_25: .byte "SEND THREE VS ATTACKS.",0
t2_25: .byte "PAIR UP EQUAL HEIGHTS.",0
t3_25: .byte "CHECK BOTH COLORS.",0
to_25: .byte "SEND THREE ATTACKS",0
trn_rec_25:
  .byte 25, 3, OBJ_SEND, 3, 2, 31
  .byte 3, 2, 7, 5
  .byte $5D, $01, $5E, $02, $5F, $03, $60, $01, $61, $02
  .byte $65, $02, $66, $02, $67, $03, $68, $01, $69, $02
  .byte $6B, $03, $6C, $01, $6D, $03, $6E, $06, $6F, $03
  .byte $70, $05, $71, $02, $72, $02, $73, $03, $74, $01
  .byte $75, $02, $76, $01, $77, $01, $78, $03, $79, $03
  .byte $7A, $01, $7B, $07, $7C, $01, $7D, $02, $7E, $03
  .byte $7F, $02

; Lesson 27 - AFTERSHOCKS
trn_n26: .byte "AFTERSHOCKS",0
t1_26: .byte "CLEAR THE TALLER STACK.",0
t2_26: .byte "LET THE OTHER HALF DROP",0
t3_26: .byte "TO COMPLETE A SECOND LINE.",0
to_26: .byte "THREE 2X CASCADES",0
trn_rec_26:
  .byte 26, 3, OBJ_RELAY, 3, 2, 30
  .byte 2, 3, 6, 5
  .byte $5A, $02, $5D, $03, $60, $01, $62, $02, $63, $01
  .byte $65, $03, $66, $01, $68, $01, $69, $03, $6A, $06
  .byte $6B, $01, $6C, $03, $6D, $07, $6E, $01, $70, $05
  .byte $71, $03, $72, $01, $73, $01, $74, $01, $75, $02
  .byte $76, $01, $77, $02, $78, $02, $79, $03, $7A, $03
  .byte $7B, $03, $7C, $02, $7D, $01, $7E, $03, $7F, $03

; Lesson 28 - CATCH THE JUNK
trn_n27: .byte "CATCH THE JUNK",0
t1_27: .byte "AFTER ONE DROP YELLOW AND",0
t2_27: .byte "BLUE HIT THE TWO GERMS.",0
t3_27: .byte "REMOVE THE RED LID FIRST.",0
to_27: .byte "USE THE FALLING JUNK",0
trn_rec_27:
  .byte 27, 3, OBJ_CLEAR_ALL, 0, 1, 23
  .byte 0, 5, 5, 5
  .byte $61, $01, $66, $02, $68, $01, $69, $01, $6A, $01
  .byte $6C, $01, $6E, $03, $70, $02, $71, $02, $72, $03
  .byte $73, $03, $74, $02, $75, $03, $76, $02, $77, $01
  .byte $78, $03, $79, $06, $7A, $02, $7B, $01, $7C, $03
  .byte $7D, $07, $7E, $01, $7F, $02

; Lesson 29 - FREE FINISH
trn_n28: .byte "FREE FINISH",0
t1_28: .byte "RED AND BLUE WILL LAND ON",0
t2_28: .byte "THE TWO GERM TOWERS.",0
t3_28: .byte "BUILD THE SHORT ONE NOW.",0
to_28: .byte "WIN ON THEIR ATTACK",0
trn_rec_28:
  .byte 28, 1, OBJ_CLEAR_ALL, 0, 1, 22
  .byte 1, 5
  .byte $64, $02, $68, $03, $6C, $01, $6D, $01, $6E, $03
  .byte $6F, $01, $70, $01, $71, $01, $72, $01, $73, $02
  .byte $74, $03, $75, $02, $76, $03, $77, $03, $78, $02
  .byte $79, $03, $7A, $05, $7B, $03, $7C, $01, $7D, $03
  .byte $7E, $07, $7F, $02

; Lesson 30 - NECK IMPACT
trn_n29: .byte "NECK IMPACT",0
t1_29: .byte "CLEAR SPACE OR TOP OUT.",0
t2_29: .byte "YELLOW HITS THE NECK AND",0
t3_29: .byte "BLUE HITS THE RIGHT WALL.",0
to_29: .byte "SURVIVE THE IMPACT",0
trn_rec_29:
  .byte 29, 2, OBJ_CLEAR_ALL, 0, 2, 34
  .byte 2, 1, 5
  .byte $0B, $05, $13, $01, $1B, $01, $23, $02, $2B, $06
  .byte $33, $03, $3B, $02, $43, $03, $4B, $02, $53, $03
  .byte $5B, $02, $62, $02, $63, $03, $69, $01, $6A, $01
  .byte $6B, $02, $6D, $03, $6F, $03, $70, $03, $71, $03
  .byte $72, $02, $73, $03, $74, $03, $75, $01, $76, $02
  .byte $77, $03, $78, $01, $79, $02, $7A, $03, $7B, $02
  .byte $7C, $01, $7D, $02, $7E, $03, $7F, $07

; Lesson 31 - FOUR CORNERS
trn_n30: .byte "FOUR CORNERS",0
t1_30: .byte "FOUR HITS AFTER ONE DROP.",0
t2_30: .byte "UNSEAL RED. LET THE HITS",0
t3_30: .byte "WORK. SWEEP THE FAR WALL.",0
to_30: .byte "EMPTY THE BOTTLE",0
trn_rec_30:
  .byte 30, 2, OBJ_EMPTY, 0, 2, 12
  .byte 4, 4, 5
  .byte $59, $02, $61, $02, $69, $01, $6B, $03, $6D, $01
  .byte $71, $01, $73, $03, $75, $01, $79, $05, $7B, $07
  .byte $7D, $05, $7F, $06

; Lesson 32 - FINAL CONSULT
trn_n31: .byte "FINAL CONSULT",0
t1_31: .byte "SAVE THE BOTTOM YELLOWS.",0
t2_31: .byte "FEED RED TO THE FAR WALL.",0
t3_31: .byte "TRIGGER FROM THE RIGHT.",0
to_31: .byte "BUILD A 5X CASCADE",0
trn_rec_31:
  .byte 31, 4, OBJ_CHAIN_2X, 5, 2, 35
  .byte 4, 1, 8, 1, 5
  .byte $47, $02, $4F, $02, $57, $01, $5F, $01, $60, $03
  .byte $61, $03, $62, $07, $63, $02, $64, $02, $65, $06
  .byte $67, $05, $68, $01, $69, $03, $6A, $01, $6B, $03
  .byte $6C, $03, $6D, $03, $6E, $01, $6F, $03, $70, $01
  .byte $71, $01, $72, $03, $73, $01, $74, $01, $75, $02
  .byte $76, $02, $77, $02, $78, $05, $79, $02, $7A, $02
  .byte $7B, $06, $7C, $03, $7D, $01, $7E, $03, $7F, $03

trn_tutor_img_load:          ; TUTORIMG1 is linked right after BANK1_RO
