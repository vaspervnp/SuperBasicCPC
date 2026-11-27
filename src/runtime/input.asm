; SuperBasic CPC runtime - keyboard and joysticks
;
; These ask the firmware, which scans the keyboard fifty times a second.

; rt_key: HL = -1 if key number HL is down, else 0.
; Destroys: AF, BC
rt_key:
        ld a,l
        call KM_TEST_KEY
        ld hl,0
        ret z
        dec hl
        ret

; rt_joy: HL = joystick HL (0 or 1) as bits: 1 up, 2 down, 4 left,
; 8 right, 16 the second fire button, 32 fire.
; Destroys: AF
rt_joy:
        ld a,l
        push af
        call KM_GET_JOYSTICK    ; H = joystick 0, L = joystick 1
        pop af
        or a
        ld a,l
        jr nz,rt_joy_done
        ld a,h
rt_joy_done:
        ld l,a
        ld h,0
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
