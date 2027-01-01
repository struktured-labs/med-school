; =====================================================================
;  Pause commentary - native, read-only, incremental board analysis.
;  Drawn on the otherwise unused second nametable ($2400, vertical
;  mirroring). The play nametable at $2000 is left intact.
;  Scratch: OAM shadow sprites 29-62, unused during gameplay and all $FF.
;  Sprites are disabled while the overlay is shown; scratch is restored
;  to $FF on unpause.
; =====================================================================
PC = oam + 29*4
PC_SIZE = 34*4

pc_ptr   = $FD              ; [2] free zero page


pc_state = PC+0
pc_pl    = PC+1
pc_base  = PC+2
pc_col   = PC+3
pc_idx   = PC+4
pc_t0    = PC+5
pc_t1    = PC+6
pc_t2    = PC+7
pc_t3    = PC+8
pc_t4    = PC+9
pc_t5    = PC+10
pc_t6    = PC+11
pc_t7    = PC+12
pc_line  = PC+13
pc_pos   = PC+14
pc_len   = PC+15
pc_a     = PC+16
pc_b     = PC+17
pc_c     = PC+18
pc_who   = PC+19
pc_save  = PC+21            ; [2]
pc_bur   = PC+23            ; [2]
pc_row   = PC+25
pc_type  = PC+26
pc_left  = PC+27
pc_right = PC+28
pc_hor   = PC+29
pc_vert  = PC+30
pc_scan  = PC+31
pc_fp    = PC+32
pc_fc    = PC+33
pc_org   = PC+34
pc_cnt   = PC+35
pc_delay = PC+36

pc_rec   = PC+37            ; 2 x 16
F_TOTAL  = 0
F_C      = 1                ; 1..3 red, yellow, blue
F_MAXH   = 4
F_WCOL   = 5
F_WSCORE = 6
F_WTYPE  = 7                ; 0 stable, 1 buried, 2 choked, 3 neck danger, 4 neck blocked
F_WDEPTH = 8
F_COMBO  = 9                ; 0 none, 1 pair, 2 row, 3 stack, 4 cross, 5 chain
                          ; $80/$81 flat/upright pair clear, $82..85 live pattern, $86/$87 upright double/chain, $7F tuck
PC_TUCK_FLAT = $7D
PC_TUCK_PAIR = $7E
PC_TUCK = $7F              ; reachable but below every open clear
F_CC     = 10
F_CCOL   = 11
F_NECK   = 12
F_DANGER = 13
F_CAPS   = 14
F_WHEIGHT= 15

pc_h     = PC+69            ; [8] current player's column heights
pc_buf   = PC+77            ; [28] composed line
pc_quit_port = PC+105       ; 0 idle, 1 or 2 asks to leave a regular game
pc_motion = PC+106          ; [2] status label, zero for stable bottles
pc_access = PC+108          ; [16] reachable upright anchors by row
pc_live_a = PC+124          ; exposed columns reachable with the first color
pc_live_b = PC+125          ; likewise for the second color
pc_low_a = PC+126           ; first color can land at the bottom of an upright
pc_low_b = PC+127           ; likewise for the second color
pc_prev_a = PC+128          ; reachable colors in the previous row
pc_prev_b = PC+129
pc_flat_a = PC+130          ; exposed adjacent supports, A on the left
pc_flat_b = PC+131          ; same, B on the left
PC_USED  = 132
.assert PC_USED <= PC_SIZE, error, "pause commentary scratch overflow"

PC_WIDTH = 28

.export pc_view, pc_state, pc_rec, pc_buf, pc_line, pc_pl, pc_ptr

.segment "BANK1"

; ------------------------------------------------------------- enter / leave
; The chart and frozen board keep NMI enabled during the transition.
; Reading PPUSTATUS in a tight loop can miss VBlank at the boundary,
; stretching a blank frame over the next controller press.
pc_blank:
  lda #NMI_BLANK
  sta nmi_ready
  jsr b1_wait_blank
  lda #0
  sta PPUMASK
  bit PPUSTATUS
  rts

b1_wait_blank:
  lda nmi_ready
:
  cmp nmi_ready
  beq :-
  rts

pc_present:
  jsr b1_wait_blank
  lda #0
  sta nmi_ready
  rts

; START and SELECT held into the first visible frame still belong
; to that frame. A held input from before the redraw must not repeat.
; B can abandon a drill, so it needs a fresh tap on the visible chart.
pc_sample_release:
  jsr read_pads
  jsr pause_releases
  .assert pad2 = pad1+1 .and padprev2 = padprev+1, error, "pad history layout"
  ldx #1
@port:
  lda padprev,x
  ora #($FF ^ (BTN_START | BTN_SELECT))
  and pad1,x
  sta pad1,x
  dex
  bpl @port
  rts

pc_start:
  jsr pc_blank
  ; A completed NMI only guarantees one section of the bottle.
  ; Finish the rest before freezing the board or rebuilding sprites.
  jsr upload_full_1p_or_vs
  ; Chart entry finished any pending whole-bottle update. A retained
  ; lock sprite would cover the completed flash in frozen board view.
  ldx #1
  ldy #8
@completed:
  lda whole_board,x
  beq :+
  lda #0
  sta whole_board,x
  lda #$FF
  sta oam,y
  sta oam+4,y
:
  ldy #0
  dex
  bpl @completed
  ; A whole-bottle transfer can consume the normal HUD slot.
  ; Finish this frame's counters while rendering is still off.
  ldx #0
@he:
  ldy hudbuf,x
  beq @nopend
  lda hudbuf+1,x
  sta PPUADDR
  lda hudbuf+2,x
  sta PPUADDR
  inx
  inx
  inx
@hb:
  lda hudbuf,x
  sta PPUDATA
  inx
  dey
  bne @hb
  jmp @he
@nopend:
  lda #0
  sta hudbuf

  lda #0
  jsr pc_fill

  bit PPUSTATUS
  lda #$24
  sta PPUADDR
  lda #0
  sta PPUADDR
  ; Leave room for the pending VS upload and controller sampling
  ; before waiting for the final vblank.
  ldx #60
  lda #' '
@blank:
  .repeat 16
    sta PPUDATA
  .endrepeat
  dex
  bne @blank               ; 60 * 16 = 960
  jsr pc_draw_static

  lda #1
  sta pc_state
  sta pc_view
  ; Sample the release while drawing is still blanked. Waiting for
  ; the final vblank first can swallow a fresh START on the chart.
  jsr pc_sample_release
pc_present_chart:
  jsr pc_present
  jsr pc_load_pal
  lda #0
  sta PPUSCROLL
  sta PPUSCROLL
  lda #$91                 ; nametable $2400, BG pattern table 1
  sta PPUCTRL
  lda #%00001110           ; background only
  sta PPUMASK
  rts

upload_full_1p_or_vs:
  lda layout
  bne @vs
  jmp upload_full_1p
@vs:
  jmp upload_full_vs

; Clear both halves of sprite scratch within the chart entry frame.
pc_fill:
  .assert PC_SIZE .mod 2 = 0 .and PC_SIZE <= 256, error, "pause scratch size"
  ldx #PC_SIZE/2-1
@loop:
  sta PC,x
  sta PC+PC_SIZE/2,x
  dex
  bpl @loop
  rts

pc_stop:
  ; Keep the chart visible until the restored sprite list is ready.
  ; The next NMI switches palette, sprites and nametable together.
  lda #$FF
  jsr pc_fill
  lda #0
  sta hudbuf
  lda #2
  sta pc_view              ; NMI switches back together with the restored frame
  lda pause_nmi
  sta nmi_count
  rts                      ; trampoline restores Bank 0 and jumps to build_frame

; ------------------------------------------------------------- state machine
; 1 colors, 2 columns and paths, 3 combos (one/frame),
; 4 verdict, 5 compose line, 6 typewrite, 7 done
pc_toggle:
  jsr pc_blank
  jsr pc_sample_release
  lda pc_view
  cmp #1
  bne @to_chart
  ; Switch commentary chart ($2400) -> paused game board ($2000)
  ; Upload frozen play sprites (0..28) and hide scratch slots (29..63) in PPU OAM
  ; without touching PC scratch in RAM.
  lda #0
  sta OAMADDR
  tax
@o1:
  lda oam,x
  sta OAMDATA
  inx
  cpx #29*4
  bne @o1
  lda #$FF
@o2:
  sta OAMDATA
  inx
  bne @o2
  lda #3
  sta pc_view
  jsr pc_present
  jsr restore_play_palette
  lda #0
  sta PPUSCROLL
  sta PPUSCROLL
  lda #%10000000           ; nametable $2000, BG pattern table 0
  sta PPUCTRL
  lda #%00011110           ; background + sprites
  sta PPUMASK
  rts
@to_chart:
  lda pc_quit_port
  beq :+
  lda #0
  sta pc_quit_port
  jsr pc_reset_hint
:
  ; Switch paused game board ($2000) -> commentary chart ($2400)
  lda #1
  sta pc_view
  jmp pc_present_chart

; A selects the player. Each analysis record occupies sixteen bytes.
pc_set_base:
  asl a
  asl a
  asl a
  asl a
  sta pc_base
  rts

pc_tick:
  lda padnew
  and #BTN_SELECT
  beq @nosel
  jmp pc_toggle
@nosel:
  lda pc_view
  cmp #1
  beq @is_chart
  rts                      ; board view (pc_view == 3): stay frozen
@is_chart:
  lda exp_mode
  bne :+
  lda padnew
  and #BTN_B
  beq :+
  jmp pc_ask_quit
:
  lda nmi_ready
  beq @go
  rts                      ; previous upload still pending
@go:
  lda ptr
  sta pc_save
  lda ptr+1
  sta pc_save+1
  lda #0
  sta ptr
  lda pc_pl
  clc
  adc #4
  sta ptr+1
  lda pc_pl
  jsr pc_set_base
  lda pc_delay
  beq @run
  dec pc_delay
  jmp @out
@run:
  lda pc_state
  cmp #5
  bcc @disp
  lda pc_meter_stage
  cmp #3
  bcs @disp
  cmp #2
  bcs @dang
  jsr pc_meters
  jmp @out
@dang:
  jsr pc_danger_attr
  jmp @out
@disp:
  jsr pc_dispatch
@out:
  lda pc_save
  sta ptr
  lda pc_save+1
  sta ptr+1
  rts

pc_dispatch:
  ldx pc_state
  lda pc_jt_hi,x
  pha
  lda pc_jt_lo,x
  pha
pc_none:
  rts

pc_jt_lo: .byte <(pc_none-1), <(pc_colors-1), <(pc_columns-1), <(pc_combos-1), <(pc_verdict-1), <(pc_compose-1), <(pc_typewrite-1), <(pc_none-1)
pc_jt_hi: .byte >(pc_none-1), >(pc_colors-1), >(pc_columns-1), >(pc_combos-1), >(pc_verdict-1), >(pc_compose-1), >(pc_typewrite-1), >(pc_none-1)

; ---- stage 1: virus colours
pc_colors:
  ldy #0
@l:
  lda (ptr),y
  beq @n
  and #4
  beq @cap
  lda (ptr),y
  and #3
  clc
  adc pc_base
  tax
  inc pc_rec+F_C-1,x
  ldx pc_base
  inc pc_rec+F_TOTAL,x
  jmp @n
@cap:
  ldx pc_base
  inc pc_rec+F_CAPS,x
@n:
  iny
  bpl @l
  ; The frozen playfield includes singles in transit and unsupported
  ; stacks. Keep the real germ totals but defer height, pressure and
  ; placement analysis for just this bottle until gravity is done.
  lda exp_mode
  bne @settled               ; drills have their own drop and goal logic
  ldx pc_pl
  ldy pc_player,x
  lda P1::state,y
  cmp #ST_CHECK
  bcc @settled
  beq @clear                 ; a lock can hold warnings during ST_CHECK
  lda P1::junk_warning,y
  bpl @clear
  and #$1C                   ; only halves that entered can fall
  bne :+
  lda #S_STOPPED
  bne @moving
:
  lda #S_FALLING
  bne @moving
@clear:
  lda P1::lines,y
  beq @checking
  lda #S_CLEARING
  bne @moving
@checking:
  lda #S_CHECK
@moving:
  sta pc_motion,x
  jmp pc_next_bottle
@settled:
  lda #0
  sta pc_col
  inc pc_state
  rts

; ---- stage 2: column heights, neck and buried viruses
; Two columns per frame leave four frames for the reachability
; scan without delaying the chart. Keep polling the pads in between.
pc_columns:
  ldy pc_col
  cpy #8
  bcc @top
  ldx #PC_PATHS_VECTOR
  ldy #3
  jmp bank_call_y
@top:
  lda (ptr),y
  bne @found
  tya
  clc
  adc #8
  tay
  cpy #128
  bcc @top
@found:
  sty pc_idx               ; 128+col if empty
  tya
  lsr a
  lsr a
  lsr a
  sta pc_t0                ; top row
  lda #16
  sec
  sbc pc_t0
  sta pc_t1                ; height
  ldx pc_col
  sta pc_h,x
  ldx pc_base
  lda pc_t1
  cmp pc_rec+F_MAXH,x
  bcc @nh
  sta pc_rec+F_MAXH,x
@nh:
  lda #0
  sta pc_t2                ; depth of deepest virus
  ldy pc_idx
  cpy #128
  bcs @deepdone
@deep:
  lda (ptr),y
  and #4
  beq @dn
  tya
  lsr a
  lsr a
  lsr a
  sec
  sbc pc_t0
  sta pc_t2
@dn:
  tya
  clc
  adc #8
  tay
  cpy #128
  bcc @deep
@deepdone:
  ; classify this column
  lda #0
  sta pc_type
  sta pc_t3                ; score
  lda pc_t2
  cmp #4
  bcc @high
  lda #1
  sta pc_type
  lda pc_t2
  clc
  adc #20
  sta pc_t3
@high:
  lda pc_t1
  cmp #12
  bcc @neck
  lda #2
  sta pc_type
  lda pc_t1
  clc
  adc #40
  sta pc_t3
@neck:
  lda pc_col
  cmp #3
  beq @isneck
  cmp #4
  bne @choose
@isneck:
  lda pc_t1
  cmp #13
  bcc @choose
  ldx pc_base
  lda #1
  ldy pc_t1
  cpy #16
  bne @nd
  lda #2
@nd:
  cmp pc_rec+F_NECK,x
  bcc @nk
  sta pc_rec+F_NECK,x
@nk:
  clc
  adc #2
  sta pc_type              ; 3 neck danger, 4 blocked
  lda pc_t1
  clc
  adc #80
  ldy pc_type
  cpy #4
  bne @ns
  lda #120
@ns:
  sta pc_t3
@choose:
  ldx pc_base
  lda pc_t3
  cmp pc_rec+F_WSCORE,x
  bcc @next
  beq @next
  sta pc_rec+F_WSCORE,x
  lda pc_col
  sta pc_rec+F_WCOL,x
  lda pc_type
  sta pc_rec+F_WTYPE,x
  lda pc_t2
  sta pc_rec+F_WDEPTH,x
  lda pc_t1
  sta pc_rec+F_WHEIGHT,x
@next:
  inc pc_col
  lda pc_col
  cmp #8
  beq @finish
  and #1
  beq :+
  jmp pc_columns
:
  rts
@finish:
  ldx pc_base
  lda pc_rec+F_MAXH,x
  ldy #0
  cmp #10
  bcc @d
  ldy #4
  cmp #12
  bcc @d
  ldy #12
  cmp #14
  bcc @d
  ldy #24
@d:
  sty pc_t0
  lda pc_rec+F_NECK,x
  beq @g
  cmp #2
  beq @blocked
  lda pc_t0
  cmp #24
  bcs @g
  lda #24
  sta pc_t0
  jmp @g
@blocked:
  lda #40
  sta pc_t0
@g:
  ldy pc_pl
  lda gq_n,y
  asl a
  clc
  adc pc_t0
  sta pc_rec+F_DANGER,x
  rts

.pushseg
.segment "BANK3"
; One bit per anchor column, one mask per orientation. The two
; upright poses are distinct when the shaft is too narrow to turn.
pc_above = pc_t0
pc_open = pc_t1
pc_flat = pc_t2
pc_up = pc_t3
pc_turns = pc_t4
pc_changed = pc_t5
pc_bits = pc_t6
pc_depth = pc_t7
pc_window = pc_buf+23      ; active ticks remaining on this row
pc_period = pc_buf+22      ; ticks on a new row, including its landing tick
pc_pose = pc_left           ; [4] reuses the later row scan's bounds and counts
.assert pc_vert = pc_pose+3, error, "chart pose masks"

; One tick can shift once and then rotate once. Keep all four
; shifted masks intact until both turn directions are computed.
; The masks bound travel by gravity, without predicting held keys.
.macro pc_shift turn, legal
  lda pc_pose+turn
  asl
  sta pc_bits
  lda pc_pose+turn
  lsr
  ora pc_bits
  ora pc_pose+turn
  and legal
  pc_keep turn
.endmacro

.macro pc_keep turn
  cmp pc_pose+turn
  beq :+
  sta pc_pose+turn
  inc pc_changed
:
.endmacro

pc_step_poses:
  lda #0
  sta pc_changed
  pc_shift 0, pc_flat
  pc_shift 2, pc_flat
  pc_shift 1, pc_up
  pc_shift 3, pc_up
  lda pc_pose
  ora pc_pose+2
  and pc_up
  sta pc_bits
  lda pc_pose+1
  ora pc_pose+3
  sta pc_turns
  ; A horizontal turn kicks left only if its original anchor failed.
  lda pc_flat
  eor #$FF
  and pc_turns
  lsr
  ora pc_turns
  and pc_flat
  sta pc_turns
  .repeat 2, i
    lda pc_pose+2*i
    ora pc_turns
    pc_keep 2*i
    lda pc_pose+2*i+1
    ora pc_bits
    pc_keep 2*i+1
  .endrepeat
  lda pc_changed
  rts
.delmacro pc_shift
.delmacro pc_keep

; In two ticks one pad cannot tap the same direction or turn twice.
; A shift and a turn can share either tick. Group the paths by their
; first shift and keep turns separate until the second shift is known.
pc_start_pose = pc_buf+16       ; [4] saved input, outside the landing masks
pc_kick = pc_buf+20
pc_shifted = pc_buf+21
pc_two_ticks:
  ldx #3
@copy:
  lda pc_pose,x
  sta pc_start_pose,x
  dex
  bpl @copy
  ldx #3
@next:
  lda pc_start_pose,x
  beq @skip
  txa
  and #1
  tay
  ; No turn: the second shift can only return to the start.
  lda pc_start_pose,x
  lsr
  and pc_flat,y
  sta pc_shifted
  lda pc_start_pose,x
  asl
  and pc_flat,y
  sta pc_bits
  ora pc_shifted
  ora pc_pose,x
  sta pc_pose,x

  ; Turn first, then shift. After RIGHT only LEFT is available
  ; on tick two. A neutral first direction permits both.
  tya
  eor #1
  tay
  lda pc_start_pose,x
  jsr @turn
  sta pc_turns
  lda pc_bits
  jsr @turn
  ora pc_turns
  sta pc_bits
  lsr
  and pc_flat,y
  ora pc_bits
  sta pc_bits
  ; Same construction for LEFT followed by RIGHT.
  lda pc_shifted
  jsr @turn
  ora pc_turns
  sta pc_turns
  asl
  and pc_flat,y
  ora pc_turns
  ora pc_bits
  sta pc_turns
  ; Either perpendicular orientation can be reached with one turn.
  ora pc_pose,y
  sta pc_pose,y
  lda pc_turns
  ora pc_pose+2,y
  sta pc_pose+2,y
  ; A second turn uses the other button. It restores the original
  ; orientation, but may leave the anchor displaced by a kick.
  tya
  eor #1
  tay
  lda pc_turns
  jsr @turn
  ora pc_pose,x
  sta pc_pose,x
@skip:
  dex
  bmi @check
  jmp @next
@check:
  ldx #3
@changed:
  lda pc_pose,x
  eor pc_start_pose,x
  bne @done
  dex
  bpl @changed
  lda #0
@done:
  rts
@turn:
  cpy #0
  bne @legal
  sta pc_kick
  lda pc_flat
  eor #$FF
  and pc_kick
  lsr
  ora pc_kick
@legal:
  and pc_flat,y
  rts

; A three-tick route must survive both ways of grouping the taps.
; In particular, if a low ceiling forces a turn in place first,
; the last two ticks cannot both be RIGHT. Save the 2+1 result
; on the stack while evaluating 1+2 from the same starting masks.
pc_three_ticks:
  jsr pc_two_ticks
  beq @done
  jsr pc_step_poses
  ldx #3
@save:
  lda pc_pose,x
  pha
  lda pc_start_pose,x
  sta pc_pose,x
  dex
  bpl @save
  jsr pc_step_poses
  jsr pc_two_ticks
  ldx #0
@both:
  pla
  and pc_pose,x
  sta pc_pose,x
  inx
  cpx #4
  bne @both
@done:
  rts

pc_paths:
  lda pc_col
  cmp #8
  beq @start
  ldy pc_scan
  lda pc_open
  jmp pc_paths_row
@start:
  lda pc_pl
  beq :+
  lda #CPU_STRIDE
:
  tay
  lda P1::state,y
  cmp #ST_FALL
  beq :+
  jmp pc_paths_finish
:
  ; Index exposed landings by row. Once a row is processed, reuse
  ; its byte for flat anchors in the matching-pair check.
  lda #0
  sta pc_live_a
  sta pc_live_b
  sta pc_low_a
  sta pc_low_b
  sta pc_prev_a
  sta pc_prev_b
  sta pc_flat_a
  sta pc_flat_b
  ldx #15
:
  sta pc_buf,x
  sta pc_access,x
  dex
  bpl :-
  ldx #3
:
  sta pc_pose,x
  dex
  bpl :-
  sty pc_depth
  ldx #7
@tops:
  lda pc_h,x
  cmp #16
  bcs :+
  eor #15
  tay
  lda pc_buf,y
  ora pc_path_bit,x
  sta pc_buf,y
:
  dex
  bpl @tops
  ; Index the first support under either half, including ledges.
  ; Each row is reused for upright access once the scan reaches it.
  ldx #6
@ledges:
  jsr pc_pair_height
  cmp #16
  bcs :+
  eor #15
  tay
  lda pc_access,y
  ora pc_path_bit,x
  sta pc_access,y
:
  dex
  bpl @ledges
  ; Gravity runs before shift and rotation. After a successful
  ; descent the player still has the same tick to act.
  ldx pc_depth
  read_fall_threshold
  tay
  iny
  sty pc_period
  sec
  sbc P1::pcnt,x
  bcs :+
  lda #0
:
  sta pc_window
  ldy pc_depth
  lda P1::px,y
  tax
  lda pc_path_bit,x
  ldx P1::po,y
  sta pc_pose,x
  lda P1::py,y
  sta pc_depth
  asl
  asl
  asl
  tay
  lda #$FF                 ; upper half may be above row zero
  cpy #0
  beq pc_paths_row
  tya
  sec
  sbc #8
  tay
  jsr pc_empty_row
pc_paths_row:
  sta pc_above
  jsr pc_empty_row
  sta pc_open
  jsr pc_tuck_stack
  lda pc_open
  and pc_above
  sta pc_up
  lda pc_open
  lsr
  and pc_open
  sta pc_flat
  .repeat 4, i
    lda pc_pose+i
    and pc_flat+(i & 1)
    sta pc_pose+i
  .endrepeat
  sty pc_scan              ; preserve the next board row across two-tick scans
  lda pc_window
  beq @save
  ; A neutral tick between inputs makes any sequence of N moves
  ; legal in 2*N-1 ticks. If those moves already reach a fixed point,
  ; the exact two-tick search cannot discover another pose.
  cmp #3
  bcc @spread
  ldx #3
@snapshot:
  lda pc_pose,x
  sta pc_start_pose,x
  dex
  bpl @snapshot
  lda pc_window
  lsr
  tax
  inx                       ; final iteration only checks for changes
@quick:
  jsr pc_step_poses
  beq @save
  dex
  bne @quick
  ; Not settled. Restore the actual starting poses before accounting
  ; for adjacent inputs that do not need a neutral tick.
  ldx #3
@restore:
  lda pc_start_pose,x
  sta pc_pose,x
  dex
  bpl @restore
@spread:
  ; In an open row the previous descent often reaches every
  ; legal pose already. Don't spend another two ticks proving it.
  lda pc_pose
  and pc_pose+2
  cmp pc_flat
  bne @expand
  lda pc_pose+1
  and pc_pose+3
  cmp pc_up
  beq @save
@expand:
  lda pc_window
  cmp #1
  bne :+
  jsr pc_step_poses
  jmp @save
:
  and #1
  beq @even
  jsr pc_three_ticks
  dec pc_window
  jmp @subtract
@even:
  jsr pc_two_ticks
  beq @save                  ; no new reachable poses
@subtract:
  lda pc_window
  sec
  sbc #2
  sta pc_window
  bne @spread
@save:
  ldy pc_scan
  lda pc_period
  sta pc_window
  ; In poses 0 and 1 the anchor holds A. In 2 and 3 it holds B.
  ; A flat pair also reaches one column to the right of its anchor.
  ldx pc_depth
  lda pc_pose+2
  asl
  ora pc_pose
  ora pc_pose+1
  sta pc_prev_a
  and pc_buf,x
  ora pc_live_a
  sta pc_live_a
  lda pc_pose
  asl
  ora pc_pose+2
  ora pc_pose+3
  sta pc_prev_b
  and pc_buf,x
  ora pc_live_b
  sta pc_live_b
  lda pc_pose+1
  and pc_buf,x
  ora pc_low_a
  sta pc_low_a
  lda pc_pose+3
  and pc_buf,x
  ora pc_low_b
  sta pc_low_b
  lda pc_access,x
  and pc_pose
  ora pc_flat_a
  sta pc_flat_a
  lda pc_access,x
  and pc_pose+2
  ora pc_flat_b
  sta pc_flat_b
  lda pc_pose
  ora pc_pose+2
  sta pc_buf,x
  lda pc_pose+1
  ora pc_pose+3
  sta pc_access,x
  inc pc_depth
  cpy #128
  bcs @pairs
  ; Resume at the next group of four rows. pc_scan holds its
  ; board offset and pc_open is the upper half's clearance mask.
  lda pc_depth
  and #3
  bne :+
  inc pc_col
  rts
:
  lda pc_open
  jmp pc_paths_row
@pairs:
  jsr pc_pairs
pc_paths_finish:
  lda #0
  sta pc_col
  inc pc_state
  rts
pc_path_bit: .byte 1,2,4,8,16,32,64,128

; A roof can hide a stack below the first occupied cell. Check the
; previous row against this row's supports, before filtering out the
; poses that have landed. Leave ordinary open stacks to pc_combos.
pc_tuck_stack:
  lda pc_depth
  cmp #14
  bcs @done
  ldx pc_base
  lda pc_rec+F_COMBO,x
  bne @done
  lda pc_open
  eor #$FF
  sta pc_bits
  lda pc_prev_a
  ora pc_prev_b
  and pc_bits
  bne :+
@done:
  rts
:
  sta pc_bits
  sty pc_scan
  ldx #0
@col:
  lsr pc_bits
  bcc @next
  lda pc_h,x
  clc
  adc pc_depth
  cmp #17                   ; 16 means the support is exposed
  bcc @next
  txa
  clc
  adc pc_scan
  sec
  sbc #8                     ; scan points one row past the support
  tay
  lda (ptr),y
  and #3
  sta pc_up
  tya
  clc
  adc #8
  tay
  lda (ptr),y
  and #3
  cmp pc_up
  bne @next
  tya
  adc #7                    ; carry set
  tay
  lda (ptr),y
  and #3
  cmp pc_up
  bne @next
  lda pc_pl
  beq :+
  lda #CPU_STRIDE
:
  tay
  lda pc_path_bit,x
  and pc_prev_a
  beq @second
  lda P1::cur_a,y
  cmp pc_up
  beq @record
@second:
  lda pc_path_bit,x
  and pc_prev_b
  beq @next
  lda P1::cur_b,y
  cmp pc_up
  bne @next
@record:
  ldy pc_base
  sta pc_rec+F_CC,y
  txa
  sta pc_rec+F_CCOL,y
  lda #PC_TUCK
  sta pc_rec+F_COMBO,y
  bne @restore
@next:
  inx
  lda pc_bits
  bne @col
@restore:
  ldy pc_scan
  rts

; Y advances to the next row. After eight shifts bit 0 is column 0.
pc_empty_row:
  ldx #8
:
  lda (ptr),y
  cmp #1
  ror pc_bits
  iny
  dex
  bne :-
  lda pc_bits
  eor #$FF
  rts

; The chart buffer is idle until chain analysis. During this scan
; pc_buf holds flat anchors and pc_access holds upright anchors.
; Keep a clear that needs both halves ahead of future patterns but
; below live triples, crosses and chains.
pc_pair_color = pc_t0
pc_pair_min = pc_t1
pc_pair_x = pc_t2
pc_pair_base = pc_t3
pc_pair_run = pc_t4
pc_pair_depth = pc_t5

pc_pair_height:
  lda pc_h,x
  cmp pc_h+1,x
  bcs :+
  lda pc_h+1,x
:
  rts

; Adjacent halves can clear together only in a reachable
; flat order. Prefer them to either of the individual stack cues.
pc_parallel:
  lda pc_flat_a
  ora pc_flat_b
  beq @none
  ldx #0
@try:
  lda pc_path_bit,x
  and pc_flat_a
  beq @reverse
  lda pc_pair_color
  sta pc_pair_base
  lda pc_pair_min
  sta pc_pair_run
  jsr @match
  bcs @done
@reverse:
  lda pc_path_bit,x
  and pc_flat_b
  beq @next
  lda pc_pair_min
  sta pc_pair_base
  lda pc_pair_color
  sta pc_pair_run
  jsr @match
  bcs @done
@next:
  inx
  cpx #7
  bcc @try
@none:
  clc
@done:
  rts
@match:
  ; Both halves land on the row above the higher support.
  jsr pc_pair_height
  eor #15
  asl
  asl
  asl
  sta pc_pair_x
  txa
  ora pc_pair_x
  sta pc_pair_x
  tay
  lda #0
  sta pc_t6                 ; did the left half use a horizontal run?
  lda pc_pair_base
  jsr @stack
  bcs @right
  inc pc_t6
  cpx #3
  bcc @none
  ldy pc_pair_x
  .repeat 3
    dey
    lda (ptr),y
    and #3
    cmp pc_pair_base
    bne @none
  .endrepeat
@right:
  ldy pc_pair_x
  iny
  lda pc_pair_run
  jsr @stack
  bcs @both
  cpx #4
  bcs @none
  ; Two horizontal runs of the same color join into one line.
  lda pc_t6
  beq :+
  lda pc_pair_run
  cmp pc_pair_base
  beq @none
:
  ldy pc_pair_x
  iny
  .repeat 3
    iny
    lda (ptr),y
    and #3
    cmp pc_pair_run
    bne @short
  .endrepeat
@both:
  ldy pc_base
  txa
  ora #$80                  ; horizontal cue, same rank as upright double
  sta pc_rec+F_CCOL,y
  lda pc_pair_base
  sta pc_rec+F_CC,y
  lda #$86
  sta pc_rec+F_COMBO,y
  sec
  rts

@stack:
  sta pc_t5
  cpy #13*8
  bcs @short
  .repeat 3
    tya
    clc
    adc #8
    tay
    lda (ptr),y
    and #3
    cmp pc_t5
    bne @short
  .endrepeat
  sec
  rts
@short:
  clc
  rts

pc_pairs:
  lda pc_pl
  beq :+
  lda #CPU_STRIDE
:
  tay
  lda P1::cur_a,y
  sta pc_pair_color
  lda P1::cur_b,y
  sta pc_pair_min
  jsr pc_parallel
  bcc :+
  rts
:
  lda pc_pl
  beq :+
  lda #CPU_STRIDE
:
  tay
  lda P1::py,y
  sta pc_pair_min
  lda P1::cur_a,y
  cmp P1::cur_b,y
  beq :+
  rts
:
  sta pc_pair_color
  ldx #0
@column:
  ; Upright: the anchor needs room above and two matches below.
  lda #15
  sec
  sbc pc_h,x
  beq @flat                  ; the clipped half cannot contribute
  cmp #14
  bcs @flat
  cmp pc_pair_min
  bcc @flat
  jsr @upright
  bcc @flat
  lda #$81
  bne @found
@flat:
  cpx #7
  beq @roof
  ; The taller of the two columns stops a flat pair.
  jsr pc_pair_height
  cmp #16
  bcs @next
  eor #15
  cmp pc_pair_min
  bcc @next
  tay
  lda pc_buf,y
  and pc_path_bit,x
  beq @next
  jsr @match_row
  bcc @next
  lda #$80
@found:
  ldy pc_base
  sta pc_rec+F_COMBO,y
  txa
  sta pc_rec+F_CCOL,y
  lda pc_pair_color
  sta pc_rec+F_CC,y
@done:
  rts
@next:
  inx
  jmp @column
; The skyline scan above only sees the roof. If no easier clear
; was found, look below it for an upright landing on two matches.
; pc_access holds reachable upright anchors from the current row
; down. The upper half must also be inside the bottle.
@roof:
  ldy pc_base
  lda pc_rec+F_COMBO,y
  bne @done
  ldx #7
@shaft:
  lda pc_h,x
  cmp #5                    ; roof, two open cells, two supports
  bcc @prev
  lda #18                   ; first anchor two rows below the roof
  sec
  sbc pc_h,x
  cmp pc_pair_min
  bcs @row
  lda pc_pair_min
@row:
  cmp #14
  bcs @prev
  sta pc_pair_base
  jsr @upright
  bcc @lower
  lda #PC_TUCK_PAIR
  jmp @found
@lower:
  lda pc_pair_base
  clc
  adc #1
  bne @row
@prev:
  dex
  bpl @shaft
  ; A flat pair can slip below the taller column. Search only
  ; below that roof, never above the current capsule or in midair.
  ldx #6
@tunnel:
  jsr pc_pair_height
  cmp #2
  bcc @previous
  sta pc_pair_base
  lda #17                    ; first anchor one row below the roof
  sec
  sbc pc_pair_base
  cmp pc_pair_min
  bcs @try
  lda pc_pair_min
@try:
  sta pc_pair_depth
  tay
  lda pc_buf,y
  and pc_path_bit,x
  beq @descend
  cpy #15
  beq @supported
  iny
  jsr @index
  lda (ptr),y
  iny
  ora (ptr),y
  beq @descend
@supported:
  ldy pc_pair_depth
  jsr @match_row
  bcc @descend
  lda #PC_TUCK_FLAT
  jmp @found
@descend:
  lda pc_pair_depth
  clc
  adc #1
  cmp #16
  bcc @try
@previous:
  dex
  bpl @tunnel
  rts

; Y = row, X = left anchor. Both halves contribute to the run.
@match_row:
  jsr @index
  sty pc_pair_base
  lda #0
  sta pc_pair_run
@left:
  tya
  and #7
  beq @right
  dey
  lda (ptr),y
  and #3
  cmp pc_pair_color
  bne @right
  inc pc_pair_run
  bne @left
@right:
  ldy pc_pair_base
  iny
@extend:
  tya
  and #7
  cmp #7
  beq @test
  iny
  lda (ptr),y
  and #3
  cmp pc_pair_color
  bne @test
  inc pc_pair_run
  bne @extend
@test:
  lda pc_pair_run
  cmp #2
  rts

; A = anchor row, X = column. Carry set for a reachable upright clear.
@upright:
  tay
  lda pc_access,y
  and pc_path_bit,x
  beq @miss
  jsr @index
  tya
  clc
  adc #8
  tay
  lda (ptr),y
  and #3
  cmp pc_pair_color
  bne @miss
  tya
  adc #7                     ; equal compare set carry
  tay
  lda (ptr),y
  and #3
  cmp pc_pair_color
  bne @miss
  rts                       ; equal compare set carry
@miss:
  clc
  rts
@index:
  stx pc_pair_x
  tya
  asl
  asl
  asl
  ora pc_pair_x
  tay
  rts

.popseg
pc_bit: .byte 1,2,4,8,16,32,64,128

pc_player: .byte 0,CPU_STRIDE

; ---- stage 3: one-piece clears, double clears and cascades
; Bound neighbor scans per frame, even when a whole wall moves.
; pc_fill clears the continuation slot on every pause.
pc_resume = pc_buf+24       ; saved column + 1, or zero for a fresh scan
pc_budget = pc_buf+25
pc_combos:
  lda #8
  sta pc_budget
  ldx pc_resume
  beq :+
  lda #0
  sta pc_resume
  dex
  lda pc_fp
  jmp pc_check_landing
:
  ldx pc_col
  lda pc_h,x
  cmp #16
  bcc @space
  jmp pc_combo_next
@space:
  lda #15
  sec
  sbc pc_h,x
  sta pc_row
  asl a
  asl a
  asl a
  ora pc_col
  sta pc_idx
  lda #1
  sta pc_c
pc_combo_color:
  lda #0
  sta pc_vert
  sta pc_type
  ldy pc_idx
@v:
  cpy #120
  bcs @vd
  tya
  clc
  adc #8
  tay
  lda (ptr),y
  and #3
  cmp pc_c
  bne @vd
  inc pc_vert
  jmp @v
@vd:
  lda pc_idx
  sta pc_left
  sta pc_right
@l:
  lda pc_left
  and #7
  beq @r
  ldy pc_left
  dey
  lda (ptr),y
  and #3
  cmp pc_c
  bne @r
  sty pc_left
  jmp @l
@r:
  lda pc_right
  and #7
  cmp #7
  beq @eval
  ldy pc_right
  iny
  lda (ptr),y
  and #3
  cmp pc_c
  bne @eval
  sty pc_right
  jmp @r
@eval:
  lda pc_right
  sec
  sbc pc_left
  sta pc_hor
  cmp #2
  bcs @pair
  lda pc_vert
  cmp #2
  bcc @check
@pair:
  lda #1
  sta pc_type
@check:
  lda pc_hor
  cmp #3
  bcc @cv
  lda #2
  sta pc_type
  lda pc_vert
  cmp #3
  bcc @chain
  lda #4
  sta pc_type
  jmp pc_combo_commit
@chain:
  jsr pc_split_chain
  bcs pc_combo_commit
  jmp pc_chain
@cv:
  lda pc_vert
  cmp #3
  bcc pc_combo_commit
  lda #3
  sta pc_type
pc_combo_commit:
  ; Prefer an accessible clear in a live color over a stronger
  ; pattern for a later pair. Preserve the pattern in the low bits.
  lda pc_type
  cmp #2
  bcc @rank
  ldx pc_pl
  ldy pc_player,x
  lda P1::state,y
  cmp #ST_FALL
  bne @later
  ldx pc_col
  lda pc_c
  cmp P1::cur_a,y
  bne @second
  lda pc_live_a
  and pc_bit,x
  bne @live
@second:
  lda pc_c
  cmp P1::cur_b,y
  bne @later
  lda pc_live_b
  and pc_bit,x
  beq @later
@live:
  lda pc_type
  ora #$80
  bne @rank
@later:
  lda pc_type
@rank:
  ldx pc_base
  cmp pc_rec+F_COMBO,x
  bcc @nc
  beq @nc
  sta pc_rec+F_COMBO,x
  lda pc_c
  sta pc_rec+F_CC,x
  lda pc_col
  sta pc_rec+F_CCOL,x
@nc:
  inc pc_c
  lda pc_c
  cmp #4
  beq pc_combo_next
  jmp pc_combo_color

pc_combo_next:
  inc pc_col
  lda pc_col
  cmp #8
  beq pc_next_bottle
  rts
pc_next_bottle:
  lda #0
  sta pc_col
  lda pc_pl
  bne @verdict
  lda vs_mode
  beq @verdict
  inc pc_pl
  lda #1
  sta pc_state
  rts
@verdict:
  lda #4
  sta pc_state
  rts

; The bottom of an upright capsule completes the current row. The
; top may complete a second row immediately, or fall onto a stack
; of three after the first clear. Check that this order is reachable.
pc_split_chain:
  lda pc_row
  beq @no                    ; upper half would be clipped
  ldx pc_pl
  ldy pc_player,x
  lda P1::state,y
  cmp #ST_FALL
  bne @no
  ldx pc_col
  lda pc_bit,x
  and pc_low_a
  beq @second
  lda P1::cur_a,y
  cmp pc_c
  bne @second
  lda P1::cur_b,y
  jmp @top
@second:
  lda pc_bit,x
  and pc_low_b
  beq @no
  lda P1::cur_b,y
  cmp pc_c
  bne @no
  lda P1::cur_a,y
@top:
  sta pc_t0
  ; Count adjacent matches on both sides of the upper half.
  lda pc_idx
  sec
  sbc #8
  tay
  ldx #3
@left:
  tya
  and #7
  beq @right
  dey
  lda (ptr),y
  and #3
  cmp pc_t0
  bne @right
  dex
  bne @left
@double:
  lda #6
  bne @found
@no:
  clc
  rts
@right:
  lda pc_idx
  sec
  sbc #8
  tay
@next:
  tya
  and #7
  cmp #7
  beq @below
  iny
  lda (ptr),y
  and #3
  cmp pc_t0
  bne @below
  dex
  bne @next
  beq @double
@below:
  lda pc_row
  cmp #13
  bcs @no                    ; need three rows below the cut
  ldy pc_idx
  ldx #3
@stack:
  tya
  clc
  adc #8
  tay
  lda (ptr),y
  and #3
  cmp pc_t0
  bne @no
  dex
  bne @stack
  lda #7
@found:
  sta pc_type
  sec
  rts

; A row can release loose halves and intact or split upright pairs. Plan
; all their destinations before checking for a new line. The text
; buffer is idle until composition. Keep both playfields read-only.
pc_from = pc_buf
pc_dest = pc_buf+8
pc_shift = pc_buf+16
pc_chain:
  ldx #7
  lda #$FF
@reset:
  sta pc_from,x
  sta pc_dest,x
  dex
  bpl @reset
  lda pc_left
  sta pc_scan
@plan:
  ldy pc_scan
  tya
  and #7
  tax
  lda #0
  sta pc_t6                 ; neighbor offset for a bridge over the cut
  ; Loose halves and upright pairs move with the base of the stack.
@above:
  tya
  cmp #8
  bcc @down
  sbc #8
  tay
  lda (ptr),y
  beq @down
  cmp #$30
  bcc @single
  ; A flat pair directly on the cut falls only if both ends are
  ; released. Stop both ends at the first support in either column.
  lda pc_from,x
  bpl @down
  lda (ptr),y
  cmp #$40
  lda pc_scan
  bcs @left
  cmp pc_left
  beq @next
  dec pc_t6
  bne @move
@left:
  cmp pc_right
  beq @next
  inc pc_t6
  bne @move
@single:
  and #4
  bne @down
@move:
  tya
  sta pc_from,x
  bpl @above                ; board index 0..127
@down:
  lda pc_from,x
  bmi @next                  ; no moving cells above this cut
  lda pc_scan
@fall:
  sta pc_dest,x
  cmp #120
  bcs @distance
  adc #8
  tay
  lda (ptr),y
  bne @distance
  tya
  pha
  adc pc_t6                  ; adding eight above left carry clear
  tay
  lda (ptr),y
  tay
  pla
  cpy #0
  beq @fall
@distance:
  ; The lowest moving half started one row above the cut.
  lda pc_dest,x
  sec
  sbc pc_scan
  adc #7                     ; subtraction always set carry
  sta pc_shift,x
@next:
  lda pc_scan
  cmp pc_right
  beq @scan
  inc pc_scan
  jmp @plan
@scan:
  ldx #7
pc_next_stack:
  lda pc_dest,x
  bmi pc_advance_stack
pc_check_landing:
  sta pc_fp
  sec
  sbc pc_shift,x
  bcc pc_advance_stack
  cmp pc_from,x
  bcc pc_advance_stack
  dec pc_budget
  bpl :+
  inx
  stx pc_resume
  rts
:
  tay
  lda (ptr),y
  and #3
  sta pc_fc
  stx pc_scan
  ; Scan two opposite directions per axis. Stop on the third
  ; matching neighbor, or at the edge before a row can wrap.
  ldx #3
@axis:
  lda #3
  sta pc_cnt
@side:
  stx pc_org
  ldy pc_fp
@step:
  tya
  and pc_axis_mask,x
  cmp pc_axis_edge,x
  beq @stop
  tya
  clc
  adc pc_axis_delta,x
  tay
  jsr pc_after
  ldx pc_org
  cmp pc_fc
  bne @stop
  dec pc_cnt
  bne @step
  lda #5
  sta pc_type
  jmp pc_combo_commit
@stop:
  dex
  bmi @done
  txa
  lsr
  bcs @axis
  bcc @side
@done:
  ldx pc_scan
  lda pc_fp
  sec
  sbc #8
  bcs pc_check_landing
pc_advance_stack:
  dex
  bpl pc_next_stack
  jmp pc_combo_commit
pc_axis_mask:  .byte 7,7,$78,$78
pc_axis_edge:  .byte 0,7,0,120
pc_axis_delta: .byte <(-1),1,<(-8),8

; Y = projected cell. Read a moving stack at its old coordinates,
; preserving Y so the next neighbor is still relative to the landing.
pc_after:
  tya
  and #7
  tax
  tya
  cmp pc_from,x
  bcc @fixed
  cmp pc_dest,x
  beq :+
  bcs @normal
:
  sec
  sbc pc_shift,x
  bcc @empty
  cmp pc_from,x
  bcc @empty
  sty pc_t7
  tay
  lda (ptr),y
  ldy pc_t7
  and #3
  rts
@fixed:
  cpy pc_left
  bcc @normal
  cpy pc_right
  beq @empty
  bcc @empty
@normal:
  lda (ptr),y
  and #3
  rts
@empty:
  lda #0
  rts

; ---- stage 4: verdict
pc_verdict:
  lda #0
  sta pc_meter_stage
  lda pc_rec+F_TOTAL
  clc
  adc pc_rec+F_DANGER
  sta pc_bur
  lda pc_rec+16+F_TOTAL
  clc
  adc pc_rec+16+F_DANGER
  sta pc_bur+1
  lda #0
  sta pc_line
  lda #5
  sta pc_state
  rts

; The solo play HUD ends with a nine-tile objective readout. The
; chart types into hudbuf[0..5], leaving that frozen row intact.
pc_case:
  cmp #6
  bne @goal
  ldx exp_puz_idx
  inx
  stx pc_a
  lda #S_CASE
  cpx #10
  bcs :+
  lda #S_CASE_SMALL
:
  jsr pc_emit
  jmp pc_status
@goal:
  cmp #7
  bne :+
  ldx #CASE_CHART_VECTOR
  jsr bank_call
  jmp pc_composed
:
  ldx #0                   ; every case requires clearing all germs
  cmp #8
  beq @emit
  ldx exp_obj_param
  stx pc_a
  ldx exp_obj_type
@emit:
  lda @rules,x
  jmp pc_emit_done
@rules:
  .byte S_GERMS,S_WAVES,S_LINES,S_NECK,S_BOTTLE,S_ATTACK
  .byte 0,S_RELAY,0,S_PULSE,S_HOLD

pc_status:
  lda exp_obj_type
  beq @done
  ldy #0
@status:
  lda hudbuf+42,y
  jsr pc_putc
  iny
  cpy #9
  bcc @status
@done:
  jmp pc_composed

; ---- stage 5: compose one line
; Lines: 0 headline, 1 detail, 2-5 P1, 6-9 P2, case or coach, 10 advice, 11 drill goal
pc_compose:
  lda #0
  sta pc_len
  lda pc_line
  cmp #11
  bcc @ok
  bne @done
  lda exp_mode
  cmp #EXP_TRAINING
  bne @done
  lda #S_DRILL_GOAL
  jsr pc_emit
  ldx exp_lesson
  jsr trn_show_obj
  jmp pc_composed
@done:
  jmp pc_finish
@ok:
  cmp #2
  bcs @nothead
  jmp pc_head
@nothead:
  cmp #10
  bcc @body
  jmp pc_advice
@body:
  cmp #6
  bcc @player
  ldx exp_mode
  cpx #EXP_PUZZLE
  bne :+
  jmp pc_case
:
  cpx #EXP_TRAINING
  bne @player
  ; The second bottle's four rows fit the lesson name and three tips.
  ldx exp_lesson
  cmp #6
  bne @tip
  jsr trn_show_name
  ; Save the next tip before touching Y. Keep the last nine tiles
  ; beside the title for the same progress readout as the bottle.
  jsr trn_next_text
  lda exp_obj_type
  beq pc_status
@pad:
  lda pc_len
  cmp #PC_WIDTH-9
  bcs pc_status
  lda #' '
  jsr pc_putc
  bcc @pad
@tip:
  jsr b1_puts
  jsr trn_next_text
  jmp pc_composed
@player:
  sec
  sbc #2
  pha
  lsr a
  lsr a
  sta pc_who               ; 0 or 1
  jsr pc_set_base
  tax
  pla
  and #3
  beq @counts
  cmp #1
  beq @color
  ldy pc_who
  pha
  lda pc_motion,y
  beq @settled
  pla
  cmp #2
  bne @lines
  lda pc_motion,y
  jmp pc_emit_done
@lines:
  lda P1::lines
  cpy #0
  beq :+
  lda P2::lines
:
  cmp #0
  bne :+
  jmp pc_composed
:
  sta pc_a
  lda #S_DROP_LINES
  jmp pc_emit_done
@settled:
  pla
  cmp #2
  bne :+
  jmp @column
:
  jmp pc_combo_text

@counts:
  lda pc_rec+F_C,x
  sta pc_a
  lda pc_rec+F_C+1,x
  sta pc_b
  lda #S_COUNTS
  jsr pc_emit
  ldx pc_base
  lda pc_rec+F_C+2,x
  jsr pc_num
  jmp pc_composed

@color:
  lda pc_rec+F_TOTAL,x
  bne @some
  lda #S_NOVIRUS
  jmp pc_emit_done
@some:
  ; Compare the actual count against the minimum before resetting
  ; the tie flag for a new maximum. X walks the player's three totals.
  lda #$FF
  sta pc_b                 ; minimum
  lda #0
  sta pc_a                 ; maximum
  sta pc_t1                ; number of colours present
  ldy #1
@cl:
  lda pc_rec+F_C,x
  cmp pc_b
  bcs :+
  sta pc_b
  sty pc_t0                ; least common colour
:
  cmp #0
  beq @next_color
  inc pc_t1
  cmp pc_a
  bcc @next_color
  beq @tie
  sta pc_a
  sty pc_c
  lda #0
  beq @flag
@tie:
  lda #1
@flag:
  sta pc_t2                ; tie for maximum
@next_color:
  inx
  iny
  cpy #4
  bne @cl

  lda pc_t1
  cmp #1
  bne @multi
  lda #S_ALLONE
  jmp pc_emit_done
@multi:
  ; dominant: strictly most common and at least twice the least common + 1
  lda pc_t2
  bne @short
  lda pc_a
  cmp #3
  bcc @short
  lda pc_b
  asl a
  cmp pc_a
  bcs @short
  lda #S_HEAVY
  jmp pc_emit_done
@short:
  lda pc_b
  bne @balanced
  lda pc_t0
  sta pc_c
  lda #S_SHORT
  jmp pc_emit_done
@balanced:
  lda pc_t2
  bne @even
  lda #S_MOSTLY
  jmp pc_emit_done
@even:
  lda #S_BALANCED
  jmp pc_emit_done

@column:
  lda pc_rec+F_WCOL,x
  clc
  adc #1
  sta pc_a
  lda pc_rec+F_WTYPE,x
  beq @stable
  cmp #1
  beq @buried
  pha
  lda pc_rec+F_WHEIGHT,x
  sta pc_b
  pla
  clc
  adc #S_BURIED-1
  jmp pc_emit_done
@buried:
  lda pc_rec+F_WDEPTH,x
  sta pc_b
  lda #S_BURIED
  jmp pc_emit_done
@stable:
  lda pc_rec+F_MAXH,x
  sta pc_a
  beq @emptycol
  lda #S_STABLE
  jmp pc_emit_done
@emptycol:
  lda #S_EMPTY
  jmp pc_emit_done

; No drop suggestion between lock and evaluation, or during
; the final volley. A remaining chain or volley can still decide the goal.
; Carry set while awaiting the result. Otherwise A is the current
; objective (zero in solo and VS) and Y the next preset drop.
pc_turn:
  clc
  lda exp_mode
  beq @done
  lda pc_rec+F_TOTAL
  beq @last
  ldy exp_caps_used
  cpy P1::locked
  bcc @last
  cpy exp_caps_par
  bcs @done
  iny
  lda exp_obj_type
@done:
  rts
@last:
  sec
  rts

pc_combo_text:
  lda pc_rec+F_CC,x
  sta pc_c
  lda pc_rec+F_CCOL,x
  and #7
  clc
  adc #1
  sta pc_a
  jsr pc_turn
  bcc :+
  lda P1::locked
  sta pc_a
  lda #S_SETTLING
  bne pc_emit_done
:
  cmp #OBJ_HOLD
  bne @normal
  cpy exp_caps_par
  bcs @normal
  lda pc_rec+F_COMBO,x
  cmp #2
  bcc @normal
  lda #S_AVOID
  bne pc_emit_done
@normal:
  ; Two-column cues also name the adjacent column. Single-column
  ; cues ignore pc_b. Ranks $7D..$81 have distinct cue strings.
  ldy pc_a
  iny
  sty pc_b
  lda pc_rec+F_CCOL,x
  bpl :+
  lda #S_PARALLEL
  bne pc_emit_done
:
  lda pc_rec+F_COMBO,x
  cmp #PC_TUCK_FLAT
  bcc @pattern
  cmp #$82
  bcs @pattern
  tay
  lda @cue-PC_TUCK_FLAT,y
  bne pc_emit_done
@cue:
  .byte S_TUCK_FLAT, S_TUCK_PAIR, S_TUCK, S_FLAT_PAIR, S_UP_PAIR
  .assert *-@cue = $82-PC_TUCK_FLAT, error, "chart cue count"
@pattern:
  and #$7F
  clc
  adc #S_NOCOMBO
pc_emit_done:
  jsr pc_emit
  jmp pc_composed

pc_head:
  lda pc_line
  bne :+
  lda pc_motion
  ora pc_motion+1
  beq :+
  lda #S_MOVING
  jmp pc_emit_done
:
  lda vs_mode
  bne @vs
  jmp pc_head_1p
@vs:
  lda pc_bur
  cmp pc_bur+1
  bne @unequal
  lda pc_line
  bne @detail
  lda #S_EVEN
  jmp pc_emit_done
@unequal:
  ldy #0
  bcc @lead                ; bur0 < bur1 -> P1
  iny
@lead:
  sty pc_who
  tya
  asl a
  asl a
  asl a
  asl a
  tax                      ; leader base
  tya
  eor #1
  asl a
  asl a
  asl a
  asl a
  tay                      ; trailer base
  lda pc_line
  bne @detail
  lda pc_rec+F_TOTAL,y
  sec
  sbc pc_rec+F_TOTAL,x
  sta pc_a
  beq @boardlead
  bcc @boardlead
  lda pc_rec+F_TOTAL,x
  cmp #4
  bcs @leads
  sta pc_a
  lda #S_CLOSING
  jmp pc_emit_done
@leads:
  lda #S_LEADS
  jmp pc_emit_done
@boardlead:
  lda #S_BOARDS
  jmp pc_emit_done

@detail:
  ; Report the larger incoming batch. With no junk pending, rank
  ; pressure by the same column warnings as the advice below.
  ldx #0
  lda gq_n
  cmp gq_n+1
  bcs :+
  inx
  lda gq_n+1
:
  cmp #0
  bne @garb
  ldx #F_WSCORE
  jsr pc_stronger
  lda pc_rec+F_DANGER,y
  cmp #12
  bcs @press
  lda pc_rec+F_TOTAL
  sta pc_a
  lda pc_rec+16+F_TOTAL
  sta pc_b
  lda #S_VSCOUNT
  jmp pc_emit_done
@press:
  lda #S_PRESSURE
  jmp pc_emit_done
@garb:
  sta pc_a
  stx pc_who
  lda #S_GARBAGE
  jmp pc_emit_done

; X = field. Return the larger value in A, its bottle in pc_who,
; and its record offset in Y. On ties prefer P1. Chart entry zeroes
; the unused record in solo play.
pc_stronger:
  ldy #0
  sty pc_who
  lda pc_rec,x
  cmp pc_rec+16,x
  bcs :+
  lda pc_rec+16,x
  inc pc_who
  ldy #16
:
  rts

pc_head_1p:
  lda pc_line
  beq @h
  lda pc_rec+F_TOTAL
  sta pc_a
  lda #S_1PDETAIL
  jsr pc_emit
  ; locked is only the units digit. speedups counts completed groups
  ; of ten until the cap, after which the exact total isn't retained.
  lda P1::speedups
  beq @units
  cmp #49
  bcc :+
  lda #S_CAPPED
  jmp pc_emit_done
:
  jsr pc_num
@units:
  lda P1::locked
  jsr pc_num
  lda exp_mode
  beq @done
  lda #'/'
  jsr pc_putc
  lda exp_caps_par
  jsr pc_num
@done:
  jmp pc_composed
@h:
  lda pc_rec+F_TOTAL
  sta pc_a
  bne @alive
  lda exp_mode
  beq :+
  lda #S_PENDING
  bne :++
:
  lda #S_ALLCLEAR
:
  jmp pc_emit_done
@alive:
  lda pc_rec+F_NECK
  cmp #2
  bne @n1
  lda #S_CODEBLUE
  jmp pc_emit_done
@n1:
  lda pc_rec+F_DANGER
  cmp #12
  bcc @n2
  lda #S_DANGER
  jmp pc_emit_done
@n2:
  lda pc_a
  cmp #4
  bcs @n3
  lda #S_ALMOST
  jmp pc_emit_done
@n3:
  lda pc_rec+F_CAPS
  bne @n4
  lda #S_CLEAN
  jmp pc_emit_done
@n4:
  lda #S_OK
  jmp pc_emit_done

pc_advice:
  lda pc_motion
  ora pc_motion+1
  bne @resume
  jsr pc_turn
  bcc :+
@resume:
  lda #S_RESUME
  jmp pc_emit_done
:
  cmp #OBJ_PULSE
  bne @hold
  jsr pulse_left
  sta pc_a
  lda #S_NEED
  jmp pc_emit_done
@hold:
  cmp #OBJ_HOLD
  bne @normal
  cpy exp_caps_par
  lda exp_caps_par
  sta pc_a
  lda #S_WAIT
  bcc :+
  lda #S_FINISH
:
  jmp pc_emit_done
@normal:
  ; A blocked neck outranks every open neck. Among open necks
  ; the stack closest to spawn has the highest warning score.
  ldx #F_WSCORE
  jsr pc_stronger
  lda pc_rec+F_NECK,y
  beq @combo
  lda #S_ADV_NECK
  jmp pc_emit_done
@combo:
  ldx #F_COMBO
  jsr pc_stronger
  cmp #$85
  beq @chain
  cmp #$87
  beq @chain
  cmp #PC_TUCK_FLAT
  bcs @clear
  cmp #2
  bcc :+
  lda #S_ADV_LATER
  jmp pc_emit_done
:
  lda #S_ADV_BUILD
  jmp pc_emit_done
@chain:
  lda #S_ADV_CHAIN
  jmp pc_emit_done
@clear:
  lda #S_ADV_CLEAR
  jmp pc_emit_done

pc_composed:
  ; pad lines that overwrite the initial "analyzing" text
  lda pc_line
  bne @nopad
@pad:
  lda pc_len
  cmp #PC_WIDTH
  bcs @nopad
  lda #' '
  jsr pc_putc
  jmp @pad
@nopad:
  lda #0
  sta pc_pos
  lda #6
  sta pc_state
  rts

pc_finish:
  lda #7
  sta pc_state
  rts

; ---- stage 6: reveal two characters per frame through the NMI HUD queue
pc_typewrite:
  lda pc_pos
  cmp pc_len
  bcc @write
  ; line complete
  inc pc_line
  lda vs_mode
  bne @next
  lda pc_line
  ldx exp_mode
  cpx #EXP_PUZZLE
  bne @drill
  cmp #9
  bne @next
  lda exp_obj_type
  beq @skip
  bne @next
@drill:
  cpx #EXP_TRAINING
  beq @next
  cmp #6
  bne @next
@skip:
  lda #10                  ; 1P: skip the second bottle
  sta pc_line
@next:
  lda #5
  sta pc_state
  lda #3
  sta pc_delay
  rts
@write:
  ldx pc_line
  lda pc_rows,x
  ldy #2
  jsr pc_location
  clc
  adc pc_pos
  sta hudbuf+2
  stx hudbuf+1
  ldx #0
  ldy pc_pos
@l:
  lda pc_buf,y
  sta hudbuf+3,x
  iny
  inx
  cpy pc_len
  beq @end
  cpx #2
  bne @l
@end:
  sty pc_pos
  stx hudbuf
  lda #0
  sta hudbuf+3,x
  lda #2
  sta nmi_ready
  rts

pc_rows: .byte 5,6, 10,11,12,13, 16,17,18,19, 22,24

; ---- text expansion
pc_emit:                   ; chart IDs follow lesson IDs in the same index
  tax
  jmp trn_show_name

; The decoder needs Y for the next token. All substitutions preserve Y.
pc_token:
  cmp #8
  bcs pc_putc
  cmp #T_WHO
  bne :+
  lda pc_who
  jmp pc_name
:
  cmp #T_COL
  bne :+
  jmp pc_colorname
:
  cmp #T_A
  bne :+
  lda pc_a
  jmp pc_num
:
  cmp #T_B
  bne :+
  lda pc_b
  jmp pc_num
:
  sec
  sbc #T_P1
  jmp pc_name

pc_putc:
  ldx pc_len
  cpx #PC_WIDTH
  bcs @r
  sta pc_buf,x
  inc pc_len
@r:
  rts

pc_colorname:
  ldx pc_c                  ; 1..3 follow P1, P2 and CPU
  inx
  inx
  bne pc_word

pc_name:                    ; A = player
  tax
  beq :+
  lda game_mode
  cmp #1
  bne :+
  inx                       ; P2 is the CPU
:
pc_word:
  tya
  pha
  ldy pc_offsets,x
@next:
  lda pc_words,y
  beq @done
  jsr pc_putc
  iny
  bne @next
@done:
  pla
  tay
  rts

pc_offsets:
  .byte 0, pc_word_p2-pc_words, pc_word_cpu-pc_words
  .byte pc_word_red-pc_words, pc_word_yellow-pc_words, pc_word_blue-pc_words
pc_words:
  .byte "P1",0
pc_word_p2:     .byte "P2",0
pc_word_cpu:    .byte "CPU",0
pc_word_red:    .byte "RED",0
pc_word_yellow: .byte "YELLOW",0
pc_word_blue:   .byte "BLUE",0

pc_num:                    ; A = 0..255, no leading zeroes
  ldx #0
  stx pc_t4                ; printed flag
  ldx #100
  jsr @digit
  ldx #10
  jsr @digit
  ora #'0'
  jmp pc_putc
@digit:
  stx pc_t5
  ldx #'0'
@sub:
  cmp pc_t5
  bcc @out
  sbc pc_t5
  inx
  jmp @sub
@out:
  pha
  cpx #'0'
  bne @print
  lda pc_t4
  beq @skip
@print:
  txa
  jsr pc_putc
  inc pc_t4
@skip:
  pla
  rts

; ------------------------------------------------------------- styled chart
; Pause screen art lives in BG pattern table 1 (see tools/pause_chr.py).
PT_TL = $22
PT_TR = UI_TR
PT_BL = $24
PT_BR = $25
PT_H  = UI_H
PT_V  = $27
PT_ML = $2A
PT_MR = UI_MR
PT_SOLID = $12
PT_BAR_R = $3B
PT_BAR_Y = $3C
PT_BAR_B = $3D
PT_EMPTY = $3F
PT_VIR_R = $5D
PT_VIR_Y = $5F
PT_VIR_B = $60
PT_PILL = $5C

; A = row, Y = column -> X:A = address in nametable $2400.
; Used for both the static frame and incremental NMI uploads.
pc_location:
  sta pc_t7
  lsr a
  lsr a
  lsr a
  ora #$24
  tax
  lda pc_t7
  asl a
  asl a
  asl a
  asl a
  asl a
  sta pc_t7
  tya
  ora pc_t7
  rts

; Each static draw has a nametable address and either a tile or
; an offset from pc_title. Y advances to the following record.
.macro chart_item row, col, value
  .dbyt $2400 + 32*row + col
  .byte value
.endmacro

pc_ask_quit:
  ldy #pc_menu_hint-pc_title
  lda pc_quit_port
  bne @cancel
  ldx #1
  lda padprev
  eor #$FF
  and pad1
  and #BTN_B
  bne @asked
  inx
@asked:
  stx pc_quit_port
  ldy #pc_confirm-pc_title
  bne @write
@cancel:
  lda #0
  sta pc_quit_port
@write:
  lda #24
  sta hudbuf
  lda #$27
  sta hudbuf+1
  lda #$64                   ; row 27, column 4
  sta hudbuf+2
  ldx #0
@copy:
  lda pc_title,y
  sta hudbuf+3,x
  iny
  inx
  cpx #24
  bcc @copy
  ; Only the port that asked can confirm. It can differ from the
  ; one that paused, even in a single-player game.
  lda pc_quit_port
  beq :+
  ora #'0'
  sta hudbuf+4
:
  lda #0
  sta hudbuf+27
  lda #2
  sta nmi_ready
  rts

pc_reset_hint:
  lda #1
  bne pc_chart_entry
pc_draw_static:
  lda #0
pc_chart_entry:
  beq :+
  ldy #@quit-@items
  jmp @label
:
  ; The blank tile fill has already advanced the PPU to $27C0.
  ldy #0
@attributes:
  ldx pc_attr,y
  lda pc_attr+1,y
  jsr @fill
  iny
  iny
  cpy #pc_attr_end-pc_attr
  bcc @attributes
  ldy #0
  ; The horizontal tees must replace both vertical rails at every divider.
  lda #$84                    ; vertical increment for both sides
  sta PPUCTRL
@rail:
  jsr @position
  ldx #26
  jsr @fill
  cpy #@banner-@items
  bcc @rail
  lda #$80
  sta PPUCTRL
@band:
  jsr @position
  jsr @wide
  cpy #@borders-@items
  bcc @band

@frame:
  jsr @position
  sta PPUDATA
  lda #PT_H
  jsr @wide
  lda @items,y
  sta PPUDATA
  iny
  cpy #@text-@items
  bcc @frame
@common:
  jsr @label
  cpy #@cpu-@items
  bcc @common
  lda vs_mode
  beq @footer
  lda game_mode
  cmp #1
  beq :+
  ldy #@p2-@items
:
  jsr @label
@footer:
  ldy #@regular-@items
  lda exp_mode
  bne :+
  jsr @label
  jmp @label
:
  ; Row 15 shares the meter palette. Show the queue from the first
  ; unlocked pair through par, never the extra NEXT after the budget.
  ; Do not promise another capsule while a clear or volley resolves.
  lda P1::state
  cmp #ST_FALL
  bne @controls
  ldy #@plan-@items
  jsr @label
  ldx P1::locked
@pair:
  ldy pills+1,x
  lda pill_a,y
  ora #$E4
  sta PPUDATA
  lda pill_b,y
  ora #$E8
  sta PPUDATA
  lda #' '
  sta PPUDATA
  inx
  cpx exp_caps_par
  bcc @pair
@controls:
  ldy #@regular-@items
  jsr @label
  ldy #@preset-@items
@label:
  jsr @position
  tax
@copy:
  lda pc_title,x
  beq @done
  sta PPUDATA
  inx
  bne @copy
@done:
  rts

@wide:
  ldx #28
@fill:
  sta PPUDATA
  dex
  bne @fill
  rts

@position:
  lda @items,y
  sta PPUADDR
  lda @items+1,y
  sta PPUADDR
  lda @items+2,y
  iny
  iny
  iny
  rts

@items:
  chart_item 2, 1, PT_V
  chart_item 2, 30, PT_V
@banner:
  chart_item 2, 2, PT_SOLID
  chart_item 3, 2, PT_SOLID
@borders:
  chart_item 1, 1, PT_TL
  .byte PT_TR
  chart_item 28, 1, PT_BL
  .byte PT_BR
  chart_item 8, 1, PT_ML
  .byte PT_MR
  chart_item 20, 1, PT_ML
  .byte PT_MR
  chart_item 25, 1, PT_ML
  .byte PT_MR
@text:
  chart_item 2, 6, 0
  chart_item 4, 3, pc_lbl_vitals-pc_title
  chart_item 14, 3, pc_lbl_p1-pc_title
  chart_item 21, 3, pc_lbl_rx-pc_title
  chart_item 5, 2, pc_analyzing-pc_title
@cpu:
  chart_item 15, 3, pc_lbl_cpu-pc_title
@p2:
  chart_item 15, 3, pc_lbl_p2-pc_title
@regular:
  chart_item 26, 3, pc_footer-pc_title
@quit:
  chart_item 27, 4, pc_menu_hint-pc_title
@plan:
  chart_item 15, 3, pc_plan-pc_title
@preset:
  chart_item 27, 9, pc_list-pc_title

; pause palette (rendering off)
b1_palette_start:
  bit PPUSTATUS
  lda #$3F
  sta PPUADDR
  lda #0
  sta PPUADDR
  tax
  rts
pc_load_pal:
  jsr b1_palette_start
@l:
  lda pc_palette,x
  sta PPUDATA
  inx
  cpx #16
  bne @l
  rts

; ---- virus colour meters, queued through the HUD upload queue
; pc_meter_stage: 0 not yet, 1 P1 queued, 2 done
pc_meter_stage = pc_org      ; analysis-only scratch, free once the chart is drawn
PC_CELLS = 5

pc_meters:
  ldx pc_meter_stage
  beq @row
  lda vs_mode
  beq @done
@row:
  stx pc_who
  txa
  clc
  adc #14
  sta pc_row
  jsr pc_meter_row
@done:
  inc pc_meter_stage
  rts

; stage 3: if the chart shows danger, the VITALS band turns red
pc_danger_attr:
  lda #3
  sta pc_meter_stage
  ldx #0                   ; player 0
  jsr @danger
  bcs @yes
  lda vs_mode
  beq @no
  ldx #16
  jsr @danger
  bcs @yes
@no:
  rts
@yes:
  ldx #11
@queue:
  lda @warning,x
  sta hudbuf,x
  dex
  bpl @queue
  lda #2
  sta nmi_ready
  rts
@warning:
  ; Tint columns 2-29. Both outer rails keep their own palette.
  .byte 8, $27, $C8, $11, 0, 0, 0, 0, 0, 0, $44, 0
; X = record base. Carry set if that bottle is in danger.
@danger:
  lda pc_rec+F_NECK,x
  bne @d
  lda pc_rec+F_DANGER,x
  cmp #12
  bcs @d
  lda pc_rec+F_WTYPE,x
  cmp #2                   ; choked, neck danger, neck blocked
  bcs @d
  clc
  rts
@d:
  sec
  rts

; one meter row: pc_who = player, pc_row = screen row
; layout from column 10: [virus][5 cells] gap [virus][5 cells] gap [virus][5 cells]
pc_meter_row:
  lda pc_who
  jsr pc_set_base
  lda pc_row
  ldy #10
  jsr pc_location
  sta hudbuf+2
  stx hudbuf+1
  ldy #0                   ; output index
  ldx #0                   ; colour 0..2
@colour:
  stx pc_c
  lda pc_icons,x
  sta hudbuf+3,y
  iny
  txa
  clc
  adc pc_base
  tax
  lda pc_rec+F_C,x
  ; One filled cell per germ. The fixed-width loop caps the bar.
  sta pc_t2
  ldx pc_c
  lda #PC_CELLS
  sta pc_t5
@cell:
  lda pc_t2
  beq @empty
  dec pc_t2
  lda pc_bars,x
  bne @put
@empty:
  lda #PT_EMPTY
@put:
  sta hudbuf+3,y
  iny
  dec pc_t5
  bne @cell
  inx
  cpx #3
  beq @end
  lda #' '
  sta hudbuf+3,y
  iny
  jmp @colour
@end:
  sty hudbuf
  lda #0
  sta hudbuf+3,y
  lda #2
  sta nmi_ready
  rts

pc_icons: .byte PT_VIR_R, PT_VIR_Y, PT_VIR_B
pc_bars:  .byte PT_BAR_R, PT_BAR_Y, PT_BAR_B

.segment "BANK1_RO"
; inverted banner font: P A U S E _ - _ W A R D _ R O U N D S
pc_title: .byte $7C,$77,$7F,$7E,$79,$12,$74,$12,$72,$77,$7D,$78,$12,$7D,$7B,$7F,$7A,$78,$7E,0
; bold label font
pc_lbl_vitals: .byte $63,$19,$61,$13,$1A,$1F,0
pc_lbl_p1:     .byte $1D,"1",0
pc_lbl_p2:     .byte $1D,"2",0
pc_lbl_cpu:    .byte $15,$1D,$62,0
pc_lbl_rx:     .byte $1E,$64,0
pc_footer:    .byte PT_PILL,"  START:RESUME  SEL:BOARD",0
pc_menu_hint: .byte "     B: LEAVE           ",0
pc_confirm:   .byte "P1  A:  QUIT    B:  BACK",0
.assert pc_confirm-pc_menu_hint = 25 .and *-pc_confirm = 25, error, "quit row width"
pc_plan:      .byte "PLAN ",0
pc_list:      .byte "B: LIST",0
pc_analyzing: .byte "READING THE CHART...",0
.assert * - pc_title <= 256, error, "chart label offset overflow"
; pause BG palettes: 0 virus colours (meters), 1 white text + cyan frames,
; 2 RX card (white text, green frames), 3 gold banner
pc_palette:
  .byte $0F,$26,$28,$21, $0F,$30,$10,$21, $0F,$30,$1A,$2A, $0F,$27,$38,$28
pc_attr:
  ; Length and attribute for each run, including the final blank band.
  .byte 1,$D5, 6,$F5, 1,$75
  ; Columns 8-29 include the first red icon and its first bar.
  .byte 18,$55, 5,$05, 1,$45
  .byte 8,$55, 1,$99, 6,$AA, 1,$66
  ; The two footer lines align their buttons under START and SEL.
  .byte 1,$55, 1,$D5, 1,$F5, 2,$55, 1,$F5, 10,$55
pc_attr_end:
.segment "BANK1"
