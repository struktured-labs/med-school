; Capsule throw arcs, index = throw_t-1 (Med School design)
thr_x_1p: .byte 120,120,120,120,120,122,124,127,130,133,136,139,143,147,151,155,159,163,167,172,177,182,187,192
thr_y_1p: .byte 75,70,65,60,55,51,47,44,41,38,36,34,32,31,30,30,33,36,39,40,41,43,45,47
thr_y_vs: .byte 76,74,72,69,67,66,64,62,61,59,58,57,56,55,55,54,54,54,53,53,54,54,54,55
.assert thr_y_1p-thr_x_1p = THROW_F, error, "solo horizontal arc length"
.assert thr_y_vs-thr_y_1p = THROW_F, error, "solo vertical arc length"
.assert *-thr_y_vs = THROW_F, error, "VS vertical arc length"
