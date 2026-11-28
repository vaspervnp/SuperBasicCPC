; SuperBasic CPC runtime - keyboard and joysticks
;
; KEY and JOY read the keyboard itself, a line of it: the firmware took four
; times as long to answer. INKEY$ asks the firmware, which scans the keyboard
; fifty times a second.

; rt_key: HL = -1 if key number HL is down, else 0.
; Destroys: AF, BC
rt_key:
        ld a,l
        and 7
        add a,a
        add a,a
        add a,a
        or #41
        ld (rt_key_which+1),a   ; BIT n,C for the bit of this key
        ld a,l
        rrca
        rrca
        rrca
        and 15                  ; its line of the keyboard
        call rt_key_line
        ld c,a
        ld hl,0
rt_key_which:
        bit 0,c
        ret z
        dec hl
        ret

; rt_joy: HL = joystick HL (0 or 1) as bits: 1 up, 2 down, 4 left,
; 8 right, 16 the second fire button, 32 fire.
; Destroys: AF
rt_joy:
        push bc
        ld a,l
        or a
        ld a,9                  ; the first joystick is a line of the keyboard by itself,
        jr z,rt_joy_line
        ld a,6                  ; the second shares one with keys
rt_joy_line:
        call rt_key_line
        pop bc
        and #7F
        ld l,a
        ld h,0
        ret

; A = the keys of line A (0 to 9) of the keyboard that are down, a bit
; each. The line is read from the sound chip, whose register 14 it is,
; through the 8255: what every game of the machine does. The firmware
; sets all of this up again for its own scan and for every sound.
; Destroys: F, BC
rt_key_line:
        di
        or #40
        push af
        ld bc,#F40E
        out (c),c               ; register 14,
        ld bc,#F6C0
        out (c),c               ; chosen;
        ld c,0
        out (c),c
        ld bc,#F792
        out (c),c               ; port A reads
        pop af
        ld b,#F6
        out (c),a               ; the chip's register, with this line of the keyboard on it
        ld b,#F4
        in a,(c)
        ld bc,#F782
        out (c),c               ; port A writes, as the firmware has it
        ld bc,#F600
        out (c),c
        ei
        cpl                     ; a key that is down reads as 0
        ret

; rt_inkey: HL = a one-character string if a key was pressed, else the
; empty string.
; Destroys: AF
rt_inkey:
        call KM_READ_CHAR
        ld hl,rt_chr_buf
        jr c,rt_inkey_char
        ld (hl),0
        ret
rt_inkey_char:
        inc hl
        ld (hl),a
        dec hl
        ld (hl),1
        ret
