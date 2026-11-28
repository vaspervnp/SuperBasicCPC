; SuperBasic CPC runtime - the extra memory
;
; A CPC 6128 has 64K more than the 64K a program lives in, and a memory
; expansion more still, 16K at a time: bank 1, bank 2 and so on. A bank is
; seen in the window from #4000 to #7FFF in place of what is there, which
; may be the program itself: so nothing of a program runs while a bank is
; in. BANK copies through 256 bytes of the runtime's own. The interrupts
; go on: the music is played with the program's memory put back for it.
;
; Bank 0 is the memory of the program. An address in another bank is put
; into the window, so it may as well be given from 0.

GA_PORT_HIGH    equ #7F
RAM_MAIN        equ #C0         ; to the port: the memory of the program everywhere
k_from          equ RT_GFX+84   ; byte: what the port is given to see the bank read from
k_to            equ RT_GFX+85   ; byte: and the one written to
k_at            equ RT_GFX+86   ; word: where the next piece comes from
k_now           equ RT_GFX+88   ; byte: what the port was given while a piece is copied, else 0
k_len           equ RT_GFX+89   ; word: how much is still to copy

; rt_bank: copy BC bytes from the address rt_arg1 of bank rt_arg0 to the
; address DE of bank HL.
; A program the editor runs may not touch banks 1 to 4, where the editor,
; the compiler and the text are: it ends with error 56.
; Destroys: AF, BC, DE, HL
rt_bank:
        ld (k_len),bc
        ld a,l
        ex de,hl
        call rt_bank_window
        ld (k_to),a
        call rt_bank_fit
        ex de,hl                ; DE = where to
        ld hl,(rt_arg1)
        ld a,(rt_arg0)
        call rt_bank_window
        ld (k_from),a
        call rt_bank_fit
        ld (k_at),hl
        ld bc,(k_len)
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

; A bank ends at #7FFF, and what lies after that is the program's own
; memory again: no more is copied than is left of the bank A from HL on.
; Destroys: F
rt_bank_fit:
        cp RAM_MAIN
        ret z
        push hl
        push de
        ex de,hl
        ld hl,#8000
        or a
        sbc hl,de               ; what is left of it
        ld de,(k_len)
        sbc hl,de
        jr nc,rt_bank_fits
        add hl,de
        ld (k_len),hl
rt_bank_fits:
        pop de
        pop hl
        ret

; LDIR with the window as A says, and then as it was. The interrupts stay
; on, or frames would be lost: what the frame flyback has done
; (rt_flyback) reads k_now, and works with the program's memory back.
rt_bank_copy:
        push bc
        ld b,GA_PORT_HIGH
        di
        ld (k_now),a
        out (c),a
        ei
        pop bc
        ldir
        ld bc,GA_PORT_HIGH*256+RAM_MAIN
        di
        xor a
        ld (k_now),a
        out (c),c
        ei
        ret

; A = what the port is given for bank A, and HL = the address HL in its
; window, if it is not bank 0.
; A program the editor runs is kept off banks 1 to 4, and off a bank of an
; expansion the machine has not got: on a 6128 by itself bank 5 is bank 1
; again, and that is the editor.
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
        ld a,c
        dec a
        ld c,a
        and 3
        ld b,a
        ld a,c
        and #1C
        add a,a
        or b
        or #C4
        ld b,a
        ld a,(rt_break)
        or a
        ld a,b
        ret z
        push de
        push hl
        ld d,a                  ; the bank
        and #C7
        ld e,a                  ; the one of the first four that answers to the same bits
        cp d
        jr z,rt_bank_same       ; (Z: it is one of them)
        ; Is what is written to the one seen in the other?
        ld hl,#4000
        ld b,GA_PORT_HIGH
        di
        out (c),e
        ld a,(hl)
        cpl
        out (c),d
        ld c,(hl)
        ld (hl),a
        out (c),e
        cp (hl)                 ; Z: the same memory
        out (c),d
        ld (hl),c
        ld a,RAM_MAIN
        out (c),a
        ei
rt_bank_same:
        ld a,d
        pop hl
        pop de
        ret nz
        ld a,56
        jp rt_error
