; SuperBasic CPC runtime - text output
;
; A string is a length byte followed by that many characters.

; rt_print_chr: print the character in A.
; Destroys: nothing
rt_print_chr:
        jp TXT_OUTPUT

; rt_newline: move to the start of the next line.
; Destroys: AF
rt_newline:
        ld a,13
        call rt_print_chr
        ld a,10
        jr rt_print_chr

; rt_print_str: print the string at HL.
; Destroys: AF, B, HL
rt_print_str:
        ld a,(hl)
        or a
        ret z
        ld b,a
rt_print_str_loop:
        inc hl
        ld a,(hl)
        call rt_print_chr
        djnz rt_print_str_loop
        ret

; rt_print_lit: print the string that follows the CALL, and go on after it.
; Destroys: AF, B, HL
rt_print_lit:
        pop hl
        ld a,(hl)
        inc hl
        or a
        jr z,rt_print_lit_done
        ld b,a
rt_print_lit_loop:
        ld a,(hl)
        inc hl
        call rt_print_chr
        djnz rt_print_lit_loop
rt_print_lit_done:
        jp (hl)

; rt_print_int: print HL as a signed decimal number, with no spaces.
; Destroys: AF, BC, DE, HL, IX
rt_print_int:
        call rt_str_int
        jr rt_print_str
