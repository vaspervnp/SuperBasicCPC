; SuperBasic CPC runtime - text output
;
; A string is a length byte followed by that many characters.
;
; The runtime draws the characters itself, straight to screen memory: the
; firmware's TXT OUTPUT takes a sixth of a frame for one in mode 1. It
; keeps its own cursor and colours for that, and the firmware is given
; the cursor only when it is asked to do something: a control character,
; a character past the end of a line or below the last row (it goes to
; the next line and rolls the screen), and the end of the program.
;
; The shapes of the characters are in the lower ROM, which lies over this
; code when it is in: the few bytes that copy a shape out are in the
; central area (start.asm).

; Work area.
x_row           equ RT_GFX+40   ; byte: the row of the text cursor, from 0
x_col           equ RT_GFX+41   ; byte: its column, from 0
x_pen           equ RT_GFX+42   ; byte: the pen of the text
x_paper         equ RT_GFX+43   ; byte: its paper
x_stale         equ RT_GFX+44   ; byte: not 0 if what follows is not for these colours and this mode
x_xor           equ RT_GFX+45   ; byte: the pen xor the paper, in every pixel of a byte
x_base          equ RT_GFX+46   ; byte: the paper in every pixel
x_rows          equ RT_GFX+47   ; 8 bytes: the rows of the character being drawn
x_two           equ RT_GFX+91   ; byte: not 0 once FLIP has given the program a second screen
x_end           equ RT_GFX+55   ; byte: in mode 0, the low byte of where a row of it ends
x_bytes         equ RT_GFX+61   ; 16 bytes: what the screen gets for four pixels of a row (mode 1) or two (mode 0)
        assert (x_bytes&255)<240 && (x_stale&255)!=0 && (x_rows&255)<248

ROM_SHAPES      equ #3800       ; eight bytes for each character, in the lower ROM
TEXT_ROWS       equ 25

; The firmware prints this one. It may roll the screen, and says where
; the screen starts then - unless a SCROLL of the program's is still on
; its way to it.
rt_print_firm:
        call rt_text_sync
        pop af
        push af
        call TXT_OUTPUT
        call TXT_GET_CURSOR
        dec h
        dec l
        ld (x_row),hl
        ld a,(rt_scr_due)
        or a
        jr nz,rt_print_firm_done
        call SCR_GET_LOCATION
        ld (rt_scr_offset),hl
        ld a,h
        or l
        jr z,rt_print_firm_done
        ld (rt_scrolled),a
rt_print_firm_done:
        jp rt_print_done

; rt_print_chr: print the character in A.
; Destroys: nothing
rt_print_chr:
        push hl                 ; (the test computer notes the character here)
        push de
        push bc
        push af
        cp 32
        jr c,rt_print_firm
        ld a,(x_stale)
        or a
        call nz,rt_text_inks
        ld hl,(x_row)           ; L = the row, H = the column
        ld a,l
        cp TEXT_ROWS
        jr nc,rt_print_firm
        ld a,(rt_xshift)
        cpl
        add a,5
        ld b,a                  ; one more than the times to double: 3, 2, 1
        ld a,h
        jr rt_print_wide
rt_print_twice:
        add a,a
        jr c,rt_print_firm
rt_print_wide:
        djnz rt_print_twice     ; A = the byte of its line the character starts at
        cp SCREEN_BYTES
        jr nc,rt_print_firm
        ld e,a
        ld a,l
        add a,a
        add a,a
        add a,a
        ld l,a
        ld h,0
        push de
        call rt_line_address
        pop de
        ld d,0
        add hl,de
        call rt_scr_shift
        ex de,hl                ; DE = where the character goes
        pop af
        push af
        ld l,a
        ld h,ROM_SHAPES>>11
        add hl,hl
        add hl,hl
        add hl,hl               ; HL = its shape
        push de
        ld de,x_rows
        call rt_text_shape
        pop de
        ; A row of the shape at a time, by the routine of the mode. The
        ; eight lines of a character are in the eight blocks of the screen
        ; at the same place: going down is 8 more in D and nothing else.
        push ix
        ld ix,rt_print_two
        ld a,(rt_xshift)
        dec a
        jr z,rt_print_rows
        ld ix,rt_print_four
        dec a
        jr z,rt_print_rows
        ld ix,rt_print_eight
rt_print_rows:
        ld a,e
        add a,4
        ld (x_end),a            ; in mode 0, where a row ends
        ld bc,x_rows
        ld h,x_bytes>>8
rt_print_row:
        push de
        jp (ix)
rt_print_two:                   ; mode 0: two pixels to a byte, four bytes
        ld a,(bc)
        rlca
        rlca
        ld (bc),a
        and 3
        add a,x_bytes&255
        ld l,a
        ld a,(hl)
        ld (de),a
        RIGHT_DE
        ld a,(x_end)
        cp e
        jr nz,rt_print_two
        jr rt_print_next
rt_print_four:                  ; mode 1: four pixels to a byte, two bytes
        ld a,(bc)
        rrca
        rrca
        rrca
        rrca
        and 15
        add a,x_bytes&255
        ld l,a
        ld a,(hl)
        ld (de),a
        RIGHT_DE
        ld a,(bc)
        and 15
        add a,x_bytes&255
        ld l,a
        ld a,(hl)
        ld (de),a
        jr rt_print_next
rt_print_eight:                 ; mode 2: the row is the byte
        ld a,(x_xor)
        ld l,a
        ld a,(bc)
        and l
        ld l,a
        ld a,(x_base)
        xor l
        ld (de),a
rt_print_next:
        pop de
        ld a,d
        add a,8
        ld d,a
        inc c
        ld a,c
        cp (x_rows+8)&255
        jr nz,rt_print_row
        pop ix
        ld hl,x_col
        inc (hl)
rt_print_done:
        pop af
        pop bc
        pop de
        pop hl
        ret

; rt_text_sync: the firmware's cursor goes where the runtime's is.
; Destroys: AF, HL
rt_text_sync:
        ld hl,(x_row)
        inc h
        inc l
        jp TXT_SET_CURSOR

; rt_text_shape: copy the eight bytes at HL in the lower ROM to DE.
; Destroys: AF, BC, DE, HL
rt_text_shape:
        push hl
        ld hl,(rt_time_ptr)
        inc hl
        inc hl                  ; the routine in the central area, after the counter
        ex (sp),hl
        ret

; rt_text_home: the cursor is at the top left, as MODE and CLS leave it.
; rt_text_stale: the colours or the mode have changed.
; Destroys: HL
rt_text_home:
        ld hl,0
        ld (x_row),hl
rt_text_stale:
        ld hl,x_stale
        ld (hl),l
        ret

; rt_text_inks: work out x_bytes, x_xor and x_base for the pen, the paper
; and the mode. For a number whose bits say which of the pixels are in
; the pen, the last bit the last pixel: the bits of those pixels, then
; the paper with the pen in their place.
; Destroys: AF, BC, DE, HL
rt_text_inks:
        xor a
        ld (x_stale),a
        ld a,(x_paper)
        call rt_set_pen
        push af
        ld a,(x_pen)
        call rt_set_pen
        pop bc                  ; B = the paper in every pixel
        xor b
        ld c,a
        ld (x_xor),bc
        ld hl,x_bytes
        ld d,0
rt_text_inks_next:
        ld a,(rt_pixmask)
        add a,a
        inc a
        ld e,a                  ; the last pixel of a byte
        ld c,d
        xor a
rt_text_inks_bit:
        srl c
        jr nc,rt_text_inks_off
        or e
rt_text_inks_off:
        sla e
        inc c
        dec c
        jr nz,rt_text_inks_bit
        push hl
        ld hl,x_xor
        and (hl)
        pop hl
        xor b
        ld (hl),a
        inc hl
        inc d
        bit 4,d
        jr z,rt_text_inks_next
        ret

; rt_newline: move to the start of the next line.
; Destroys: AF
rt_newline:
        ld a,13
        call rt_print_chr
        ld a,10
        jp rt_print_chr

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
