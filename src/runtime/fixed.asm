; SuperBasic CPC runtime - fixed point and sines
;
; A fixed-point number is a 16-bit integer counting sixteenths (12.4).
; rt_fix_mul and rt_fix_int are with the integer arithmetic in math.asm.

; rt_fix_div: HL = HL / DE, both fixed point. Cut towards zero.
; The whole part comes from an integer division; four more steps on its
; remainder give the sixteenths.
; Destroys: AF, BC, DE
rt_fix_div:
        ld a,h
        xor d
        push af                 ; sign flag: that of the quotient
        bit 7,h
        call nz,rt_neg
        bit 7,d
        call nz,rt_neg_de
        push de
        call rt_div16           ; HL = quotient, DE = remainder
        pop bc                  ; BC = the divisor
        ld a,4
rt_fix_div_step:
        add hl,hl
        ex de,hl
        add hl,hl               ; the remainder is below the divisor: no carry
        or a
        sbc hl,bc
        jr nc,rt_fix_div_one
        add hl,bc
        ex de,hl
        jr rt_fix_div_next
rt_fix_div_one:
        ex de,hl
        inc hl
rt_fix_div_next:
        dec a
        jr nz,rt_fix_div_step
        pop af
        ret p
        jp rt_neg

; rt_str_fix: fixed point HL as a decimal number: the whole part, and up
; to four decimals with no zeros at the end.
; Out: HL = the string
; Destroys: AF, BC, DE, IX
rt_str_fix:
        ld ix,rt_num_buf+1
        bit 7,h
        jr z,rt_str_fix_whole
        ld (ix+0),'-'
        inc ix
        call rt_neg
rt_str_fix_whole:
        ld a,l
        and 15
        push af                 ; the sixteenths, and Z if there are none
        ld b,4
rt_str_fix_shift:
        srl h
        rr l
        djnz rt_str_fix_shift
        call rt_num_unsigned
        pop af
        jp z,rt_num_finish
        ld (ix+0),'.'
        inc ix
        ld l,a
        ld h,0
        ld de,625
        call rt_mul16           ; ten-thousandths: 625 to 9375
        ld de,-1000
        call rt_str_fix_digit
        ld de,-100
        call rt_str_fix_digit
        ld de,-10
        call rt_str_fix_digit
        ld a,l
        add a,'0'
        call rt_num_put
        jp rt_num_finish

; One decimal: DE = minus the power of ten. If nothing is left after it,
; the number is finished here.
rt_str_fix_digit:
        ld a,'0'-1
rt_str_fix_count:
        inc a
        add hl,de
        jr c,rt_str_fix_count
        sbc hl,de
        call rt_num_put
        ld a,h
        or l
        ret nz
        pop af                  ; our caller has no more to do
        jp rt_num_finish

; rt_print_fix: print fixed point HL.
; Destroys: AF, BC, DE, HL, IX
rt_print_fix:
        call rt_str_fix
        jp rt_print_str

; rt_sin, rt_cos: HL = the sine or cosine of angle HL, times 256.
; A full turn is 256; only the low byte of the angle counts.
; Destroys: AF, BC, DE
rt_cos:
        ld a,l
        add a,64
        jr rt_sin_angle
rt_sin:
        ld a,l
rt_sin_angle:
        ld c,a                  ; bit 7: the second half of the turn, negative
        and 127
        cp 65
        jr c,rt_sin_quarter
        neg
        add a,128               ; the second quarter runs back down the first
rt_sin_quarter:
        cp 64
        jr nz,rt_sin_look
        ld hl,256
        jr rt_sin_sign
rt_sin_look:
        ld e,a
        ld d,0
        ld hl,rt_sin_table
        add hl,de
        ld l,(hl)
        ld h,d
rt_sin_sign:
        bit 7,c
        ret z
        jp rt_neg

; The sine of the first quarter turn, times 256, 255 at most.
rt_sin_table:
        defb 0,6,13,19,25,31,38,44
        defb 50,56,62,68,74,80,86,92
        defb 98,104,109,115,121,126,132,137
        defb 142,147,152,157,162,167,172,177
        defb 181,185,190,194,198,202,206,209
        defb 213,216,220,223,226,229,231,234
        defb 237,239,241,243,245,247,248,250
        defb 251,252,253,254,255,255,255,255

; rt_scale: HL = HL * DE / 256, for DE a sine times 256. Cut towards zero.
; Destroys: AF, BC, DE
rt_scale:
        ld a,h
        xor d
        push af
        bit 7,h
        call nz,rt_neg
        bit 7,d
        call nz,rt_neg_de
        ld b,h
        ld c,l
        call rt_umul32          ; DE:HL
        ld l,h
        ld h,e
        pop af
        ret p
        jp rt_neg
