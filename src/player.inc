; =====================================================================
;  Per-player game logic. Included twice: .scope P1 (PNUM=0) / P2 (PNUM=1).
;  Before inclusion the scope defines PNUM, board, mask, tilebuf, WIN.
;  Every handler consumes `btn` (this frame's buttons) and the shared
;  global frame counter `gframe`.
; =====================================================================
.segment "ZEROPAGE"
state:  .res 1
btn:    .res 1
prev:   .res 1
new:    .res 1
dbg_inp: .res 1
px: .res 1
py: .res 1
po: .res 1
pcnt: .res 1
pdas: .res 1
cur_id: .res 1
nxt_id: .res 1
pidx: .res 1
throw_t: .res 1     ; frames left of the throw into the bottle
cur_a: .res 1
cur_b: .res 1
level: .res 1
speed: .res 1
speedups: .res 1
locked: .res 1
vcount: .res 1
chain_v: .res 1
score: .res 3
timer: .res 1
lines: .res 1
from_lock: .res 1
fall_snd: .res 1    ; 1 = play the falling sound on the next gravity pass that moves
gcol: .res 4
cpu: .res 1
ai_have: .res 1
ai_o: .res 1
ai_col: .res 1      ; column steered to now
ai_fin: .res 1      ; final column (tuck target)
ai_trig: .res 1     ; tuck trigger row ($FF none)
junk_warning: .res 1 ; bit 7 settling, bits 2-4 delivered count, bit 1 mascot, bits 0/5 left/right neck
ai_ty: .res 1       ; target row of the plan
ai_ok: .res 1       ; 1 = row plan valid
ai_lc: .res 1       ; last adopted live copro column ($FF none)
ai_lo: .res 1       ; last adopted live copro o4
wins: .res 1
avatar: .res 1
; CPU personality knobs (setup_cpu: pers_tab[avatar] then the difficulty layer)
k_wr: .res 1        ; eval: points per landing row (depth)
k_wm: .res 1        ; eval: per same-colour cell in the column run below
k_wg: .res 1        ; eval: extra per germ (virus) cell matched
k_wc: .res 1        ; eval: completing a 4-run (clear)
k_tp: .res 1        ; eval: rows from the top that count as danger (-24)
k_nz: .res 1        ; eval: seeded noise mask added to each score
k_pace: .res 1      ; min idle frames between move/rotate presses
k_react: .res 1     ; reaction: extra frames before the first input (from the spawn, on top of HUM_REACT)
k_soft: .res 1      ; 0 never soft-drop, 1 always when aligned, 2 coin-flip per capsule
k_tuck: .res 1      ; 1 = execute copro tucks
k_mist: .res 1      ; per-capsule deliberate-mistake chance (/256)
k_live: .res 1      ; 1 = soft-drop on the copro's live (pre-DONE) answer (risky)
k_alt: .res 1       ; per-capsule chance (/256) to use the built-in pick instead of the copro
crng: .res 1        ; per-player CPU RNG (separate from the game LFSR: no gameplay effect)
pace_t: .res 1
react_t: .res 1
pflags: .res 1      ; this capsule: bit0 soft-drop ok, bit1 use built-in, bit2 mistake
mist_n: .res 2
k_sdt: .res 1       ; human-style tucks. bit0: soft-drop to just above the tuck row, release DOWN, then tuck.
                    ; bit2: latency-aware (live-answer soft drop stays above the stack; late tucks fall back to straight)

.segment "BANK0"

; Both copies reserve the same block of zero page in the same order.
PLAYER_OFFSET = state - ::P1::state
.assert k_sdt - ::P1::k_sdt = PLAYER_OFFSET, error, "player field layout"

; ------------------------------------------------------------- setup
; clear board, place viruses for `level` (shared LFSR), reset play state
new_round:
.if PNUM = 0
  ; Every preset entry, including SELECT during play, starts a fresh
  ; solo attempt. The preset loader clears the board and supplies tiles.
  lda exp_mode
  beq @normal
  jsr preset_solo
  jmp @score
@normal:
.endif
  ldx #0
  txa
@cb: sta board,x
  sta mask,x
  inx
  bpl @cb
  ; Both boards start at page boundaries. ptr is free until draw_nt.
  .assert <board = 0, error, "placement requires a page-aligned board"
  sta ptr                   ; A is still zero from clearing both buffers
  lda #>board
  sta ptr+1
  lda level
  jsr ::P1::place_viruses
  sta vcount
  lda #0
.if PNUM = 0
  ; start_match zeros the solo score once. Carry it across later levels.
  ldx vs_mode
  beq @round
.endif
@score:
  sta score
  sta score+1
  sta score+2
@round:
  ; A retry or the other player winning can interrupt a throw or fall.
  sta throw_t
  sta HOLDN
  sta whole_board+PNUM
  sta speedups
  sta speed_notice
  sta locked
  sta chain_v
  sta pcnt
  sta pdas
  sta dbg_inp
  sta timer
  sta prev
  sta btn
  sta lines
  sta from_lock
  sta ai_have
  sta junk_warning
  lda #ST_SPAWN
  sta state
  lda #1
  sta pidx
  ldx #1
  lda pills,x
  sta cur_id
  sta nxt_id                 ; before the first spawn, NEXT is the opening pair
  ldx #PNUM
  lda #0
  sta gq_n,x
.if PNUM = 0
  lda exp_mode
  beq :+
  rts
:
.endif
  jmp build_tiles

; ------------------------------------------------------------- virus placement
.if PNUM = 0
; One placement routine serves both players. All working variables
; are shared scratch. Input A is the level, output A the germ count.
runs:
  lda #1
  sta tmp2
  sta tmp3
  ldx lx
@hl: dex
  bmi @hr0
  jsr cell_at_ly_x
  and #3
  cmp vcolor
  bne @hr0
  inc tmp2
  jmp @hl
@hr0:
  ldx lx
@hr: inx
  cpx #8
  bcs @v0
  jsr cell_at_ly_x
  and #3
  cmp vcolor
  bne @v0
  inc tmp2
  jmp @hr
@v0:
  lda ly
  sta tmp4
@vu: dec tmp4
  bmi @vd0
  jsr cell_at_t4_lx
  and #3
  cmp vcolor
  bne @vd0
  inc tmp3
  jmp @vu
@vd0:
  lda ly
  sta tmp4
@vd: inc tmp4
  lda tmp4
  cmp #16
  bcs @done
  jsr cell_at_t4_lx
  and #3
  cmp vcolor
  bne @done
  inc tmp3
  jmp @vd
@done:
  rts

cell_at_ly_x:
  stx tmp1
  lda ly
  asl a
  asl a
  asl a
  ora tmp1
  tay
  lda (ptr),y
  rts
cell_at_t4_lx:
  lda tmp4
  asl a
  asl a
  asl a
  ora lx
  tay
  lda (ptr),y
  rts

place_viruses:
  ; Cap before multiplying. Level 63 would wrap 4 * 64 to zero.
  cmp #20
  bcc :+
  lda #20
:
  asl a
  asl a
  adc #4                    ; carry clear for levels 0..20
  sta count
  clc
  adc #7
  lsr a
  lsr a
  lsr a
  sta tmp0
  lda #16
  sec
  sbc tmp0
  cmp #7
  bcc @vt
  lda #6
@vt:
  ; The column is the low three bits of the next RNG byte.
  ; A right shift puts bits 1..3 of the row sample there, so
  ; precompute both coordinates together. Rendering is off and
  ; draw_nt reuses and clears this scratch page before play.
  asl
  asl
  asl
  sta vtop                    ; first eligible row offset
  sta tmp0
  ldx #0
@positions:
  txa
  lsr
  and #7
  ora tmp0
  sta oam,x
  lda tmp0
  clc
  adc #8
  bpl :+
  lda vtop
:
  sta tmp0
  inx
  bne @positions
  lda #0
  sta max_att
  sta max_att+1
  sta thresh
  sta thresh+1
  sta attempts
  sta attempts+1
  sta placed
  ldx count
@mul:
  clc
  lda max_att
  adc #200
  sta max_att
  bcc @m1
  inc max_att+1
@m1: clc
  lda thresh
  adc #140
  sta thresh
  bcc @m2
  inc thresh+1
@m2: dex
  bne @mul
@loop:
  lda attempts
  cmp max_att
  bne @go
  lda attempts+1
  cmp max_att+1
  bne @go
  lda placed
  rts
@go:
  inc attempts
  bne @ai
  inc attempts+1
@ai:
  ; Advance both samples even for occupied cells. Late in a
  ; full bottle thousands of attempts can take this path.
  advance_rng
  ldx s0
  advance_rng
  ldy oam,x
  lda (ptr),y
  bne @loop
  sty cellidx
  tya
  and #7
  sta lx
  tya
  lsr
  lsr
  lsr
  sta ly
  lda #3
  sta tmp5
  jsr rng_step
  jsr mod_a
  clc
  adc #1
  sta vcolor
  jsr runs
  lda tmp2
  cmp #3
  bcs @three
  lda tmp3
  cmp #3
  bcc @not3
@three:
  lda attempts+1
  cmp thresh+1
  bcc @loop
  bne @not3
  lda attempts
  cmp thresh
  bcc @loop
@not3:
  lda tmp2
  cmp #4
  bcs @loop
  lda tmp3
  cmp #4
  bcs @loop
  ldy cellidx
  lda vcolor
  ora #4
  sta (ptr),y
  inc placed
  lda placed
  cmp count
  bcs :+
  jmp @loop
:
  rts

.endif

; ------------------------------------------------------------- legality
legal:
  lda lx
  cmp #8
  bcs @no
  lda ly
  cmp #16
  bcs @no
  asl a
  asl a
  asl a
  ora lx
  tay
  lda board,y
  bne @no
  lda lo_
  lsr
  bcs @vert
  lda lx
  cmp #7
  bcs @no
  lda board+1,y
  beq @yes
  bne @no
@vert:
  ; The upper half is clipped at row zero, including at either wall.
  cpy #8
  bcc @yes
  lda board-8,y
  bne @no
@yes:
  sec
  rts
@no:
  clc
  rts

; ------------------------------------------------------------- frame entry
tick:
  lda prev
  eor #$FF
  and btn
  sta new
  lda btn
  sta prev
  sta dbg_inp
  lda state
  asl a
  tax
  lda state_tab+1,x
  pha
  lda state_tab,x
  pha
  rts
state_tab:
  .word st_spawn-1, st_fall-1, st_check-1, st_clearwait-1, st_grav-1, st_idle-1, st_idle-1
st_idle:
  rts

st_spawn:
  ; pending garbage drops first (versus or scheduled drill)
  ldx #PNUM
  lda gq_n,x
  beq @nog
  sta tmp0
  ; Keep actual stack warnings while the volley passes through the
  ; upper four rows. Re-evaluate after checking the landed batch
  ; for clears, just as for a locking capsule.
  jsr hold_warnings
  ldx #(PNUM*4)
@gl:
  ldy gq_col,x
  lda board,y
  bne @gs
  lda gq_clr,x
  sta board,y
  lda vs_mode
  beq :+
  lda vs_received+PNUM
  cmp #100
  bcs :+
  inc vs_received+PNUM
:
  lda junk_warning
  clc
  adc #4                    ; count only halves that entered the bottle
  sta junk_warning
.if PNUM = 0
  lda exp_mode
  beq @gs
  inc exp_cells
.endif
@gs:
  inx
  dec tmp0
  bne @gl
  ldx #PNUM
  lda #0
  sta gq_n,x
  sta from_lock
  sta lines
  sta chain_v
  lda #<(GRAV_FRAMES-GARB_DELAY) ; first gravity pass GARB_DELAY frames after delivery
  sta timer
  lda #1                       ; garbage tumbling into the bottle: falling sound
  sta fall_snd
  lda #ST_GRAV
  sta state
  rts
@nog:
.if PNUM = 0
  ; Garbage resolves between capsules. Its clears belong to neither lock.
  lda exp_mode
  cmp #EXP_TRAINING
  bne :+
  lda exp_caps_used
  cmp exp_caps_par
  bcc :+
  lda #ST_LOSE                 ; last volley settled with germs left
  sta state
  rts
:
  lda #0
  sta exp_cur_lines
  ldy exp_mode
  beq :+                       ; keep the solo chain visible during the throw
  sta exp_cur_waves
:
.endif
  lda board+3
  ora board+4
  beq @ok
  lda #ST_LOSE
  sta state
  rts
@ok:
  ldx #PLAYER_OFFSET
  jsr ::P1::init_capsule
  sta bi_c
  sta bi_n
  sta bi_best
  lda cpu
  beq @h
  lda #0
  ; Only CPU players own HB. Presets keep the first AFTER here.
  sta H_VT
  sta H_VPY
  sta BI_LIMIT
  jsr copro_publish
@h:
  lda #ST_FALL
  sta state
  rts

.if PNUM = 0
; X = player offset throughout, Y indexes the queue and color tables.
; Return zero for the port-specific planner scratch and fall timers.
init_capsule:
  lda #THROW_F
  sta throw_t,x
  ldy pidx,x
  lda pills,y
  sta cur_id,x
  tay
  lda pill_a,y
  sta cur_a,x
  lda pill_b,y
  sta cur_b,x
  inc pidx,x
  lda pidx,x
  and #127
  sta pidx,x
  tay
  lda pills,y
  sta nxt_id,x
  lda #3
  sta px,x
  lda #0
  sta py,x
  sta po,x
  sta pcnt,x
  sta pdas,x
  sta ai_have,x
  sta junk_warning,x
  lda #$FF
  sta ai_lc,x
  sta ai_lo,x
  lda #0
  sta pace_t,x
  jsr cpu_roll
  jsr cpu_rand             ; human reaction: HUM_REACT floor + personality/difficulty + 0..3 jitter
  and #3                   ; (CPU-local seeded LFSR: deterministic), clamped to the planner's tlat
  clc
  adc k_react,x
  bcs @rsat
  ldy k_react,x
  cpy #HUM_SLOW
  bcs @rslow
  adc #HUM_REACT
  cmp #HUM_REACT_MAX+1
  bcc @rk
  lda #HUM_REACT_MAX
  bne @rk
@rslow:                    ; EASY (k_react >= HUM_SLOW): keep its old wait (throw + k_react), not
  clc                      ; clamped: it plans no tucks, and a difficulty may only be slower
  adc #THROW_F
  bcc @rk
@rsat:
  lda #255
@rk:
  sta react_t,x
  lda #0
  rts
.endif

.if PNUM = 0
; Prediction and actual gravity use the same player offset in X.
; Y is scratch. Both callers compare A with their own elapsed ticks.
fall_threshold:
  read_fall_threshold
  rts
.endif

st_fall:
  ldx #PLAYER_OFFSET
.if PNUM = 1
  jmp ::P1::fall_tick
.else
fall_tick:
  ; A held DOWN remains eligible across throws. Only the frame parity
  ; and the current direction matter once the throw has ended.
  ; Frame order (spec: MECHANICS_NES.md / tuck_enum): gravity, then lateral,
  ; then rotation. A failed drop locks at once (the lock timer is the gravity
  ; timer), so nothing moves on the lock frame.
  lda throw_t,x
  beq @thr0
  ; The landing frame is still in flight. A held input must get
  ; a fresh edge on the first active tick.
  dec throw_t,x
  lda #0
  sta btn,x
  sta prev,x
  sta new,x
  sta dbg_inp,x
  sta pdas,x
  ldy cpu,x
  beq @done
  ; CPU intent was not delivered. Reset all four press ages.
  cpx #0
  beq :+
  ldx #8
:
  sta H_LAST,x
  lda #255
  .repeat 4, age
    sta H_ANY+age,x
  .endrepeat
@done:
  rts
@thr0:
  lda exp_mode
  cmp #EXP_PUZZLE
  bne @normal_fall
  lda puz_page
  beq @normal_fall
  ; Consume only fresh pad edges. Holding a button across a throw
  ; cannot move or lock the next pair. Reuse normal collision, kicks
  ; and lock processing, including a clipped half in the neck.
  lda padnew
  sta new,x
  sta btn,x
  and #BTN_SELECT
  beq @step
@drop:
  jsr drop_legal
  bcc @land
  inc py,x
  jmp @drop
@land:
  ; A hard drop skips the final falling frame. Cache the landing
  ; sprites before lock so the split background upload cannot leave
  ; a second pair at the previous row, even after a clipped turn.
  lda #BOARD_X
  sta tmp0
  jsr cache_pair
  ldx #0
  beq @lock
@step:
  lda new,x
  and #BTN_DOWN
  beq @shift
  jsr drop_legal
  ; A legal step never locks, leaving time to slide or turn.
  ; Press DOWN again against support to commit this exact pose.
  bcc @land
  inc py,x
  rts
@shift:
  jmp fall_input
@normal_fall:
  lda gframe
  lsr
  bcc @natural
  lda btn,x
  and #$0F
  cmp #BTN_DOWN
  beq @try_drop
@natural:
  inc pcnt,x
  jsr fall_threshold
  cmp pcnt,x
  bcs fall_input
@try_drop:
  jsr drop_legal
  bcc @lock
  inc py,x
  lda #0
  sta pcnt,x
  beq fall_input
@lock:
  jsr movement_masks
  .assert <board1 = 0 .and <board2 = 0, error, "page-aligned boards"
  lda #>board1
  cpx #0
  beq :+
  lda #>board2
:
  jmp lock_pill

drop_legal:
  lda px,x
  sta lx
  lda py,x
  sta ly
  inc ly
  lda po,x
  sta lo_
  ; fall through
; Gravity already ran. X selects the zero-page player block throughout
; the shift and turn. Both legal routines leave X and the pose intact.
input_legal:
  cpx #0
  bne :+
  jmp legal
:
  jmp ::p2_legal

fall_input:
  lda btn,x
  and #BTN_LEFT
  beq @tryright
  lda #$FF
  sta tmp0
  lda new,x
  and #BTN_LEFT
  jmp @dir
@tryright:
  lda btn,x
  and #BTN_RIGHT
  beq @nodir
  lda #1
  sta tmp0
  lda new,x
  and #BTN_RIGHT
@dir:
  beq @held
  lda #0
  sta pdas,x
  beq @attempt
@held:
  inc pdas,x
  lda pdas,x
  cmp #16
  bcc @rotate
@attempt:
  lda po,x
  sta lo_
  lda py,x
  sta ly
  lda px,x
  clc
  adc tmp0
  sta lx
  jsr input_legal
  bcs @moved
  ; A blocked repeat stays primed. A blocked tap waits all 16 ticks.
  lda pdas,x
  beq @rotate
  lda #15
  bne @reset
@moved:
  jsr count_move
  lda lx
  sta px,x
  stx tmp1
  lda #4
  jsr audio_sfx
  ldx tmp1
  lda pdas,x
  beq @rotate
  lda #10
  bne @reset
@nodir:
  lda #0
@reset:
  sta pdas,x
@rotate:
  lda new,x
  and #(BTN_A|BTN_B)
  beq @done
  ; A wins a simultaneous press. Turn around the shifted anchor.
  bmi @minus
  lda #1
  bne @turn
@minus:
  lda #$FF
@turn:
  clc
  adc po,x
  and #3
  sta lo_
  lda px,x
  sta lx
  lda py,x
  sta ly
  jsr input_legal
  bcs @commit
  lda lo_
  and #1
  bne @done                ; no vertical kick
  dec lx                   ; one left kick, $FF is out of bounds
  jsr input_legal
  bcc @done
  dec px,x
@commit:
  jsr count_move
  lda lo_
  sta po,x
  lda #0
  jmp audio_sfx
@done:
  rts

count_move:
  lda puz_moves
  cmp #120
  bcs :+
  inc puz_moves
:
  rts

; A selects the board page, X the player's zero-page block. Shift
; orientation once to select the colour order and keep vertical in C.
lock_pill:
  sta tmp1
  ; A lock may clear the very cells it just filled. Keep the
  ; pre-lock warnings through the first check, including on pause.
  lda py,x
  cmp #5
  bcs :+
  cpx #0
  bne @second
  jsr hold_warnings
  jmp :+
@second:
  jsr ::p2_hold_warnings
:
  lda #0
  sta tmp0
  ldy cpu,x
  beq :+
  ; Clear the two halves together before the lock check.
  ldy #43
  cpx #0
  bne @otherMask
@retire:
  sta mask1,y
  sta mask1+44,y
  dey
  bpl @retire
  bmi :+
@otherMask:
  sta mask2,y
  sta mask2+44,y
  dey
  bpl @otherMask
:
  lda py,x
  asl a
  asl a
  asl a
  ora px,x
  tay
  lda po,x
  lsr a
  beq @normal
  lda cur_a,x
  sta tmp2
  lda cur_b,x
  bne @place                 ; colour 1..3
@normal:
  lda cur_b,x
  sta tmp2
  lda cur_a,x
@place:
  bcs @vertical
  ora #$40
  sta (tmp0),y
  iny
  lda tmp2
  ora #$30
  bne @write
@vertical:
  cpy #8
  bcs @linked
  ; Only the lower half survives at the ceiling. Keep the sprite
  ; covering the pending background upload consistent with that cell.
  sta (tmp0),y
  pha
  ldy #0
  cpx #0
  beq :+
  ldy #(HOLDN-HOLDB+1)       ; second HOLDB record
:
  ora #$80
  sta HOLDB+1,y
  lda #$FF
  sta HOLDB+4,y
  pla
  bne @placed                ; original cell color, 1..3
@linked:
  ora #$10
  sta (tmp0),y
  tya
  sbc #8                     ; carry set by CPY
  tay
  lda tmp2
  ora #$20
@write:
  sta (tmp0),y
@placed:
  cpx #0
  bne @skip_review
  stx drop_removed
  stx exp_cur_waves            ; P1 starts a fresh chain at lock
  ; Capture the actual link orientation before even the first clear.
  ldy exp_mode
  bne @preset
  ldy vs_mode
  bne @skip_review
  ; locked still holds the previous units digit. Count whole tens
  ; past the last speed change without changing the gravity index.
  ; Stop at 128 so even an endless stage stays above the display cap.
  lda locked
  cmp #9
  bne :+
  bit solo_tens
  bmi :+
  inc solo_tens
:
  ldy #2
@before:
  lda score,y
  sta solo_before,y
  dey
  bpl @before
  bmi @skip_review
@preset:
  ; The last half written is linked unless clipped at the ceiling.
  cmp #$10
  lda exp_cells
  adc #1
  sta exp_cells
  ldy #4
  ldx #REVIEW_LOCK_VECTOR
  jsr bank_call_y
  ldx #0
@skip_review:
  inc locked,x
  lda locked,x
  cmp #10
  bne @nos
  lda #0
  sta locked,x
  lda speedups,x
  cmp #49
  bcs @nos
  inc speedups,x
  ; Some consecutive speed settings have the same fall interval.
  jsr fall_threshold
  cmp gravity_tab-1,y
  beq @nos
  ldy #0
  cpx #0
  beq :+
  ldy #10
:
  lda #60
  sta speed_notice,y
  txa
  pha
  lda #8                       ; drop speed went up
  jsr audio_sfx
  pla
  tax
@nos:
  lda #0
  sta chain_v,x
  sta lines,x
  lda #ST_CHECK
  sta state,x
  lda #1
  sta from_lock,x
  jmp audio_sfx
.endif

; The warning bits describe the last settled stack. Bits 2-4 stay
; clear on a lock so the VS banner cannot announce a junk delivery.
.pushseg
.segment "CODE"
hold_warnings:
  jsr neck_cells
  ora #$80
  sta junk_warning
  jsr shake_cells
  beq :+
  inc junk_warning
  inc junk_warning
:
  rts

; Keep each shoulder separate during a lock or junk delivery.
; Bits 2-4 still count the incoming halves, up to four.
neck_cells:
  lda board+3
  ora board+11
  cmp #1
  lda board+4
  ora board+12
  beq :+
  lda #16
:
  rol
  rts
.popseg
st_check:
  lda #0
  sta junk_warning
  jsr find_clears
  lda clear_count
  beq @none
.if PNUM = 0
  clc
  adc drop_removed          ; distinct cells in this wave, including crosses
  sta drop_removed
  inc exp_cur_waves
  lda lines
  cmp exp_cur_lines
  bcc @exp_nl
  sta exp_cur_lines
@exp_nl:
.endif
  jsr apply_clear
  lda #CLEAR_FRAMES
  sta timer
  lda #ST_CLEARWAIT
  sta state
  rts
@none:
  ; No runs marked this tick.
  lda from_lock
  beq @nosend
.if PNUM = 0
  jsr minimum_moves
  lda #1
  sta exp_lock_flag
.endif
  lda lines
  cmp #2
  bcc @nosend
  lda #(5+PNUM)                ; combo (2+ clears in one chain): this player's ditty
  jsr audio_sfx
  lda vs_mode
  beq @nosend
  jsr send_garbage
@nosend:
  lda #0
  sta from_lock
  lda vcount
  bne @spawn
  lda #ST_WIN
  sta state
  rts
@spawn:
  lda #ST_SPAWN
  sta state
  rts

; lines >= 2 : queue min(lines,4) garbage singles for the opponent
send_garbage:
  lda gq_n+(1-PNUM)
  bne @r                      ; leave both the queued batch and RNG alone
  lda lines
  jsr ::P1::attack_layout
  ldx #0
@copy:
  lda gar2,y
  sta gq_col+(1-PNUM)*4,x
  lda gcol,x
  sta gq_clr+(1-PNUM)*4,x
  iny
  inx
  cpx tmp4
  bcc @copy
  stx gq_n+(1-PNUM)
@r:
  rts

.if PNUM = 0
; Both ports use the same three contiguous layout tables. Return
; the batch length in tmp4 and the first column offset in Y.
attack_layout:
  cmp #5
  bcc :+
  lda #4
:
  sta tmp4
  jsr rng_step
  ldx tmp4
  cpx #2
  bne @large
  ldy #3
  sty tmp5
  jsr mod_a
  asl
  tay
  rts
@large:
  and #1
  beq @first
  lda tmp4                    ; skip one layout
@first:
  cpx #4
  bcs @four
  adc #(gar3-gar2)            ; C clear
  tay
  rts
@four:
  adc #(gar4-gar2-1)          ; C set
  tay
  rts
.endif

st_clearwait:
  dec timer
  bne @r
  ; The last flash has already been drawn. Retire its markers now
  ; so the next wave can spend the entire check tick on the board.
  ; New rounds and preset loads start with an empty mask.
  lda #0
  ldx #31
@cm:
  .repeat 4, i
    sta mask+32*i,x
  .endrepeat
  dex
  bpl @cm
  lda #1
  sta whole_board+PNUM        ; retire the whole flash together
  sta fall_snd
  lda #ST_GRAV
  sta state
@r: rts

st_grav:
  inc timer
  lda timer
  cmp #GRAV_FRAMES
  bne @r
  lda #0
  sta timer
  jsr gravity_pass
  lda moved
  beq @set
  lda fall_snd
  beq @r
  lda #0
  sta fall_snd
  lda #7
  jmp audio_sfx
@set:
  ; A is zero. Leave junk_warning intact until st_check so a
  ; fourth matching half cannot flash a false warning for one tick.
  sta fall_snd
  lda #ST_CHECK
  sta state
@r: rts

note_run:                      ; colour in tmp3; records it, counts lines
  lda lines
  cmp #4
  bcs @c
  tay
  lda tmp3
  sta gcol,y
@c:
  inc lines
  bne @r
  dec lines
@r: rts

; X probes the fourth cell of a possible run. Check backwards. If
; the third cell differs, the next run can only start at the fourth
; cell or later. The same argument skips two or one on later misses.
; Never skip a new line at a boundary or split a run longer than four.
.macro scan_runs stride
  .local line, probe, skip4, skip3, skip2, skip1, advance, extend, next
  .if stride = 1
    lda #8
  .else
    lda #0
  .endif
  sta tmp0                   ; exclusive row end or current column
line:
  lda tmp0
  clc
  .if stride = 1
    adc #<(-5)
  .else
    adc #24
  .endif
  tax
probe:
  lda board,x
  and #3
  beq skip4
  sta tmp3
  lda board-stride,x
  and #3
  cmp tmp3
  bne skip3
  lda board-2*stride,x
  and #3
  cmp tmp3
  bne skip2
  lda board-3*stride,x
  and #3
  cmp tmp3
  bne skip1
  jsr note_run
  ; Start at the first cell of the confirmed four. The next
  ; three probes must match, then continue to the end of the run.
  txa
  sec
  sbc #3*stride
  tax
extend:
  ; Reuse this bottle's tile buffer until build_tiles replaces it.
  ; A crossing counts two runs but queues the shared cell once.
  .if stride = 8
    lda mask,x
    bne :+
  .endif
  ldy clear_count
  txa
  sta tilebuf,y
  inc clear_count
  lda tmp3
  sta mask,x
  .if stride = 8
:
  .endif
  .if stride = 1
    inx
    cpx tmp0
    beq next
  .else
    txa
    clc
    adc #8
    tax
    bmi next
  .endif
  lda board,x
  and #3
  cmp tmp3
  beq extend
skip3:
  txa
  clc
  adc #3*stride
  bne advance
skip4:
  txa
  clc
  adc #4*stride
  bne advance
skip2:
  txa
  clc
  adc #2*stride
  bne advance
skip1:
  txa
  clc
  adc #stride
advance:
  tax
  .if stride = 1
    cpx tmp0
    bcc probe
  .else
    bpl probe
  .endif
next:
  .if stride = 1
    lda tmp0
    bmi :+
    clc
    adc #8
    sta tmp0
    jmp line
:
  .else
    inc tmp0
    lda tmp0
    cmp #8
    bcc line
  .endif
.endmacro

find_clears:
  lda #0
  sta clear_count
  ; Rows first, then columns, for garbage color order at crossings.
  scan_runs 1
  scan_runs 8
  rts
.delmacro scan_runs

apply_clear:
  ; Even a single row can have two display sources. The locking
  ; half is a held sprite while the rest are background tiles.
  lda #1
  sta whole_board+PNUM
  lda #0
  sta tmp4
  ; The mask stays intact throughout. A marked partner is going
  ; away too, so its board cell never needs to be read again.
@cell:
  dec clear_count
  ldy clear_count
  ldx tilebuf,y
  lda board,x
  and #4
  beq @pill
  inc tmp4
  bne @erase                ; at most 128 germs
@pill:
  lda board,x
  lsr
  lsr
  lsr
  lsr
  beq @erase
  tay
  txa
  clc
  adc link_delta,y
  tay
  lda mask,y
  bne @erase
  lda board,y
  and #$07
  sta board,y
@erase:
.if PNUM = 0
  ; One erase per marked cell, including the centre of a cross.
  lda exp_mode
  beq :+
  dec exp_cells
:
.endif
  lda #0
  sta board,x
  lda clear_count
  bne @cell
  lda #2
  ldx tmp4
  beq :+
  lda #3
:
  jsr audio_sfx
  ldx #PLAYER_OFFSET
  jmp ::P1::score_wave

.if PNUM = 0
; tmp4 counts distinct germs in this wave. Compute the unscaled
; award once, then add it once per speed multiplier, saturating.
score_wave:
  lda tmp4
  beq @done
  lda vcount,x
  sec
  sbc tmp4
  sta vcount,x
  ldy chain_v,x
  lda chain_v,x
  clc
  adc tmp4
  sta chain_v,x
  lda #0
  sta tmp1
@prefix:
  cpy #5
  bcs @bulk
  adc chain_pts,y          ; carry clear, at most 1+2+4+8+16
  iny
  dec tmp4
  bne @prefix
  beq @ready
@bulk:
  ; From germ six onward each adds 32. The prefix fits in five
  ; bits. Split the remaining count into high and low award bytes.
  sta tmp0
  lda tmp4
  .repeat 3
    lsr
    ror tmp1
  .endrepeat
  tay
  lda tmp1
  ora tmp0
  sty tmp1
@ready:
  sta tmp0
  ldy speed,x
@add:
  clc
  lda score,x
  adc tmp0
  sta score,x
  lda score+1,x
  adc tmp1
  sta score+1,x
  bcc @next
  inc score+2,x
  bne @next
  lda #$FF
  sta score,x
  sta score+1,x
  sta score+2,x
  rts
@next:
  dey
  bpl @add
@done:
  rts
.endif

gravity_pass:
  lda #0
  sta moved
  ldx #112
@l:
  ; Only loose halves, left anchors and bottom anchors can move.
  ; All three need an empty destination directly below the anchor.
  ldy board,x
  beq @n
  lda board+8,x
  bne @n
  tya
  and #$F4                  ; link and virus bits, ignoring color
  beq @single
  cmp #$10
  beq @vertical
  cmp #$40
  bne @n
  lda board+9,x
  bne @n
  lda board+1,x
  sta board+9,x
  lda #0
  sta board+1,x
@single:
  tya
  sta board+8,x
  lda #0
  beq @store
@vertical:
  tya
  sta board+8,x
  ldy board-8,x
  lda #0
  sta board-8,x
  tya
  sta board,x
  ; A vertical pair can straddle the split before or after moving.
  cpx #72
  bcc @boundary
  bcs @moved
@store:
  sta board,x
  cpx #64
  bcs @moved
@boundary:
  cpx #56
  bcc @moved
  inc whole_board+PNUM      ; upload the two halves together once
@moved:
  inc moved
@n:
  txa
  and #7
  cmp #7
  beq @up
  inx
  jmp @l
@up:
  txa
  sec
  sbc #15
  bmi @done
  tax
  jmp @l
@done:
  rts

; ------------------------------------------------------------- display
build_tiles:
  ; Reuse each index across eight 16-cell sections. The longer
  ; flash path uses four 32-cell sections to keep its branch short.
  lda state
  cmp #ST_CLEARWAIT
  beq @flash
  ldx #15
@l:
  .repeat 8, section
    ldy board+section*16,x
    lda (ctp),y
    sta tilebuf+section*16,x
  .endrepeat
  dex
  bpl @l
  rts
@flash:
  ldx #31
@pop:
  .repeat 4, section
    ldy board+section*32,x
    lda (ctp),y
    ldy mask+section*32,x
    beq :+
    tya
    ora #$98
:
    sta tilebuf+section*32,x
  .endrepeat
  dex
  bpl @pop
  rts

; Spawn-cell warning in the bottle neck (2 sprites at OAM+NECKOFF; display only, no rule change).
; The top-out rule is "lose at spawn if row 0 col 3 or 4 is occupied", so:
;  - while either spawn cell or the cell right under it (row 1, cols 3/4) is occupied, a red
;    "!" (tile $72) blinks over the affected column only;
;  - after a top-out (ST_LOSE) the capsule that could not get in (nxt_id) is shown stuck in the
;    neck, alternating with the "!!", so the loss never looks like it came "before the pill".
; tmp0 = screen board x (tiles); uses A/X/Y only.
NECKOFF = 32 + PNUM*8
NECK_Y  = (BOARD_Y - 1) * 8 - 1
neck_warn:
  ldx #NECKOFF
  lda state
  cmp #ST_LOSE
  bne :+
  ldy nxt_id
  jmp ::P1::neck_lose
:
  lda junk_warning
  bpl :+
  and #$21
  jmp ::P1::neck_check
:
  jsr neck_cells
  jmp ::P1::neck_check
.if PNUM = 0
; X points at this bottle's two warning sprites. The loss animation
; alternates between the blocked pair in Y and the warning marks.
neck_lose:
  lda nmi_count
  and #16
  beq neck_bang
  lda pill_a,y
  ora #$84
  sta oam+1,x
  lda pill_b,y
  ora #$88
  sta oam+5,x
  jmp neck_place
neck_check:
  beq @hide
  tay
  lda nmi_count
  and #8
  beq @hide
  jsr neck_bang
  tya
  lsr
  bcc @right
  bne @both
  lda #$FF
  sta oam+4,x
@both:
  rts
@right:
  lda #$FF
  sta oam,x
  rts
@hide:
  lda #$FF
  sta oam,x
  sta oam+4,x
  rts
neck_bang:
  lda #$72
  sta oam+1,x
  sta oam+5,x
neck_place:
  lda #NECK_Y
  sta oam,x
  sta oam+4,x
  lda #0
  sta oam+2,x
  sta oam+6,x
  lda tmp0
  clc
  adc #3
  asl
  asl
  asl
  sta oam+3,x
  clc
  adc #8
  sta oam+7,x
  rts
.endif

; sprites: falling pill at OAM+OAMOFF; tmp0 = screen board x (tiles)
; The falling capsule is two sprites; once it locks it becomes BG tiles, but the NMI uploads the
; bottle in halves (1P: every 2nd frame) or quarters (VS: every 4th), so for up to 1 (1P) / 3 (VS)
; frames after the lock the BG still shows the old cells and the capsule would vanish for those
; frames. HOLD keeps the last sprite pair on screen over the not-yet-uploaded cells (identical
; pixels to the tiles that replace it), including when only one half clears.
HOLDB = $03E4 + PNUM*9      ; 8 OAM bytes, then the frames left ($03E4-$03F5 is free)
HOLDN = HOLDB + 8
build_sprites:
  jsr neck_warn
  lda state
  cmp #ST_FALL
  beq @pill
  ldx HOLDN
  beq @hide
  ; A simultaneous result can reserve the next transfer for trophies.
  ; Keep the lock visible until the queued flash reaches the bottle.
  lda whole_board+PNUM
  bne :+
  dec HOLDN
:
  ; A blocked spawn, junk delivery or clear can start before
  ; the last lock reaches the screen. Finish the full hold.
  ldx #7
@hr:
  lda HOLDB,x
  sta oam+OAMOFF,x
  dex
  bpl @hr
  lda state
  cmp #ST_CLEARWAIT
  bne @done
  ; While another bottle or a result owns the next upload, keep
  ; the pair intact. Flash its sprite on the same tick as the run.
  lda whole_board+PNUM
  beq @flash
  lda layout
  beq @flash
  lda nmi_count
  and #1
  cmp #PNUM
  bne @done
  lda hudbuf+47
  ora pc_view               ; resume restores the last frame without a row upload
  bne @done
@flash:
  ; build_tiles already resolved each half into a flash or a
  ; surviving single. Use those same tiles during the upload.
  lda py
  asl
  asl
  asl
  ora px
  tay
  lda tilebuf,y
  sta oam+OAMOFF+1
  lda po
  lsr
  bcs @vertical
  iny
  bne @second
@vertical:
  tya
  sbc #8                      ; carry set by the orientation test
  bcc @done                   ; upper half clipped
  tay
@second:
  lda tilebuf,y
  sta oam+OAMOFF+5
@done:
  rts
@hide:
  lda #0
  sta HOLDN
  lda #$FF
  sta oam+OAMOFF
  sta oam+OAMOFF+4
  rts
@pill:
cache_pair:
  ldx #PLAYER_OFFSET
  ldy #OAMOFF
  jsr ::P1::draw_capsule
  lda throw_t
  bne @nh                  ; in flight: nothing to hold
  ldx #7
@hs:
  lda oam+OAMOFF,x
  sta HOLDB,x
  dex
  bpl @hs
  lda layout
  beq @h1
  lda #3
  .byte $2C                ; bit abs: skip the next lda
@h1:
  lda #1
  sta HOLDN
  rts
@nh:
  ; In VS the first throw tick can overlap the last held tick.
  ; The throw owns the active pair, so use slots 24-27 for the lock.
  ; build_frame hides them again before the following sprite pass.
  lda HOLDN
  beq @done
  ldx #7
@handoff:
  lda HOLDB,x
  sta oam+24*4+OAMOFF,x
  dex
  bpl @handoff
  dec HOLDN
@done:
  rts

.if PNUM = 0
; X stays on the player throughout. Save the sprite offset while
; Y indexes the throw tables, then use Y for all eight OAM bytes.
draw_capsule:
  sty tmp3
  ldy throw_t,x              ; in flight: follow the throw arc from the preview
  beq @inb
  dey
  lda layout
  bne @tv
  lda thr_x_1p,y
  sta tmp2
  lda thr_y_1p,y
  jmp @arc
@tv:
  ; Both VS previews sit directly over the neck. the throw lock keeps
  ; every capsule centered through the last frame of either arc.
  lda tmp0
  clc
  adc #3
  asl
  asl
  asl
  sta tmp2
  lda thr_y_vs,y
@arc:
  sta tmp1
  ; Both halves cross the opening together on the final descent.
  ; Warning sprites sit 32 bytes after this player's active pair.
  cmp #NECK_Y-7
  bcc @pos
  ldy tmp3
  lda #$FF
  sta oam+32,y
  sta oam+36,y
  jmp @pos
@inb:
  lda px,x
  clc
  adc tmp0
  asl a
  asl a
  asl a
  sta tmp2
  lda py,x
  clc
  adc #BOARD_Y
  asl a
  asl a
  asl a
  sec
  sbc #1
  sta tmp1
@pos:
  ldy tmp3
  lda tmp1
  sta oam,y
  lda tmp2
  sta oam+3,y
  lda #0
  sta oam+2,y
  sta oam+6,y

  ; Resolve color order once for both horizontal and vertical pairs.
  lda po,x
  cmp #2
  bcs @reverse
  lda cur_b,x
  pha
  lda cur_a,x
  jmp @order
@reverse:
  lda cur_a,x
  pha
  lda cur_b,x
@order:
  sta tmp3
  lda po,x
  lsr
  bcs @vertical
  lda tmp3
  ora #$84
  sta oam+1,y
  pla
  ora #$88
  sta oam+5,y
  lda tmp1
  sta oam+4,y
  lda tmp2
  adc #8                   ; carry clear from the orientation test
  sta oam+7,y
  rts
@vertical:
  lda tmp3
  ora #$90
  sta oam+1,y
  pla
  ora #$8C
  sta oam+5,y
  lda tmp2
  sta oam+7,y
  ; An upright pair can travel across row zero. Keep its upper half
  ; in front of the rim until a ceiling lock discards that half.
  lda tmp1
  sec
  sbc #8
  sta oam+4,y
  ; A vertical pair at spawn covers just one warning. Do not
  ; let the red mark flash through the capsule's transparent rim.
  cmp #NECK_Y
  bne @done
  lda px,x
  sec
  sbc #3
  cmp #2
  bcs @done
  cmp #1
  lda #$FF
  bcs @right
  sta oam+32,y
  rts
@right:
  sta oam+36,y
@done:
  rts
.endif

; ------------------------------------------------------------- copro (mailbox WIN)
; Board -> WIN+$00..$7F (cart byte format: $FF empty, $Dc germ, $4c/$5c/$6c/$7c
; linked down/up/right/left, $8c single; c = colour 0..2), capsule colours ->
; WIN+$80..$83 (na/nb high nibbles carry speed + speed-ups, tap period 2), GO -> WIN+$84.
copro_publish:
  ldx #0
@b:
  ldy board,x
  lda copro_enc,y
  sta WIN,x
  inx
  bpl @b
  ldx cur_a
  dex
  stx WIN+$80
  ldx cur_b
  dex
  stx WIN+$81
  lda speedups
  asl a
  asl a
  asl a
  asl a
  ldy nxt_id
  ora pill_a,y
  sec
  sbc #1
  sta WIN+$82
  ldx #PLAYER_OFFSET
  jsr ::P1::hum_pp               ; tap period the reach mask assumes: pp = max(HUM_REP, HUM_GAP+k_pace)
  and #3
  asl a
  asl a
  ora WIN+$82              ; pp bits 0-1 -> na bits 2-3
  sta WIN+$82
  lda speed
  clc
  adc #1
  asl a
  asl a
  sta tmp1
  lda speedups
  lsr a
  lsr a
  lsr a
  lsr a
  and #3
  ora tmp1
  asl a
  asl a
  asl a
  asl a
  ora pill_b,y
  sec
  sbc #1
  sta WIN+$83
  ldx #PLAYER_OFFSET
  jsr ::P1::hum_pp               ; pp bits 2-3 -> nb bits 2-3
  and #$0C
  ora WIN+$83
  sta WIN+$83
  lda avatar               ; DRSTYLES: copro personality register = $A0|style, style = avatar+1
  clc                      ; (1 METHODICAL .. 5 AGGRESSIVE); one-shot, so written before EVERY GO.
  adc #$A1                 ; A DRDANGER/TE core ignores it (scratch cell) -> exact DRDANGER search.
  sta WIN+$89
  lda #1
  sta WIN+$84              ; GO
  rts

; CPU input synthesis (Med School driver; register protocol unchanged).
; On the first frame an answer is available, plan a ROW PLAN to the target state:
;   target = (done col, done orientation) at the tuck trigger row, or at the straight
;   landing row when there is no tuck descriptor.
; Forward: reachable (x,o) sets per row under the frame rules (lateral, A/B rotation with
; left kick, then descend).  Backward: for each row, the state the pill must hold when
; gravity carries it to the next row (fewest in-row moves to the next row's state).
; Every frame: predict whether gravity drops the pill THIS frame (st_fall runs gravity,
; then lateral, then rotation), take the row it will be on, and press the first move
; of a shortest in-row path to that row's planned state (new presses only: release if the
; same button was held last frame).  Soft-drop only when no further move is planned.
PLAN = $03C0 + PNUM * 16

; empty / legal-anchor masks of every row into the shared scratch (bit c = column c)
build_row:
  ; Live steering only needs row X. Rebuild X-1 as well because
  ; the other player may have used the shared scratch last frame.
  txa
  clc
  adc #1
  bne mask_range
build_masks:
  ldx py
  lda ai_ty
  clc
  adc #1
mask_range:
  ; Build rows X through A-1, starting one row earlier for the
  ; upper half of vertical drops. Only the requested rows are valid.
  sta tmp1
  cpx #0
  beq :+
  dex
:
  txa
  asl
  asl
  asl
  tay
@row:
  ; Bit c means column c is empty. Eight rotates replace all bits.
  .repeat 8, col
    lda board+7-col,y
    cmp #1
    rol tmp0
  .endrepeat
  lda tmp0
  eor #$FF
  sta PL_EM,x
  lsr
  and PL_EM,x              ; shifting already excludes the right edge
  sta PL_LH,x
  lda PL_EM,x
  cpx #0
  beq :+                   ; vertical top half clips on row zero
  and PL_EM-1,x
:
  sta PL_LV,x
  tya
  clc
  adc #8
  tay
  inx
  cpx tmp1
  bne @row
  rts

; straight landing row for anchor ai_fin / ai_o from the current row -> ai_ty
straight_row:
  jsr aim_pose
  ldx py
  jsr landing_row
  stx ai_ty
  rts

aim_pose:
  lda ai_fin
  sta lx
  lda ai_o
  sta lo_
  rts

; legal preserves X and the pose. Walk from the current row in X
; until the next row is blocked, then return the last legal row.
landing_row:
  inx
  stx ly
  jsr legal
  bcc @stop
  ; Y now points to the first valid anchor. Stay in this
  ; column and check only cells that enter the footprint.
  lda lo_
  lsr
  bcs @upright
@flat:
  inx
  tya
  adc #8                    ; C clear, index never exceeds 135
  bmi @stop
  tay
  lda board,y
  ora board+1,y
  beq @flat
  bne @stop
@upright:
  clc
@single:
  inx
  tya
  adc #8
  bmi @stop
  tay
  lda board,y                ; upper half reuses previous anchor
  beq @single
@stop:
  dex
  rts

reachable_rows:
  jsr build_masks
  ; seed: {(px,po)} at row py
  lda #0
  sta pl_sa
  sta pl_sa+1
  sta pl_sa+2
  sta pl_sa+3
  ldx px
  lda bit_tab,x
  ldx po
  sta pl_sa,x
  lda py
  sta pl_y
  lda ai_ty
  sta pl_row
  jmp ::P1::plan_forward

plan_rows:
  lda #0
  sta ai_ok
  lda ai_ty
  cmp py
  bcs @ok0
  rts
@ok0:
  jsr reachable_rows
plan_target:
  ; target reachable?
  lda ai_ty
  asl a
  asl a
  ora ai_o
  tax
  ldy ai_fin
  lda PL_RCH,x
  and bit_tab,y
  bne @tgt
  ; trigger cell itself unreachable (the C port's tier-3 descriptor assumes an open
  ; slide at the trigger row): aim one row lower along the fall to the rest cell
  jsr aim_pose
  ldx ai_ty
  inx
  stx ly
  jsr legal
  bcs @lower
  rts
@lower:
  inc ai_ty
  ldx ai_ty
  jsr build_row          ; extend legal masks with the new target
  inc pl_row
  jsr ::P1::plan_extend
  jmp plan_target
@tgt:
  lda ai_o
  asl a
  asl a
  asl a
  ora ai_fin
  ldx ai_ty
  stx pl_y
  ldx py
  stx pl_row
  ldx #PNUM*16
  stx tmp5
  jsr ::P1::plan_back
  sta ai_ok
  rts

.if PNUM = 0
; Propagate reachable poses from pl_y to the requested row in pl_row.
; A lower trigger needs only one more step from the existing frontier.
plan_forward:
  ldy pl_y
  jsr close_fwd
  lda pl_y
  asl a
  asl a
  tax
  lda pl_sa
  sta PL_RCH,x
  lda pl_sa+1
  sta PL_RCH+1,x
  lda pl_sa+2
  sta PL_RCH+2,x
  lda pl_sa+3
  sta PL_RCH+3,x
  lda pl_y
  cmp pl_row
  bne plan_extend
  rts
plan_extend:
  inc pl_y
  ldy pl_y                 ; seed next row: reach(y-1) & legal(y)
  lda pl_sa
  and PL_LH,y
  sta pl_sa
  lda pl_sa+2
  and PL_LH,y
  sta pl_sa+2
  lda pl_sa+1
  and PL_LV,y
  sta pl_sa+1
  lda pl_sa+3
  and PL_LV,y
  sta pl_sa+3
  jmp plan_forward

; Backtrack in the shared reachability masks. tmp5 selects the 16-byte
; plan, pl_row is the current row and A holds the goal for row pl_y.
plan_back:
  sta pl_want
@store:
  lda pl_y
  ora tmp5
  tax
  lda pl_want
  sta PLAN,x
  ldx pl_y
  cpx pl_row
  bne @b1
  lda #1
  rts
@b1:
  dex
  stx pl_y
  ; fast path: the goal itself is reachable at row y and can descend
  lsr a
  lsr a
  lsr a
  sta tmp0                 ; o
  txa
  asl a
  asl a
  ora tmp0
  tay                      ; y*4+o
  lda pl_want
  and #7
  tax
  lda PL_RCH,y
  and bit_tab,x
  beq @slow
  ldy pl_y
  iny
  lda tmp0
  and #1
  bne @fv
  lda PL_LH,y
  jmp @fm
@fv:
  lda PL_LV,y
@fm:
  and bit_tab,x
  bne @store
@slow:
  lda pl_want
  jsr set_single           ; pl_sa = {goal}
  lda pl_y
  asl a
  asl a
  tax
  ldy pl_y
  iny
  lda PL_RCH,x
  and PL_LH,y
  sta pl_sc
  lda PL_RCH+1,x
  and PL_LV,y
  sta pl_sc+1
  lda PL_RCH+2,x
  and PL_LH,y
  sta pl_sc+2
  lda PL_RCH+3,x
  and PL_LV,y
  sta pl_sc+3
  lda #16
  sta pl_k
@lay:
  ldx #0
@ti:
  lda pl_sa,x
  and pl_sc,x
  bne @pick
  inx
  cpx #4
  bne @ti
  ldy pl_y
  iny
  jsr pred_step
  lda pl_chg
  beq @fail
  dec pl_k
  bne @lay
@fail:
  lda #0
  rts
@pick:                     ; X = orientation, A = column bits -> lowest column
  ldy #0
@lb:
  lsr a
  bcs @gotc
  iny
  bne @lb
@gotc:
  txa
  asl a
  asl a
  asl a
  sty tmp0
  ora tmp0
  jmp plan_back
.endif

; =====================================================================
;  Built-in CPU clear bonus (VS CPU on a machine without the coprocessor).
;  The original neighbour score is kept. On top of it, each of the 32
;  straight drops is tried on the board and the runs
;  through its two halves are measured:
;    + 48 per virus in a run of 4 or more, + 12 per run of 4 or more,
;    + 6 for a 3-run (16 if it contains a virus),
;    + 2 for a 2-run (6 if it contains a virus).
;  A candidate fits only on empty cells. Score both halves in place
;  and remove them before returning. NMI reads the tile buffers, and
;  neither gravity nor the other player runs inside a candidate.
; =====================================================================
bi_q  = pl_chg
.assert <board = 0, error, "board page alignment"
; Each falling CPU owns an idle 128-byte clear mask. The first 64
; bytes hold reachable poses across eight ticks. The following 24
; hold crossing deadlines and column heights. Retire both at lock.
BI_ROUTES = mask
BI_LIMIT = mask+64
.assert <BI_ROUTES = $80, error, "route mask offset"
BI_FIRST = BI_LIMIT+8     ; earliest anchor row for zero to five presses
.if PNUM = 0
; The eight scoring ticks and handoff can run inside the throw.
; The first press is one tick later. Gravity precedes input, so a
; press on a drop tick can only reach a landing on the lower row.
; A = visible timer, X = player offset, Y = private planner page.
landing_deadlines:
  sty ptr+1
  clc
  adc #9
  sec
  sbc throw_t,x
  bcs :+
  lda #0
:
  sta tmp0
  jsr hum_pp
  sta tmp1
  jsr fall_threshold
  sta tmp2
  inc tmp2
  lda #<BI_FIRST
  sta ptr
  ldy #0
  tya
  sta (ptr),y
  lda py,x                    ; slow reactions can start below the neck
  tax
  lda tmp0
  clc
  adc #1
@tap:
  iny
@fall:
  cmp tmp2
  bcc @save
  sbc tmp2
  inx
  bne @fall
@save:
  pha
  txa
  sta (ptr),y
  pla
  clc
  adc tmp1
  cpy #5
  bcc @tap
  rts
.pushseg
.segment "RODATA"
landing_shifts: .byte 3,2,1,0,1,2,3,4
landing_turns:  .byte 0,1,2,1
; Columns swept from spawn to each anchor including both halves.
landing_span: .byte $1F,$1E,$1C,$18,$38,$78,$F8,$F8
.popseg
; Check intervening columns from the far edge back toward spawn.
; The board and the earliest tap rows share the page in ptr.
; Moving left, a turn can free the trailing column just like a shift.
can_cross:
  lda lx
  cmp #4
  bcs @right
  lda lo_
  and #1
  eor #1
  adc lx                   ; carry clear, right edge of the destination
  sta tmp0
@left:
  inc tmp0
  lda #5
  sec
  sbc tmp0
  beq @ok
  jsr crossing_column
  beq @left
  bne @blocked
@right:
  ; Entering a vertical shaft from the left takes a shift and a
  ; turn. One of the two lips must stay clear through the last tap.
  cmp #7
  beq @normal
  lda lo_
  lsr
  bcc @normal
  lda lx
  sta tmp0
  inc tmp0
  sbc #2
  jsr crossing_column
  beq @normal
  dec tmp0
  dec tmp0
  lda lx
  sec
  sbc #2
  jsr crossing_column
  bne @blocked
@normal:
  lda lx
  sta tmp0
@back:
  dec tmp0
  lda tmp0
  sec
  sbc #2
  beq @ok
  cmp #4
  bne :+
  lda #5                   ; column seven requires a turn as well
:
  jsr crossing_column
  beq @back
@blocked:
  clc
  rts
@ok:
  sec
  rts
; A = number of presses to leave this column. A solid divider must
; be cleared before the first drop onto it, including on the tap tick.
; The landing test already bounded this tap by the target row.
.pushseg
.segment "CODE"
crossing_column:
  .assert (BI_FIRST & 7) = 0, error, "tap table alignment"
  ora #<BI_FIRST
  tay
  lda (ptr),y
  beq @done
  asl
  asl
  asl
  ora tmp0
  pha
  lda #<(BI_FIRST+8)
  ora tmp0
  tay
  pla
  cmp (ptr),y
  bcc @open
  lda #1
  rts
@open:
  lda #0
@done:
  rts
; Save the first occupied offset in columns 1..7. Row zero is
; handled by the neck search. A value >=128 means clear to the floor.
column_tops:
  stx ptr+1
  ldx #0
  stx ptr
  ldx #7
@next:
  txa
  ora #8
  tay
  clc
@scan:
  lda (ptr),y
  bne @top
  tya
  adc #8
  tay
  bpl @scan
@top:
  sty tmp0
  txa
  ora #<(BI_FIRST+8)
  tay
  lda tmp0
  sta (ptr),y
  dex
  bne @next
  dex
  rts
.popseg
.endif
; The throw already checked the spawn lane. After descent, straight
; drops need no second flood fill. The pair can turn in its spawn
; column, and can_cross rejects any intervening column whose first
; occupied cell reaches above the crossing row. The destination
; itself must pass legal at the current row before we score it.
.pushseg
.segment "CODE"
route_blocked:
  lda board+1
  ora board+2
  ora board+5
  ora board+6
  rts
.popseg
bi_routes:
  jsr route_blocked
  sta BI_LIMIT
  beq @done
  ; Short reactions and late starts still need the whole search now.
  lda react_t
  cmp #2
  bcc @full
  lda #$80
  sta BI_LIMIT
  lda #7
  sta ai_ty
  jsr reachable_rows
  ldx #31
  bne @copy
@full:
  lda #15
  sta ai_ty
  jsr reachable_rows
  ldx #63
@copy:
  lda PL_RCH,x
  sta BI_ROUTES,x
  dex
  bpl @copy
@done:
  rts

bi_finish:
  ; The other CPU may have used the shared scratch. Row seven
  ; contains the complete frontier needed to descend to row eight.
  lda #1
  sta BI_LIMIT
  lda #16
  ldx #8
  jsr mask_range
  lda #15
  sta ai_ty
  lda #>BI_ROUTES
  jmp ::P1::finish_rows
.if PNUM = 0
.pushseg
.segment "CODE"
finish_rows:
  sta ptr+1
  lda #<BI_ROUTES
  sta ptr
  ldy #31
  ldx #3
:
  lda (ptr),y
  sta pl_sa,x
  dey
  dex
  bpl :-
  lda #7
  sta pl_y
  lda #15
  sta pl_row
  jsr plan_extend
  ldy #63
:
  lda PL_RCH,y
  sta (ptr),y
  dey
  cpy #32
  bcs :-
  rts
.popseg
.endif

ev_columns:
  ldx #>board
  jmp ::P1::column_tops

; Run counters are live only during one candidate.
ev_clrv  = tmp0            ; germ hits through both halves
ev_clr   = tmp1            ; runs of at least four
ev_set2  = tmp2            ; setup bonus
ev_pc    = tmp3            ; cell under examination
ev_len   = tmp4
ev_vir   = tmp5
ev_s0    = pl_k
; Landing coordinates are dead after both halves have been placed.
ev_shared = lx             ; germs scored by both halves of a double
ev_row_hits = ly

.if PNUM = 0
; Y is a newly placed half. A capsule half never counts as a virus.
ev_scan_cell:
  sty ev_pc
  lda (ptr),y
  sta ev_s0
  lda #1
  sta ev_len
  lda #0
  sta ev_vir
  jsr ev_hrun
  lda ev_len
  jsr ev_run_score
  lda ev_clrv
  sta ev_row_hits
  lda #1
  sta ev_len
  lda #0
  sta ev_vir
  jsr ev_vrun
  lda ev_len
  jmp ev_run_score

ev_run_score:                  ; A = run length
  cmp #4
  bcc @s
  inc ev_clr
  lda ev_vir
  clc
  adc ev_clrv
  sta ev_clrv
  rts
@s:
  cmp #3
  bne @s2
  lda #6
  ldx ev_vir
  beq @t3
  lda #16                      ; 3-run that includes a virus: one matching half clears it
@t3:
  clc
  adc ev_set2
  sta ev_set2
  rts
@s2:
  cmp #2
  bne @r
  lda ev_set2
  clc
  adc #2
  ldx ev_vir
  beq @t2
  adc #4
@t2:
  sta ev_set2
@r:
  rts

; horizontal run through ev_pc
ev_hrun:
  ldy ev_pc
@l:
  tya
  and #7
  beq @r
  dey
  lda (ptr),y
  and #3
  cmp ev_s0
  bne @r
  inc ev_len
  lda (ptr),y
  and #4
  beq @l
  inc ev_vir
  jmp @l
@r:
  ldy ev_pc
@r2:
  tya
  and #7
  cmp #7
  bcs @d
  iny
  lda (ptr),y
  and #3
  cmp ev_s0
  bne @d
  inc ev_len
  lda (ptr),y
  and #4
  beq @r2
  inc ev_vir
  jmp @r2
@d:
  rts

ev_vrun:
  ldy ev_pc
@u:
  tya
  sec
  sbc #8
  bcc @dn                   ; above the first row
  tay
  lda (ptr),y
  and #3
  cmp ev_s0
  bne @dn
  inc ev_len
  lda (ptr),y
  and #4
  beq @u
  inc ev_vir
  jmp @u
@dn:
  ldy ev_pc
@d2:
  tya
  clc
  adc #8
  bmi @e                    ; at or below offset 128
  tay
  lda (ptr),y
  and #3
  cmp ev_s0
  bne @e
  inc ev_len
  lda (ptr),y
  and #4
  beq @d2
  inc ev_vir
  jmp @d2
@e:
  rts

.endif

; The candidate now occupies the visible cells. bi_q holds the last visible
; index, equal to the anchor for a clipped vertical at the neck.
ev_clear_bonus:
  lda #0
  sta ev_clrv
  sta ev_clr
  sta ev_set2
  sta ev_shared
  ldy bi_p
  jsr P1::ev_scan_cell
  ldy bi_q
  cpy bi_p
  beq @sum
  lda cur_a
  cmp cur_b
  bne @partner
  ; Keep the original per-half weights. For tied scores, compare
  ; actual germs removed. Only the shared axis can count twice.
  lda ev_row_hits
  cpy bi_p
  bcs @save
  lda ev_clrv
  sec
  sbc ev_row_hits
@save:
  sta ev_shared
@partner:
  jsr P1::ev_scan_cell
@sum:
  ldx ev_clrv
  beq @nv
@vl:
  lda #48
  jsr bi_add
  dex
  bne @vl
@nv:
  ldx ev_clr
  beq @nc
@cl:
  lda #12
  jsr bi_add
  dex
  bne @cl
@nc:
  lda ev_set2
  jsr bi_add
  lda ev_clrv
  sec
  sbc ev_shared
  sta ev_clrv
  ; legal checked both cells on this board before scoring the drop.
  lda #0
  ldy bi_p
  sta board,y
  ldy bi_q
  sta board,y
  rts

; ------------------------------------------------------------- built-in CPU (no copro)
; Weaker on-6502 opponent: scores the 32 (column, orientation) straight drops from the
; current row, 4 per frame; the 9th frame hands the best one to the row-plan driver.
; Start at 20 plus weighted row depth. Score neighbors, completed runs
; and setups, then apply personality noise and the top-out penalty.
BI = $03AC + PNUM * 10
bi_c  = BI+0
bi_best = BI+1
bi_bc = BI+2
bi_n  = BI+3
bi_germs = BI+4             ; unique germs in the best landing
speed_notice = BI+6          ; separate timer per bottle
bi_y  = BI+5
bi_p  = BI+7
bi_s  = BI+8
bi_c2 = BI+9
bi_k  = pl_k

bi_think:
  lda bi_c
  cmp #32
  bcc @eval
  lda bi_best
  bne @use
  lda px
  sta ai_fin
  lda po
  sta ai_o
  jmp @fin
@use:
  lda bi_bc
  lsr a
  lsr a
  sta ai_fin
  lda bi_bc
  and #3
  sta ai_o
@fin:
  lda pflags
  and #4
  beq @fn
  ldx #PLAYER_OFFSET
  jsr ::P1::mistake
@fn:
  jsr straight_row
  jsr bi_plan
  lda #2
  sta ai_have
  rts
@eval:
  ; Scan columns even when the first candidate cannot fit at the left wall.
  cmp #0
  bne :+
  lda H_VT
  ldx #PLAYER_OFFSET
  ldy #>board
  jsr ::P1::landing_deadlines
  lda bi_n
  bne @prepared
  jsr ev_columns
@prepared:
  lda BI_LIMIT
  asl                       ; recheck open lanes or an interrupted half-search
  bne :+
  jsr bi_routes
:
  ; Use the current bottle and its adjacent idle mask.
  lda #<board
  sta ptr
  lda #>board
  sta ptr+1
  ; Equal colors make the swapped poses redundant unless this
  ; style adds independent noise to each score. Keep one column
  ; per tick and the same handoff time in either case.
  lda k_nz
  bne @four
  lda cur_a
  cmp cur_b
  bne @four
  lda #2
  bne @count
@four:
  lda #4
@count:
  sta bi_n
@loop:
  jsr bi_cand
  inc bi_c
  dec bi_n
  bne @loop
  lda bi_c
  clc
  adc #2
  and #$FC
  sta bi_c
  rts

; If the pair has not descended, the forward search that admitted
; the selected landing still holds. The opponent uses the same work
; page, so restore this side's rows before backtracking. Blocked late starts
; and intentional mistakes need the general route planner.
bi_plan:
  lda pflags
  and #4
  bne @fresh
  lda bi_best
  beq @fresh
  ldx py
  beq :+
  jsr build_row
  ldx py
  lda PL_LV,x
  eor #$FF
  ldx ai_fin
  and ::P1::landing_span,x
  bne @fresh
  beq @open
:
  lda BI_LIMIT
  bne @obstructed
@open:
  ; An open spawn lane connects the starting pose to every
  ; legal straight descent. The scorer already checked the drop.
  ; Backtracking would choose the same pose on every row.
  lda ai_o
  asl
  asl
  asl
  ora ai_fin
  ldx ai_ty
@straight:
  sta PLAN,x
  dex
  bpl @straight
  lda #1
  sta ai_ok
  rts
@obstructed:
  jsr build_masks
  ldx #15
@restore:
  .repeat 4, block
    lda BI_ROUTES+block*16,x
    sta PL_RCH+block*16,x
  .endrepeat
  dex
  bpl @restore
  lda #0
  sta ai_ok
  jmp plan_target
@fresh:
  jmp plan_rows

bi_cand:
  lda bi_c
  and #3
  sta lo_
  lda bi_c
  lsr a
  lsr a
  sta lx
  ldx py
  stx ly
  jsr legal
  bcs :+
  rts
:
  jsr landing_row
  stx bi_y
  lda BI_FIRST+5          ; all five presses fit above the first fall if zero
  beq @geometry
  ldy lx
  lda ::P1::landing_shifts,y
  ldy lo_
  clc
  adc ::P1::landing_turns,y
  tay
  txa
  cmp BI_FIRST,y
  bcc @reject
  ; Descent during scoring does not erase a missed crossing deadline.
  jsr ::P1::can_cross
  bcs @geometry
@reject:
  rts
@geometry:
  lda BI_LIMIT
  beq @score
  txa
  asl
  asl
  ora lo_
  tay
  lda BI_ROUTES,y
  ldy lx
  and bit_tab,y
  bne @score
  rts                     ; legal at rest, unreachable from the neck
@score:
  txa
  asl
  asl
  asl
  ora lx
  sta bi_p
  ; The depth weight is 0..3. Add the row that many times.
  lda #20
  ldx k_wr
  beq @b0
@bm:
  clc
  adc bi_y
  dex
  bne @bm
@b0:
  sta bi_s
  ; Bit 1 swaps colors, bit 0 puts the partner above the anchor.
  lda cur_a
  ldx cur_b
  ldy lo_
  cpy #2
  bcc :+
  lda cur_b
  ldx cur_a
:
  stx bi_c2
  pha                       ; score neighbours on the unmodified bottle
  ldy bi_p
  jsr bi_cell
  ldy bi_p
  lda lo_
  lsr
  bcc @right
  tya
  sec
  sbc #8
  bcc @tot                 ; upper half clipped at the neck
  tay
  bcs @partner
@right:
  iny
@partner:
  lda bi_c2
  jsr bi_cell
@tot:
  ; Only the run scans see the pair. A clipped pair has q = p,
  ; so the visible anchor must be written last.
  ldy bi_q
  lda bi_c2
  sta board,y
  pla
  ldy bi_p
  sta board,y
  jsr ev_clear_bonus
  lda k_nz
  beq @tp
  ldx #PLAYER_OFFSET
  jsr ::P1::cpu_rand
  and k_nz
  jsr bi_add
@tp:
  lda bi_y
  cmp k_tp
  bcs @cmp
  lda bi_s
  sec
  sbc #24
  bcs @st
  lda #1
@st:
  sta bi_s
@cmp:
  lda bi_s
  cmp bi_best
  bcc @r
  bne @take
  cmp #255
  bne @r
  ldx ev_clrv
  cpx bi_germs
  bcc @r
  beq @r
@take:
  sta bi_best
  lda ev_clrv
  sta bi_germs
  lda bi_c
  sta bi_bc
@r:
  rts

bi_cell:                   ; A = colour, Y = cell index; neighbours -> bi_s
  sta bi_k
  sty bi_q
  ; column run below: +6 per same-colour cell (germ +4 more), 3 below = a clear (+24)
  ldx #0
@dl:
  cpy #120
  bcs @de
  lda board+8,y
  and #3
  cmp bi_k
  bne @dm
  lda board+8,y
  and #4
  beq @dg
  lda k_wg
  jsr bi_add
@dg:
  lda k_wm
  jsr bi_add
  inx
  tya
  clc
  adc #8
  tay
  cpx #3
  bcc @dl
  lda k_wc
  jsr bi_add
  jmp @de
@dm:
  cpx #0                   ; first cell below is another colour: burying penalty
  bne @de
  lda board+8,y
  beq @de
  lda bi_s
  sec
  sbc #6
  bcs @dp
  lda #0
@dp:
  sta bi_s
@de:
@l:
  lda bi_q
  and #7
  beq @rt
  ldy bi_q
  lda board-1,y
  jsr bi_nb
@rt:
  lda bi_q
  and #7
  cmp #7
  beq @e
  ldy bi_q
  lda board+1,y
  jsr bi_nb
@e:
  rts

bi_nb:
  tax
  and #3
  beq @r
  cmp bi_k
  bne @mis
  lda #4
  jsr bi_add
  txa
  and #4
  beq @r
  lda k_wg
  jsr bi_add
@r:
  rts
@mis:
  lda bi_s
  beq @r
  dec bi_s
  rts

bi_add:                    ; bi_s += A, saturating at 255
  clc
  adc bi_s
  bcc @o
  lda #255
@o:
  sta bi_s
  rts

; avatar with mood: tmp2 = x, X = y, Y = slot (0/16).  Victory bounce + dance flip,
; defeat sink + pale palette + shiver, hop on a clear, shake in danger, idle bob.
avatar_anim:
.if PNUM = 0
  lda exp_mode             ; Training / Puzzle: the professor tutor takes the avatar slot
  beq :+
  jmp tutor_game
:
.endif
  lda avatar
  sta tmp5
  lda state
  sta tmp4
  lda junk_warning
  bpl :+
  and #2
  jmp avatar_mood
:
  jsr shake_cells
  jmp avatar_mood
shake_cells:
  ; Shake only for stacks near the neck, rows 2-3, columns 2-5.
  lda board+18
  ora board+19
  ora board+20
  ora board+21
  ora board+26
  ora board+27
  ora board+28
  ora board+29
  rts

; ---- CPU personality / difficulty layer
.if PNUM = 0
; Keep the RNG, difficulty settings and per-capsule decisions independent.
; All helpers take and preserve X = PLAYER_OFFSET.
cpu_rand:                  ; 8-bit Galois LFSR (x^8+x^4+x^3+x^2+1)
  lda crng,x
  asl a
  bcc @n
  eor #$1D
@n:
  sta crng,x
  rts

cpu_roll:                  ; per-capsule seeded decisions
  lda #0
  sta pflags,x
  lda k_soft,x
  cmp #1
  beq @s
  cmp #2
  bne @a
  jsr cpu_rand
  and #1
  beq @a
@s:
  lda #1
  sta pflags,x
@a:
  jsr cpu_rand
  cmp k_alt,x
  bcs @b
  lda pflags,x
  ora #2
  sta pflags,x
@b:
  jsr cpu_rand
  cmp k_mist,x
  bcs @r
  lda pflags,x
  ora #4
  sta pflags,x
  lda cpu,x
  beq @r
  inc mist_n,x
  bne @r
  inc mist_n+1,x
@r:
  rts

mistake:                   ; nudge the chosen target: wrong rotation or column +-1
  jsr cpu_rand
  and #3
  beq @rot
  and #1
  beq @lf
  lda ai_fin,x
  cmp #7
  bcs @lf
  inc ai_fin,x
  jmp @fix
@lf:
  lda ai_fin,x
  beq @rt
  dec ai_fin,x
  jmp @fix
@rt:
  inc ai_fin,x
  jmp @fix
@rot:
  lda ai_o,x
  clc
  adc #1
  and #3
  sta ai_o,x
@fix:
  lda ai_o,x
  and #1
  bne @x
  lda ai_fin,x
  cmp #7
  bcc @x
  lda #6
  sta ai_fin,x
@x:
  rts

.pushseg
.segment "CODE"
hum_pp:
  lda k_pace,x
  clc
  adc #HUM_GAP
  cmp #HUM_REP
  bcs @c
  lda #HUM_REP
@c:
  cmp #16
  bcc @r
  lda #15
@r:
  rts

.popseg
.endif

; ---------------------------------------------------------------- human input limits (Dec 2026)
; Carmelo 2026-12-07: the CPU gets the same inputs, reaction windows and rules as a human, only
; more precision (replaces the 2026-09-25 allowance for 1 press / 2 frames). One cap for every
; difficulty; a difficulty may be slower (k_pace), never faster:
;  - same button (LEFT/RIGHT as one d-pad thumb, A/B as one, DOWN) re-pressed >= HUM_REP frames
;    apart (4 f = 15 Hz, the top of elite NES hyper-tapping, ~10-15 Hz sustained);
;  - any two new presses, whatever the buttons, >= HUM_GAP (+k_pace) frames apart, at most one new
;    button per frame (two thumbs alternating: 2 f = 33 ms);
;  - holding is always allowed (DAS 16/6 and soft drop come from the game rules, as for a human);
;  - first input >= HUM_REACT frames after the spawn (+personality, +0..3 jitter), clamped to the
;    copro reach model's first-move frame (tlat) so the planner never assumes a later start.
; The copro is told the same tap period (pp = max(HUM_REP, HUM_GAP + k_pace)) in copro_publish.
HUM_REP       = 4
HUM_GAP       = 4           ; Carmelo 2026-12-07 19:37: ANY two new presses >= 4 f (+k_pace), whatever the buttons
HUM_REACT     = 12
HUM_REACT_MAX = 19          ; copro cfg tlat (first move the reach mask assumes)
HUM_SLOW      = 24          ; k_react from here on (EASY) is not clamped to tlat
HB    = $0170 + PNUM*8      ; free stack-page bytes above the planner scratch (PL_RCH ends $016F)
H_LAST = HB+0               ; buttons sent last frame
H_ANY  = HB+1               ; frames since the last new press (any button)
H_LR   = HB+2               ; ... LEFT/RIGHT
H_AB   = HB+3               ; ... A/B
H_DN   = HB+4               ; ... DOWN
H_VPY  = HB+5               ; last row seen (gravity is judged from visible drops, not the counter)
H_VT   = HB+6               ; frames since the capsule was last seen to drop (or the throw ended)
H_NEW  = HB+7
drive:
  lda py                   ; what a human sees: did the capsule drop since last frame?
  cmp H_VPY
  beq @seen
  sta H_VPY
  lda #0
  sta H_VT
@seen:
  jsr drive_core
  ldx #PNUM*8
  ldy #PLAYER_OFFSET
.if PNUM = 1
  jmp ::P1::limit_input
.else
; X indexes the two eight-byte histories, Y indexes player fields.
; The planners choose their own buttons. Both obey the same limits.
limit_input:
  .repeat 4, age
    inc H_ANY+age,x
    bne :+
    dec H_ANY+age,x
:
  .endrepeat
  lda btn,y
  eor H_LAST,x
  and btn,y
  beq @fin
  sta H_NEW,x
  lda H_ANY,x
  sec
  sbc k_pace,y
  bcc @block
  cmp #HUM_GAP
  bcc @block
  ; Accept the first requested class in priority order. A class
  ; still on cooldown blocks that frame, even with another request.
  lda H_NEW,x
  and #(BTN_A|BTN_B)
  beq @lateral
  lda H_AB,x
  cmp #HUM_REP
  bcc @block
  lda #0
  sta H_AB,x
  lda H_NEW,x
  and #(BTN_A|BTN_B)
  bne @apply
@lateral:
  lda H_NEW,x
  and #(BTN_LEFT|BTN_RIGHT)
  beq @down
  lda H_LR,x
  cmp #HUM_REP
  bcc @block
  lda #0
  sta H_LR,x
  lda H_NEW,x
  and #(BTN_LEFT|BTN_RIGHT)
  bne @apply
@down:
  lda H_NEW,x
  and #BTN_DOWN
  beq @fin
  lda H_DN,x
  cmp #HUM_REP
  bcc @block
  lda #0
  sta H_DN,x
  lda #BTN_DOWN
@apply:
  sta H_NEW,x
  lda #0
  sta H_ANY,x
  lda btn,y
  and H_LAST,x
  ora H_NEW,x
  bne @store
@block:
  lda btn,y
  and H_LAST,x
@store:
  sta btn,y
@fin:
  lda btn,y
  sta H_LAST,x
  lda throw_t,y
  bne @r
  inc H_VT,x
  bne @r
  dec H_VT,x
@r:
  rts
.endif

drive_core:
  lda #0
  sta btn
  lda state
  cmp #ST_FALL
  beq @f
  rts
@f:
  lda react_t              ; reaction delay from the spawn (the throw counts): no input yet
  beq @f2
  dec react_t
  ; Alternate the two searches over the first four throw ticks.
  ; A negative limit means this side still needs rows 8 to 15.
  lda throw_t
  cmp #(THROW_F-PNUM-2)
  bne :+
  lda BI_LIMIT
  bpl @wait
  jmp bi_finish
:
  cmp #(THROW_F-PNUM)
  bne @wait
  lda pflags
  and #2
  bne @prepare
  lda copro_ok
  and #(1 << PNUM)
  bne @wait
@prepare:
  ; Scan columns on the staggered reaction tick. The bottle stays frozen
  ; until this capsule locks. bi_n is idle until scoring starts.
  jsr ev_columns
  stx bi_n                    ; $FF marks prepared columns
  jmp bi_routes
@wait:
  rts
@f2:
  lda ai_have
  cmp #2
  bne @nf
  jmp @have                ; final plan in force
@nf:
  lda pflags
  and #2
  bne @bi                  ; personality: this capsule uses the built-in pick
  lda copro_ok
  and #(1 << PNUM)
  bne @cop
@bi:
  jmp bi_think             ; no copro: built-in 6502 CPU picks the target (over 9 frames)
@cop:
  lda WIN+$84
  bne @a0
  ; ANYTIME: the copro live-publishes its running best ($86 = $FF until it has one).
  ; Steer toward it while the search refines, like the copro cart does; never wait.
  lda WIN+$86
  cmp #4
  bcs @lnone
  ldx WIN+$85
  cpx #8
  bcs @lnone
  cmp WIN+$86              ; torn-read guard
  bne @lnone
  cmp ai_lo
  bne @adopt
  cpx ai_lc
  bne @adopt
@lnone:
  lda ai_have
  beq @lr
  jmp @have
@lr:
  rts
@adopt:
  sta ai_lo
  stx ai_lc
  stx ai_fin
  tax
  lda o4_to_o,x
  sta ai_o
  jsr straight_row
  jsr plan_rows
  lda #1
  sta ai_have
  rts
@a0:
  lda WIN+$85
  cmp #8
  bcc @a1
  rts
@a1:
  sta ai_fin
  ldx WIN+$86
  cpx #4
  bcc @a2
  rts
@a2:
  lda o4_to_o,x
  sta ai_o
  lda pflags
  and #4
  beq @a3
  ldx #PLAYER_OFFSET
  jsr ::P1::mistake
  jmp @nt
@a3:
  lda k_tuck
  beq @nt
  lda WIN+$87
  cmp #8
  bcs @nt
  lda WIN+$88
  cmp #16                  ; malformed trigger would index beyond the route masks
  bcs @nt
  sta ai_ty
  lda k_sdt                ; latency-aware (bit2): a tuck whose trigger row the capsule has
  and #4                   ; already passed (the answer came late) cannot be executed any more;
  beq @pl                  ; take the straight drop to the answer's column instead
  lda ai_ty
  cmp py
  bcs @pl
  jmp @nt
@nt:
  jsr straight_row
@pl:
  jsr plan_rows
  lda #2
  sta ai_have
@have:
  ; also steer during the throw so the AI gets the same neck-entry window as a human
@hv:
  ; will gravity move the pill down this frame?  (pcnt+1 > g and the cell below is free)
  lda py
  sta pl_yy
  ldx #PLAYER_OFFSET
  jsr P1::fall_threshold      ; predict from the visible drop timer
  cmp H_VT                 ; drop the player saw (H_VT), not the hidden gravity counter
  beq @dn
  bcs @nodrop
@dn:
  jsr P1::drop_legal
  bcc @nodrop
  inc pl_yy
@nodrop:
  ; want = PLAN[yy] (yy <= ai_ty) else the target state
  lda ai_o
  asl a
  asl a
  asl a
  ora ai_fin
  sta pl_want
  lda ai_ok
  beq @w1
  lda ai_ty
  cmp pl_yy
  bcc @w1
  ldx pl_yy
  lda PLAN,x
  sta pl_want
@w1:
  lda po
  asl a
  asl a
  asl a
  ora px
  sta pl_cur
  cmp pl_want
  bne @move
  ; no move this frame: soft-drop if every remaining planned row is this state
  lda ai_ok
  beq @down
  ldx pl_yy
@sc:
  cpx ai_ty
  beq @sc1
  bcs @down
@sc1:
  lda PLAN,x
  cmp pl_cur
  bne @chg
  inx
  jmp @sc
@chg:                      ; X = first row where the plan changes state (a tuck / sidestep)
  lda k_sdt                ; human-style tuck: soft-drop to just above that row (a drop is at
  and #1                   ; most one row per frame, so >= 2 rows of clearance keeps us above it),
  beq @idle
  txa                      ; then release DOWN so gravity brings the capsule onto the tuck row
  sec                      ; with its full gravity period for the lateral tap
  sbc pl_yy
  cmp #2
  bcc @idle
@down:
  lda ai_have              ; live (not yet DONE) target: steer only, never soft-drop --
  cmp #2                   ; the final answer may be a tuck under an overhang
  beq @dk                  ; (unless the personality takes that risk: k_live)
  lda k_live
  beq @idle
  lda k_sdt                ; latency-aware (bit2): on a live answer, soft-drop only while the
  and #4                   ; capsule is well above the stack, so a late DONE tuck stays reachable
  beq @dk
  jsr live_drop_ok
  bcc @idle
@dk:
  lda pflags
  and #1
  beq @idle
  lda #BTN_DOWN
  sta btn
@idle:
  rts
@move:
  ldx pl_yy
  jsr build_row
  lda pl_want
  jsr set_single
  lda #16
  sta pl_k
@bl:
  ; cur in pl_sa ?
  lda pl_cur
  lsr a
  lsr a
  lsr a
  tax
  lda pl_cur
  and #7
  tay
  lda pl_sa,x
  and bit_tab,y
  bne @found
  ldx #3
@cp:
  lda pl_sa,x
  sta pl_sc,x
  dex
  bpl @cp
  ldy pl_yy
  jsr pred_step
  lda pl_chg
  beq :+
  dec pl_k
  bne @bl
:
  jmp @greedy
@found:
  ; The leading half can land on a lip before the planned vertical
  ; turn, even below the neck. Turn on the approach when legal.
  lda po
  bne @shift_first
  lda pl_want
  and #8
  beq @shift_first
  lda pl_yy
  cmp ai_ty
  bcs @shift_first
  ldy px
  cpy #6
  bcs @shift_first
  iny
  cpy ai_fin
  bne @shift_first
  asl
  asl
  asl
  ora px
@look:
  clc
  adc #8
  bmi @shift_first
  tay
  lda board,y
  bne @shift_first
  lda board+2,y
  bne @turn
  tya
  bpl @look
@turn:
  lda pl_want
  lsr
  lsr
  lsr
  jsr rot_result
  bcs @ta
@shift_first:
  ; pick a move from cur landing in pl_sc (distance one less)
  lda px
  beq @tr
  sec
  sbc #1
  sta tmp4
  lda po
  sta tmp5
  jsr in_sc_legal
  bcc @tr
  lda #BTN_LEFT
  jmp @lat
@tr:
  lda px
  cmp #7
  bcs @ta
  adc #1
  sta tmp4
  lda po
  sta tmp5
  jsr in_sc_legal
  bcc @ta
  lda #BTN_RIGHT
  jmp @lat
@ta:
  lda po
  sec
  sbc #1
  and #3
  jsr rot_result
  bcc @tb
  lda #BTN_A
  jmp @rot
@tb:
  lda po
  clc
  adc #1
  and #3
  jsr rot_result
  bcc @greedy
  lda #BTN_B
  jmp @rot
@greedy:                   ; fallback: rotate, then tap toward the column
  lda po
  cmp ai_o
  beq @gc
  lda ai_o
  sec
  sbc po
  and #3
  cmp #3
  beq @ga
  lda #BTN_B
  jmp @rot
@ga:
  lda #BTN_A
  jmp @rot
@gc:
  lda px
  cmp ai_fin
  bne @gn
  lda ai_have
  cmp #2
  beq @gk                  ; live target: no soft drop before DONE
  lda k_live
  beq @gx
@gk:
  lda pflags
  and #1
  beq @gx
  lda #BTN_DOWN
  sta btn
@gx:
  rts
@gn:
  bcc @gr
  lda #BTN_LEFT
  jmp @lat
@gr:
  lda #BTN_RIGHT
@lat:
  sta tmp0
  and prev
  bne @rel
  lda tmp0
  sta btn
@rel:
  rts
@rot:
  sta tmp0
  lda prev
  and #(BTN_A|BTN_B)
  bne @rel
  lda tmp0
  sta btn
  rts

; C=1 if the capsule (anchor row py) is at least 3 rows above the highest occupied cell
live_drop_ok:
  ldy #0
@s:
  lda board,y
  bne @f
  iny
  cpy #128
  bne @s
@f:
  tya
  lsr a
  lsr a
  lsr a                    ; top occupied row (16 = empty board)
  sec
  sbc #3
  bcc @no
  cmp py                   ; C = (top - 3) >= py
  rts
@no:
  clc
  rts

; rotation of cur to orientation A at row pl_yy: C=1 if the result is legal and in pl_sc
rot_result:
  sta tmp5
  lda px
  sta tmp4
  jsr in_sc_legal
  bcs @y
  bne @n                   ; legal but not in pl_sc
  lda tmp5
  and #1
  bne @n                   ; vertical: no kick
  lda tmp4
  beq @n
  dec tmp4                 ; horizontal: one left kick
  jmp in_sc_legal
@y: rts
@n: clc
  rts
