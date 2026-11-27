; SuperBasic CPC runtime - strings
;
; A string is a length byte followed by that many characters. A string
; expression is known by its address in HL: a variable, a literal in the
; program, or one of the runtime's own buffers.

; rt_str_copy: store string HL in the variable at DE, of capacity A.
; A longer string is cut.
; Destroys: AF, BC, DE, HL
rt_str_copy:
        ld c,a
        ld a,(hl)
        cp c
        jr c,rt_str_copy_length
        ld a,c
rt_str_copy_length:
        ld (de),a
        or a
        ret z
        ld c,a
        ld b,0
        inc hl
        inc de
        ldir
        ret

; rt_str_start: begin a joined string with string HL.
; Out: HL = the accumulator
; Destroys: AF, BC, DE
rt_str_start:
        ld de,RT_STR_ACC
        ld a,255
        call rt_str_copy
        ld hl,RT_STR_ACC
        ret

; rt_str_add: join string HL to the end of the accumulator, cut at 255.
; Out: HL = the accumulator
; Destroys: AF, BC, DE
rt_str_add:
        ld c,(hl)               ; characters to add
        ld a,(RT_STR_ACC)
        ld e,a                  ; characters there
        add a,c
        jr nc,rt_str_add_length
        ld a,255
        sub e
        ld c,a                  ; only what still fits
        ld a,255
rt_str_add_length:
        ld (RT_STR_ACC),a
        inc c
        dec c
        jr z,rt_str_add_done
        push hl
        ld hl,RT_STR_ACC+1
        ld d,0
        add hl,de
        ex de,hl                ; DE = the end of what is there
        pop hl
        inc hl
        ld b,0
        ldir
rt_str_add_done:
        ld hl,RT_STR_ACC
        ret

; rt_str_cmp: compare string HL with string DE, character by character.
; Out: Z if equal, carry if HL comes first
; Destroys: AF, BC, DE, HL
rt_str_cmp:
        ld b,(hl)               ; characters left in HL's string
        ld a,(de)
        ld c,a                  ; and in DE's
rt_str_cmp_loop:
        inc hl
        inc de
        ld a,b
        or a
        jr z,rt_str_cmp_first_ended
        ld a,c
        or a
        jr z,rt_str_cmp_second_ended
        ld a,(de)
        cp (hl)
        jr nz,rt_str_cmp_differ
        dec b
        dec c
        jr rt_str_cmp_loop
rt_str_cmp_differ:
        ccf                     ; CP gave the carry for DE's character below HL's:
        ret                     ; equal is ruled out, so turn it over
rt_str_cmp_first_ended:
        ld a,c
        or a
        ret z                   ; both ended: equal
        scf                     ; the shorter comes first
        ret
rt_str_cmp_second_ended:
        ld a,1
        or a                    ; not equal, no carry
        ret

; rt_str_chr: the one-character string of code HL.
; Out: HL = the string
; Destroys: AF
rt_str_chr:
        ld a,l
        ld hl,rt_chr_buf+1
        ld (hl),a
        dec hl
        ld (hl),1
        ret

; rt_asc: HL = the code of the first character of string HL, 0 if empty.
; Destroys: AF
rt_asc:
        ld a,(hl)
        or a
        jr z,rt_asc_done
        inc hl
        ld a,(hl)
rt_asc_done:
        ld l,a
        ld h,0
        ret

; rt_str_int: HL as a signed decimal number, with no spaces.
; Out: HL = the string
; Destroys: AF, BC, DE, IX
rt_str_int:
        ld ix,rt_num_buf+1
        bit 7,h
        jr z,rt_str_int_digits
        ld (ix+0),'-'
        inc ix
        call rt_neg
rt_str_int_digits:
        call rt_num_unsigned
        ; fall through

; The string in rt_num_buf is complete up to IX: set its length.
rt_num_finish:
        push ix
        pop hl
        ld de,-(rt_num_buf+1)
        add hl,de
        ld a,l
        ld hl,rt_num_buf
        ld (hl),a
        ret

; rt_num_unsigned: write HL, taken as 0 to 65535, in decimal at IX.
; Destroys: AF, BC, DE, HL
rt_num_unsigned:
        ld b,0                  ; no digit written yet
        ld de,-10000
        call rt_str_int_digit
        ld de,-1000
        call rt_str_int_digit
        ld de,-100
        call rt_str_int_digit
        ld de,-10
        call rt_str_int_digit
        ld a,l
        add a,'0'
        jr rt_num_put

; One decimal digit: DE = minus the power of ten.
rt_str_int_digit:
        ld a,'0'-1
rt_str_int_count:
        inc a
        add hl,de               ; carries while HL holds the power once more
        jr c,rt_str_int_count
        sbc hl,de               ; one too many; the carry is clear
        cp '0'
        jr nz,rt_str_int_show
        inc b
        dec b
        ret z                   ; a leading zero
rt_str_int_show:
        ld b,1
rt_num_put:
        ld (ix+0),a
        inc ix
        ret

; rt_str_hex: HL in hexadecimal, with at least DE digits (1 to 4).
; Out: HL = the string
; Destroys: AF, BC, DE, IX
rt_str_hex:
        ld ix,rt_num_buf+1
        ld c,e                  ; digits wanted at least
        ld d,0                  ; no digit written yet
        ld b,4                  ; digits still to come
rt_str_hex_loop:
        xor a
        add hl,hl
        rla
        add hl,hl
        rla
        add hl,hl
        rla
        add hl,hl
        rla                     ; A = the next digit, from the top
        or a
        jr nz,rt_str_hex_show
        ld a,d
        or a
        jr nz,rt_str_hex_zero
        ld a,c
        cp b
        jr c,rt_str_hex_next    ; a leading zero not asked for
rt_str_hex_zero:
        xor a
rt_str_hex_show:
        ld d,1
        add a,#90
        daa
        adc a,#40
        daa
        call rt_num_put
rt_str_hex_next:
        djnz rt_str_hex_loop
        ld a,d
        or a
        jr nz,rt_num_finish
        ld a,'0'                ; nothing written: the value is 0
        call rt_num_put
        jr rt_num_finish
