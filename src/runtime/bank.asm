; SuperBasic CPC runtime - the extra memory
;
; A CPC 6128 has 64K more than the 64K a program lives in, and a memory
; expansion more still, 16K at a time: bank 1, bank 2 and so on. A bank is
; seen in the window from #4000 to #7FFF in place of what is there, which
; may be the program itself: so nothing of a program runs while a bank is
; in. BANK copies, with the interrupts off, through 256 bytes of the
; runtime's own.
;
; Bank 0 is the memory of the program. An address in another bank is put
; into the window, so it may as well be given from 0.

GA_PORT_HIGH    equ #7F
RAM_MAIN        equ #C0         ; to the port: the memory of the program everywhere
k_from          equ RT_GFX+84   ; byte: what the port is given to see the bank read from
k_to            equ RT_GFX+85   ; byte: and the one written to
k_at            equ RT_GFX+86   ; word: where the next piece comes from

; rt_bank: copy BC bytes from the address rt_arg1 of bank rt_arg0 to the
; address DE of bank HL.
; A program the editor runs may not touch banks 1 to 4, where the editor,
; the compiler and the text are: it ends with error 56.
; Destroys: AF, BC, DE, HL
rt_bank:
        push bc
        ld a,l
        ex de,hl
        call rt_bank_window
        ld (k_to),a
        ex de,hl                ; DE = where to
        ld hl,(rt_arg1)
        ld a,(rt_arg0)
        call rt_bank_window
        ld (k_from),a
        ld (k_at),hl
        pop bc
rt_bank_more:
        ld a,b
        or c
        ret z
        push bc
        ld a,b
        or a
        jr z,rt_bank_piece
        ld bc,256
rt_bank_piece:
        push bc
        push de
        ld hl,(k_at)
        ld de,RT_STR_TMP
        ld a,(k_from)
        call rt_bank_copy
        ld (k_at),hl
        pop de
        pop bc
        push bc
        ld hl,RT_STR_TMP
        ld a,(k_to)
        call rt_bank_copy
        pop bc                  ; the piece
        pop hl                  ; what there was
        or a
        sbc hl,bc
        ld b,h
        ld c,l
        jr rt_bank_more

; LDIR with the window as A says, and then as it was.
rt_bank_copy:
        di
        push bc
        ld b,GA_PORT_HIGH
        out (c),a
        pop bc
        ldir
        ld bc,GA_PORT_HIGH*256+RAM_MAIN
        out (c),c
        ei
        ret

; A = what the port is given for bank A, and HL = the address HL in its
; window, if it is not bank 0.
; Destroys: BC
rt_bank_window:
        or a
        ld c,a
        ld a,RAM_MAIN
        ret z
        ld a,h
        and #3F
        or #40
        ld h,a
        ld a,(rt_break)
        or a
        ld a,c
        jr z,rt_bank_free
        cp 5
        ld a,56
        jp c,rt_error
        ld a,c
rt_bank_free:
        dec a
        ld c,a
        and 3
        ld b,a
        ld a,c
        and #1C
        add a,a
        or b
        or #C4
        ret
