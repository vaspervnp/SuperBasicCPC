; SuperBasic CPC runtime - integer and fixed-point arithmetic
;
; Integers are 16 bits, two's complement. Overflow wraps.

; rt_mul16: HL = HL * DE, low 16 bits.
; The low word of a product is the same for signed and unsigned operands,
; so this one routine serves both.
; Destroys: AF, BC
rt_mul16:
        ld a,h
        ld c,l                  ; multiplier in A:C, shifted out from the top
        ld hl,0
        ld b,16
rt_mul16_loop:
        add hl,hl
        sla c
        rla
        jr nc,rt_mul16_next
        add hl,de
rt_mul16_next:
        djnz rt_mul16_loop
        ret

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

; rt_div16: HL = HL / DE, DE = remainder. Signed; the quotient is cut
; towards zero and the remainder takes the sign of the dividend, so that
; (a / b) * b + (a mod b) = a.
; Dividing by zero gives no error here and an unspecified result.
; Destroys: AF, BC
rt_div16:
        ld a,h
        xor d
        push af                 ; sign flag: that of the quotient
        ld a,h
        or a
        push af                 ; sign flag: that of the dividend and remainder
        call m,rt_neg
        bit 7,d
        call nz,rt_neg_de
        ld a,h
        ld c,l                  ; dividend in A:C, quotient built in its place
        ld hl,0                 ; remainder
        ld b,16
rt_div16_loop:
        sla c
        rla
        adc hl,hl               ; never carries: the remainder is below 32768
        sbc hl,de
        jr nc,rt_div16_one
        add hl,de
        djnz rt_div16_loop
        jr rt_div16_signs
rt_div16_one:
        inc c
        djnz rt_div16_loop
rt_div16_signs:
        ex de,hl                ; DE = remainder
        ld h,a
        ld l,c                  ; HL = quotient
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
