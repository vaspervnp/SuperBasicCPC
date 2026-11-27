; SuperBasic CPC IDE - reading and writing the source text
;
; The text is 32K: extra page 2 (#C6) holds its bytes 0 to 16383, extra
; page 3 (#C7) the rest. A place in the text is a number from 0 to 32767.
; The editor and the compiler both run in the window where those pages
; appear, so the copying is done by the routines of the system page
; (system.asm); these work out which page and how much.
;
; Shared by the editor and the compiler: each has its own t_page and t_rest.

; t_part: where a run of the text is, and how much of it is in one page.
; In:  HL = place in the text, BC = bytes (1 or more)
; Out: A = the page, HL = the address in the window, BC = the bytes of the
;      run that are in that page; t_rest = the bytes left, which start the
;      next page
; Destroys: F
t_part:
        push de
        ld a,h
        rlca
        rlca
        and 1
        add a,RAM_BANK6
        ld (t_page),a
        ld a,h
        and #3F
        ld d,a
        ld e,l                  ; DE = the place within its page
        ld hl,WINDOW
        or a
        sbc hl,de               ; HL = bytes from there to the end of the page
        or a
        sbc hl,bc
        jr nc,t_part_whole
        ; HL = minus what does not fit.
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
        ld (t_rest),hl
        ex de,hl                ; DE = the rest, HL = the place in the page
        push hl
        ld h,b
        ld l,c
        or a
        sbc hl,de
        ld b,h
        ld c,l                  ; BC = what does fit
        pop de
        jr t_part_address
t_part_whole:
        ld hl,0
        ld (t_rest),hl
t_part_address:
        ld hl,WINDOW
        add hl,de
        pop de
        ld a,(t_page)
        ret

; t_read: copy BC bytes of the text from place HL to DE, in base memory
; outside the window.
; Destroys: AF, BC, DE, HL
t_read:
        ld a,b
        or c
        ret z
        call t_part
        call x_ldir
        ld bc,(t_rest)
        ld a,b
        or c
        ret z
        ld hl,WINDOW
        ld a,RAM_BANK7
        jp x_ldir

; t_write: copy BC bytes from DE, in base memory outside the window, to
; place HL of the text.
; Destroys: AF, BC, DE, HL
t_write:
        ld a,b
        or c
        ret z
        call t_part
        ex de,hl
        call x_ldir
        ld bc,(t_rest)
        ld a,b
        or c
        ret z
        ld de,WINDOW
        ld a,RAM_BANK7
        jp x_ldir

; t_peek: A = the byte at place HL of the text.
; Destroys: F
t_peek:
        push bc
        push hl
        ld a,h
        rlca
        rlca
        and 1
        add a,RAM_BANK6
        ld c,a
        ld a,h
        and #3F
        or WINDOW/256
        ld h,a
        ld a,c
        call x_peek
        pop hl
        pop bc
        ret
