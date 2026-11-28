; SuperBasic CPC IDE - the editor
;
; The line the cursor is on is open: it is text in e_buf, and in neither
; run of the stored lines. When the cursor leaves it, it is closed: turned
; into its stored form and put back. A line that cannot be stored (a
; character that may only be in a string, or too many of them) is not
; left: the cursor goes to the fault and a message says what it is.

LINE_MOST       equ 255         ; characters in a line of text
ROOM_LEAST      equ 520         ; free bytes below which no line is added

; In:  HL = the last free byte of base memory
ed_cold:
        push hl
        ld hl,ide_vars
        ld bc,ide_vars_end-ide_vars
ed_cold_clear:
        ld (hl),0
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,ed_cold_clear
        pop hl
        ld (ide_top),hl
        call sys_install
        call sc_init
        call ed_empty
        ; fall through

; The loop: show where things stand, wait for a key, do what it asks.
ed_loop:
        call vw_status
        call vw_cursor
ed_wait:
        call KM_WAIT_KEY
        push af
        call vw_cursor
        ld hl,0
        ld (v_message),hl
        pop af
        call ed_key
        jr ed_loop

; ed_empty: a text of one empty line, with no name.
ed_empty:
        xor a
        ld (f_name),a
        call t_new
        call ed_blank_line
        ; fall through

; ed_first: the text is whole and its lines are all before the gap: go to
; the first, and show it.
ed_first:
        ld hl,(t_lines)
        inc hl
        ld (t_line),hl
        ld hl,1
        call t_goto
        ld hl,1
        ld (v_top),hl
        xor a
        ld (v_left),a
        ld (e_col),a
        ld (e_want),a
        ld (e_changed),a
        ld h,a
        ld l,a
        ld (e_mark),hl
        call ed_open
        jp vw_all

; An empty line is added before the gap.
ed_blank_line:
        ld hl,XBUF
        ld (hl),3
        inc hl
        ld (hl),0
        inc hl
        ld (hl),0
        call t_push_before
        ld hl,(t_lines)
        inc hl
        ld (t_lines),hl
        ret

; ed_open: the first line after the gap becomes the open one.
; Destroys: AF, BC, DE, HL
ed_open:
        call t_pop_after
        ; fall through
; The stored line in XBUF becomes the open one. Its stored form is kept,
; to go back as it is if the line is not changed.
ed_open_this:
        ld hl,XBUF
        ld de,KEPT
        ld a,(hl)
        ld c,a
        ld b,0
        ldir
        ld hl,XBUF
        ld de,e_buf
        call tk_detokenize
        ld (e_len),a
        xor a
        ld (e_dirty),a
        ret

; ed_close: the open line goes back, as the first after the gap.
; Out: carry if it cannot: the cursor is at the fault, a message is up
; Destroys: AF, BC, DE, HL
ed_close:
        ld a,(e_dirty)
        or a
        jr nz,ed_close_changed
        ld hl,KEPT
        ld de,XBUF
        ld a,(hl)
        ld c,a
        ld b,0
        ldir
        jr ed_close_push
ed_close_changed:
        call ed_store
        ret c
ed_close_push:
        call t_push_after
        or a
        ret

; ed_store: the stored form of the open line, in XBUF, if there is room
; for it in the text.
; Out: carry if not, as ed_close
ed_store:
        ld hl,e_buf
        ld a,(e_len)
        ld b,a
        ; fall through
; The same for the first B characters of the open line.
ed_store_part:
        call tk_tokenize
        jr c,ed_store_fault
        call t_free
        ld a,(XBUF)
        ld e,a
        ld d,0
        inc de
        or a
        sbc hl,de
        ret nc
        ld hl,msg_no_room
        ld (v_message),hl
        scf
        ret
ed_store_fault:
        ld hl,msg_bad_char
        cp ERR_BAD_CHAR
        jr z,ed_store_say
        ld hl,msg_too_long
ed_store_say:
        ld (v_message),hl
        ld a,c
        ld (e_col),a
        ld (e_want),a
        call vw_follow
        scf
        ret

; The open line was changed.
ed_touch:
        ld a,1
        ld (e_dirty),a
        ld (e_changed),a
        ret

; The cursor's column after a move up or down: the one it keeps to, or
; the end of the line if that is nearer.
ed_column:
        ld a,(e_len)
        ld b,a
        ld a,(e_want)
        cp b
        jr c,ed_column_set
        ld a,b
ed_column_set:
        ld (e_col),a
        jp vw_follow

; The cursor's column was chosen by the user: keep to it.
ed_keep:
        ld a,(e_col)
        ld (e_want),a
        jp vw_follow

; --- keys

ed_key:
        ld hl,ed_keys
        ld c,a
ed_key_find:
        ld a,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        or a
        jr z,ed_key_other
        cp c
        jr nz,ed_key_find
        ex de,hl
        jp (hl)
ed_key_other:
        ld a,c
        cp ' '
        ret c
        cp #7F
        jr c,ed_type
        cp #A0
        ret c
        cp #E0
        ret nc
        ; fall through

; A character is typed.
ed_type:
        ld c,a
        ld a,(e_over)
        or a
        jr z,ed_type_insert
        ld a,(e_col)
        ld hl,e_len
        cp (hl)
        jr c,ed_type_put        ; over a character; at the end, added
ed_type_insert:
        push bc
        call ed_room
        pop bc
        jr c,ed_line_full
ed_type_put:
        ld a,(e_col)
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de
        ld (hl),c
        push af
        inc a
        ld (e_col),a
        call ed_touch
        pop af
        call vw_tail
        jp ed_keep
ed_line_full:
        ld hl,msg_too_long
        ld (v_message),hl
        ret

; ed_room: make room for one character at the cursor.
; Out: carry if the line is full
; Destroys: AF, BC, DE, HL
ed_room:
        ld a,(e_len)
        cp LINE_MOST
        scf
        ret z
        ld hl,e_col
        sub (hl)
        ld c,a
        ld b,0                  ; characters from the cursor on
        ld a,(e_len)
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de
        ld d,h
        ld e,l
        dec hl
        ld a,c
        or a
        jr z,ed_room_made
        lddr
ed_room_made:
        ld hl,e_len
        inc (hl)
        or a
        ret

; ed_remove: take out the character at column A of the open line.
; Destroys: AF, BC, DE, HL
ed_remove:
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de
        ld b,a
        ld a,(e_len)
        sub b
        dec a
        ld c,a
        ld b,0                  ; characters after it
        ld d,h
        ld e,l
        inc hl
        jr z,ed_remove_done
        ldir
ed_remove_done:
        ld hl,e_len
        dec (hl)
        jp ed_touch

ed_tab:
        ld a,' '
        call ed_type
        ld a,(e_col)
        rra
        ret nc                  ; an even column now
        ld a,' '
        jp ed_type

ed_over:
        ld a,(e_over)
        xor 1
        ld (e_over),a
        ret

ed_left:
        ld a,(e_col)
        or a
        jr z,ed_left_up
        dec a
        ld (e_col),a
        jp ed_keep
ed_left_up:
        ld hl,(t_line)
        dec hl
        ld a,h
        or l
        ret z
        ld a,LINE_MOST
        ld (e_want),a
        jr ed_up

ed_right:
        ld a,(e_col)
        ld hl,e_len
        cp (hl)
        jr nc,ed_right_down
        inc a
        ld (e_col),a
        jp ed_keep
ed_right_down:
        call ed_last
        ret z
        xor a
        ld (e_want),a
        jr ed_down

ed_home:
        xor a
        ld (e_col),a
        jp ed_keep
ed_end:
        ld a,(e_len)
        ld (e_col),a
        jp ed_keep

; Z if the cursor is on the last line.
ed_last:
        ld hl,(t_line)
        ld de,(t_lines)
        or a
        sbc hl,de
        ret

; Before the cursor leaves its line: is the line to be drawn again as it
; is stored? It is if it was changed (keywords in one case, no spaces at
; its end) or a block is being marked (its marking may change).
ed_leaving:
        ld hl,(e_mark)
        ld a,(e_dirty)
        or h
        or l
        ld (e_show),a
        ret

ed_up:
        ld hl,(t_line)
        dec hl
        ld a,h
        or l
        ret z
        call ed_leaving
        call ed_close
        ret c
        call t_step_back
        call ed_open
        ld hl,(t_line)
        ld de,(v_top)
        or a
        sbc hl,de
        jr nc,ed_up_on_screen
        ld hl,(t_line)
        ld (v_top),hl
        call sc_roll_down
        xor a
        call vw_tail
        jr ed_up_left
ed_up_on_screen:
        ld hl,(e_mark)
        ld a,h
        or l
        jr z,ed_up_left
        xor a
        call vw_tail
ed_up_left:
        ld a,(e_show)
        or a
        jr z,ed_up_done
        ld de,(t_line)
        inc de
        ld hl,(t_tail)
        call vw_line            ; the line left is the first after the gap
ed_up_done:
        jp ed_column

ed_down:
        call ed_last
        ret z
        call ed_leaving
        call ed_close
        ret c
        call t_step_on
        call ed_open
        call vw_row
        cp TEXT_ROWS
        jr c,ed_down_on_screen
        ld hl,(v_top)
        inc hl
        ld (v_top),hl
        call sc_roll_up
        xor a
        call vw_tail
        jr ed_down_left
ed_down_on_screen:
        ld hl,(e_mark)
        ld a,h
        or l
        jr z,ed_down_left
        xor a
        call vw_tail
ed_down_left:
        ld a,(e_show)
        or a
        jr z,ed_down_done
        ld hl,(t_gap)
        call t_back
        ld de,(t_line)
        dec de
        call vw_line            ; the line left is the last before the gap
ed_down_done:
        jp ed_column

; ed_jump: the cursor goes to line HL, which is brought on to the screen.
; Out: carry if the line it is on cannot be left
; Destroys: AF, BC, DE, HL
ed_jump:
        push hl
        call ed_close
        pop hl
        ret c
        call t_goto
        call ed_open
        call vw_centre
        call ed_column
        call vw_all
        or a
        ret

; HL = a line number DE away from the cursor's (DE may be negative),
; kept within the text.
ed_away:
        ld hl,(t_line)
        add hl,de
        bit 7,h
        jr nz,ed_away_first
        ld a,h
        or l
        jr z,ed_away_first
        ex de,hl
        ld hl,(t_lines)
        or a
        sbc hl,de
        ex de,hl
        ret nc
        ld hl,(t_lines)
        ret
ed_away_first:
        ld hl,1
        ret

ed_page_up:
        ld hl,(v_top)
        ld de,-(TEXT_ROWS-1)
        add hl,de
        bit 7,h
        jr nz,ed_page_up_first
        ld a,h
        or l
        jr nz,ed_page_up_set
ed_page_up_first:
        ld hl,1
ed_page_up_set:
        ld (v_top),hl
        ld de,-(TEXT_ROWS-1)
        call ed_away
        jr ed_jump

ed_page_down:
        ld hl,(v_top)
        ld de,TEXT_ROWS-1
        add hl,de
        ex de,hl
        ld hl,(t_lines)
        or a
        sbc hl,de
        jr c,ed_page_down_go    ; that would be past the end: the screen stays
        ld (v_top),de
ed_page_down_go:
        ld de,TEXT_ROWS-1
        call ed_away
        jr ed_jump

ed_top:
        xor a
        ld (e_want),a
        ld hl,1
        jr ed_jump
ed_bottom:
        ld a,LINE_MOST
        ld (e_want),a
        ld hl,(t_lines)
        jr ed_jump

; RETURN: the line is split at the cursor. The new line starts under the
; first character of the old one.
ed_return:
        call t_free
        ld de,ROOM_LEAST
        or a
        sbc hl,de
        jr nc,ed_return_room
        ld hl,msg_no_room
        ld (v_message),hl
        ret
ed_return_room:
        ld hl,e_buf
        ld a,(e_col)
        ld b,a
        call ed_store_part
        ret c
        call t_push_before
        ld hl,(t_line)
        inc hl
        ld (t_line),hl
        ld hl,(t_lines)
        inc hl
        ld (t_lines),hl
        ; The spaces the old line starts with, up to the cursor.
        ld a,(e_col)
        ld b,a
        ld c,0
        ld hl,e_buf
        inc b
        jr ed_return_count_next
ed_return_count:
        ld a,(hl)
        cp ' '
        jr nz,ed_return_counted
        inc hl
        inc c
ed_return_count_next:
        djnz ed_return_count
ed_return_counted:
        ; What was from the cursor on moves down to follow them.
        ld a,(e_col)
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de               ; from here
        ld a,(e_len)
        sub e
        ld b,a                  ; so many
        ld e,c
        push hl
        ld hl,e_buf
        add hl,de
        ex de,hl                ; to here
        pop hl
        ld a,b
        add a,c
        ld (e_len),a
        ld a,c
        ld (e_col),a
        ld (e_want),a
        ld a,b
        or a
        jr z,ed_return_moved
        ld c,b
        ld b,0
        ldir
ed_return_moved:
        call ed_touch
        ; The old line, as it is stored, is still in XBUF.
        call vw_row
        cp TEXT_ROWS
        jr c,ed_return_shown
        ld hl,(v_top)
        inc hl
        ld (v_top),hl
        call sc_roll_up
        call ed_return_old
        xor a
        call vw_tail
        jp vw_follow
ed_return_shown:
        call ed_return_old
        call vw_below
        jp vw_follow
ed_return_old:
        call vw_row
        dec a
        ld hl,(t_line)
        dec hl
        jp vw_stored

; DEL: the character before the cursor goes; at the start of a line, the
; line joins the one before.
ed_delete:
        ld a,(e_col)
        or a
        jr z,ed_delete_join
        dec a
        ld (e_col),a
        push af
        call ed_remove
        pop af
        call vw_tail
        jp ed_keep
ed_delete_join:
        ld hl,(t_line)
        dec hl
        ld a,h
        or l
        ret z
        call t_pop_before
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize      ; the line before, as text
        ld c,a
        ld a,(e_len)
        add a,c
        jr nc,ed_delete_fits
        call t_push_before      ; back where it was
        jp ed_line_full
ed_delete_fits:
        ld (e_len),a
        sub c                   ; the characters of the open line
        ld b,0
        push bc                 ; C = the characters that go before them
        jr z,ed_delete_front
        ld c,a
        ld hl,e_buf-1
        add hl,bc               ; the last of them
        pop de
        push de
        push hl
        ld d,0
        add hl,de
        ex de,hl
        pop hl
        lddr
ed_delete_front:
        pop bc
        ld a,c
        ld (e_col),a
        ld (e_want),a
        or a
        jr z,ed_delete_joined
        ld hl,d_buf
        ld de,e_buf
        ldir
ed_delete_joined:
        call ed_touch
        ld hl,(t_lines)
        dec hl
        ld (t_lines),hl
        ld hl,(t_line)
        dec hl
        ld (t_line),hl
        ld de,(v_top)
        or a
        sbc hl,de
        jr nc,ed_delete_shown
        ld hl,(t_line)
        ld (v_top),hl
ed_delete_shown:
        call vw_below
        jp vw_follow

; CLR: the character under the cursor goes; at the end of a line, the
; next line joins it.
ed_clear:
        ld a,(e_col)
        ld hl,e_len
        cp (hl)
        jr nc,ed_clear_join
        push af
        call ed_remove
        pop af
        jp vw_tail
ed_clear_join:
        call ed_last
        ret z
        call t_pop_after
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        ld c,a
        ld a,(e_len)
        add a,c
        jr nc,ed_clear_fits
        call t_push_after
        jp ed_line_full
ed_clear_fits:
        ld b,a
        ld a,(e_len)
        ld e,a
        ld d,0
        ld a,b
        ld (e_len),a
        ld hl,e_buf
        add hl,de
        ex de,hl
        ld hl,d_buf
        ld b,0
        ld a,c
        or a
        jr z,ed_clear_joined
        ldir
ed_clear_joined:
        call ed_touch
        ld hl,(t_lines)
        dec hl
        ld (t_lines),hl
        jp vw_below

; CTRL-Z: the cursor's line as it was when the cursor came to it, if it
; was changed since; else the line CTRL-D took last comes back where it
; was. No more than that is kept.
ed_undo:
        ld a,(e_dirty)
        or a
        jr z,ed_undo_drop
        ld hl,KEPT
        call ed_undo_line
        xor a
        call vw_tail
        jp ed_column
ed_undo_drop:
        ld a,(u_have)
        or a
        ld hl,msg_no_undo
        jr z,ed_undo_say
        call t_free
        ld de,ROOM_LEAST
        or a
        sbc hl,de
        ld hl,msg_no_room
        jr c,ed_undo_say
        ld de,(u_at)
        ld hl,(t_lines)
        or a
        sbc hl,de               ; carry: it was the last line, and will be again
        push af
        jr nc,ed_undo_there
        ld de,(t_lines)
ed_undo_there:
        ex de,hl
        call ed_jump            ; to the line that is where it was
        call ed_close
        pop af
        jr nc,ed_undo_put
        call t_pop_after        ; after the last line, not before it
        call t_push_before
        ld hl,(t_line)
        inc hl
        ld (t_line),hl
ed_undo_put:
        ld hl,(t_lines)
        inc hl
        ld (t_lines),hl
        ld hl,U_LINE
        call ed_undo_line
        xor a
        ld (u_have),a
        inc a
        ld (e_changed),a
        call ed_column
        jp vw_all
ed_undo_say:
        ld (v_message),hl
        ret
; The stored line at HL becomes the open one.
ed_undo_line:
        ld de,XBUF
        ld a,(hl)
        ld c,a
        ld b,0
        ldir
        jp ed_open_this

; CTRL-D: the cursor's line goes. It is kept, as it was when the cursor
; came to it, for CTRL-Z.
ed_drop:
        ld hl,KEPT
        ld de,U_LINE
        ld a,(hl)
        ld c,a
        ld b,0
        ldir
        ld hl,(t_line)
        ld (u_at),hl
        ld a,1
        ld (e_changed),a
        xor a
        ld (e_col),a
        ld (e_want),a
        ld hl,(t_lines)
        dec hl
        ld a,h
        or l
        jr nz,ed_drop_one
        ld (e_len),a            ; the only line: it is emptied
        call ed_touch
        xor a
        call vw_tail
        jp vw_follow
ed_drop_one:
        ld (t_lines),hl
        ld a,1
        ld (u_have),a
        ld hl,(t_tail)
        ld a,h
        cp TEXT_SIZE/256
        jr z,ed_drop_last
        call ed_open            ; the next line takes its place
        jr ed_drop_show
ed_drop_last:
        call t_pop_before       ; it was the last: the one before
        call ed_open_this
        ld hl,(t_line)
        dec hl
        ld (t_line),hl
        ld de,(v_top)
        or a
        sbc hl,de
        jr nc,ed_drop_show
        ld hl,(t_line)
        ld (v_top),hl
        call vw_all
        jp vw_follow
ed_drop_show:
        call vw_below
        jp vw_follow

; f0: 80 columns, or 40 with colours.
ed_wide:
        ld a,(sc_wide)
        xor 1
        ld (sc_wide),a
        call sc_mode
        xor a
        ld (v_left),a
        call vw_all
        jp vw_follow

ed_later:
        ld hl,msg_later
        ld (v_message),hl
        ret

ed_escape:
        ld hl,(e_mark)
        ld a,h
        or l
        ret z
        ld hl,0
        ld (e_mark),hl
        jp vw_all

ed_keys:
        defb #F0 : defw ed_up
        defb #F1 : defw ed_down
        defb #F2 : defw ed_left
        defb #F3 : defw ed_right
        defb #F4 : defw ed_page_up
        defb #F5 : defw ed_page_down
        defb #F6 : defw ed_home
        defb #F7 : defw ed_end
        defb #F8 : defw ed_top
        defb #F9 : defw ed_bottom
        defb #0D : defw ed_return
        defb #7F : defw ed_delete
        defb #10 : defw ed_clear
        defb #09 : defw ed_tab
        defb #FC : defw ed_escape
        defb 'D'-64 : defw ed_drop
        defb 'Z'-64 : defw ed_undo
        defb 'O'-64 : defw ed_over
        defb #E0 : defw bl_copy_key
        defb 'X'-64 : defw bl_cut
        defb 'V'-64 : defw bl_paste
        defb #80 : defw ed_wide
        defb #81 : defw hp_help
        defb #82 : defw fl_save
        defb #83 : defw fl_load
        defb #84 : defw fl_catalogue
        defb 'N'-64 : defw fl_new
        defb #85 : defw bd_run
        defb #86 : defw bd_check
        defb #89 : defw bd_build
        defb 'W'-64 : defw bd_watch
        defb #87 : defw nv_labels
        defb #88 : defw sr_find
        defb 'L'-64 : defw sr_again
        defb 'R'-64 : defw sr_replace
        defb 'A'-64 : defw sr_all
        defb 'G'-64 : defw sr_goto
        defb 0 : defw 0

msg_bad_char:   defb 44,' This character may only be in a string or a'
msg_too_long:   defb 15,' Line too long.'
msg_no_room:    defb 14,' Memory full. '
msg_no_undo:    defb 17,' Nothing to undo.'
msg_later:      defb 26,' Building comes next: M6. '
