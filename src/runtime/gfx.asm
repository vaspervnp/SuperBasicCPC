; SuperBasic CPC runtime - the screen: tables, points, rectangles, lines
;
; These write straight to screen memory at #C000. Coordinates are in
; pixels of the current mode, x from the left and y from the top, and
; anything off the screen is left out.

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
; Destroys: AF
rt_line_down:
        ld a,h
        add a,8
        ld h,a
        ret nc
        push de
        ld de,SCREEN+SCREEN_BYTES
        add hl,de
        pop de
        ret

; rt_line_address: HL = the screen address of line HL (0 to 199).
; Destroys: AF, DE
rt_line_address:
        add hl,hl
        ld de,RT_LINES
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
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
        ld a,d
        cpl
        and (hl)
        or e
        ld (hl),a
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
