; Lesson records stay in the same bank as the common preset loader.
; The final sentinel supplies the last record end.
.pushseg
.segment "BANK2_RO"
trn_length:
.repeat TRN_LESSONS, number
  .byte .ident(.sprintf("trn_rec_%d",number+1)) - .ident(.sprintf("trn_rec_%d",number))
.endrepeat

.segment "BANK1_RO"
.include "build/lesson_data.inc"
.ident(.sprintf("trn_rec_%d",TRN_LESSONS)):
.repeat TRN_LESSONS, i
  .assert .ident(.sprintf("trn_rec_%d",i+1)) - .ident(.sprintf("trn_rec_%d",i)) < 256, error, "lesson pointer wrap"
.endrepeat

.popseg
