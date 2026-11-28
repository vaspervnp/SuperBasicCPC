; SuperBasic CPC runtime - the screen: tables, points, rectangles, lines
;
; These write straight to screen memory at #C000. Coordinates are in
; pixels of the current mode, x from the left and y from the top, and
; anything off the screen is left out.
;
; Screen memory is eight blocks of 2K, one for each of the eight lines of
; a row of characters; in a block the rows follow each other, 80 bytes
; each. SCROLL moves where the screen starts in the blocks, and a block
; goes round: the byte after its last is its first. So once the screen
; has been scrolled, one row of characters is in two pieces, and a run of
; bytes along a line may have to go round. Three things take care of it:
; - rt_scr_shift, for every address worked out from a line and a column;
; - going down a line stays in its block (RES 3 after the step to the
;   next row of characters), which costs nothing worth counting, and is
;   done always;
; - going right a byte at a time with RIGHT_HL or RIGHT_DE instead of INC,
;   in loops of their own. A picture is drawn by them only on a screen
;   that was scrolled (rt_scrolled) and only if the place where the block
;   goes round may be in it (rt_joins): everything else is drawn as fast
;   as on a screen that was never scrolled.

; The next byte to the right, in a block that goes round. Destroys: AF
        macro RIGHT_HL
        inc l
        jr nz,@same
        inc h
        ld a,h
        and 7
        jr nz,@same
        ld a,h
        sub 8
        ld h,a
@same
        mend
        macro RIGHT_DE
        inc e
        jr nz,@same
        inc d
        ld a,d
        and 7
        jr nz,@same
        ld a,d
        sub 8
        ld d,a
@same
        mend

; Work area.
g_pat           equ RT_GFX+0    ; byte: the pen as the leftmost pixel of a byte
g_byte          equ RT_GFX+1    ; byte: the pen in every pixel of a byte
g_x0            equ RT_GFX+2    ; word
g_x1            equ RT_GFX+4    ; word
g_y0            equ RT_GFX+6    ; word
g_y1            equ RT_GFX+8    ; word
g_x             equ RT_GFX+10   ; word
g_dx            equ RT_GFX+12   ; word
g_dy            equ RT_GFX+14   ; word
g_sx            equ RT_GFX+16   ; word
g_sy            equ RT_GFX+18   ; word
g_err           equ RT_GFX+20   ; word
; rt_line_fast has these in place of the ends of the line:
g_long          equ g_x0        ; 3 bytes: JP to the step the longer way
g_short         equ g_x0+3      ; 3 bytes: JP to the step the shorter way
g_more          equ g_y1        ; word: twice the longer way
g_less          equ g_x         ; word: twice the shorter way, below zero
g_high          equ g_err       ; byte: the high byte of the steps left
g_bits          equ g_err+1     ; byte: the first pixel's bits

SCREEN          equ #C000
SCREEN_LINES    equ 200
SCREEN_BYTES    equ 80          ; across

; rt_gfx_init: fill in the table of line addresses, set up for mode 1.
; Destroys: AF, BC, DE, HL
rt_gfx_init:
        ld hl,SCREEN
        ld de,RT_LINES
        ld b,SCREEN_LINES
rt_gfx_init_line:
        ld a,l
        ld (de),a
        inc de
        ld a,h
        ld (de),a
        inc de
        call rt_line_down
        djnz rt_gfx_init_line
        call rt_scr_home
        ld a,1
        ; fall through

; rt_gfx_mode: note screen mode A (0, 1 or 2).
; Destroys: AF, DE, HL
rt_gfx_mode:
        ld (rt_mode_now),a
        ld e,a
        add a,a
        add a,a
        add a,e
        add a,e                 ; six bytes for each mode
        ld e,a
        ld d,0
        ld hl,rt_mode_table
        add hl,de
        ld de,rt_xshift
        ld bc,6
        ldir
        ret

; For each mode: shift, pixels in a byte less one, leftmost pixel, highest
; pen, width. In the order of the variables from rt_xshift on.
rt_mode_table:
        defb 1,1,#AA,15
        defw 160
        defb 2,3,#88,3
        defw 320
        defb 3,7,#80,1
        defw 640

; The leftmost pixel of a byte in each pen. Mode 0 uses all sixteen;
; modes 1 and 2 use the first four and the first two, which are the same.
rt_pen_table:
        defb #00,#80,#08,#88,#20,#A0,#28,#A8
        defb #02,#82,#0A,#8A,#22,#A2,#2A,#AA

; rt_line_down: HL = the screen address one line below HL.
; The eight lines of a row of characters are in the eight blocks of the
; screen: 8 more in the high byte, until the three bits that say which
; block come round to none. That holds for a screen at #4000 as well
; (FLIP), and so does what follows: #C050 more is the next row, #40 less.
; Destroys: AF
rt_line_down:
        ld a,h
        add a,8
        ld h,a
        and #38
        ret nz
        push de
        ld de,SCREEN+SCREEN_BYTES
        add hl,de
        pop de
        res 3,h                 ; in its block, if the row goes round
        ret

; rt_scr_home: the screen starts where its memory starts: after MODE.
; Destroys: HL
rt_scr_home:
        ld hl,0
        ld (rt_scr_offset),hl
        ld (rt_scrolled),hl     ; (and rt_scr_due, the byte after it)
        ret

; rt_scr_shift: HL = where the byte that is at HL in a screen that was
; never scrolled is now.
; Destroys: AF, DE
rt_scr_shift:
        ld a,(rt_scrolled)
        or a
        ret z
        ld de,(rt_scr_offset)
        ld a,h
        add hl,de
        xor h
        and #F8
        ret z
        ld a,h                  ; into the next block: round, to the start of its own
        sub 8
        ld h,a
        ret

; rt_joins: carry if the place where a block goes round may be inside a
; row of B lines of C bytes from the screen address DE on. Only a row cut
; in two matters: going down a line finds its own way round. (It may be:
; the lines are counted as rows of characters, as many as they can touch.)
; Destroys: AF
rt_joins:
        push hl
        push de
        push bc
        ld a,d
        cpl
        and 7
        ld h,a
        ld a,e
        cpl
        ld l,a
        inc hl                  ; HL = the bytes from DE to the end of its block
        ld a,b
        add a,6
        rra
        srl a
        srl a
        inc a
        ld b,a                  ; B = the rows of characters, at most
        ld de,-SCREEN_BYTES
rt_joins_row:
        ld a,h
        or a
        jr nz,rt_joins_next
        ld a,l
        cp c
        jr c,rt_joins_found     ; fewer bytes to the end than the row has
rt_joins_next:
        add hl,de               ; the row below starts 80 bytes on
        jr nc,rt_joins_clear    ; past the end: it and the rest are whole
        ld a,h
        or l
        jr z,rt_joins_clear     ; at the end exactly: so is it
        djnz rt_joins_row
rt_joins_clear:
        or a
rt_joins_found:
        pop bc
        pop de
        pop hl
        ret

; rt_scroll: move the screen HL characters to the right and DE rows down
; over its picture (so the picture goes left and up). A character is two
; bytes of screen, a row eight lines. What comes in at the edges is
; whatever the memory holds: the program draws over it.
;
; From here on everything is drawn where the screen will be. The display
; chip is told at the next frame flyback (rt_flyback), and shows it from
; the frame that follows: told at any other time, it would take the step
; a frame early or a frame late, as the program happened to be quick or
; slow.
; Destroys: AF, BC, DE, HL
rt_scroll:
        add hl,hl               ; bytes across
        ex de,hl
        ld b,h
        ld c,l
        add hl,hl
        add hl,hl
        add hl,bc               ; rows times 5,
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl               ; times 80: bytes
        add hl,de
        ld de,(rt_scr_offset)
        add hl,de
        ld a,h
        and 7
        ld h,a                  ; a block goes round at 2K
        ld (rt_scr_offset),hl
        ld hl,#0101
        ld (rt_scrolled),hl     ; and rt_scr_due: the next frame flyback tells the chip
        ret

; rt_line_address: HL = the screen address of line HL (0 to 199).
; Destroys: AF, DE
rt_line_address:
        add hl,hl
        ld de,RT_LINES
        add hl,de
        ld e,(hl)
        inc hl
        ld a,(rt_page)
        xor (hl)
        ld h,a                  ; on the page that is drawn on
        ld l,e
        ret

; rt_set_pen: make pen A the one rt_point and rt_fill draw in.
; Destroys: AF, BC, DE, HL
rt_set_pen:
        ld hl,rt_penmask
        and (hl)
        ld e,a
        ld d,0
        ld hl,rt_pen_table
        add hl,de
        ld a,(hl)
        ld (g_pat),a
        ld c,a
        ld a,(rt_idxmask)
        ld b,a
        ld a,c
rt_set_pen_spread:
        srl c
        or c
        djnz rt_set_pen_spread
        ld (g_byte),a
        ret

; rt_plot: set the pixel at x = HL, y = DE to pen BC.
; Destroys: AF, BC, DE, HL
rt_plot:
        push hl
        push de
        ld a,c
        call rt_set_pen
        pop de
        pop hl
        ; fall through

; rt_point: set the pixel at x = HL, y = DE to the pen of rt_set_pen.
; Destroys: AF, BC, DE, HL
rt_point:
        ld a,d
        or a
        ret nz
        ld a,e
        cp SCREEN_LINES
        ret nc                  ; above or below the screen
        bit 7,h
        ret nz
        push de
        ld de,(rt_width)
        or a
        sbc hl,de
        add hl,de               ; carry if x is below the width
        pop de
        ret nc
        call rt_point_where
        ld a,d
        cpl
        and (hl)
        or e
        ld (hl),a
        ret

; rt_point_where: where the pixel at x = HL, y = DE is, which must be on
; the screen: HL = its byte, D = its bits in that byte, E = those bits in
; the pen of rt_set_pen.
; Destroys: AF, BC
rt_point_where:
        ld a,(rt_idxmask)
        and l
        ld c,a                  ; C = which pixel of its byte
        ld a,(rt_xshift)
        ld b,a
rt_point_column:
        srl h
        rr l
        djnz rt_point_column    ; HL = which byte of its line
        push hl
        ex de,hl
        call rt_line_address
        pop de
        add hl,de
        call rt_scr_shift
        ld a,(rt_pixmask)
        ld d,a
        ld a,(g_pat)
        ld e,a
        inc c
        jr rt_point_shift
rt_point_right:
        srl d
        srl e
rt_point_shift:
        dec c
        jr nz,rt_point_right
        ret

; rt_fill: a filled rectangle. Its left edge is rt_arg0, its top rt_arg1;
; HL = width, DE = height, BC = pen.
; Destroys: AF, BC, DE, HL
rt_fill:
        push de
        push hl
        ld a,c
        call rt_set_pen
        pop hl                  ; width
        ld de,(rt_arg0)
        push de
        add hl,de               ; the right edge, not included
        ld de,(rt_width)
        call rt_min
        ld (g_x1),hl
        pop hl
        ld de,0
        call rt_max
        ld (g_x0),hl
        pop hl                  ; height
        ld de,(rt_arg1)
        push de
        add hl,de
        ld de,SCREEN_LINES
        call rt_min
        ld (g_y1),hl
        pop hl
        ld de,0
        call rt_max
        ld (g_y0),hl
        ; Anything left? After the clipping all four are from 0 up, so
        ; the unsigned comparisons below will do.
        ld hl,(g_x0)
        ld de,(g_x1)
        call rt_cmp16
        ret nc
        ld hl,(g_y0)
        ld de,(g_y1)
        call rt_cmp16
        ret nc
        ld a,(g_y1)
        ld hl,g_y0
        sub (hl)
        ld (g_dy),a             ; the lines to fill, 1 to 200

        ; The rectangle is whole bytes with, at each end, a byte of which
        ; only some pixels change. What changes in the byte at the right:
        ; its pixels up to the last one of the rectangle.
        ld hl,(g_x1)
        dec hl
        ld (g_x1),hl            ; the last pixel
        ld a,(rt_idxmask)
        and l
        inc a
        ld b,a
        call rt_fill_less
        cpl
        ld (g_sx),a
        ; And at the left: its pixels from the first one on.
        ld a,(g_x0)
        ld hl,rt_idxmask
        and (hl)
        ld b,a
        call rt_fill_less
        ld (g_sy),a

        ld hl,(g_x1)
        call rt_fill_column
        push hl
        ld hl,(g_x0)
        call rt_fill_column
        pop de
        ld a,e
        sub l                   ; A = byte columns, less one
        push af
        push hl
        ld hl,(g_y0)
        call rt_line_address
        pop de
        add hl,de               ; HL = the top left byte
        call rt_scr_shift
        ld a,(g_byte)
        ld c,a                  ; C = the pen in every pixel
        pop af
        jr nz,rt_fill_wide

        ; One byte column: what changes is what both ends allow.
        ld a,(g_sx)
        ld b,a
        ld a,(g_sy)
        and b
        cpl
        ld d,a                  ; D = the bits to keep
        ld a,(g_dy)
        ld b,a
rt_fill_narrow:
        ld a,(hl)
        xor c
        and d
        xor c                   ; kept bits from the screen, the rest from the pen
        ld (hl),a
        call rt_line_down
        djnz rt_fill_narrow
        ret

rt_fill_wide:
        dec a
        ld (rt_fill_whole+1),a  ; the whole bytes between the two ends
        ld a,(g_sy)
        cpl
        ld d,a                  ; D = the bits to keep at the left
        ld a,(g_sx)
        cpl
        ld e,a                  ; E = and at the right
        ld a,(rt_scrolled)
        or a
        jr nz,rt_fill_round_line
rt_fill_wide_line:
        push hl
        ld a,(hl)
        xor c
        and d
        xor c
        ld (hl),a
        inc hl
rt_fill_whole:
        ld a,0
        or a
        jr z,rt_fill_wide_right
        ld b,a
rt_fill_wide_byte:
        ld (hl),c
        inc hl
        djnz rt_fill_wide_byte
rt_fill_wide_right:
        ld a,(hl)
        xor c
        and e
        xor c
        ld (hl),a
        pop hl
        call rt_line_down
        ld a,(g_dy)
        dec a
        ld (g_dy),a
        jr nz,rt_fill_wide_line
        ret

; The same on a screen that was scrolled: the line may go round.
rt_fill_round_line:
        push hl
        ld a,(hl)
        xor c
        and d
        xor c
        ld (hl),a
        RIGHT_HL
        ld a,(rt_fill_whole+1)
        or a
        jr z,rt_fill_round_right
        ld b,a
rt_fill_round_byte:
        ld (hl),c
        RIGHT_HL
        djnz rt_fill_round_byte
rt_fill_round_right:
        ld a,(hl)
        xor c
        and e
        xor c
        ld (hl),a
        pop hl
        call rt_line_down
        ld a,(g_dy)
        dec a
        ld (g_dy),a
        jr nz,rt_fill_round_line
        ret

; A = all the pixels of a byte less the B leftmost ones.
; Destroys: F, BC, E
rt_fill_less:
        ld a,(rt_pixmask)
        ld c,a
        ld a,#FF
        inc b
        jr rt_fill_less_next
rt_fill_less_one:
        ld e,a
        ld a,c
        cpl
        and e
        srl c
rt_fill_less_next:
        djnz rt_fill_less_one
        ret

; HL = the byte column of pixel column HL.
; Destroys: AF, B
rt_fill_column:
        ld a,(rt_xshift)
        ld b,a
rt_fill_column_shift:
        srl h
        rr l
        djnz rt_fill_column_shift
        ret

; rt_line: a line from rt_arg0, rt_arg1 to x = HL, y = DE, in pen BC.
; Both ends are drawn. (Bresenham's way.)
;
; A line with both ends on the screen is all on it, and is drawn by going
; from byte to byte of the screen: rt_line_fast, under a third of the time. One
; with an end off the screen asks rt_point for every pixel, which leaves
; out what is not there. Both set the same pixels: with F for twice the
; error less the longer way less one, a step the shorter way is taken
; when F is below zero.
; Destroys: AF, BC, DE, HL
rt_line:
        ld (g_x1),hl
        ld (g_y1),de
        ld a,c
        call rt_set_pen
        ld hl,(rt_arg0)
        ld (g_x0),hl
        ld hl,(rt_arg1)
        ld (g_y0),hl
        ; dx = |x1 - x0|, sx = the way x goes
        ld hl,(g_x1)
        ld de,(g_x0)
        call rt_line_delta
        ld (g_dx),hl
        ld (g_sx),bc
        ; dy = -|y1 - y0|, sy = the way y goes
        ld hl,(g_y1)
        ld de,(g_y0)
        call rt_line_delta
        push hl
        push bc
        ld hl,(g_x1)
        ld de,(g_y1)
        call rt_line_inside
        jr nc,rt_line_slow
        ld hl,(g_x0)
        ld de,(g_y0)
        push hl
        push de
        call rt_line_inside
        pop de
        pop hl
        jr c,rt_line_quick
rt_line_slow:
        pop bc
        pop hl
        call rt_neg
        ld (g_dy),hl
        ld (g_sy),bc
        ld de,(g_dx)
        add hl,de
        ld (g_err),hl           ; err = dx + dy
rt_line_step:
        ld hl,(g_x0)
        ld de,(g_y0)
        call rt_point
        ld hl,(g_x0)
        ld de,(g_x1)
        or a
        sbc hl,de
        jr nz,rt_line_on
        ld hl,(g_y0)
        ld de,(g_y1)
        or a
        sbc hl,de
        ret z                   ; the end was drawn
rt_line_on:
        ld hl,(g_err)
        add hl,hl
        ld (g_x),hl             ; e2 = 2 * err
        ; if e2 >= dy: err += dy, x += sx
        ld de,(g_dy)
        call rt_cmp16
        jr c,rt_line_y
        ld hl,(g_err)
        ld de,(g_dy)
        add hl,de
        ld (g_err),hl
        ld hl,(g_x0)
        ld de,(g_sx)
        add hl,de
        ld (g_x0),hl
rt_line_y:
        ; if e2 <= dx: err += dx, y += sy
        ld hl,(g_dx)
        ld de,(g_x)
        call rt_cmp16
        jr c,rt_line_step
        ld hl,(g_err)
        ld de,(g_dx)
        add hl,de
        ld (g_err),hl
        ld hl,(g_y0)
        ld de,(g_sy)
        add hl,de
        ld (g_y0),hl
        jr rt_line_step

; The line is all on the screen. HL = x0, DE = y0; on the stack the way y
; goes, then |dy|.
rt_line_quick:
        call rt_point_where
        ld a,d
        ld (g_bits),a
        pop bc                  ; the way y goes
        pop de
        ld (g_dy),de            ; |dy|
        push hl                 ; where the first pixel is
        ld de,rt_line_down
        bit 7,b
        jr z,rt_line_ystep
        ld de,rt_line_up
rt_line_ystep:
        ld bc,rt_line_right
        ld a,(g_sx+1)
        rla
        jr nc,rt_line_xstep
        ld bc,rt_line_left
rt_line_xstep:
        ; the longer way goes to g_dx with its step in BC, the shorter to
        ; g_dy with its step in DE
        push de
        ld hl,(g_dx)
        ld de,(g_dy)
        or a
        sbc hl,de
        add hl,de
        jr nc,rt_line_longer
        ld (g_dx),de
        ld (g_dy),hl
        pop de
        push bc
        ld b,d
        ld c,e
rt_line_longer:
        pop de
        ld a,#C3                ; JP
        ld (g_long),a
        ld (g_long+1),bc
        ld (g_short),a
        ld (g_short+1),de
        ld hl,(g_dy)
        add hl,hl
        call rt_neg
        ld (g_less),hl          ; twice the shorter way, taken away
        ex de,hl
        ld hl,(g_dx)
        ld b,l
        ld a,h
        ld (g_high),a           ; steps to take: the high byte, and B
        push hl
        add hl,hl
        ld (g_more),hl          ; twice the longer way
        pop hl
        add hl,de
        dec hl
        ex de,hl                ; DE = F
        pop hl
        ld a,(g_bits)
        ld c,a
rt_line_fast:
        ld a,(g_byte)
        xor (hl)
        and c
        xor (hl)
        ld (hl),a
        ld a,b
        or a
        jr nz,rt_line_more
        ld a,(g_high)
        or a
        ret z                   ; the end was drawn
        dec a
        ld (g_high),a
rt_line_more:
        dec b
        bit 7,d
        jr z,rt_line_straight
        push hl
        ld hl,(g_more)
        add hl,de
        ex de,hl
        pop hl
        call g_short
rt_line_straight:
        push hl
        ld hl,(g_less)
        add hl,de
        ex de,hl
        pop hl
        call g_long
        jr rt_line_fast

; A step of rt_line_fast: HL = the byte, C = the pixel's bits in it.
; The bits that fall out of a byte leave the first or the last pixel's
; less one bit, in every mode.
; Destroys: AF
rt_line_right:
        srl c
        ret nc
        set 7,c
        RIGHT_HL
        ret
rt_line_left:
        sla c
        ret nc
        inc c
        ld a,l
        dec l
        or a
        ret nz
        dec h
        ld a,h
        and 7
        cp 7
        ret nz
        ld a,h                  ; out of its block: round, to the end of its own
        add a,8
        ld h,a
        ret

; rt_line_up: HL = the screen address one line above HL.
; Destroys: AF
rt_line_up:
        ld a,h
        sub 8
        ld h,a
        bit 6,h
        ret nz
        push de
        ld de,#4000-SCREEN_BYTES
        add hl,de
        pop de
        set 3,h                 ; in its block, if the row goes round
        ret

; rt_line_inside: carry if x = HL, y = DE is on the screen.
; Destroys: AF, DE, HL
rt_line_inside:
        ld a,d
        or a
        ret nz
        ld a,e
        cp SCREEN_LINES
        ret nc
        ld de,(rt_width)
        or a
        sbc hl,de               ; carry if x is below the width, and not below 0
        ret

; HL = |HL - DE|, BC = 1 or -1 as HL was above DE or not.
rt_line_delta:
        or a
        sbc hl,de
        ld bc,1
        bit 7,h
        ret z
        dec bc
        dec bc
        jp rt_neg
