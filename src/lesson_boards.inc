; Training board headers, queues and packed cells. IDs are zero-based.
.pushseg
.segment "BANK2_RO"
trn_rec_lo:
.repeat TRN_LESSONS, number
  .byte <.ident(.sprintf("trn_rec_%d",number))
.endrepeat

; The low-byte table stays in the loader bank. Store the early records with
; the coach text. Both banks use the same packed format.
TRN_SPLIT = TRN_FIRST_PAGE
.segment "BANK1_RO"
.macro lesson number, budget, objective, param, speed_id, count
  .if number = TRN_SPLIT
    .segment "BANK2_RO"
trn_second_base:
  .endif
  .ident(.sprintf("trn_rec_%d",number)):
  .assert budget <= 7 .and speed_id <= 2 .and param <= 7, error, "lesson header overflow"
  .byte budget | (speed_id << 3) | (param << 5), objective, count
.endmacro
.include "build/lesson_data.inc"
.repeat TRN_LESSONS-1, i
  .if i+1 <> TRN_SPLIT
    .assert .ident(.sprintf("trn_rec_%d",i+1)) - .ident(.sprintf("trn_rec_%d",i)) < 256, error, "lesson pointer wrap"
  .endif
.endrepeat
.popseg
