; SuperBasic CPC IDE - the screen
;
; 25 rows of 80 columns in mode 2, or of 40 columns and four colours in
; mode 1, written straight to screen memory with the characters of the
; firmware, copied from its ROM once.
;
; The screen scrolls by hardware: the firmware is told a new offset and
; every row moves at once. So a cell's place in memory is counted from
; the offset: place = (offset + row * 80 + column) and 2047, and its
; eight lines are at #C000 + line * #800 + place.
;
; 25 rows take 2000 of those 2048 places. The 48 left over are just
; behind the bottom row and come into view with a roll, so they are kept
; blank; and the bottom row, which the editor uses for its status, is
; kept blank from column 48 on, for the same reason.
;
; In mode 1 a cell is two bytes across, so everything said in columns is
; half as much: 40 columns, 24 of them for the status. The four pens are
; the background, plain text, keywords, and strings with comments.

SC_COLS         equ 80          ; the most columns: those of mode 2
SC_ROWS         equ 25
SC_SPARE        equ 48          ; places not on the screen
INVERSE         equ #FF
KEYWORD         equ 1           ; ways to draw characters, besides 0 and INVERSE:
QUOTED          equ 2           ; they show in mode 1 only

KM_WAIT_KEY       equ #BB18
ROM_MATRICES      equ #3800     ; eight bytes for each character, in the lower ROM

; sc_init: mode 2, the colours, the characters.
; Destroys: AF, BC, DE, HL
sc_init:
        call KL_L_ROM_ENABLE
        push af
        ld hl,ROM_MATRICES+32*8
        ld de,sc_font
        ld bc,96*8
        ldir
        pop af
        call KL_ROM_RESTORE
        jr sc_mode

; HL = the eight bytes of the matrix of character A. They do not cross a
; page. The characters up to 127 are kept here, since they are nearly all
; that is ever drawn; one above that is fetched from the ROM each time.
; Destroys: AF
sc_matrix:
        sub 32
        jr nc,sc_matrix_shown
        ld a,127-32             ; a control character shows as a block
sc_matrix_shown:
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        cp 96
        jr nc,sc_matrix_rom
        ld a,h
        add a,sc_font/256
        ld h,a
        ret
sc_matrix_rom:
        push bc
        push de
        ld bc,ROM_MATRICES+32*8
        add hl,bc
        call KL_L_ROM_ENABLE
        ld de,sc_shape
        ld bc,8
        ldir
        call KL_ROM_RESTORE
        pop de
        pop bc
        ld hl,sc_shape
        ret

; sc_mode: the mode sc_wide asks for and the editor's colours, on a
; cleared screen.
sc_mode:
        ld a,(sc_wide)
        or a
        ld hl,SC_COLS*256+SC_SPARE
        ld a,2
        jr z,sc_mode_set
        ld hl,(SC_COLS/2)*256+SC_SPARE/2
        dec a
sc_mode_set:
        ld (sc_hidden),hl        ; and sc_width after it
        call SCR_SET_MODE
        ld hl,sc_inks
        xor a
sc_mode_ink:
        ld b,(hl)
        ld c,b
        inc hl
        push af
        push hl
        call SCR_SET_INK
        pop hl
        pop af
        inc a
        cp 4
        jr nz,sc_mode_ink
        ld bc,#0101
        call SCR_SET_BORDER
        jr sc_reset
sc_inks:
        defb 1,24,20,18         ; blue; bright yellow, bright cyan, bright green

; sc_reset: after the firmware has cleared or moved the screen: ask it
; where the screen is, and take every row as blank.
sc_reset:
        call SCR_GET_LOCATION
        ld a,h
        and 7
        ld h,a
        ld (sc_offset),hl
        ld hl,sc_used
        ld b,SC_ROWS
sc_reset_row:
        ld (hl),0
        inc hl
        djnz sc_reset_row
        ret

; sc_unknown: the rows may hold anything: draw every cell of them next time.
sc_unknown:
        ld hl,sc_used
        ld b,SC_ROWS
sc_unknown_row:
        ld (hl),SC_COLS         ; more than a row of mode 1 has: the same to it
        inc hl
        djnz sc_unknown_row
        ret

; sc_place: DE = the place of the cell at row A, column E.
; Destroys: AF, BC
sc_place:
        push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld b,h
        ld c,l
        add hl,hl
        add hl,hl
        add hl,bc               ; the row times 80
        ld d,0
        add hl,de
        ld a,(sc_wide)
        or a
        jr z,sc_place_column
        add hl,de               ; two bytes to a cell
sc_place_column:
        ld de,(sc_offset)
        add hl,de
        ld a,h
        and 7
        ld d,a
        ld e,l
        pop hl
        ret

; sc_chars: draw characters.
; In:  HL = the characters, B = how many, DE = the place of the first,
;      C = 0, or INVERSE
; Out: HL, DE = after them
; Destroys: AF, B
sc_chars:
        ld a,b
        or a
        ret z
        ld a,(sc_wide)
        or a
        jp nz,sc_wide_chars
        ld a,c
        inc a
        jr z,sc_chars_one
        ld c,0                  ; mode 2 has no colours for keywords
sc_chars_one:
        ld a,(hl)
        inc hl
        push hl
        call sc_matrix          ; (it does not cross a page, so INC L will do below)
        push de
        ld a,d
        or #C0
        ld d,a
        repeat 7
        ld a,(hl)
        xor c
        ld (de),a
        inc l
        ld a,d
        add a,8
        ld d,a
        rend
        ld a,(hl)
        xor c
        ld (de),a
        pop de
        inc de
        ld a,d
        and 7
        ld d,a
        pop hl
        djnz sc_chars_one
        ret

; sc_blank: fill cells with one byte.
; In:  DE = the place of the first, B = how many, C = the byte
; Out: DE = after them
; Destroys: AF, B, HL
sc_blank:
        ld a,b
        or a
        ret z
        ld a,c
        inc a
        jr z,sc_blank_way
        ld c,0
sc_blank_way:
        ld a,(sc_wide)
        or a
        jr z,sc_blank_one
        ; Mode 1: twice the bytes, and inverse is all of pen 1.
        sla b
        ld a,c
        and #F0
        ld c,a
sc_blank_one:
        ld a,d
        or #C0
        ld h,a
        ld l,e
        repeat 7
        ld (hl),c
        ld a,h
        add a,8
        ld h,a
        rend
        ld (hl),c
        inc de
        ld a,d
        and 7
        ld d,a
        djnz sc_blank_one
        ret

; sc_part: draw a row, or the rest of one.
; In:  A = the row, E = the column it starts at, HL = the characters,
;      B = how many, C = 0 or INVERSE,
;      D = the column up to which the row is filled in C's way (at least
;          E + B)
; What was drawn on the row past D before is cleared.
; Destroys: AF, BC, DE, HL
sc_part:
        ld (sc_row),a
        ld a,d
        ld (sc_upto),a
        ld a,e
        add a,b
        ld (sc_drawn),a         ; the column after the characters
        push bc
        ld a,(sc_row)
        call sc_place
        pop bc
        push bc
        call sc_draw
        pop bc
        ld a,(sc_drawn)
        ld b,a
        ld a,(sc_upto)
        sub b
        jr nc,sc_part_fill
        ld a,b
        ld (sc_upto),a          ; more characters than the filling asked for
        xor a
sc_part_fill:
        ld b,a
        call sc_blank           ; C is still the way
        ld a,(sc_row)
        ld c,a
        ld b,0
        ld hl,sc_used
        add hl,bc
        ld a,(sc_upto)
        ld c,a
        ld a,(hl)
        ld (hl),c
        sub c
        ret c
        ret z
        ld b,a
        ld c,0
        jp sc_blank

; sc_draw: sc_chars, or, if sc_classes points to a way for each of the
; characters and they are drawn plainly, each in its own way.
sc_draw:
        ld a,c
        or a
        jp nz,sc_chars
        push hl
        ld hl,(sc_classes)
        ld a,h
        or l
        ld a,(sc_wide)
        jr z,sc_draw_plain
        or a
        jr nz,sc_draw_runs
sc_draw_plain:
        pop hl
        jp sc_chars
sc_draw_runs:
        ex (sp),hl              ; HL = the characters; the ways are on the stack
        ld a,b
        or a
        jr z,sc_draw_done
sc_draw_run:
        ; As many characters as go the same way.
        ex (sp),hl
        ld c,(hl)               ; the way of this one
        push de
        ld e,0
sc_draw_same:
        ld a,(hl)
        cp c
        jr nz,sc_draw_counted
        inc hl
        inc e
        dec b
        jr nz,sc_draw_same
sc_draw_counted:
        ld a,e
        pop de
        ex (sp),hl              ; HL = the characters again
        push bc
        ld b,a
        call sc_chars
        pop bc
        ld a,b
        or a
        jr nz,sc_draw_run
sc_draw_done:
        pop hl
        ld c,0
        ret

; sc_cursor: turn the cell at row A, column E over. Twice puts it back.
; Destroys: AF, BC, DE, HL
sc_cursor:
        call sc_place
        ld a,d
        or #C0
        ld h,a
        ld l,e
        ld b,8
        ld a,(sc_wide)
        or a
        jr nz,sc_cursor_wide
sc_cursor_line:
        ld a,(hl)
        cpl
        ld (hl),a
        ld a,h
        add a,8
        ld h,a
        djnz sc_cursor_line
        ret
sc_cursor_wide:
        ld a,(hl)
        xor #F0
        ld (hl),a
        inc l
        ld a,(hl)
        xor #F0
        ld (hl),a
        dec l
        ld a,h
        add a,8
        ld h,a
        djnz sc_cursor_wide
        ret

; sc_wide_chars: sc_chars for mode 1. A character is two bytes across,
; a place is always even, and C chooses the pen: 0 is pen 1 on pen 0,
; INVERSE pen 0 on pen 1, KEYWORD pen 2, QUOTED pen 3.
sc_wide_chars:
        push hl
        ld hl,sc_wide_keyword
        ld a,c
        cp KEYWORD
        jr z,sc_wide_chosen
        ld hl,sc_wide_quoted
        cp QUOTED
        jr z,sc_wide_chosen
        and #F0                 ; 0, or the bits of pen 1 to turn over
        ld (sc_wide_turn_1+1),a
        ld (sc_wide_turn_2+1),a
        ld hl,sc_wide_plain
sc_wide_chosen:
        ld (sc_wide_lines+1),hl
        pop hl
sc_wide_one:
        push bc
        ld a,(hl)
        inc hl
        push hl
        call sc_matrix
        push de
        ld a,d
        or #C0
        ld d,a
        ld b,8
sc_wide_lines:
        call 0                  ; one of the three below
        pop de
        inc de
        inc de
        ld a,d
        and 7
        ld d,a
        pop hl
        pop bc
        djnz sc_wide_one
        ret

; The eight lines of a character in mode 1: HL = its matrix, DE = its
; screen address, B = 8.
sc_wide_plain:
        ld a,(hl)
        and #F0
sc_wide_turn_1:
        xor 0
        ld (de),a
        inc e
        ld a,(hl)
        rlca
        rlca
        rlca
        rlca
        and #F0
sc_wide_turn_2:
        xor 0
        ld (de),a
        dec e
        inc l
        ld a,d
        add a,8
        ld d,a
        djnz sc_wide_plain
        ret
sc_wide_keyword:
        ld a,(hl)
        rrca
        rrca
        rrca
        rrca
        and #0F
        ld (de),a
        inc e
        ld a,(hl)
        and #0F
        ld (de),a
        dec e
        inc l
        ld a,d
        add a,8
        ld d,a
        djnz sc_wide_keyword
        ret
sc_wide_quoted:
        ld a,(hl)
        rrca
        rrca
        rrca
        rrca
        xor (hl)
        and #0F
        xor (hl)                ; the left four pixels, in both halves of the byte
        ld (de),a
        inc e
        ld a,(hl)
        rlca
        rlca
        rlca
        rlca
        xor (hl)
        and #F0
        xor (hl)                ; and the right four
        ld (de),a
        dec e
        inc l
        ld a,d
        add a,8
        ld d,a
        djnz sc_wide_quoted
        ret

; sc_roll_up: every row moves up one; the bottom row is to be drawn.
; sc_roll_down: every row moves down one; the top row is to be drawn.
; Destroys: AF, BC, DE, HL
;
; A roll up takes the top row off: 32 cells of it come round to the end
; of the bottom row, and its other 48 become the places not on the screen.
; A roll down takes the bottom row off: its first 48 cells become the
; places not on the screen, the rest the start of the top row. What has
; gone off the screen is blanked, as far as it was drawn.
sc_roll_up:
        ld a,(sc_used)
        push af
        ld hl,sc_used+1
        ld de,sc_used
        ld bc,SC_ROWS-1
        ldir
        pop af
        ld c,a                  ; what the old top row had
        ld hl,(sc_hidden)        ; L = the spare cells, H = the columns
        ld a,h
        sub l
        ld b,a                  ; the cells that come round to the bottom row
        ld a,c
        cp b
        jr c,sc_roll_up_some
        ld a,b
sc_roll_up_some:
        add a,l
        ld (sc_used+SC_ROWS-1),a
        ld a,c
        sub b                   ; the cells to blank off the screen
        jr nc,sc_roll_up_blank
        xor a
sc_roll_up_blank:
        ld de,SC_COLS
        jr sc_roll
sc_roll_down:
        ld hl,(sc_hidden)
        ld a,(sc_used+SC_ROWS-1)
        ld c,a
        sub l                   ; of the old bottom row, the cells after the spare ones
        jr nc,sc_roll_down_top
        xor a
sc_roll_down_top:
        push af
        push hl
        ld hl,sc_used+SC_ROWS-2
        ld de,sc_used+SC_ROWS-1
        push bc
        ld bc,SC_ROWS-1
        lddr
        pop bc
        pop hl
        pop af
        ld (sc_used),a
        ld a,c
        cp l
        jr c,sc_roll_down_blank
        ld a,l
sc_roll_down_blank:
        ld de,-SC_COLS
; A = the cells to blank, from the first place not on the screen.
sc_roll:
        push af
        ld hl,(sc_offset)
        add hl,de
        ld a,h
        and 7
        ld h,a
        ld (sc_offset),hl
        push hl
        call MC_WAIT_FLYBACK
        pop hl
        call SCR_SET_OFFSET
        ld hl,(sc_offset)
        ld de,SC_ROWS*SC_COLS
        add hl,de
        ld a,h
        and 7
        ld d,a
        ld e,l
        pop bc                  ; B = the cells
        ld c,0
        jp sc_blank
