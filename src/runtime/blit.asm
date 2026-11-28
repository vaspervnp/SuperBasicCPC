; SuperBasic CPC runtime - pictures on the screen
;
; A picture is a byte with its width in screen bytes (1 to 80), a byte
; with its height in lines (1 to 200), then its lines from the top down,
; each from the left. A plain picture has one byte for each screen byte.
; A masked one has two: the bits of the screen to keep, then the bits to
; put in.
;
; A picture is placed with its left edge on a byte: x is in pixels and
; goes down to the byte it falls in. What is off the screen is left out.

; Work area, after that of gfx.asm.
b_x             equ RT_GFX+24   ; word
b_y             equ RT_GFX+26   ; word
b_src           equ RT_GFX+28   ; word: the first byte to draw from
b_scr           equ RT_GFX+30   ; word: the screen address of that byte
b_iw            equ RT_GFX+32   ; byte: bytes across the whole picture
b_ih            equ RT_GFX+33   ; byte: its lines
b_w             equ RT_GFX+34   ; byte: bytes across the part on the screen
b_h             equ RT_GFX+35   ; byte: lines of that part
b_left          equ RT_GFX+36   ; byte: bytes cut off at the left
b_skip          equ RT_GFX+37   ; byte: picture bytes to pass after each line
b_unit          equ RT_GFX+38   ; byte: picture bytes for each screen byte
b_col           equ RT_GFX+39   ; byte: the screen column of the left edge

; The widest picture, in screen bytes, that the sprites draw and put back
; with a run of instructions instead of a loop.
RUN_BYTES             equ 16

; rt_clip: work out what part of a picture is on the screen.
; In:  HL = picture, DE = x, BC = y, A = picture bytes for each screen byte
; Out: carry if nothing shows; else the work area is filled in
; Destroys: AF, BC, DE, HL
rt_clip:
        ld (b_unit),a
        ld (b_x),de
        ld (b_y),bc
        ld a,(hl)
        ld (b_iw),a
        inc hl
        ld a,(hl)
        ld (b_ih),a
        inc hl
        ld (b_src),hl

        ; The usual case first: all of it is on the screen.
        ld a,b
        or a
        jr nz,rt_clip_part
        bit 7,d
        jr nz,rt_clip_part
        ex de,hl                ; HL = x
        ld a,(rt_xshift)
        ld b,a
rt_clip_whole_column:
        srl h
        rr l
        djnz rt_clip_whole_column
        ld a,h
        or a
        jr nz,rt_clip_part
        ld a,(b_iw)
        ld (b_w),a
        add a,l
        jr c,rt_clip_part
        cp SCREEN_BYTES+1
        jr nc,rt_clip_part
        ld a,(b_ih)
        ld (b_h),a
        add a,c
        jr c,rt_clip_part
        cp SCREEN_LINES+1
        jr nc,rt_clip_part
        ld e,l
        ld d,b                  ; DE = the column; DJNZ left B at 0
        ld l,c
        ld h,b                  ; HL = the line
        add hl,hl
        ld bc,RT_LINES
        add hl,bc
        ld c,(hl)
        inc hl
        ld a,(rt_page)
        xor (hl)
        ld h,a                  ; on the page that is drawn on
        ld l,c
        add hl,de
        call rt_scr_shift
        ld (b_scr),hl
        xor a
        ld (b_skip),a
        ret

        ; Across. The column is x shifted down, keeping its sign.
rt_clip_part:
        ld hl,(b_x)
        ld a,(rt_xshift)
        ld b,a
rt_clip_column:
        sra h
        rr l
        djnz rt_clip_column
        ld a,(b_iw)
        ld c,a                  ; C = bytes that show
        ld e,0                  ; E = bytes cut off at the left
        bit 7,h
        jr z,rt_clip_right
        ld a,h
        inc a
        jr nz,rt_clip_nothing   ; further left than any picture is wide
        ld a,l
        neg
        jr z,rt_clip_nothing
        cp c
        jr nc,rt_clip_nothing   ; all of it is off the left edge
        ld e,a
        ld a,c
        sub e
        ld c,a
        ld l,0
        jr rt_clip_across
rt_clip_right:
        ld a,h
        or a
        jr nz,rt_clip_nothing
        ld a,l
        cp SCREEN_BYTES
        jr nc,rt_clip_nothing
        add a,c
        jr c,rt_clip_cut_right
        cp SCREEN_BYTES+1
        jr c,rt_clip_across
rt_clip_cut_right:
        ld a,SCREEN_BYTES
        sub l
        ld c,a
rt_clip_across:
        ld a,l
        ld (b_col),a
        ld a,c
        ld (b_w),a
        ld a,e
        ld (b_left),a

        ; Down.
        ld hl,(b_y)
        ld a,(b_ih)
        ld c,a                  ; C = lines that show
        ld e,0                  ; E = lines cut off at the top
        bit 7,h
        jr z,rt_clip_bottom
        ld a,h
        inc a
        jr nz,rt_clip_nothing
        ld a,l
        neg
        jr z,rt_clip_nothing
        cp c
        jr nc,rt_clip_nothing
        ld e,a
        ld a,c
        sub e
        ld c,a
        ld hl,0
        jr rt_clip_down
rt_clip_nothing:
        scf
        ret
rt_clip_bottom:
        ld a,h
        or a
        jr nz,rt_clip_nothing
        ld a,l
        cp SCREEN_LINES
        jr nc,rt_clip_nothing
        add a,c
        jr c,rt_clip_cut_bottom
        cp SCREEN_LINES+1
        jr c,rt_clip_down
rt_clip_cut_bottom:
        ld a,SCREEN_LINES
        sub l
        ld c,a
rt_clip_down:
        ld a,c
        ld (b_h),a

        ; The screen address: line L (H is 0), column b_col.
        push de
        call rt_line_address
        ld a,(b_col)
        ld e,a
        ld d,0
        add hl,de
        call rt_scr_shift
        ld (b_scr),hl
        pop de

        ; The first byte to draw from: lines cut off times the width,
        ; and the bytes cut off at the left.
        ld a,(b_iw)
        ld c,a
        ld b,0                  ; BC = the width
        ld hl,0
        ld a,e
        or a
        jr z,rt_clip_first
rt_clip_lines:
        add hl,bc
        dec a
        jr nz,rt_clip_lines
rt_clip_first:
        ld a,(b_left)
        ld e,a
        ld d,0
        add hl,de
        ld a,(b_w)
        ld e,a
        ld a,c
        sub e
        ld e,a                  ; E = bytes of each line that do not show
        ld a,(b_unit)
        dec a
        jr z,rt_clip_source
        add hl,hl               ; a masked picture has two bytes for each
        sla e
rt_clip_source:
        ld a,e
        ld (b_skip),a
        ld de,(b_src)
        add hl,de
        ld (b_src),hl
        or a
        ret

; After one line: HL (the picture) passes what does not show, DE (the
; screen, back at the start of the line) goes down a line.
; Out: Z when the last line is done
; Destroys: AF, BC
rt_blit_next:
        ld a,(b_skip)
        add a,l
        ld l,a
        jr nc,rt_blit_down
        inc h
rt_blit_down:
        ld a,d
        add a,8
        ld d,a
        and #38
        jr nz,rt_blit_count
        ex de,hl
        ld bc,SCREEN+SCREEN_BYTES
        add hl,bc
        res 3,h
        ex de,hl
rt_blit_count:
        ld a,(b_h)
        dec a
        ld (b_h),a
        ret

; rt_blit: draw a plain picture, covering what is there.
; In:  HL = picture, DE = x, BC = y
; Destroys: AF, BC, DE, HL
rt_blit:
        ld a,1
        call rt_clip
        ret c
        ld hl,(b_src)
        ld de,(b_scr)
        ld bc,(b_w)             ; C = bytes across, B = lines
        ld a,(rt_scrolled)
        or a
        call nz,rt_joins
        jr c,rt_blit_round
        ld a,(b_skip)
        or a
        jr nz,rt_blit_line
        jp rt_put               ; all of it shows: it goes as a sprite's background does
rt_blit_round:                  ; on a screen that was scrolled
        push de
        ld a,(b_w)
        ld b,a
rt_blit_round_byte:
        ld a,(hl)
        ld (de),a
        inc hl
        RIGHT_DE
        djnz rt_blit_round_byte
        pop de
        call rt_blit_next
        jr nz,rt_blit_round
        ret
rt_blit_line:
        push de
        ld a,(b_w)
        ld c,a
        ld b,0
        ldir
        pop de
        call rt_blit_next
        jr nz,rt_blit_line
        ret

; rt_blitx: draw a plain picture with XOR: drawn twice, it is gone.
; In:  HL = picture, DE = x, BC = y
; Destroys: AF, BC, DE, HL
rt_blitx:
        ld a,1
        call rt_clip
        ret c
        ld hl,(b_src)
        ld de,(b_scr)
rt_blitx_line:
        push de
        ld a,(b_w)
        ld b,a
rt_blitx_byte:
        ld a,(de)
        xor (hl)
        ld (de),a
        inc hl
        RIGHT_DE                ; always: this one is not in a hurry
        djnz rt_blitx_byte
        pop de
        call rt_blit_next
        jr nz,rt_blitx_line
        ret

; rt_blitm: draw a masked picture: the screen shows through where the
; picture says so.
; In:  HL = picture, DE = x, BC = y
; Destroys: AF, BC, DE, HL
rt_blitm:
        call rt_pick
        ld a,2
        call rt_clip
        ret c
        ; fall through

; Draw the masked picture the work area describes. This is the loop the
; sprites spend their time in, so the width and what to pass after each
; line are written into the instructions that use them.
rt_blitm_clipped:
        ld de,(b_scr)
        ld bc,(b_w)
        ld a,(rt_scrolled)
        or a
        call nz,rt_joins
        jr c,rt_blitm_round
        ld a,(b_w)
        ld (rt_blitm_width+1),a
        ld a,(b_skip)
        ld (rt_blitm_skip+1),a
        ld a,(b_h)
        ld c,a
        ld hl,(b_src)
        ld de,(b_scr)
rt_blitm_line:
        push de
rt_blitm_width:
        ld b,0
rt_blitm_byte:
        ld a,(de)
        and (hl)
        inc hl
        or (hl)
        inc hl
        ld (de),a
        inc de
        djnz rt_blitm_byte
        pop de
rt_blitm_skip:
        ld a,0
        add a,l
        ld l,a
        jr nc,rt_blitm_down
        inc h
rt_blitm_down:
        ld a,d
        add a,8
        ld d,a
        and #38
        jr nz,rt_blitm_next
        ld a,e
        add a,SCREEN_BYTES
        ld e,a
        ld a,d
        adc a,SCREEN/256
        and #F7
        ld d,a
rt_blitm_next:
        dec c
        jr nz,rt_blitm_line
        ret

; The same on a screen that was scrolled.
rt_blitm_round:
        ld hl,(b_src)
        ld de,(b_scr)
rt_blitm_round_line:
        push de
        ld a,(b_w)
        ld b,a
rt_blitm_round_byte:
        ld a,(de)
        and (hl)
        inc hl
        or (hl)
        inc hl
        ld (de),a
        RIGHT_DE
        djnz rt_blitm_round_byte
        pop de
        call rt_blit_next
        jr nz,rt_blitm_round_line
        ret

; rt_grab: copy a part of the screen to a store.
; rt_put:  copy it back.
; In:  HL = the store, DE = screen address, B = lines, C = bytes across
; Destroys: AF, BC, DE, HL
rt_grab:
        ld a,(rt_scrolled)
        or a
        call nz,rt_joins
        jr c,rt_grab_round
        ex de,hl                ; HL = screen, DE = store
        ld a,c
        ld (rt_grab_width+1),a
        ld a,b
rt_grab_line:
        push hl
rt_grab_width:
        ld bc,0                 ; the width
        ldir
        pop hl
        ld bc,#0800             ; down a line
        add hl,bc
        ld c,a
        ld a,h
        and #38
        ld a,c
        jr nz,rt_grab_next
        ld bc,SCREEN+SCREEN_BYTES
        add hl,bc
        res 3,h
rt_grab_next:
        dec a
        jr nz,rt_grab_line
        ret

; The same two on a screen that was scrolled.
rt_grab_round:
        push de
        push bc
        ld b,c
rt_grab_round_byte:
        ld a,(de)
        ld (hl),a
        inc hl
        RIGHT_DE
        djnz rt_grab_round_byte
        jr rt_round_down
rt_put_round:
        push de
        push bc
        ld b,c
rt_put_round_byte:
        ld a,(hl)
        ld (de),a
        inc hl
        RIGHT_DE
        djnz rt_put_round_byte
        pop bc
        pop de
        ex de,hl
        call rt_line_down
        ex de,hl
        djnz rt_put_round
        ret
rt_round_down:
        pop bc
        pop de
        ex de,hl
        call rt_line_down
        ex de,hl
        djnz rt_grab_round
        ret

rt_put:
        ld a,(rt_scrolled)
        or a
        call nz,rt_joins
        jr c,rt_put_round
        ld a,c
        cp RUN_BYTES+1
        jr nc,rt_put_wide
        ; Up to RUN_BYTES bytes across: a run of LDIs, entered that many before
        ; its end. C starts each line high enough that they leave B, the
        ; lines to go, alone.
        push hl
        add a,a
        neg
        ld l,a
        ld h,#FF                ; HL = minus two bytes of code for each screen byte
        push de
        ld de,rt_put_run_end
        add hl,de
        pop de
        ld (rt_put_enter+1),hl
        pop hl
rt_put_line:
        push de
        ld c,#FF
rt_put_enter:
        jp 0
        repeat RUN_BYTES
        ldi
        rend
rt_put_run_end:
        pop de
        ld a,d
        add a,8
        ld d,a
        and #38
        jr nz,rt_put_next
        ld a,e
        add a,SCREEN_BYTES
        ld e,a
        ld a,d
        adc a,SCREEN/256
        and #F7
        ld d,a
rt_put_next:
        djnz rt_put_line
        ret

rt_put_wide:
        ld (rt_put_width+1),a
        ld a,b
rt_put_wide_line:
        push de
rt_put_width:
        ld bc,0
        ldir
        pop de
        ex de,hl
        ld bc,#0800
        add hl,bc
        ld c,a
        ld a,h
        and #38
        ld a,c
        jr nz,rt_put_wide_next
        ld bc,SCREEN+SCREEN_BYTES
        add hl,bc
        res 3,h
rt_put_wide_next:
        ex de,hl
        dec a
        jr nz,rt_put_wide_line
        ret
