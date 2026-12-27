song_rounds = 0
song_code_blue = 1
song_pulse = 2
song_title_theme = 3
song_stage_clear = 4
song_game_over = 5
song_level_select = 6
song_vitals = 7
song_pulse_rx = 8
song_vitals_rx = 9
song_swing_rx = 10
song_trance = 11
song_weird_rx = 12
song_swing_rx_danger = 13
song_trance_danger = 14
song_weird_rx_danger = 15
song_max = 16

.if SONG_STRINGS
song_strings:
.asciiz "Rounds"
.asciiz "Code Blue"
.asciiz "Pulse"
.asciiz "Title Theme"
.asciiz "Stage Clear"
.asciiz "Game Over"
.asciiz "Level Select"
.asciiz "Vitals"
.asciiz "Swing Rx"
.asciiz "Trance"
.asciiz "Weird Rx"
.endif
