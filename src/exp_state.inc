; =====================================================================
;  Phase 1 Expansion State & Persistent SRAM Layout
;  Volatile working state lives in SRAM $7810-$784F and the idle second player.
;  Persistent save data lives inside the active dual-slot SRAM payload
;  at (sram_slot_ptr) + $10 .. +$BFF (atomic CRC-16 via sram_begin/commit).
; =====================================================================

; --- Expansion Activity Mode ($7810)
EXP_NONE     = 0
EXP_TRAINING = 1
EXP_PUZZLE   = 2

; --- Expansion UI Screen ($7811, active when main mode == 3)
ESCR_NONE      = 0
ESCR_TRN_PICK  = 1       ; Bank 1: Residency lesson picker
ESCR_TRN_COACH = 2       ; Bank 1: Mascot instructor coach card
ESCR_TRN_RES   = 3       ; Bank 1: Lesson pass/fail result card
ESCR_PUZ_PICK  = 4       ; Bank 2: Case Files category/diff/case picker
ESCR_PUZ_RES   = 5       ; Bank 2: Puzzle solved/fail result card
ESCR_RECORDS   = 6       ; Bank 2: Records & Leaderboards screen

; --- Objective types (shared by Training and Puzzle)
OBJ_CLEAR_ALL  = 0       ; clear all viruses
OBJ_CHAIN_2X   = 1       ; clear all viruses AND trigger >= 2 gravity waves
OBJ_COMBO_2L   = 2       ; clear all viruses AND >= 2 lines in a single lock
OBJ_NECK_CLR   = 3       ; clear all viruses AND rows 0..3 cols 3..4 empty

; Fellowship drills (Training only)
OBJ_EMPTY       = 4      ; leave no capsule halves behind
OBJ_SEND        = 5      ; count locks sending two or more lines
OBJ_TIME        = 6      ; obj_param seconds of active play, including resolution
OBJ_PULSE       = 9      ; minimum total lines over all drops
OBJ_HOLD        = 10     ; any clearing drop must finish the case
OBJ_RUN         = 8      ; count capsules that clear a line
OBJ_RELAY       = 7      ; count locks with at least two waves
exp_successes   = $783E  ; qualifying locks this attempt

; --- Grade codes
GR_NONE = 0
GR_D    = 1
GR_C    = 2
GR_B    = 3
GR_A    = 4
GR_S    = 5

; --- Volatile Expansion RAM ($7810-$784F, $A7-$E5)
exp_mode        = $7810  ; 0 normal, 1 training, 2 puzzle
exp_screen      = $7811  ; ESCR_*
exp_lesson      = $7812  ; 0..84
exp_puz_cat     = $7813  ; 0..13 original, 14 Random, 15 Daily, 16 expansion
exp_puz_diff    = $7814  ; 0..2 (EASY, MED, HARD)
exp_puz_idx     = $7815  ; 0..251 original or 0..251 expansion
exp_puz_sub     = $7816  ; 0..5 sub-index inside bucket
exp_caps_used   = $7817  ; capsules locked so far in drill/puzzle
exp_caps_par    = $7818  ; par / max capsule budget
exp_obj_type    = $7819  ; OBJ_*
exp_obj_param   = $781A
exp_max_chain   = $781B  ; max gravity waves in any single lock
exp_max_lines   = $781C  ; max lines cleared in any single lock
exp_retries     = $781D  ; nonzero after any retry on this drill/puzzle
exp_result      = $781E  ; 0 playing, 1 pass, 2 fail
exp_grade       = $781F  ; GR_*
exp_daily_step  = $7820  ; 0..4 in Daily Dose gauntlet
exp_daily_ok    = $7821  ; solved count in current Daily Dose
exp_puz_rng     = $7822  ; [2] 16-bit xorshift RNG for puzzle randomizer
exp_cur_waves   = $7824  ; gravity wave counter within current lock
exp_cursor      = $7825  ; UI cursor row
exp_dirty       = $7826  ; UI redraw request
exp_cells       = exp_dirty  ; settled count during play, picker is inactive
exp_lock_flag   = $7827  ; 1 = capsule just finished resolving (st_check @none)
exp_orig_mode   = $7828  ; saved cfg_mode
exp_stars       = $7829  ; stars earned on current lesson (1..3)
; Solo never runs a lesson. Remember its last checkpoint until start_match,
; including across the graduation scene. Zero means no score recorded yet.
solo_slot       = exp_stars
exp_puz_list    = $782A  ; [5] 5 puzzle IDs for Daily Dose gauntlet
vs_received     = exp_puz_list   ; [2] halves admitted this round, capped at 100
solo_tens       = exp_puz_list+2 ; groups of ten solo locks, independent of gravity
solo_clock_hi   = exp_puz_list+3 ; solo and VS, whole 65536-frame intervals
solo_peak       = exp_puz_list+4 ; max waves per lock during a solo stage
exp_arm         = $782F  ; 1 after release. Bit 7 stages picker text. Other screens use 2–4 for study or review.
exp_tmp0        = $7830
exp_tmp1        = $7831
exp_tmp2        = $7832
solo_start      = exp_caps_used ; [3] stage entry score, solo only
solo_before     = exp_tmp0  ; [3] score before this solo lock
exp_tmp3        = $7833
drop_removed    = $F9      ; distinct P1 cells cleared since lock, before trophy scratch
exp_tmp4        = $7834
exp_tmp5        = $7835
solo_best       = exp_tmp5  ; live target pending, then leader flag on results
exp_tmp6        = $7836
exp_tmp7        = $7837
exp_cur_lines   = $7838  ; lines cleared in current lock (persisted across st_check)
exp_in_daily    = $7839  ; 1 while playing a Daily Dose gauntlet
exp_ui_ptr      = $FD    ; [2] ZP pointer (shared with pc_ptr/SRAM_DST_ZP; never overlaps)

; --- Persistent SRAM Slot Offsets (relative to active slot $6000 or $6C00)
;   +$00..+$0F : 16-byte slot header (owned by sram.inc)
;   +$10..+$1F : Global profile counters (16 bytes)
SV_1P_GAMES     = $10    ; 1B
SV_PUZ_SOLVED   = $11    ; 1B (0..252)
SV_PUZ_STREAK   = $12    ; 1B current puzzle streak
SV_PUZ_BEST_STR = $13    ; 1B best puzzle streak
SV_DAILY_BEST   = $14    ; 1B best Daily Dose score (0..5)
SV_RES_CLEARED  = $15    ; 1B Residency lessons cleared (0..85)
SV_RES_STARS    = $16    ; 1B Residency total stars (0..255)
SV_VS_WINS      = $17    ; 1B VS CPU total match wins
SV_FALL         = $1A    ; zero NORMAL or STILL_PAGE
STILL_PAGE      = 9      ; +$910 profile, +$9C0 grades
STILL_TRIED     = 11     ; +$B00 attempted cases
puz_page        = $C6  ; gap after seven drop columns
.assert STILL_TRIED*$100 + PUZ_COUNT <= SRAM_SLOT_SIZE, error, "STILL history exceeds slot"
; Both attempted tables retain 0 unseen and 1 attempted without time.
; Values 2..236 encode the high byte of a best time in frames plus 2.
; Low bytes occupy unused gaps in Mirror and STILL. Existing slot CRC
; covers both halves. No conversion or write is required at boot.
SV_TIME_NORMAL = $4C0
SV_TIME_STILL = $420
SV_TIME_LATE = $8C0
TIME_SPLIT = 96
.assert SV_TIME_NORMAL + PUZ_COUNT <= $5C0, error, "Mirror grades"
.assert SV_TIME_STILL + TIME_SPLIT <= $480, error, "Mirror list"
.assert SV_TIME_LATE + TIME_SPLIT >= $920 .and SV_TIME_LATE + PUZ_COUNT <= $9C0, error, "STILL grades"
SV_LAST_PUZZLE  = $19    ; one-based, zero for old saves
SV_TRIED_PAGE   = 8      ; +$800..+$8FB, $01 for cases played
.assert SV_TRIED_PAGE*$100 >= $7D4 .and SV_TRIED_PAGE*$100 + PUZ_COUNT <= SRAM_SLOT_SIZE, error, "case history outside slot"
SV_STREAK_CASE  = $18    ; 1B last clear in current streak, one-based or zero
;   +$20..+$4F : 1P High Scores (6 entries x 8 bytes = 48 bytes)
;     +0..+2: score[3] (LE, units of 100)
;     +3: level, +4: speed, +5: grade (1..5), +6: avatar, +7: flags (bit0=valid)
SV_1P_BOARD     = $20
SV_1P_SLOTS     = 6
; +$50..+$7F was reserved. VS CPU records use the win count at $17.
; Keep $50..$57 intact. Six more clocks per fall setting and six
; two-mode grade bytes fit before Training. The tag is set on first use.
SV_END_GRADES = $58
SV_END_CLOCKS = $5E
SV_END_TAG = $76
END_CASES = 6
;   +$80..+$BF : Training Residency Lessons (16 lessons x 4 bytes = 64 bytes)
;     +0: completed (0/1), +1: best_grade (1..5), +2: best_caps, +3: best_stars (1..3)
SV_TRN_BASE     = $80
;   +$1C0..+$27F: lessons 17..64 use the same four-byte records, one
;   page above the linear offset. Version 1 initializes this area to zero.
TRN_FIRST_PAGE  = 16
.assert SV_TRN_BASE + TRN_FIRST_PAGE * 4 = $C0, error, "Training page boundary"
;   +$C0..+$1BF: Puzzle Mode Solved Table (256 bytes; 1 byte per puzzle)
;     bit7 = solved, bits2..0 = best_grade (1..6, including S+)
SV_PUZ_BASE     = $C0

; --- Pattern Table 1 Frame & Decoration Tiles (from tools/pause_chr.py)
UI_TL    = $22
UI_TR    = $DB
UI_BL    = $24
UI_BR    = $25
UI_H     = $2C
UI_V     = $27
UI_ML    = $2A
UI_MR    = $DC
UI_DOT   = $2C
UI_BAR1  = $3B
UI_BAR2  = $3C
UI_BAR3  = $3D
UI_EMPTY = $3F
UI_CROSS = $5B
UI_PILL  = $5C
UI_VIR1  = $5D
UI_VIR2  = $5F
UI_VIR3  = $60
UI_SOLID = $12
UI_LEFT_ARROW = $83      ; PT1 setup arrow and highlighted numeric font
UI_INVERSE_ZERO = $B0
UI_ARROW = $82           ; selection arrow in PT1 (from menu-polish)

TRN_LINK = 40
; Grades 65..85 start at $380. Clocks continue at $300.
TRN_LESSONS = 85
.assert TRN_LESSONS*3 <= 255, error, "Training stars must fit in one byte"

; Personal bests, active NTSC frames in little endian. A zero entry in
; a v1 slot means no recorded finish yet, including pre-clock profiles.
SV_TRN_TIME = $280
.assert SV_TRN_BASE + $100 + 64*4 <= SV_TRN_TIME, error, "grade and time tables overlap"
; The revised-clock table checks its upper bound in exp_trampolines.inc.
trn_best     = $784E ; [2] time to beat when this attempt started
trn_race     = $A7 ; voluntary strict time goal
trn_faster   = $A8 ; 1 new best, $FF missed the race time
; The save pages are persistent. Review reuses idle internal buffers.
; See review_address for the remaining locations.
trn_step    = $AE      ; zero for overview, otherwise one-based drop
trn_waves   = $AF      ; [7]
trn_lines   = $B7      ; [7]
review_final = $BE     ; result card ends a path, lesson list or Daily Dose
trn_col     = $BF      ; [7]
trn_row     = $C7      ; [7]
trn_credit  = $CE      ; [7] 0 no per-drop goal, 1 hit, $FF miss
first_miss   = $D5     ; first drop missing a per-drop goal, one-based
puz_pauses  = $D6     ; current attempt only, outside both save slots
TRN_LAST    = $0500     ; idle second board, decoded into tile1 at results
TRN_HISTORY = PL_EM
PRESET_WORK = $A7       ; P2::new through P2::k_sdt, only during presets
.assert TRN_HISTORY + 128 = $0180, error, "preset planner overlay"

; Mirror drills use a second copy of the Training fields in the
; reserved zero-filled part of each version 1 CRC slot.
TRN_MIRROR_PAGE = 4
trn_mirror = $B6 ; 0 regular, 4 mirrored
.assert $400 + $3D4 <= SRAM_SLOT_SIZE, error, "mirror grades outside slot"

PUZ_FIELD = 16
FIELD_SET = 18
PACK_START = 36
FORK_START = 54
SPLIT_START = 72
FIELD_COUNT = 252
; A second expansion page reuses local indices for cases 505 and up.
; The file selector distinguishes the pages. Old IDs never change.
PUZ_PLUS = PUZ_FIELD+1
PLUS_FIRST = 0
PLUS_COUNT = 14*FIELD_SET
PLUS_END = PLUS_FIRST+PLUS_COUNT
PLUS_BIAS = FIELD_COUNT-PLUS_FIRST
MORE_FIRST = PLUS_FIRST+3*FIELD_SET
THREE_FIRST = MORE_FIRST+FIELD_SET
FLIP_FIRST = THREE_FIRST+FIELD_SET
SPAN_FIRST = FLIP_FIRST+FIELD_SET
TURN_FIRST = SPAN_FIRST+FIELD_SET
TRIAGE_FIRST = TURN_FIRST+FIELD_SET
SWEEP_FIRST = TRIAGE_FIRST+FIELD_SET
SALVAGE_FIRST = SWEEP_FIRST+FIELD_SET
COLOR_FIRST = SALVAGE_FIRST+FIELD_SET
AXIS_FIRST = COLOR_FIRST+FIELD_SET
GRAVITY_FIRST = AXIS_FIRST+FIELD_SET
PLUS_MARK = FIELD_COUNT+1
; A fourth page reuses high local IDs with its own bookmark and streak tags.
PUZ_RELAY = PUZ_PLUS+1
RELAY_MARK = PLUS_MARK+1
RELAY_COUNT = 14*FIELD_SET
RELAY_FIRST = FIELD_COUNT-RELAY_COUNT
MAPPED_FIRST = RELAY_FIRST+8*FIELD_SET
; Fifth page uses the final mapped file. Bookmarks use $FF and
; a one-based file index, independent of its high local IDs.
PUZ_SLOT = PUZ_RELAY+1
SLOT_COUNT = 5*FIELD_SET
SLOT_FIRST = FIELD_COUNT-SLOT_COUNT
EXPANSION_COUNT = FIELD_COUNT+PLUS_COUNT+RELAY_COUNT+SLOT_COUNT
.assert PUZ_PLUS = (PUZ_FIELD ^ 1), error, "page toggle"
.assert PLUS_END <= 255, error, "local case ID overflow"
.assert PLUS_FIRST .mod FIELD_SET = 0, error, "tier alignment"
PUZ_TOTAL = PUZ_COUNT + EXPANSION_COUNT

; Version 1 slots initialize these gaps to zero. Each side uses the
; tail after lesson 85, plus 14 bytes following the revised clocks.
SV_FIELD_LAST = $1B
SV_FIELD_STREAK = $1C
SV_FIELD_SOLVED = $1D
FIELD_GRADE = $D4
FIELD_HIGH = FIELD_GRADE + FIELD_SET
FIELD_LOW = $72
FIELD_TAIL = FIELD_HIGH + FIELD_SET
.assert FIELD_TAIL + FIELD_SET-14 <= $100, error, "field times"

; The second set keeps all earlier addresses. Grade bytes follow
; the classic STILL records. Two free regions across page boundaries
; hold the attempted/time bytes. The last four low bytes fit before
; the first extended lesson.
LATE_GRADES = $ABC
LATE_HIGH = $3FC
LATE_STILL_HIGH = $8FC
LATE_LOW = LATE_GRADES + 2*FIELD_SET
LATE_END = $1BC
.assert LATE_LOW + 2*FIELD_SET - 4 = $B00, error, "late times collide"
.assert LATE_HIGH + FIELD_SET <= $415, error, "mirror header"
.assert LATE_STILL_HIGH + FIELD_SET <= $910, error, "still header"
hint_target = $A9     ; five anchor cells, high bit for a blocked drop
