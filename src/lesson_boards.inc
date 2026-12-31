; Lesson records stay in the same bank as the common preset loader.
; The final sentinel supplies the last length by low-byte subtraction.
.pushseg
.segment "BANK2_RO"
trn_rec_lo:
.repeat TRN_LESSONS+1, number
  .byte <.ident(.sprintf("trn_rec_%d",number))
.endrepeat

.macro lesson number, budget, objective, param, speed_id
  .ident(.sprintf("trn_rec_%d",number)):
  .assert objective < 16, error, "lesson objective overflow"
  .assert budget <= 7 .and speed_id <= 2 .and param <= 7, error, "lesson header overflow"
  .byte objective | (param << 4)
.endmacro
.segment "BANK1_RO"
.include "build/lesson_data.inc"
.ident(.sprintf("trn_rec_%d",TRN_LESSONS)):
.repeat TRN_LESSONS, i
  .assert .ident(.sprintf("trn_rec_%d",i+1)) - .ident(.sprintf("trn_rec_%d",i)) < 256, error, "lesson pointer wrap"
.endrepeat

.popseg
