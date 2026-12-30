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

; The picker reads only the budget in Bank 1. Store board data once in
; Bank 2 beside the common loader, with the budget defined by the header.
.macro lesson number, budget, objective, param, speed_id, count
  .ident(.sprintf("trn_par_%d",number)) = budget
  .ident(.sprintf("trn_rec_%d",number)):
  .assert budget <= 7 .and speed_id <= 2 .and param <= 7, error, "lesson header overflow"
  .byte number, budget | (speed_id << 3) | (param << 5), objective, count
.endmacro
.include "build/lesson_data.inc"
.popseg
