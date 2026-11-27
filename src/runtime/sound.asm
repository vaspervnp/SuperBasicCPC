; SuperBasic CPC runtime - sound
;
; The three channels of the sound chip, written directly: a tone of a
; given period at a given volume, for a number of frames or until changed.

AY_MIXER        equ 7
AY_VOLUME       equ 8

; rt_sound_init: silence, tones allowed, noise not.
; Destroys: AF, BC, HL
rt_sound_init:
        xor a
        ld hl,rt_snd_time
        ld (hl),a
        inc hl
        ld (hl),a
        inc hl
        ld (hl),a
        ld a,#38
        ld (rt_mixer),a
        ld c,a
        ld a,AY_MIXER
        call MC_SOUND_REGISTER
        ld a,AY_VOLUME
rt_sound_init_volume:
        push af
        ld c,0
        call MC_SOUND_REGISTER
        pop af
        inc a
        cp AY_VOLUME+3
        jr nz,rt_sound_init_volume
        ret

; rt_sound: channel rt_arg0 (1 to 3) sounds a tone of period HL (1 to
; 4095) at volume DE (0 to 15) for BC frames (1 to 255), or until
; changed if BC is 0. Period 0 or volume 0 is silence.
; Destroys: AF, BC, DE, HL
rt_sound:
        ld a,(rt_arg0)
        dec a
        cp 3
        ret nc
        ld d,a                  ; D = channel 0 to 2, E = volume
        ld a,e
        and 15
        ld e,a
        ld a,h
        or l
        jr nz,rt_sound_tone
        ld e,a                  ; no period: no volume
rt_sound_tone:
        push bc
        push de
        ld a,d
        add a,a                 ; the register of the low part of the period
        push af
        ld c,l
        push hl
        call MC_SOUND_REGISTER
        pop hl
        pop af
        inc a
        ld c,h
        call MC_SOUND_REGISTER
        pop de
        push de
        ld a,d
        add a,AY_VOLUME
        ld c,e
        call MC_SOUND_REGISTER
        pop de
        pop bc
        ld e,d
        ld d,0
        ld hl,rt_snd_time
        add hl,de
        ld (hl),c
        ret

; rt_sound_tick: a frame has passed: count down the channels that sound
; for a time, and silence those that have had it.
; Destroys: AF, BC, DE, HL
rt_sound_tick:
        ld hl,rt_snd_time
        ld d,AY_VOLUME
rt_sound_tick_channel:
        ld a,(hl)
        or a
        jr z,rt_sound_tick_next
        dec (hl)
        jr nz,rt_sound_tick_next
        push hl
        push de
        ld a,d
        ld c,0
        call MC_SOUND_REGISTER
        pop de
        pop hl
rt_sound_tick_next:
        inc hl
        inc d
        ld a,d
        cp AY_VOLUME+3
        jr nz,rt_sound_tick_channel
        ret
