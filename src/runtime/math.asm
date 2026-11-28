; SuperBasic CPC runtime - integer and fixed-point arithmetic
;
; Integers are 16 bits, two's complement. Overflow wraps.

; rt_mul16: HL = HL * DE, low 16 bits.
; The low word of a product is the same for signed and unsigned operands,
; so this one routine serves both. If either operand is below 256, as one
; nearly always is in a game, eight steps do instead of sixteen.
; Destroys: AF, BC, DE
rt_mul16:
        ld a,h
        or a
        jr nz,rt_mul16_wide
        ld a,l                  ; HL below 256: it is the multiplier
rt_mul16_byte:
        ld hl,0
        ld b,8
rt_mul16_byte_loop:
        add hl,hl
        rla                     ; the multiplier leaves A from the top
        jr nc,rt_mul16_byte_next
        add hl,de
rt_mul16_byte_next:
        djnz rt_mul16_byte_loop
        ret
rt_mul16_wide:
        ld a,d
        or a
        jr nz,rt_mul16_full
        ld a,e                  ; DE below 256: multiply HL by it
        ex de,hl
        jr rt_mul16_byte
rt_mul16_full:
        ld a,h
        ld c,l
        ld hl,0
        ld b,8
rt_mul16_high_loop:
        add hl,hl
        rla
        jr nc,rt_mul16_high_next
        add hl,de
rt_mul16_high_next:
        djnz rt_mul16_high_loop
        ld a,c
        ld b,8
        jr rt_mul16_byte_loop

; rt_umul32: DE:HL = BC * DE, unsigned.
; Destroys: AF
rt_umul32:
        ld hl,0
        ld a,16
rt_umul32_loop:
        add hl,hl
        rl e
        rl d                    ; the multiplier leaves DE as the product enters
        jr nc,rt_umul32_next
        add hl,bc
        jr nc,rt_umul32_next
        inc de
rt_umul32_next:
        dec a
        jr nz,rt_umul32_loop
        ret

rt_div16_zero:
        ld a,(rt_break)
        or a
        ret z
        ld a,51
        jp rt_error

; rt_div16: HL = HL / DE, DE = remainder. Signed; the quotient is cut
; towards zero and the remainder takes the sign of the dividend, so that
; (a / b) * b + (a mod b) = a.
; Dividing by zero gives an unspecified result, or, in a program that the
; editor runs, the error 51.
; Sixteen steps only when the quotient needs them: a divisor below 256
; that goes into the high byte of the dividend. Otherwise the quotient is
; below 256 and eight steps make it.
; Destroys: AF, BC
rt_div16:
        ld a,d
        or e
        jr z,rt_div16_zero
        ld a,h
        xor d
        push af                 ; sign flag: that of the quotient
        ld a,h
        or a
        push af                 ; sign flag: that of the dividend and remainder
        call m,rt_neg
        bit 7,d
        call nz,rt_neg_de
        ld a,d
        or a
        jr nz,rt_div16_wide

        ; Divisor in E: the remainder fits A.
        ld a,h
        cp e
        ld b,16
        jr nc,rt_div16_byte     ; the divisor goes into the high byte: sixteen steps
        ld h,l                  ; it does not: the high byte is the remainder so far,
        ld l,0                  ; and eight steps bring in the low one
        ld b,8
        jr rt_div16_byte_loop
rt_div16_byte:
        xor a
rt_div16_byte_loop:
        add hl,hl               ; the dividend leaves HL from the top
        rla                     ; and the quotient enters at the bottom
        jr c,rt_div16_byte_one  ; over 255: the divisor goes into it for sure
        cp e
        jr c,rt_div16_byte_next
rt_div16_byte_one:
        sub e
        inc l
rt_div16_byte_next:
        djnz rt_div16_byte_loop
        ld e,a
        ld d,0                  ; DE = remainder, HL = quotient
        jr rt_div16_signs

; A divisor over 255: the quotient is below 256, so the high byte of the
; dividend is where the remainder starts, and eight steps bring in the low.
rt_div16_wide:
        ld a,l                  ; the low byte: its bits leave at the top, the quotient's enter below
        ld l,h
        ld h,0                  ; remainder
        ld b,8
rt_div16_loop:
        add a,a
        adc hl,hl               ; never carries: the remainder is below 32768
        sbc hl,de
        jr nc,rt_div16_one
        add hl,de
        djnz rt_div16_loop
        jr rt_div16_done
rt_div16_one:
        inc a
        djnz rt_div16_loop
rt_div16_done:
        ex de,hl                ; DE = remainder
        ld l,a
        ld h,b                  ; HL = quotient (B is 0)
rt_div16_signs:
        pop af
        call m,rt_neg_de
        pop af
        ret p
        ; fall through

; rt_neg: HL = -HL
; Destroys: AF
rt_neg:
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
        ret

; rt_neg_de: DE = -DE
; Destroys: AF
rt_neg_de:
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
        ret

; rt_mod16: HL = HL mod DE (see rt_div16).
; Destroys: AF, BC, DE
rt_mod16:
        call rt_div16
        ex de,hl
        ret

; rt_cmp16: compare HL with DE as signed numbers.
; Out: Z if equal, carry if HL < DE
; Destroys: AF, DE, HL
rt_cmp16:
        ld a,h
        xor #80
        ld h,a
        ld a,d
        xor #80                 ; with the sign bits turned over, the order
        ld d,a                  ; of signed numbers is that of unsigned ones
        sbc hl,de               ; the XOR left the carry clear
        ret

; rt_abs: HL = |HL|
; Destroys: AF
rt_abs:
        bit 7,h
        ret z
        jp rt_neg

; rt_sgn: HL = -1, 0 or 1 as HL is negative, zero or positive
; Destroys: AF
rt_sgn:
        ld a,h
        or l
        ret z
        bit 7,h
        ld hl,1
        ret z
        dec hl
        dec hl
        ret

; rt_min: HL = the smaller of HL and DE (signed)
; Destroys: AF, DE
rt_min:
        push hl
        push de
        call rt_cmp16
        pop de
        pop hl
        ret c
        ex de,hl
        ret

; rt_max: HL = the larger of HL and DE (signed)
; Destroys: AF, DE
rt_max:
        push hl
        push de
        call rt_cmp16
        pop de
        pop hl
        ret nc
        ex de,hl
        ret

; Fixed point is 12.4: a 16-bit integer counting sixteenths.
; Adding, subtracting and comparing are the integer operations.

; rt_fix_mul: HL = HL * DE, both fixed point. Cut towards zero.
; Destroys: AF, BC, DE
rt_fix_mul:
        ld a,h
        xor d
        push af                 ; sign flag: that of the product
        bit 7,h
        call nz,rt_neg
        bit 7,d
        call nz,rt_neg_de
        ld b,h
        ld c,l
        call rt_umul32          ; DE:HL has eight fraction bits; drop four
        ld b,4
rt_fix_mul_shift:
        srl e
        rr h
        rr l
        djnz rt_fix_mul_shift
        pop af
        ret p
        jp rt_neg

; rt_fix_int: HL = the whole part of fixed point HL, rounded down.
; Destroys: AF
rt_fix_int:
        sra h
        rr l
        sra h
        rr l
        sra h
        rr l
        sra h
        rr l
        ret
