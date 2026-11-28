; SuperBasic CPC runtime - sound
;
; Six voices. Three play the music, one for each channel of the sound
; chip; the other three are for effects and for SOUND, and while one of
; them has something to play it is what its channel gives: the music goes
; on under it, unheard.
;
; A voice plays a note: a period, which may slide; a volume; and an
; envelope, which shapes the volume in four stages (attack, decay,
; sustain, release). The notes come from a stream of bytes (MUSIC, SFX),
; or one at a time from SOUND.
;
; rt_sound_frame does all the work, fifty times a second, called from the
; frame flyback interrupt: it reads the streams, moves the envelopes, and
; gives the chip what has changed. The statements only change the voices,
; with the interrupts off.

AY_NOISE        equ 6
AY_MIXER        equ 7
AY_VOLUME       equ 8
AY_ENV_PERIOD   equ 11          ; the chip's own envelope: how long, a word,
AY_ENV_SHAPE    equ 13          ; and its shape; writing the shape starts it again
AY_REGISTERS    equ 14          ; those that are used

VOICES          equ 6
V_PTR           equ 0           ; word: the next byte of its stream; 0: no stream
V_START         equ 2           ; word: where the stream starts
V_WAIT          equ 4           ; word: frames to the next note of the stream
V_TEMPO         equ 6           ; frames in a step
V_PERIOD        equ 7           ; word
V_SLIDE         equ 9           ; word: added to the period every frame
V_VOL           equ 11          ; 0 to 15; bit 4: the chip's own envelope gives the volume
V_ENV           equ 12          ; four times the number of its envelope
V_STAGE         equ 13          ; 0 silent, or ST_
V_LEVEL         equ 14          ; what the envelope gives now: 0 to 240, sixteen to a step of volume
V_HOLD          equ 15          ; frames before the release; 0: no limit
V_NOISE         equ 16          ; bits 0-4: the period of the noise, 0 for none; bit 7: no tone
V_NOTE          equ 17          ; the note that sounds, 1 to 96: the arpeggio and the vibrato start from it
V_ARP           equ 18          ; the arpeggio: semitones up in the second and the third frame; 0: none
V_APOS          equ 19          ; which of its three frames this is
V_VIB           equ 20          ; the vibrato: how fast (bits 4 to 7, 1 to 15) and how wide (bits 0 and 1:
                                ; a 256th of the period, a 128th, a 64th, a 32nd); 0: none
V_VPOS          equ 21          ; how far round it is: 32 is once round
V_SIZE          equ 22
V_EFFECT        equ 3*V_SIZE    ; from the voice of the music to that of the effects

ST_ATTACK       equ 1
ST_DECAY        equ 2
ST_SUSTAIN      equ 3
ST_RELEASE      equ 4
LEVEL_FULL      equ 240

; An envelope: four bytes. Number 0 is plain: full at once, silent at once.
ENVELOPES       equ 8
E_ATTACK        equ 0           ; added to the level every frame; 0: full at once
E_DECAY         equ 1           ; then taken from it, down to the sustain level; 0: at once
E_SUSTAIN       equ 2           ; 0 to 240
E_RELEASE       equ 3           ; taken from it every frame at the end; 0: silent at once

RT_SND_VOICES   equ RT_SND_AREA
RT_SND_ENVS     equ RT_SND_VOICES+VOICES*V_SIZE
RT_SND_REGS     equ RT_SND_ENVS+4*ENVELOPES     ; what the chip was last given
RT_SND_WANT      equ RT_SND_REGS+AY_REGISTERS    ; what it should have
RT_SND_BUSY     equ RT_SND_WANT+AY_REGISTERS    ; byte: not 0 while any voice has something to play
RT_SND_AREA_END equ RT_SND_BUSY+1
        assert RT_SND_AREA_END<=RT_SND_AREA+RT_SND_SIZE

; In a stream: a note (1 to 96; 0 is a rest) and its length in steps, or:
SN_VOLUME       equ #80         ; to #8F: the volume
SN_ENV          equ #90         ; to #97: the envelope
SN_NOISE        equ #A0         ; and a byte, as V_NOISE
SN_SLIDE        equ #A2         ; and a word
SN_TEMPO        equ #A3         ; and a byte: frames in a step
SN_ARP          equ #A4         ; and a byte, as V_ARP
SN_VIB          equ #A5         ; and a byte, as V_VIB
SN_HARD         equ #A6         ; and three: the shape and the period of the chip's envelope, which
                                ; gives the volume of the notes that follow until a volume is set
SN_SET          equ #A7         ; and five: an envelope is set, as ENV does it - its number, attack,
                                ; decay, sustain and release. A tune in a file brings its own so
SN_AGAIN        equ #FE         ; from the start again
SN_END          equ #FF

; rt_sound_init: no voice plays, the chip is silent.
; Destroys: AF, BC, DE, HL
rt_sound_init:
        di
        ld hl,RT_SND_AREA
        ld bc,RT_SND_SIZE
        call rt_clear_bytes
        ld a,LEVEL_FULL
        ld (RT_SND_ENVS+E_SUSTAIN),a
        ld a,#3F                ; no tone, no noise
        ld (RT_SND_REGS+AY_MIXER),a
        ei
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
; changed if BC is 0. Period 0 or volume 0 is silence, and gives the
; channel back to the music.
; Destroys: AF, BC, DE, HL, IX
rt_sound:
        ld a,(rt_arg0)
        dec a
        cp 3
        ret nc
        add a,3
        call rt_snd_voice
        ld a,e
        and 15
        ld e,a
        xor a
        ld (ix+V_PTR),a
        ld (ix+V_PTR+1),a
        ld (ix+V_STAGE),a
        ld a,h
        or l
        jr z,rt_sound_done
        ld a,e
        or a
        jr z,rt_sound_done
        ld (ix+V_PERIOD),l
        ld (ix+V_PERIOD+1),h
        ld (ix+V_VOL),e
        ld (ix+V_HOLD),c
        xor a
        ld (ix+V_SLIDE),a
        ld (ix+V_SLIDE+1),a
        ld (ix+V_ENV),a
        ld (ix+V_NOISE),a
        ld (ix+V_ARP),a
        ld (ix+V_VIB),a
        ld (ix+V_LEVEL),a
        ld (ix+V_STAGE),ST_ATTACK
rt_sound_done:
        ei
        ret

; IX = voice A, and the interrupts are off. The sound has work to do.
; Destroys: AF
rt_snd_voice:
        push de
        ld de,RT_SND_BUSY
        ex de,hl
        ld (hl),1
        ex de,hl
        ld ix,RT_SND_VOICES
        ld de,V_SIZE
        or a
        jr z,rt_snd_voice_found
rt_snd_voice_next:
        add ix,de
        dec a
        jr nz,rt_snd_voice_next
rt_snd_voice_found:
        pop de
        di
        ret

; rt_sfx: channel HL (1 to 3) plays the stream at DE, over the music. No
; stream (0): the effect stops.
; Destroys: AF, BC, DE, HL, IX
rt_sfx:
        ld a,h
        or a
        ret nz
        ld a,l
        dec a
        cp 3
        ret nc
        add a,3
        call rt_snd_voice
        ex de,hl
        call rt_snd_stream
        ei
        ret

; rt_music: play the tune at HL: three words, the stream of each channel
; (0: none). No tune (0): the music stops.
; A word below PROGRAM_START is no address a stream of a program can have:
; it counts from the tune's own first byte. That is a tune as a file has
; it (LOAD, INCBIN), which does not know where it will lie.
; Destroys: AF, BC, DE, HL, IX
rt_music:
        xor a
        call rt_snd_voice
        ld (rt_arg0),hl
        ld b,3
rt_music_channel:
        ld de,0
        ld a,h
        or l
        jr z,rt_music_stream
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        cp PROGRAM_START/256
        jr nc,rt_music_stream
        or e
        jr z,rt_music_stream
        push hl
        ld hl,(rt_arg0)
        add hl,de
        ex de,hl
        pop hl
rt_music_stream:
        push hl
        ex de,hl
        call rt_snd_stream
        pop hl
        ld de,V_SIZE
        add ix,de
        djnz rt_music_channel
        ei
        ret

; Voice IX plays the stream at HL from its start, as a stream starts:
; six frames to a step, volume 12, the plain envelope.
; Destroys: AF
rt_snd_stream:
        ld (ix+V_PTR),l
        ld (ix+V_PTR+1),h
        ld (ix+V_START),l
        ld (ix+V_START+1),h
        xor a
        ld (ix+V_STAGE),a
        ld (ix+V_WAIT+1),a
        ld (ix+V_SLIDE),a
        ld (ix+V_SLIDE+1),a
        ld (ix+V_ENV),a
        ld (ix+V_NOISE),a
        ld (ix+V_ARP),a
        ld (ix+V_VIB),a
        ld (ix+V_HOLD),a
        inc a
        ld (ix+V_WAIT),a
        ld (ix+V_TEMPO),6
        ld (ix+V_VOL),12
        ret

; rt_env: envelope rt_arg0 (1 to 7): rt_arg1 frames from silence to the
; full volume, HL frames from there down to the level DE (0 to 15), and
; BC frames from that to silence when the note ends. No frames: at once.
; Destroys: AF, BC, DE, HL
rt_env:
        ld a,(rt_arg0)
        dec a
        cp ENVELOPES-1
        ret nc
        inc a
        add a,a
        add a,a
        push bc
        push hl
        ld hl,RT_SND_ENVS
        add a,l
        ld l,a
        jr nc,rt_env_at
        inc h
rt_env_at:
        ld a,e
        and 15
        add a,a
        add a,a
        add a,a
        add a,a
        ld d,a                  ; D = the sustain level
        ld a,(rt_arg1)
        ld e,LEVEL_FULL
        call rt_snd_rate
        ld (hl),a
        inc hl
        pop bc
        ld a,LEVEL_FULL
        sub d
        ld e,a
        ld a,c
        call rt_snd_rate
        ld (hl),a
        inc hl
        ld (hl),d
        inc hl
        pop bc
        ld e,d
        ld a,c
        call rt_snd_rate
        ld (hl),a
        ret

; In a stream: an envelope is set. HL = the five bytes that say how.
rt_snd_set:
        ; This is the interrupt: the program may be in the middle of a
        ; statement that has its own first arguments where ENV has its.
        push bc
        ld de,(rt_arg0)
        push de
        ld de,(rt_arg1)
        push de
        ld a,(hl)
        inc hl
        ld (rt_arg0),a
        ld a,(hl)
        inc hl
        ld (rt_arg1),a
        ld c,(hl)               ; the decay
        inc hl
        ld e,(hl)               ; the sustain
        inc hl
        ld a,(hl)               ; the release
        inc hl
        push hl
        ld l,c
        ld c,a
        call rt_env
        pop hl
        pop de
        ld (rt_arg1),de
        pop de
        ld (rt_arg0),de
        pop bc
        jp rt_snd_more

; A = what to add every frame to go E in A frames: one at least. No
; frames: 0, which stands for at once.
; Destroys: F, BC
rt_snd_rate:
        or a
        ret z
        ld b,a
        ld a,e
        ld c,255
rt_snd_rate_count:
        inc c
        sub b
        jr nc,rt_snd_rate_count
        ld a,c
        or a
        ret nz
        inc a
        ret

; rt_sound_frame: a frame has passed.
; Destroys: AF, BC, DE, HL
rt_sound_frame:
        ld a,(RT_SND_BUSY)
        or a
        ret z                   ; all is silent, and the chip knows
        push ix
        ld ix,RT_SND_VOICES
        ld bc,VOICES*256        ; C: does any voice still play?
rt_sound_frame_voice:
        ld a,(ix+V_PTR)
        or (ix+V_PTR+1)
        or (ix+V_STAGE)
        jr z,rt_sound_frame_idle
        push bc
        call rt_snd_events
        call rt_snd_shape
        pop bc
        ld a,(ix+V_PTR)
        or (ix+V_PTR+1)
        or (ix+V_STAGE)
        or c
        ld c,a
rt_sound_frame_idle:
        ld de,V_SIZE
        add ix,de
        djnz rt_sound_frame_voice
        ld a,c
        ld (RT_SND_BUSY),a

        ; What each channel gives: its effect, if there is one.
        ld ix,RT_SND_VOICES
        ld a,#3F
        ld (RT_SND_WANT+AY_MIXER),a
        ld c,0                  ; the channel
        ld e,1                  ; and its bit in the mixer
rt_sound_frame_channel:
        push ix
        ld a,(ix+V_EFFECT+V_PTR)
        or (ix+V_EFFECT+V_PTR+1)
        or (ix+V_EFFECT+V_STAGE)
        jr z,rt_sound_frame_heard
        push de
        ld de,V_EFFECT
        add ix,de
        pop de
rt_sound_frame_heard:
        ld a,(ix+V_STAGE)
        or a
        jr z,rt_sound_frame_volume
        ld a,(ix+V_LEVEL)
        rrca
        rrca
        rrca
        rrca
        and 15
        ld b,(ix+V_VOL)
        call rt_snd_scale
        bit 4,(ix+V_VOL)
        jr z,rt_sound_frame_soft
        ld a,16                 ; the chip's own envelope
rt_sound_frame_soft:
        push af
        bit 7,(ix+V_NOISE)
        jr nz,rt_sound_frame_noise
        ld a,c
        add a,a
        call rt_snd_new
        ld a,(ix+V_PERIOD)
        ld (hl),a
        inc hl
        ld a,(ix+V_PERIOD+1)
        ld (hl),a
        ld hl,RT_SND_WANT+AY_MIXER
        ld a,e
        cpl
        and (hl)
        ld (hl),a
rt_sound_frame_noise:
        ld a,(ix+V_NOISE)
        and 31
        jr z,rt_sound_frame_shaped
        ld (RT_SND_WANT+AY_NOISE),a
        ld a,e
        add a,a
        add a,a
        add a,a
        cpl
        ld hl,RT_SND_WANT+AY_MIXER
        and (hl)
        ld (hl),a
rt_sound_frame_shaped:
        pop af
rt_sound_frame_volume:
        push af
        ld a,c
        add a,AY_VOLUME
        call rt_snd_new
        pop af
        ld (hl),a
        pop ix
        push de
        ld de,V_SIZE
        add ix,de
        pop de
        sla e
        inc c
        ld a,c
        cp 3
        jr nz,rt_sound_frame_channel

        ; The chip is given what is not as it was.
        ld hl,RT_SND_WANT
        ld de,RT_SND_REGS
        ld b,AY_REGISTERS
rt_sound_frame_register:
        ld a,(de)
        cp (hl)
        jr z,rt_sound_frame_same
        ld a,(hl)
        ld (de),a
        push hl
        push de
        push bc
        ld c,a
        ld a,AY_REGISTERS
        sub b
        call MC_SOUND_REGISTER
        pop bc
        pop de
        pop hl
rt_sound_frame_same:
        inc hl
        inc de
        djnz rt_sound_frame_register
        pop ix
        ret

; HL = where register A is in what the chip should have. Destroys: AF
rt_snd_new:
        ld hl,RT_SND_WANT
        add a,l
        ld l,a
        ret nc
        inc h
        ret

; A = the level A (0 to 15) of an envelope at the volume B (0 to 15):
; their product over fifteen.
; Destroys: F, HL
rt_snd_scale:
        ld l,a
        ld h,b
        xor a
        ld b,4
rt_snd_scale_bit:
        srl h
        jr nc,rt_snd_scale_next
        add a,l
rt_snd_scale_next:
        sla l
        djnz rt_snd_scale_bit
        ld l,a                  ; at most 225; times 17 over 256 is over 15
        ld h,b
        push de
        ld d,h
        ld e,l
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de
        ld de,128
        add hl,de
        pop de
        ld a,h
        ret

; The stream of voice IX: if the time of its note is over, what comes
; next, up to the next note.
; Destroys: AF, BC, DE, HL
rt_snd_events:
        ld l,(ix+V_PTR)
        ld h,(ix+V_PTR+1)
        ld a,h
        or l
        ret z
        ld e,(ix+V_WAIT)
        ld d,(ix+V_WAIT+1)
        dec de
        ld (ix+V_WAIT),e
        ld (ix+V_WAIT+1),d
        ld a,d
        or e
        ret nz
        ld b,16                 ; a stream with no note in it does not hold the machine
rt_snd_event:
        ld a,(hl)
        inc hl
        cp 97
        jp c,rt_snd_note
        cp SN_VOLUME
        jr c,rt_snd_end
        cp SN_ENV
        jr c,rt_snd_volume
        cp SN_NOISE
        jr c,rt_snd_envelope
        jr z,rt_snd_noise
        cp SN_SLIDE
        jr z,rt_snd_slide
        cp SN_TEMPO
        jr z,rt_snd_tempo
        cp SN_ARP
        jr z,rt_snd_arp
        cp SN_VIB
        jr z,rt_snd_vib
        cp SN_HARD
        jr z,rt_snd_hard
        cp SN_SET
        jp z,rt_snd_set
        cp SN_AGAIN
        jr nz,rt_snd_end
        ld l,(ix+V_START)
        ld h,(ix+V_START+1)
        jr rt_snd_more
rt_snd_volume:
        and 15
        ld (ix+V_VOL),a
        jr rt_snd_more
rt_snd_envelope:
        and ENVELOPES-1
        add a,a
        add a,a
        ld (ix+V_ENV),a
        jr rt_snd_more
rt_snd_noise:
        ld a,(hl)
        inc hl
        ld (ix+V_NOISE),a
        jr rt_snd_more
rt_snd_slide:
        ld a,(hl)
        inc hl
        ld (ix+V_SLIDE),a
        ld a,(hl)
        inc hl
        ld (ix+V_SLIDE+1),a
        jr rt_snd_more
rt_snd_arp:
        ld a,(hl)
        inc hl
        ld (ix+V_ARP),a
        jr rt_snd_more
rt_snd_vib:
        ld a,(hl)
        inc hl
        ld (ix+V_VIB),a
        jr rt_snd_more
rt_snd_hard:
        set 4,(ix+V_VOL)
        ld de,RT_SND_WANT+AY_ENV_SHAPE
        ld a,(hl)
        inc hl
        ld (de),a
        dec de
        dec de
        ld a,(hl)
        inc hl
        ld (de),a
        inc de
        ld a,(hl)
        inc hl
        ld (de),a
        jr rt_snd_more
rt_snd_tempo:
        ld a,(hl)
        inc hl
        ld (ix+V_TEMPO),a
rt_snd_more:
        dec b
        jp nz,rt_snd_event
rt_snd_end:
        xor a
        ld (ix+V_PTR),a
        ld (ix+V_PTR+1),a
rt_snd_release:
        ld a,(ix+V_STAGE)
        or a
        ret z
        ld (ix+V_STAGE),ST_RELEASE
        ret
rt_snd_note:
        ld c,a                  ; the note; 0 is a rest
        ld e,(hl)               ; its length in steps
        inc hl
        ld (ix+V_PTR),l
        ld (ix+V_PTR+1),h
        ld d,0
        ld hl,0
        ld b,(ix+V_TEMPO)
        inc b
        dec b
        jr nz,rt_snd_length
        inc b
rt_snd_length:
        add hl,de
        djnz rt_snd_length
        ld a,h
        or l
        jr nz,rt_snd_waits
        inc hl
rt_snd_waits:
        ld (ix+V_WAIT),l
        ld (ix+V_WAIT+1),h
        ld a,c
        or a
        jr z,rt_snd_release
        ld (ix+V_NOTE),a
        call rt_snd_pitch
        ld e,(ix+V_SLIDE)       ; the slide begins with the second frame
        ld d,(ix+V_SLIDE+1)
        or a
        sbc hl,de
        ld (ix+V_PERIOD),l
        ld (ix+V_PERIOD+1),h
        xor a
        ld (ix+V_LEVEL),a
        ld (ix+V_HOLD),a
        ld (ix+V_VPOS),a
        ld (ix+V_APOS),2        ; the arpeggio starts with the note itself
        ld (ix+V_STAGE),ST_ATTACK
        bit 4,(ix+V_VOL)
        ret z
        dec a                   ; the chip's envelope starts again with the note:
        ld (RT_SND_REGS+AY_ENV_SHAPE),a         ; its shape is written whatever it was
        ret

; HL = the period of note A (1 to 96): that of its place in the lowest
; octave, halved for every octave above.
; Destroys: AF, B, DE
rt_snd_pitch:
        dec a
        ld b,0
rt_snd_octave:
        cp 12
        jr c,rt_snd_place
        sub 12
        inc b
        jr rt_snd_octave
rt_snd_place:
        add a,a
        ld e,a
        ld d,0
        ld hl,rt_snd_periods
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        inc b
        dec b
        ret z
rt_snd_halve:
        srl h
        rr l
        djnz rt_snd_halve
        ret nc
        inc hl                  ; to the nearest
        ret

; The periods of C, C#, D ... B at 32.7 Hz and up: 62500 over the pitch.
rt_snd_periods:
        defw 1911,1804,1703,1607,1517,1432,1351,1276,1204,1136,1073,1012

; The note of voice IX, a frame on: its period slides, its envelope goes
; a step, its time runs.
; Destroys: AF, BC, DE, HL
rt_snd_shape:
        ld a,(ix+V_STAGE)
        or a
        ret z
        ld a,(ix+V_ARP)
        or (ix+V_VIB)
        jr z,rt_snd_slides
        ; An arpeggio or a vibrato: the period is worked out from the
        ; note at every frame (and a slide is not heard).
        ld c,0                  ; semitones above the note
        ld a,(ix+V_ARP)
        or a
        jr z,rt_snd_wobble
        ld b,a
        ld a,(ix+V_APOS)
        inc a
        cp 3
        jr c,rt_snd_arp_frame
        xor a
rt_snd_arp_frame:
        ld (ix+V_APOS),a
        or a
        jr z,rt_snd_wobble      ; the note itself,
        dec a
        ld a,b
        jr nz,rt_snd_arp_up     ; the third frame: the low half,
        rrca                    ; the second: the high half
        rrca
        rrca
        rrca
rt_snd_arp_up:
        and 15
        ld c,a
rt_snd_wobble:
        ld a,(ix+V_NOTE)
        add a,c
        cp 97
        jr c,rt_snd_wobble_note
        ld a,96
rt_snd_wobble_note:
        call rt_snd_pitch
        ld a,(ix+V_VIB)
        or a
        jr z,rt_snd_pitched
        ld c,a
        rrca
        rrca
        rrca
        rrca
        and 15
        add a,(ix+V_VPOS)
        ld (ix+V_VPOS),a
        rrca
        rrca
        and 7                   ; where in its round of eight: up to the top, back, down, back
        ld b,a
        and 3
        jr z,rt_snd_pitched     ; in the middle
        push bc
        ld d,h
        ld e,l
        ld a,c
        cpl
        and 3
        add a,5                 ; wider by one is a shift less: 8 for the narrowest, 5 for the widest
        ld b,a
rt_snd_wobble_wide:
        srl d
        rr e
        djnz rt_snd_wobble_wide
        pop bc
        ld a,b
        and 3
        cp 2
        jr z,rt_snd_wobble_full
        srl d                   ; half way up or down
        rr e
rt_snd_wobble_full:
        bit 2,b
        jr z,rt_snd_wobble_low
        or a
        sbc hl,de               ; the second half of the round: a shorter period, a higher note
        jr rt_snd_pitched
rt_snd_wobble_low:
        add hl,de               ; the first half: lower
rt_snd_pitched:
        ld a,h
        and 15
        ld (ix+V_PERIOD),l
        ld (ix+V_PERIOD+1),a
        jr rt_snd_envelope_step
rt_snd_slides:
        ld e,(ix+V_SLIDE)
        ld d,(ix+V_SLIDE+1)
        ld a,d
        or e
        jr z,rt_snd_envelope_step
        ld l,(ix+V_PERIOD)
        ld h,(ix+V_PERIOD+1)
        add hl,de
        ld a,h
        and 15
        ld (ix+V_PERIOD),l
        ld (ix+V_PERIOD+1),a
rt_snd_envelope_step:
        ld e,(ix+V_ENV)
        ld d,0
        ld hl,RT_SND_ENVS
        add hl,de
        ld a,(ix+V_STAGE)
        dec a
        jr z,rt_snd_attack
        dec a
        jr z,rt_snd_decay
        dec a
        jr z,rt_snd_hold
        inc hl                  ; the release
        inc hl
        inc hl
        ld a,(hl)
        or a
        jr z,rt_snd_silent
        ld c,a
        ld a,(ix+V_LEVEL)
        sub c
        jr c,rt_snd_silent
        jr z,rt_snd_silent
        ld (ix+V_LEVEL),a
        ret
rt_snd_silent:
        xor a
        ld (ix+V_LEVEL),a
        ld (ix+V_STAGE),a
        ret
rt_snd_attack:
        ld a,(hl)
        or a
        jr z,rt_snd_full
        add a,(ix+V_LEVEL)
        jr c,rt_snd_full
        cp LEVEL_FULL
        jr nc,rt_snd_full
        ld (ix+V_LEVEL),a
        jr rt_snd_hold
rt_snd_full:
        ld (ix+V_LEVEL),LEVEL_FULL
        ld (ix+V_STAGE),ST_DECAY
        jr rt_snd_hold
rt_snd_decay:
        inc hl
        ld c,(hl)
        inc hl
        ld b,(hl)               ; C = what to take, B = down to where
        ld a,c
        or a
        jr z,rt_snd_sustained
        ld a,(ix+V_LEVEL)
        sub c
        jr c,rt_snd_sustained
        cp b
        jr c,rt_snd_sustained
        ld (ix+V_LEVEL),a
        jr rt_snd_hold
rt_snd_sustained:
        ld a,b
        or a
        jr z,rt_snd_silent      ; an envelope that dies away ends the note
        ld (ix+V_LEVEL),a
        ld (ix+V_STAGE),ST_SUSTAIN
rt_snd_hold:
        ld a,(ix+V_HOLD)
        or a
        ret z
        dec (ix+V_HOLD)
        ret nz
        ld (ix+V_STAGE),ST_RELEASE
        ret
