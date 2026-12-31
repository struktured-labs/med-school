; Training board headers, queues and packed cells. IDs are zero-based.
.pushseg
.segment "BANK2_RO"
trn_rec_lo:
.repeat TRN_LESSONS, number
  .byte <.ident(.sprintf("trn_rec_%d",number))
.endrepeat
trn_rec_hi:
.repeat TRN_LESSONS, number
  .byte >.ident(.sprintf("trn_rec_%d",number))
.endrepeat

; Pointer arrays stay in the loader bank. Store the early records with
; the coach text. Both banks use the same packed format.
TRN_SPLIT = 33
.segment "BANK1_RO"
.macro lesson number, budget, objective, param, speed_id, count
  .if number = TRN_SPLIT
    .segment "BANK2_RO"
  .endif
  .ident(.sprintf("trn_par_%d",number)) = budget
  .ident(.sprintf("trn_rec_%d",number)):
  .assert budget <= 7 .and speed_id <= 2 .and param <= 7, error, "lesson header overflow"
  .byte budget | (speed_id << 3) | (param << 5), objective, count
.endmacro
.include "build/lesson_data.inc"
.popseg
