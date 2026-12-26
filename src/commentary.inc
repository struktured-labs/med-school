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
pc_sy    = PC+20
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
F_COMBO  = 9                ; 0 none, 1 pair, 2 horizontal, 3 vertical, 4 cross, 5 chain
F_CC     = 10
F_CCOL   = 11
F_NECK   = 12
F_DANGER = 13
F_CAPS   = 14
F_WHEIGHT= 15

pc_h     = PC+69            ; [8] current player's column heights
pc_buf   = PC+77            ; [28] composed line
PC_USED  = 105
.assert PC_USED <= PC_SIZE, error, "pause commentary scratch overflow"

PC_WIDTH = 28
T_WHO = 1
T_COL = 2
T_A   = 3
T_B   = 4
T_OPP = 5
T_P1  = 6
T_P2  = 7

.export pc_view, pc_state, pc_rec, pc_buf, pc_line, pc_pl, pc_ptr

.segment "CODE"

; ------------------------------------------------------------- enter / leave
pc_start:
  lda #0
  sta PPUCTRL
  bit PPUSTATUS
@w1:
  bit PPUSTATUS
  bpl @w1
  lda #0
  sta PPUMASK

  ; Preserve any board/HUD upload that had not reached the PPU yet.
  lda nmi_ready
  beq @nopend
  and #1
  beq @pendhud
  jsr upload_full_1p_or_vs
@pendhud:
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
  sta nmi_ready
  sta hudbuf

  ldx #PC_SIZE-1
@clr:
  sta PC,x
  dex
  cpx #$FF
  bne @clr

  bit PPUSTATUS
  lda #$24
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
  bne @c1                  ; 768
@c2:
  sta PPUDATA
  inx
  cpx #192
  bne @c2                  ; +192 = 960
  ldx #0
@attr:
  lda #$55
  cpx #8
  bcs @a1
  lda #$FF                 ; rows 0-3: gold
@a1:
  sta PPUDATA
  inx
  cpx #64
  bne @attr

  ; static header, rules and footer
  lda #2
  jsr pc_setaddr0
  ldx #0
@hd:
  lda pc_header,x
  beq @rules
  sta PPUDATA
  inx
  bne @hd
@rules:
  lda #3
  jsr pc_rule
  lda #8
  jsr pc_rule
  lda #25
  jsr pc_rule
  lda #26
  jsr pc_setaddr0
  ldx #0
@ft:
  lda pc_footer,x
  beq @an
  sta PPUDATA
  inx
  bne @ft
@an:
  lda #5
  jsr pc_setaddr0
  ldx #0
@anl:
  lda pc_analyzing,x
  beq @on
  sta PPUDATA
  inx
  bne @anl
@on:
  lda #1
  sta pc_state
  sta pc_view
  bit PPUSTATUS
@w2:
  bit PPUSTATUS
  bpl @w2
  lda #0
  sta PPUSCROLL
  sta PPUSCROLL
  lda #$81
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

; A = row -> PPU address of $2400, column 2
pc_setaddr0:
  sta pc_t7
  lda #0
  sta pc_t6
  lda pc_t7
  asl a
  asl a
  asl a
  asl a
  rol pc_t6
  asl a
  rol pc_t6
  ora #2
  pha
  lda pc_t6
  clc
  adc #$24
  sta PPUADDR
  pla
  sta PPUADDR
  rts

pc_rule:
  jsr pc_setaddr0
  ldx #PC_WIDTH
  lda #'-'
@l:
  sta PPUDATA
  dex
  bne @l
  rts

pc_stop:
  ldx #PC_SIZE-1
  lda #$FF
@l:
  sta PC,x
  dex
  cpx #$FF
  bne @l
  lda #0
  sta hudbuf
  lda #2
  sta pc_view              ; NMI switches back together with the restored frame
  lda pause_nmi
  sta nmi_count
  jmp build_frame

; ------------------------------------------------------------- state machine
; 1 colors, 2 columns (one/frame), 3 combos (one/frame),
; 4 verdict, 5 compose line, 6 typewrite, 7 done
pc_tick:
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
  asl a
  asl a
  asl a
  asl a
  sta pc_base
  lda pc_delay
  beq @run
  dec pc_delay
  jmp @out
@run:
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
  cpy #128
  bne @l
  lda #0
  sta pc_col
  inc pc_state
  rts

; ---- stage 2: column heights, neck and buried viruses
pc_columns:
  ldy pc_col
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
  lda #0
  sta pc_col
  inc pc_state
  rts

; ---- stage 3: one-piece clears, double clears and cascades
pc_combos:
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
  jmp @store
@chain:
  jsr pc_chain
  jmp @store
@cv:
  lda pc_vert
  cmp #3
  bcc @store
  lda #3
  sta pc_type
@store:
  ldx pc_base
  lda pc_type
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
  beq @done
  rts
@done:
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

; A horizontal clear may drop a loose single half sitting above it.
; Report a chain only if that half then completes another line.
pc_chain:
  lda pc_left
  sta pc_scan
@l:
  lda pc_scan
  cmp #8
  bcs @skip668
  jmp @next
@skip668:
  sec
  sbc #8
  tay
  lda (ptr),y
  bne @skip673
  jmp @next
@skip673:
  and #$F4                 ; virus or linked half: skip
  beq @skip675
  jmp @next
@skip675:
  sty pc_org
  lda (ptr),y
  and #3
  sta pc_fc
  lda pc_scan
  sta pc_fp
@fall:
  lda pc_fp
  cmp #120
  bcs @land
  clc
  adc #8
  tay
  jsr pc_after
  bne @land
  sty pc_fp
  jmp @fall
@land:
  lda #1
  sta pc_cnt
  ldy pc_fp
@hl:
  tya
  and #7
  beq @hr0
  dey
  jsr pc_after
  cmp pc_fc
  bne @hr0
  inc pc_cnt
  jmp @hl
@hr0:
  ldy pc_fp
@hr:
  tya
  and #7
  cmp #7
  beq @hd
  iny
  jsr pc_after
  cmp pc_fc
  bne @hd
  inc pc_cnt
  jmp @hr
@hd:
  lda pc_cnt
  cmp #4
  bcs @yes
  lda #1
  sta pc_cnt
  ldy pc_fp
@vu:
  cpy #8
  bcc @vd0
  tya
  sec
  sbc #8
  tay
  jsr pc_after
  cmp pc_fc
  bne @vd0
  inc pc_cnt
  jmp @vu
@vd0:
  ldy pc_fp
@vd:
  cpy #120
  bcs @end
  tya
  clc
  adc #8
  tay
  jsr pc_after
  cmp pc_fc
  bne @end
  inc pc_cnt
  jmp @vd
@end:
  lda pc_cnt
  cmp #4
  bcs @yes
@next:
  lda pc_scan
  cmp pc_right
  beq @no
  inc pc_scan
  jmp @l
@yes:
  lda #5
  sta pc_type
@no:
  rts

; Y = cell -> colour after removing the horizontal run and the falling half.
; Preserves Y. Z flag reflects A.
pc_after:
  cpy pc_org
  beq @empty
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

; ---- stage 5: compose one line
; Lines: 0 headline, 1 detail, 2-5 P1, 6-9 P2 (1P: 6 pace), 10 advice
pc_compose:
  lda #0
  sta pc_len
  lda pc_line
  cmp #11
  bcc @ok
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
  sec
  sbc #2
  pha
  lsr a
  lsr a
  sta pc_who               ; 0 or 1
  asl a
  asl a
  asl a
  asl a
  sta pc_base
  tax
  pla
  and #3
  beq @counts
  cmp #1
  beq @color
  cmp #2
  bne @skip839
  jmp @column
@skip839:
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
  ; find maximum and minimum colours
  lda #1
  sta pc_c
  lda pc_rec+F_C,x
  sta pc_a                 ; max
  sta pc_b                 ; min
  lda #1
  sta pc_t0                ; min colour
  lda #0
  sta pc_t1                ; number of colours present
  sta pc_t2                ; ties for max
  ldy #1
@cl:
  tya
  clc
  adc pc_base
  tax
  lda pc_rec+F_C-1,x
  beq @absent
  inc pc_t1
@absent:
  cmp pc_a
  bcc @notmax
  beq @tie
  sta pc_a
  sty pc_c
  lda #0
  sta pc_t2
  jmp @min
@tie:
  cpy #1
  beq @min
  inc pc_t2
  jmp @min
@notmax:
@min:
  cmp pc_b
  bcs @mn
  sta pc_b
  sty pc_t0
@mn:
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

pc_combo_text:
  lda pc_rec+F_CC,x
  sta pc_c
  lda pc_rec+F_CCOL,x
  clc
  adc #1
  sta pc_a
  lda pc_rec+F_COMBO,x
  clc
  adc #S_NOCOMBO
pc_emit_done:
  jsr pc_emit
  jmp pc_composed

pc_head:
  lda vs_mode
  bne @vs
  jmp pc_head_1p
@vs:
  lda pc_bur
  cmp pc_bur+1
  bne @unequal
  lda pc_line
  bne @detail_even
  lda #S_EVEN
  jmp pc_emit_done
@detail_even:
  lda #0
  sta pc_who
  jmp @detail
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
  ; incoming garbage takes priority, then pressure, then counts
  ldx #0
  lda gq_n
  bne @garb
  inx
  lda gq_n+1
  bne @garb
  lda pc_who
  eor #1
  jsr pc_pressure
  bcs @press
  lda pc_who
  jsr pc_pressure
  bcs @press
  lda pc_rec+F_TOTAL
  sta pc_a
  lda pc_rec+16+F_TOTAL
  sta pc_b
  lda #S_VSCOUNT
  jmp pc_emit_done
@press:
  sta pc_who
  lda #S_PRESSURE
  jmp pc_emit_done
@garb:
  sta pc_a
  stx pc_who
  lda #S_GARBAGE
  jmp pc_emit_done

; A = player; carry set if that player is under pressure. Preserves A.
pc_pressure:
  pha
  asl a
  asl a
  asl a
  asl a
  tax
  lda pc_rec+F_DANGER,x
  cmp #12
  pla
  rts

pc_head_1p:
  lda pc_line
  beq @h
  lda pc_rec+F_TOTAL
  sta pc_a
  lda P1::locked
  sta pc_b
  lda #S_1PDETAIL
  jmp pc_emit_done
@h:
  lda pc_rec+F_TOTAL
  sta pc_a
  bne @alive
  lda #S_ALLCLEAR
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
  ; prioritize neck danger, then the best available clear
  lda #0
  sta pc_who
  lda pc_rec+F_NECK
  bne @neck
  lda vs_mode
  beq @combo
  lda pc_rec+16+F_NECK
  beq @combo
  inc pc_who
@neck:
  lda #S_ADV_NECK
  jmp pc_emit_done
@combo:
  lda pc_rec+F_COMBO
  sta pc_t0
  lda vs_mode
  beq @c1
  lda pc_rec+16+F_COMBO
  cmp pc_t0
  bcc @c1
  beq @c1
  sta pc_t0
  inc pc_who
@c1:
  lda pc_t0
  cmp #5
  beq @chain
  cmp #2
  bcs @clear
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
  cmp #6
  bne @next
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
  ; compute address into hudbuf
  ldy #0
  sty pc_t6
  asl a
  asl a
  asl a
  asl a
  rol pc_t6
  asl a
  rol pc_t6
  clc
  adc #2
  adc pc_pos
  sta hudbuf+2
  lda pc_t6
  adc #$24
  sta hudbuf+1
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

pc_rows: .byte 5,6, 10,11,12,13, 16,17,18,19, 22

; ---- text expansion
pc_emit:                   ; A = string id
  asl a
  tax
  lda pc_strings,x
  sta pc_ptr
  lda pc_strings+1,x
  sta pc_ptr+1
  ldy #0
@l:
  sty pc_sy
  lda (pc_ptr),y
  beq @done
  cmp #8
  bcs @lit
  cmp #T_WHO
  bne @t2
  lda pc_who
  jsr pc_name
  jmp @next
@t2:
  cmp #T_COL
  bne @t3
  jsr pc_colorname
  jmp @next
@t3:
  cmp #T_A
  bne @t4
  lda pc_a
  jsr pc_num
  jmp @next
@t4:
  cmp #T_B
  bne @t5
  lda pc_b
  jsr pc_num
  jmp @next
@t5:
  cmp #T_OPP
  bne @t6
  lda pc_who
  eor #1
  jsr pc_name
  jmp @next
@t6:
  cmp #T_P1
  bne @t7
  lda #0
  jsr pc_name
  jmp @next
@t7:
  lda #1
  jsr pc_name
  jmp @next
@lit:
  jsr pc_putc
@next:
  ldy pc_sy
  iny
  jmp @l
@done:
  rts

pc_putc:
  ldx pc_len
  cpx #PC_WIDTH
  bcs @r
  sta pc_buf,x
  inc pc_len
@r:
  rts

pc_name:                   ; A = player
  tax
  bne @second
  lda #'P'
  jsr pc_putc
  lda #'1'
  jmp pc_putc
@second:
  lda game_mode
  cmp #1
  beq @cpu
  lda #'P'
  jsr pc_putc
  lda #'2'
  jmp pc_putc
@cpu:
  lda #'C'
  jsr pc_putc
  lda #'P'
  jsr pc_putc
  lda #'U'
  jmp pc_putc

pc_colorname:
  lda pc_c
  sec
  sbc #1
  asl a
  asl a
  asl a                    ; 8 bytes per name
  tax
@l:
  lda pc_cnames,x
  beq @r
  txa
  pha
  lda pc_cnames,x
  jsr pc_putc
  pla
  tax
  inx
  jmp @l
@r:
  rts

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

pc_cnames:
  .byte "RED",0,0,0,0,0
  .byte "YELLOW",0,0
  .byte "BLUE",0,0,0,0

pc_header:    .byte "PAUSE - WARD ROUNDS",0
pc_footer:    .byte "START: RESUME GAME",0
pc_analyzing: .byte "READING THE CHART...",0

.segment "RODATA"
S_COUNTS = 0
S_NOVIRUS = 1
S_ALLONE = 2
S_HEAVY = 3
S_SHORT = 4
S_MOSTLY = 5
S_BALANCED = 6
S_BURIED = 7
S_CHOKED = 8
S_NECKD = 9
S_NECKB = 10
S_STABLE = 11
S_EMPTY = 12
S_NOCOMBO = 13
S_PAIR = 14
S_HOR = 15
S_VER = 16
S_CROSS = 17
S_CHAIN = 18
S_EVEN = 19
S_CLOSING = 20
S_LEADS = 21
S_BOARDS = 22
S_VSCOUNT = 23
S_PRESSURE = 24
S_GARBAGE = 25
S_1PDETAIL = 26
S_ALLCLEAR = 27
S_CODEBLUE = 28
S_DANGER = 29
S_ALMOST = 30
S_CLEAN = 31
S_OK = 32
S_ADV_NECK = 33
S_ADV_CHAIN = 34
S_ADV_CLEAR = 35
S_ADV_BUILD = 36
pc_strings:
  .word pcstr_COUNTS
  .word pcstr_NOVIRUS
  .word pcstr_ALLONE
  .word pcstr_HEAVY
  .word pcstr_SHORT
  .word pcstr_MOSTLY
  .word pcstr_BALANCED
  .word pcstr_BURIED
  .word pcstr_CHOKED
  .word pcstr_NECKD
  .word pcstr_NECKB
  .word pcstr_STABLE
  .word pcstr_EMPTY
  .word pcstr_NOCOMBO
  .word pcstr_PAIR
  .word pcstr_HOR
  .word pcstr_VER
  .word pcstr_CROSS
  .word pcstr_CHAIN
  .word pcstr_EVEN
  .word pcstr_CLOSING
  .word pcstr_LEADS
  .word pcstr_BOARDS
  .word pcstr_VSCOUNT
  .word pcstr_PRESSURE
  .word pcstr_GARBAGE
  .word pcstr_1PDETAIL
  .word pcstr_ALLCLEAR
  .word pcstr_CODEBLUE
  .word pcstr_DANGER
  .word pcstr_ALMOST
  .word pcstr_CLEAN
  .word pcstr_OK
  .word pcstr_ADV_NECK
  .word pcstr_ADV_CHAIN
  .word pcstr_ADV_CLEAR
  .word pcstr_ADV_BUILD
pcstr_COUNTS: .byte T_WHO, "  R:", T_A, "  Y:", T_B, "  B:", 0
pcstr_NOVIRUS: .byte "NO VIRUSES LEFT - NICE WORK", 0
pcstr_ALLONE: .byte "ALL ", T_COL, " LEFT (", T_A, ")", 0
pcstr_HEAVY: .byte T_COL, " HEAVY (", T_A, ")", 0
pcstr_SHORT: .byte T_COL, " SHORTAGE", 0
pcstr_MOSTLY: .byte T_COL, " LEADS THE VIRUS COUNT", 0
pcstr_BALANCED: .byte "VIRUS COLORS ARE BALANCED", 0
pcstr_BURIED: .byte "COL ", T_A, " BURIED: ", T_B, " ROWS ABOVE", 0
pcstr_CHOKED: .byte "COL ", T_A, " CHOKED - HEIGHT ", T_B, 0
pcstr_NECKD: .byte "NECK DANGER: COL ", T_A, 0
pcstr_NECKB: .byte "NECK BLOCKED: COL ", T_A, "!", 0
pcstr_STABLE: .byte "COLUMNS STABLE - TOP ", T_A, 0
pcstr_EMPTY: .byte "EMPTY BOTTLE - CLEAN SLATE", 0
pcstr_NOCOMBO: .byte "NO CLEAR SETUP - BUILD PAIRS", 0
pcstr_PAIR: .byte T_COL, " PAIR AT COL ", T_A, 0
pcstr_HOR: .byte T_COL, " 3-ROW: DROP IN COL ", T_A, 0
pcstr_VER: .byte T_COL, " 3-STACK: COL ", T_A, 0
pcstr_CROSS: .byte T_COL, " DOUBLE CLEAR: COL ", T_A, 0
pcstr_CHAIN: .byte "CHAIN: ", T_COL, " INTO COL ", T_A, 0
pcstr_EVEN: .byte "DEAD EVEN - ANYONE CAN WIN", 0
pcstr_CLOSING: .byte T_WHO, " CLOSING IN - ", T_A, " LEFT", 0
pcstr_LEADS: .byte T_WHO, " LEADS BY ", T_A, 0
pcstr_BOARDS: .byte T_WHO, " IN FRONT - SAFER BOTTLE", 0
pcstr_VSCOUNT: .byte "VIRUSES: ", T_P1, " ", T_A, " / ", T_P2, " ", T_B, 0
pcstr_PRESSURE: .byte T_WHO, " UNDER PRESSURE!", 0
pcstr_GARBAGE: .byte T_WHO, ": ", T_A, " GARBAGE INCOMING", 0
pcstr_1PDETAIL: .byte "VIRUSES: ", T_A, "   DROPS: ", T_B, 0
pcstr_ALLCLEAR: .byte "ALL CLEAR - PATIENT CURED", 0
pcstr_CODEBLUE: .byte "CODE BLUE! NECK BLOCKED", 0
pcstr_DANGER: .byte "DANGER HIGH - CUT THE STACK", 0
pcstr_ALMOST: .byte "ALMOST CLEAR - ", T_A, " TO GO", 0
pcstr_CLEAN: .byte "CLEAN BOARD - NO CAPSULES", 0
pcstr_OK: .byte "STABLE VITALS - KEEP GOING", 0
pcstr_ADV_NECK: .byte "RX: ", T_WHO, " MUST CLEAR THE NECK", 0
pcstr_ADV_CHAIN: .byte "RX: ", T_WHO, " CAN TRIGGER A CHAIN", 0
pcstr_ADV_CLEAR: .byte "RX: ", T_WHO, " HAS A CLEAR READY", 0
pcstr_ADV_BUILD: .byte "RX: GROUP MATCHING COLORS", 0
.segment "CODE"
