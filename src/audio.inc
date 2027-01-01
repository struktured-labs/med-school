; Audio glue. AUDIO=0: silent stubs. Requests are queued by game code and
; serviced inside NMI so the engine is only ever entered from one context.
.ifndef AUDIO
AUDIO = 0
.endif
.segment "ZEROPAGE"
song_req: .res 1
song_cur: .res 1
song_pend: .res 1
sfx_q: .res 1
sfx_q2: .res 1
bar_timer: .res 1
sfx_last: .res 1           ; last audio_sfx id (RAM probe for tests / debug)
mute_shadow: .res 1        ; last forced APU pulse volume (pause mute probe)
.segment "CODE"
SONG_STOP = $7F
audio_song:            ; immediate song change (A = song)
  ora #$80
  sta song_req
  rts
audio_song_bar:        ; change between Rounds/Code Blue on a bar boundary
  cmp song_cur
  beq @same
  sta song_pend
  rts
@same:
  lda #$FF
  sta song_pend
  rts
audio_sfx:             ; A = sfx id 0..12 (bitmask queues: 0..7 sfx_q, 8.. sfx_q2)
  sta sfx_last
  cmp #8
  bcs @hi
  tax
  lda sfx_bits,x
  ora sfx_q
  sta sfx_q
  rts
@hi:
  and #7
  tax
  lda sfx_bits,x
  ora sfx_q2
  sta sfx_q2
  rts
sfx_bits: .byte 1, 2, 4, 8, 16, 32, 64, 128
.if AUDIO
.import famistudio_init, famistudio_update, famistudio_music_play, famistudio_sfx_init, famistudio_sfx_play, famistudio_music_pause, famistudio_music_stop
.import music_data_med_school, sounds, famistudio_sfx_ptr_hi
MUSIC_BANK = 0         ; music data starts at the top of bank 0 and continues into the fixed bank
audio_saved_bank = $03FF   ; bank to restore after the NMI audio update (spare byte, no BSS growth)
FAMISTUDIO_SFX_CH0 = 0
FAMISTUDIO_SFX_CH1 = 15
audio_init:
  lda #$FF
  sta song_pend
  ldx #<music_data_med_school
  ldy #>music_data_med_school
  lda #1
  jsr famistudio_init
  ldx #<sounds
  ldy #>sounds
  jsr famistudio_sfx_init
  rts
audio_nmi:
  ; On a pause edge: freeze the FamiStudio sequencer (speed bit 7), mute BGM
  ; envelopes, and drop any in-flight SFX. While paused we still call
  ; famistudio_update so the muted output is written to the APU (and a short
  ; pause blip can finish), but we do not tick bar_timer or start new game SFX
  ; — otherwise a pending calm/danger switch would call music_play and clear
  ; the pause flag. Unpause restores speed (including the fast/danger tempo)
  ; and the track continues from the frozen position.
  lda paused
  cmp pause_last
  beq @pp
  sta pause_last
  jsr famistudio_music_pause
  lda #0
  sta famistudio_sfx_ptr_hi+FAMISTUDIO_SFX_CH0
  sta famistudio_sfx_ptr_hi+FAMISTUDIO_SFX_CH1
  sta sfx_q
  sta sfx_q2
  lda #9                   ; short original menu-cursor blip as pause/unpause click
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@pp:
  lda paused
  beq @run
  jsr famistudio_update    ; keeps the sequencer frozen; may still rewrite volumes
  lda #$30                 ; so force BGM/noise silent. Triangle linear=0 (bit7 clear).
  sta $4000
  sta $4004
  sta $400C
  lda #$80
  sta $4008
  lda #$30
  sta mute_shadow
  rts
@run:
  lda song_req
  bpl @bar
  and #$7F
  sta song_cur
  cmp #SONG_STOP
  bne @play
  jsr famistudio_music_stop
  jmp @stopped
@play:
  jsr famistudio_music_play
@stopped:
  lda #0
  sta song_req
  sta bar_timer
  lda #$FF
  sta song_pend
  jmp @sfx
@bar:
  inc bar_timer
  ldx song_cur
  cpx #16
  bcs @sfx
  lda bar_len,x
  beq @sfx                 ; only the in-game songs switch calm/danger on a bar
  lda bar_timer
  cmp bar_len,x
  bcc @sfx
  lda song_pend
  bpl @pending
  ; A cancelled switch may have waited one tick for a clear.
  ; Keep the original bar phase when the same track continues.
  lda bar_timer
  sbc bar_len,x              ; carry still set by CMP
  sta bar_timer
  jmp @sfx
@pending:
  ; A lock or junk landing can briefly fill the top rows, then
  ; clear on the very next tick. Wait only if every high stack is
  ; still being checked. A settled threat on either side wins.
  ldy #0
  lda stack_danger
  beq @other
  lda P1::state
  cmp #ST_CHECK
  bne @change
  iny
@other:
  lda vs_mode
  beq @decide
  lda stack_danger+1
  beq @decide
  lda P2::state
  cmp #ST_CHECK
  bne @change
  iny
@decide:
  tya
  bne @sfx
@change:
  lda #0
  sta bar_timer
  lda song_pend
  sta song_cur
  jsr famistudio_music_play
  lda #$FF
  sta song_pend
@sfx:
  lsr sfx_q
  bcc @s1
  lda #0
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s1:
  lsr sfx_q
  bcc @s2
  lda #1
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s2:
  lsr sfx_q
  bcc @s3
  lda #2
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s3:
  lsr sfx_q
  bcc @s4
  lda #3
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s4:
  lsr sfx_q                ; 4 move tick (noise, CH1 stream so it never cuts a rotate
  bcc @s5                  ; blip on CH0); a clear/virus jingle on CH1 wins over it
  lda famistudio_sfx_ptr_hi+FAMISTUDIO_SFX_CH1
  bne @s5
  lda #4
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s5:
  lsr sfx_q                ; 5 / 6 combo ditty P1 / P2 (CH1; a later one wins)
  bcc @s6
  lda #5
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s6:
  lsr sfx_q
  bcc @s7
  lda #6
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s7:
  lsr sfx_q                ; 7 falling pieces (CH0)
  bcc @s8
  lda #7
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s8:
  lsr sfx_q2               ; 8 speed up (CH1, unless a combo/clear jingle is playing)
  bcc @s9
  lda famistudio_sfx_ptr_hi+FAMISTUDIO_SFX_CH1
  bne @s9
  lda #8
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@s9:
  lsr sfx_q2               ; 9 menu cursor (CH0, short square; leaves triangle to the menu theme)
  bcc @s10
  lda #9
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s10:
  lsr sfx_q2               ; 10 menu value tick (CH0)
  bcc @s11
  lda #10
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s11:
  lsr sfx_q2               ; 11 menu confirm (CH0)
  bcc @s12
  lda #11
  ldx #FAMISTUDIO_SFX_CH0
  jsr famistudio_sfx_play
@s12:
  lsr sfx_q2               ; 12 menu bump at min/max (CH1 noise, so it does not steal the melody square)
  bcc @sdone
  lda #12
  ldx #FAMISTUDIO_SFX_CH1
  jsr famistudio_sfx_play
@sdone:
  lda #0
  sta sfx_q2
  sta sfx_q
  jmp famistudio_update
bar_len: .byte 96, 80, 96, 0, 0, 0, 0, 80, 80, 67, 80, 96, 96, 67, 80, 80   ; frames per bar (0 = not an in-game song)
.else
audio_init:
audio_nmi:
  lda #0
  sta sfx_q
  sta sfx_q2
  sta song_req
  rts
.endif
.if AUDIO
; The FamiStudio engine reads song data through plain pointers. The data starts in
; bank 0 and continues into the fixed bank, so bank 0 must be mapped while it runs.
; Gameplay already runs with bank 0 mapped, so the common case does not switch.
; audio_nmi is the only engine entry after boot and runs in NMI, so map bank 0
; around it when needed and put back the bank the main thread had.
; If NMI interrupted a main-thread bank switch (mmc1_busy), the hardware bank is
; indeterminate: leave the mapper alone and skip this frame of audio (the queued
; song/SFX requests stay queued for the next frame).
audio_bank_enter:
  lda mmc1_busy
  bne @skip
  lda mmc1_bank
  sta audio_saved_bank
  cmp #MUSIC_BANK
  beq @go
  lda #MUSIC_BANK
  jsr mmc1_write_prg
@go:
  lda #0
  rts
@skip:
  lda #1
  rts
audio_bank_leave:
  lda audio_saved_bank
  cmp #MUSIC_BANK
  beq @r
  jmp mmc1_write_prg
@r:
  rts
.endif
