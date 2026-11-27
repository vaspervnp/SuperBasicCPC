; SuperBasic CPC IDE - the text on the screen
;
; Rows 0 to 23 show lines v_top to v_top + 23 of the text, from column
; v_left on. Row 24 is the status line: as many columns of it as there
; are cells not on the screen (screen.asm says why no more): 48, or 24 in
; mode 1.

TEXT_ROWS       equ 24
STATUS_ROW      equ 24
SB_STR_INT      equ #0184       ; the runtime's: HL as a decimal number

; vw_row: A = the row of the cursor's line.
; Destroys: F, DE, HL
vw_row:
        ld hl,(t_line)
        ld de,(v_top)
        or a
        sbc hl,de
        ld a,l
        ret

; vw_marked: is a line in the block being marked?
; In:  HL = its number
; Out: C = INVERSE if it is, else 0
; Keeps: HL
vw_marked:
        ld c,0
        ld de,(e_mark)
        ld a,d
        or e
        ret z
        push hl
        ld bc,(t_line)
        ld h,b
        ld l,c
        or a
        sbc hl,de
        jr nc,vw_marked_ordered ; the block is from DE to BC
        push de
        ld d,b
        ld e,c
        pop bc
vw_marked_ordered:
        pop hl
        push hl
        or a
        sbc hl,de
        pop hl
        ld a,0
        jr c,vw_marked_done     ; before the block
        ld a,c
        sub l
        ld a,b
        sbc a,h
        ld a,0
        jr c,vw_marked_done     ; after it
        ld a,INVERSE
vw_marked_done:
        ld c,a
        ret

; vw_text: draw a line of text on a row, from column v_left of it.
; In:  A = the row, HL = the text, B = its length, C = 0 or INVERSE
; Destroys: AF, BC, DE, HL
vw_text:
        push af
        ld a,(v_left)
        ld e,a
        ld d,0
        add hl,de
        ld a,b
        sub e
        jr nc,vw_text_some
        xor a
vw_text_some:
        push hl
        ld hl,sc_width
        cp (hl)
        jr c,vw_text_fits
        ld a,(hl)
vw_text_fits:
        pop hl
        ld b,a
        ld d,a
        ld a,c
        inc a
        jr nz,vw_text_draw
        ld a,(sc_width)
        ld d,a                  ; a marked line is marked all across
vw_text_draw:
        ld e,0
        pop af
        jp sc_part

; vw_stored: draw the stored line in XBUF on row A, as line HL.
; Destroys: AF, BC, DE, HL
vw_stored:
        push af
        call vw_marked
        push bc
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        pop de
        ld c,e
        ld a,(v_left)
        ld l,a
        ld h,d_cls/256
        ld (sc_classes),hl      ; for mode 1: the colour of each character
        ld hl,d_buf
        pop af
        call vw_text
        ld hl,0
        ld (sc_classes),hl
        ret

; vw_tail: draw the open line from column A of its text to its end.
; Destroys: AF, BC, DE, HL
vw_tail:
        ld c,a
        ld a,(v_left)
        cp c
        jr c,vw_tail_from
        ld c,a                  ; no further left than the screen starts
vw_tail_from:
        ld hl,sc_width
        add a,(hl)
        jr nc,vw_tail_limit
        ld a,255
vw_tail_limit:
        ld b,a                  ; the text column after the last on the screen
        ld a,(e_len)
        cp b
        jr c,vw_tail_end
        ld a,b
vw_tail_end:
        sub c
        jr nc,vw_tail_count
        xor a
vw_tail_count:
        ld b,a                  ; characters to draw
        ld e,c
        ld d,0
        ld hl,e_buf
        add hl,de               ; the first of them
        ld a,(v_left)
        ld e,a
        ld a,c
        sub e
        ld e,a                  ; its column on the screen
        push hl
        push de
        push bc
        ld hl,(t_line)
        call vw_marked
        ld a,c
        pop bc
        ld c,a
        pop de
        ld a,e
        add a,b
        ld d,a
        ld a,c
        or a
        jr z,vw_tail_draw
        ld a,(sc_width)
        ld d,a
vw_tail_draw:
        push de
        push bc
        call vw_row
        pop bc
        pop de
        pop hl
        jp sc_part

; vw_all: draw every row of the text. The cursor's line must be open.
; vw_below: draw the row of the cursor's line and those below it.
; Destroys: AF, BC, DE, HL
vw_all:
        call vw_row
        ld (vw_stop),a
        ld b,a
        ld hl,(t_gap)
        inc b
        jr vw_all_back_next
vw_all_back:
        call t_back
vw_all_back_next:
        djnz vw_all_back
        ld (vw_place),hl
        ld hl,(v_top)
        ld (vw_number),hl
        xor a
        ld (vw_at),a
vw_all_above:
        ld a,(vw_stop)
        ld b,a
        ld a,(vw_at)
        cp b
        jr z,vw_all_cursor
        call vw_one
        jr vw_all_above
vw_below:
        call vw_row
        ld (vw_at),a
        ld hl,(t_line)
        ld (vw_number),hl
vw_all_cursor:
        xor a
        call vw_tail
        ld hl,vw_at
        inc (hl)
        ld hl,(vw_number)
        inc hl
        ld (vw_number),hl
        ld hl,(t_tail)
        ld (vw_place),hl
vw_all_below:
        ld a,(vw_at)
        cp TEXT_ROWS
        ret nc
        ld hl,(vw_place)
        ld a,h
        cp TEXT_SIZE/256
        jr z,vw_all_blank       ; no more lines
        call vw_one
        jr vw_all_below
vw_all_blank:
        ld a,(vw_at)
        ld de,0
        ld bc,0
        call sc_part
        ld hl,vw_at
        inc (hl)
        jr vw_all_below

; Draw the line at vw_place on row vw_at as line vw_number; all three move on.
vw_one:
        ld hl,(vw_place)
        call t_fetch
        ld (vw_place),hl
        ld hl,(vw_number)
        ld a,(vw_at)
        call vw_stored
        ld hl,(vw_number)
        inc hl
        ld (vw_number),hl
        ld hl,vw_at
        inc (hl)
        ret

; vw_line: draw line DE, which is at place HL of the text, if it is on
; the screen.
; Destroys: AF, BC, DE, HL
vw_line:
        push hl
        ld hl,(v_top)
        ex de,hl
        push hl
        or a
        sbc hl,de               ; its row
        ld a,h
        or a
        jr nz,vw_line_off
        ld a,l
        cp TEXT_ROWS
        jr nc,vw_line_off
        pop de                  ; its number
        pop hl
        push af
        push de
        call t_fetch
        pop hl
        pop af
        jp vw_stored
vw_line_off:
        pop hl
        pop hl
        ret

; vw_follow: bring the cursor's column on to the screen, moving the whole
; text sideways if it is not.
; Destroys: AF, BC, DE, HL
vw_follow:
        ld a,(e_col)
        ld b,a
        ld a,(v_left)
        ld c,a
        ld a,b
        cp c
        jr c,vw_follow_move
        sub c
        ld hl,sc_width
        cp (hl)
        ret c
vw_follow_move:
        ld a,(sc_width)
        sub 20
        ld c,a
        ld a,b
        sub c                   ; twenty columns from the right edge
        jr nc,vw_follow_left
        xor a
vw_follow_left:
        and #FC
        ld (v_left),a
        jp vw_all

; vw_centre: if the cursor's line is not on the screen, put it in the middle.
; Destroys: AF, DE, HL
vw_centre:
        ld hl,(t_line)
        ld de,(v_top)
        or a
        sbc hl,de
        jr c,vw_centre_move
        ld a,h
        or a
        jr nz,vw_centre_move
        ld a,l
        cp TEXT_ROWS
        ret c
vw_centre_move:
        ld hl,(t_line)
        ld de,-11
        add hl,de
        bit 7,h
        jr nz,vw_centre_first
        ld a,h
        or l
        jr nz,vw_centre_set
vw_centre_first:
        ld hl,1
vw_centre_set:
        ld (v_top),hl
        ret

; vw_cursor: turn the cursor's cell over.
; Destroys: AF, BC, DE, HL
vw_cursor:
        call vw_row
        push af
        ld a,(v_left)
        ld e,a
        ld a,(e_col)
        sub e
        ld e,a
        pop af
        jp sc_cursor

; vw_status: draw the status line: a message if there is one, or the
; file's name, a star if the text has changed since it was saved, the
; cursor's line and column, the free bytes.
; Destroys: AF, BC, DE, HL
vw_status:
        ld hl,(v_message)
        ld a,h
        or l
        jr nz,vw_say
        ld de,d_buf
        ld a,' '
        ld (de),a
        inc de
        ld hl,f_name
        ld a,(hl)
        or a
        jr nz,vw_status_name
        ld hl,txt_no_name
vw_status_name:
        call vw_copy
        ld a,(e_changed)
        or a
        ld a,' '
        jr z,vw_status_star
        ld a,'*'
vw_status_star:
        ld (de),a
        inc de
        ld a,' '
        ld (de),a
        inc de
        ld (de),a
        inc de
        ld hl,(t_line)
        call vw_number_out
        ld a,':'
        ld (de),a
        inc de
        ld a,(e_col)
        ld l,a
        ld h,0
        inc hl
        call vw_number_out
        ld a,' '
        ld (de),a
        inc de
        ld (de),a
        inc de
        push de
        call t_free
        pop de
        bit 7,h
        jr z,vw_status_free
        ld hl,32767             ; all of it, with the only line open
vw_status_free:
        call vw_number_out
        ld hl,txt_free
        call vw_copy
        ld a,(e_over)
        or a
        jr z,vw_status_draw
        ld hl,txt_over
        call vw_copy
vw_status_draw:
        ld hl,-d_buf
        add hl,de
        ld b,l                  ; its length
        ld hl,d_buf
        jr vw_status_row

; vw_say: show a text on the status line.
; In:  HL = the text: a length byte, then the characters
vw_say:
        ld b,(hl)
        inc hl
vw_status_row:
        ld a,(sc_hidden)
        ld d,a
        ld a,b
        cp d
        jr c,vw_status_fits
        ld b,d
vw_status_fits:
        ld a,STATUS_ROW
        ld e,0
        ld c,INVERSE
        jp sc_part

; Copy the text at HL (a length byte first) to DE; DE moves on.
vw_copy:
        ld a,(hl)
        or a
        ret z
        ld c,a
        ld b,0
        inc hl
        ldir
        ret

; HL as a decimal number to DE; DE moves on.
vw_number_out:
        push de
        call SB_STR_INT
        pop de
        jr vw_copy

txt_no_name:    defb 9,'(no name)'
txt_free:       defb 5,' free'
txt_over:       defb 6,'  OVER'
