; SuperBasic CPC IDE - blocks, finding and replacing, labels, help

; --- blocks
;
; A block is whole lines: from the line where COPY was pressed to the
; line the cursor is on. Copied or cut, they go to the clipboard, which is
; in base memory: stored lines one after the other.

; COPY: start marking, or copy what is marked.
bl_copy_key:
        ld hl,(e_mark)
        ld a,h
        or l
        jr nz,bl_copy
        ld hl,(t_line)
        ld (e_mark),hl
        xor a
        call vw_tail
        ld hl,msg_marking
        ld (v_message),hl
        ret
bl_copy:
        xor a
        jr bl_take

; CTRL-X: cut what is marked, or the cursor's line.
bl_cut:
        ld hl,(e_mark)
        ld a,h
        or l
        jr nz,bl_cut_marked
        ld hl,(t_line)
        ld (e_mark),hl
bl_cut_marked:
        ld a,1
bl_take:
        ld (b_cut),a
        call u_commit
        call ed_close
        ret c
        ld hl,(t_line)
        ld (e_from),hl          ; where the cursor is
        ld de,(e_mark)
        or a
        sbc hl,de
        add hl,de
        jr nc,bl_take_ordered
        ex de,hl
bl_take_ordered:                ; the block is lines DE to HL
        or a
        sbc hl,de
        inc hl
        ld (e_count),hl
        ex de,hl
        call t_goto
        ld hl,CLIPBOARD
        ld (c_end),hl
        ld hl,0
        ld (c_lines),hl
        ld hl,msg_copied
        ld (v_message),hl
bl_take_line:
        ld hl,(e_count)
        ld a,h
        or l
        jr z,bl_take_done
        ld hl,(c_end)
        ld de,CLIP_END-256
        or a
        sbc hl,de
        jr c,bl_take_room
        ld hl,msg_clip_full
        ld (v_message),hl
        jr bl_take_done
bl_take_room:
        call t_pop_after
        ld a,(XBUF)
        ld c,a
        ld b,0
        ld hl,XBUF
        ld de,(c_end)
        ld a,RAM_BASE           ; the clipboard goes on under the window, where the editor is:
        call x_ldir             ; (a plain LDIR wrote over the editor from 5K of lines on)
        ld (c_end),de
        ld hl,(c_lines)
        inc hl
        ld (c_lines),hl
        ld hl,(e_count)
        dec hl
        ld (e_count),hl
        ld a,(b_cut)
        or a
        jr nz,bl_take_cut
        call t_push_before      ; copied: the line stays, the gap goes past it
        ld hl,(t_line)
        inc hl
        ld (t_line),hl
        jr bl_take_line
bl_take_cut:
        ld de,(t_line)
        ld a,N_OUT
        ld hl,XBUF
        call u_note
        ld hl,(t_lines)
        dec hl
        ld (t_lines),hl
        ld a,1
        ld (e_changed),a
        jr bl_take_line
bl_take_done:
        ld hl,0
        ld (e_mark),hl
        ld a,(b_cut)
        or a
        jr nz,bl_cut_done
        ld hl,(e_from)
        call t_goto             ; back to where the cursor was
        jr bl_show
bl_cut_done:
        ; The cursor's line is the one after the block; with none after,
        ; the one before; with none at all, a new empty one.
        ld hl,(t_tail)
        ld a,h
        cp TEXT_SIZE/256
        jr nz,bl_show
        ld hl,(t_lines)
        ld a,h
        or l
        jr nz,bl_cut_before
        call ed_blank_line
        ld de,1
        ld b,d
        ld c,e
        call u_lines
        ld hl,2
        ld (t_line),hl
bl_cut_before:
        call t_step_back
bl_show:
        call ed_open
        call vw_centre
        call ed_column
        jp vw_all

; CTRL-V: the lines of the clipboard go in before the cursor's line.
bl_paste:
        ld hl,(c_lines)
        ld a,h
        or l
        ret z
        ld hl,(c_end)
        ld de,-CLIPBOARD
        add hl,de
        ld de,(c_lines)
        add hl,de
        ld de,ROOM_LEAST
        add hl,de               ; the room they take, and what must stay free
        push hl
        call t_free
        pop de
        or a
        sbc hl,de
        jr nc,bl_paste_room
        ld hl,msg_no_room
        ld (v_message),hl
        ret
bl_paste_room:
        call u_commit
        call ed_close
        ret c
        ld de,(t_line)
        ld bc,(c_lines)
        call u_lines
        ld hl,CLIPBOARD
        ld (e_from),hl
        ld hl,(c_lines)
        ld (e_count),hl
bl_paste_line:
        ld hl,(e_from)
        ld a,RAM_BASE
        call x_peek
        ld c,a
        ld b,0
        ld de,XBUF
        ld a,RAM_BASE
        call x_ldir
        ld (e_from),hl
        call t_push_before
        ld hl,(t_line)
        inc hl
        ld (t_line),hl
        ld hl,(t_lines)
        inc hl
        ld (t_lines),hl
        ld hl,(e_count)
        dec hl
        ld (e_count),hl
        ld a,h
        or l
        jr nz,bl_paste_line
        ld a,1
        ld (e_changed),a
        jp bl_show

; --- finding and replacing
;
; Capitals and small letters are taken as the same. A find looks from the
; cursor to the end of the text.

FIND_MOST       equ 30

; f8: ask what to look for, and look.
sr_find:
        ld hl,msg_find
        ld de,s_find
        ld c,FIND_MOST
        call pr_ask
        ret c
        ld a,(e_col)            ; from the cursor on, the cursor's place too
        jr sr_next

; CTRL-L: look for the next one, after the cursor.
sr_again:
        ld a,(e_col)
        inc a
        jr nz,sr_next
        dec a
        ; fall through

; sr_next: look from column A of the cursor's line on.
; Out: carry if there is none (and a message says so); else the cursor
;      is on it
sr_next:
        ld c,a
        ld a,(s_find)
        or a
        scf
        ret z
        ld hl,e_buf
        ld a,(e_len)
        ld b,a
        call sr_scan
        jr c,sr_next_here
        ld hl,(t_tail)
        ld (vw_place),hl
        ld hl,(t_line)
        ld (vw_number),hl
sr_next_line:
        ld hl,(vw_place)
        ld a,h
        cp TEXT_SIZE/256
        jr z,sr_next_none
        call t_fetch
        ld (vw_place),hl
        ld hl,(vw_number)
        inc hl
        ld (vw_number),hl
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        ld hl,d_buf
        ld c,0
        call sr_scan
        jr nc,sr_next_line
        ld (e_want),a
        ld hl,(vw_number)
        jp ed_jump
sr_next_here:
        ld (e_col),a
        call ed_keep
        or a
        ret
sr_next_none:
        ld hl,msg_not_found
        ld (v_message),hl
        scf
        ret

; sr_scan: look for what is sought in a text.
; In:  HL = the text, B = its length, C = the column to look from
; Out: carry and A = the column, if it is there
; Destroys: BC, DE, HL
sr_scan:
        ld a,(s_find)
        ld e,a
        ld a,b
        sub e
        jr c,sr_scan_none
        ld d,a                  ; the last column it can start at
        cp c
        jr c,sr_scan_none
        ld b,0
        add hl,bc
sr_scan_at:
        push hl
        push de
        push bc
        ld de,s_find+1
        ld a,(s_find)
        ld b,a
sr_scan_compare:
        ld a,(de)
        call tk_lower
        ld c,a
        ld a,(hl)
        call tk_lower
        cp c
        jr nz,sr_scan_differ
        inc hl
        inc de
        djnz sr_scan_compare
        pop bc
        pop de
        pop hl
        ld a,c
        scf
        ret
sr_scan_differ:
        pop bc
        pop de
        pop hl
        ld a,c
        cp d
        jr z,sr_scan_none
        inc c
        inc hl
        jr sr_scan_at
sr_scan_none:
        or a
        ret

; CTRL-R: ask what to put in its place; put it in the place of the one
; the cursor is on, if it is on one; go to the next.
sr_replace:
        call sr_ask_with
        ret c
        call sr_change
        ld a,(e_col)
        jp sr_next

; CTRL-A: the same for every one from the cursor to the end of the text.
sr_all:
        call sr_ask_with
        ret c
        ld hl,0
        ld (s_count),hl
sr_all_next:
        ld a,(e_col)
        call sr_next
        jr c,sr_all_done
        call sr_change
        jr nc,sr_all_done
        ld hl,(s_count)
        inc hl
        ld (s_count),hl
        jr sr_all_next
sr_all_done:
        ld hl,(s_count)
        call SB_STR_INT
        ld de,s_message+1
        ld a,' '
        ld (de),a
        inc de
        call vw_copy
        ld hl,msg_replaced
        call vw_copy
        ld hl,-(s_message+1)
        add hl,de
        ld a,l
        ld hl,s_message
        ld (hl),a
        ld (v_message),hl
        ret

sr_ask_with:
        ld hl,msg_with
        ld de,s_with
        ld c,FIND_MOST
        jp pr_ask

; sr_change: if what is sought is at the cursor, what replaces it takes
; its place, and the cursor goes after it.
; Out: carry if it was done
sr_change:
        ld a,(s_find)
        or a
        ret z
        ld hl,e_buf
        ld a,(e_len)
        ld b,a
        ld a,(e_col)
        ld c,a
        call sr_scan
        ret nc
        ld hl,e_col
        cp (hl)
        jr z,sr_change_here
        or a
        ret
sr_change_here:
        ld a,(s_find)
        ld b,a
        ld a,(s_with)
        ld c,a
        ld a,(e_len)
        sub b
        add a,c
        jr nc,sr_change_fits
        ld hl,msg_too_long
        ld (v_message),hl
        or a
        ret
sr_change_fits:
        push bc
        ld a,(e_col)
        call ed_remove
        pop bc
        djnz sr_change_fits
        ld a,(s_with)
        or a
        jr z,sr_change_done
        ld b,a
        ld hl,s_with+1
sr_change_put:
        push bc
        push hl
        call ed_room
        pop hl
        ld a,(e_col)
        ld e,a
        ld d,0
        inc a
        ld (e_col),a
        ld a,(hl)
        inc hl
        push hl
        ld hl,e_buf
        add hl,de
        ld (hl),a
        pop hl
        pop bc
        djnz sr_change_put
sr_change_done:
        call ed_touch
        xor a
        call vw_tail
        call ed_keep
        scf
        ret

; CTRL-G: go to a line by its number.
sr_goto:
        xor a
        ld (s_message),a
        ld hl,msg_line
        ld de,s_message
        ld c,5
        call pr_ask
        ret c
        ld hl,s_message
        call pr_number
        ret c
        ex de,hl
        ld hl,(t_lines)
        or a
        sbc hl,de
        jr nc,sr_goto_line
        ld de,(t_lines)
sr_goto_line:
        xor a
        ld (e_want),a
        ex de,hl
        jp ed_jump

; --- labels
;
; f7: every line that starts with a label, to choose one and go to it.

nv_labels:
        call ed_close
        ret c
        xor a
        ld (n_count),a
        ld (n_at),a
        ld (n_top),a
        ld hl,1
        ld (vw_number),hl
        ld hl,0
        ld de,(t_gap)
        call nv_scan
        ld hl,(t_tail)
        ld de,TEXT_SIZE
        call nv_scan
        ld a,(n_count)
        or a
        jr nz,nv_show
        call ed_open
        ld hl,msg_no_labels
        ld (v_message),hl
        ret

; Note the labels among the lines from place HL up to place DE. The last
; one at or before the cursor's line is the one offered.
nv_scan:
        ld (e_from),de
nv_scan_line:
        ld de,(e_from)
        ld a,h
        cp d
        jr nz,nv_scan_one
        ld a,l
        cp e
        ret z
nv_scan_one:
        call t_peek
        ld c,a                  ; the line's length
        inc hl
        inc hl
        call t_peek             ; the first byte of its body
        dec hl
        dec hl
        cp ':'
        jr nz,nv_scan_next
        ld a,(n_count)
        cp NV_MOST
        jr z,nv_scan_next
        push bc
        push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        ld de,n_table
        add hl,de
        ld de,(vw_number)
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        pop de
        ld (hl),e
        inc hl
        ld (hl),d
        ; Is it at or before the cursor's line?
        push de
        ld hl,(t_line)
        ld de,(vw_number)
        or a
        sbc hl,de
        ld a,(n_count)
        jr c,nv_scan_counted
        ld (n_at),a
nv_scan_counted:
        inc a
        ld (n_count),a
        pop hl
        pop bc
nv_scan_next:
        ld b,0
        inc bc
        add hl,bc
        ld de,(vw_number)
        inc de
        ld (vw_number),de
        jr nv_scan_line

nv_show:
        ; Keep the chosen one on the screen.
        ld a,(n_at)
        ld hl,n_top
        cp (hl)
        jr nc,nv_show_low
        ld (hl),a
nv_show_low:
        sub TEXT_ROWS-1
        jr c,nv_show_rows
        cp (hl)
        jr c,nv_show_rows
        ld (hl),a
nv_show_rows:
        xor a
        ld (vw_at),a
nv_show_row:
        ld a,(n_top)
        ld hl,vw_at
        add a,(hl)
        ld hl,n_count
        cp (hl)
        jr nc,nv_show_blank
        push af
        call nv_entry
        inc hl
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        call t_fetch
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        ld hl,sc_width
        cp (hl)
        jr c,nv_show_fits
        ld b,(hl)
nv_show_fits:
        pop af
        ld hl,n_at
        cp (hl)
        ld c,0
        ld d,b
        jr nz,nv_show_draw
        ld c,INVERSE
        ld a,(sc_width)
        ld d,a
nv_show_draw:
        ld e,0
        ld hl,d_buf
        ld a,(vw_at)
        call sc_part
        jr nv_show_on
nv_show_blank:
        ld a,(vw_at)
        ld de,0
        ld bc,0
        call sc_part
nv_show_on:
        ld hl,vw_at
        inc (hl)
        ld a,(hl)
        cp TEXT_ROWS
        jr c,nv_show_row
        ld hl,msg_labels
        call vw_say
        call KM_WAIT_KEY
        cp #F0
        jr z,nv_up
        cp #F1
        jr z,nv_down
        cp #0D
        jr z,nv_go
        cp #FC
        jp nz,nv_show
        ; ESC: back where the cursor was.
        ld hl,(t_line)
        jr nv_leave
nv_up:
        ld hl,n_at
        ld a,(hl)
        or a
        jp z,nv_show
        dec (hl)
        jp nv_show
nv_down:
        ld hl,n_at
        ld a,(n_count)
        dec a
        cp (hl)
        jp z,nv_show
        inc (hl)
        jp nv_show
nv_go:
        ld a,(n_at)
        call nv_entry
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (v_top),hl           ; the label at the top of the screen
        xor a
        ld (e_want),a
nv_leave:
        call t_goto
        call ed_open
        call vw_centre
        call ed_column
        jp vw_all

; HL = the entry of label A in the table.
nv_entry:
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        ld de,n_table
        add hl,de
        ret

; --- help
;
; Cards of 24 lines of 40 columns (src/ide/help.txt, packed by
; tools/sbhelp.py): two side by side in 80 columns, one in 40. Any key
; goes on to the next ones, cursor up or left back, and ESC or the end of
; the cards to the text.

HP_WIDE         equ 40

; f1 starts at the card of the keyword the cursor is in, or stands just
; after: tools/sbhelp.py has written which card that is (hp_where).
hp_help:
        ld a,(e_len)
        ld c,a
        ld a,(e_col)
        ld b,a                  ; B = the column, C = the length of the line
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de
        cp c
        jr nc,hpw_before        ; the cursor is past the end of the line
        ld a,(hl)
        call tk_is_letter
        jr c,hpw_back
hpw_before:
        ld a,b
        or a
        jr z,hp_none
        dec hl
        dec b
        ld a,(hl)
        cp '$'
        jr z,hpw_back
        call tk_is_letter
        jr nc,hp_none
hpw_back:                       ; to the first letter of the word
        ld a,b
        or a
        jr z,hpw_word
        dec hl
        ld a,(hl)
        call tk_is_letter
        dec b
        jr c,hpw_back
        inc b
        inc hl
hpw_word:
        push hl
        ld e,0                  ; its length: letters, and a $ after them
hpw_count:
        ld a,b
        add a,e
        cp c
        jr nc,hpw_counted
        ld a,(hl)
        inc hl
        inc e
        call tk_is_letter
        jr c,hpw_count
        cp '$'
        jr z,hpw_counted
        dec e
hpw_counted:
        pop hl
        ld a,e
        or a
        jr z,hp_none
        call kw_find
        jr nc,hp_none
        sub #80
        ld b,a
        srl a
        ld e,a
        ld d,0
        ld hl,hp_where
        add hl,de
        ld a,(hl)
        bit 0,b
        jr z,hpw_card
        rrca
        rrca
        rrca
        rrca
hpw_card:
        and 15
        cp HP_CARDS
        jr c,hp_from
hp_none:
        xor a
hp_from:
        ld b,a
        ld a,(sc_width)         ; two cards to a screen: the one on the left has an even number
        cp 2*HP_WIDE
        ld a,b
        jr c,hp_show
        and #FE
hp_show:
        ld (hp_first),a
        ld e,0
        call hp_card
        ld a,(sc_width)
        cp 2*HP_WIDE
        jr c,hp_shown
        ld a,(hp_first)
        inc a
        ld e,HP_WIDE
        call hp_card
hp_shown:
        ld hl,msg_help
        call vw_say
        call KM_WAIT_KEY
        cp #FC                  ; ESC
        jp z,vw_all
        ld b,a
        ld a,(sc_width)         ; the cards on a screen: two in 80 columns, one in 40
        rlca
        rlca
        and 1
        inc a
        ld c,a
        ld a,b
        ld hl,hp_first
        cp #F0                  ; cursor up
        jr z,hp_back
        cp #F2                  ; cursor left
        jr z,hp_back
        ld a,(hl)
        add a,c
        cp HP_CARDS
        jr c,hp_show
        jp vw_all
hp_back:
        ld a,(hl)
        sub c
        jr nc,hp_show
        xor a
        jr hp_show

; Draw card A, or nothing if there is no such card, from column E on.
hp_card:
        ld hl,hp_col
        ld (hl),e
        ld hl,0
        ld (hp_len),hl          ; and hp_at: no characters yet, row 0
        cp HP_CARDS
        jr nc,hp_card_rest
        ld hl,hp_text
        or a
        jr z,hp_card_next
        ld b,a
hp_card_skip:
        ld a,(hl)
        inc hl
        or a
        jr nz,hp_card_skip
        djnz hp_card_skip
hp_card_next:
        ld a,(hl)
        inc hl
        or a
        jr z,hp_card_rest
        call hp_put
        jr hp_card_next
hp_card_rest:
        ld a,(hp_at)            ; the last line, and the rows after it
        cp TEXT_ROWS
        ret nc
        call hp_row
        jr hp_card_rest

; One byte of the stored help, A: a character for the row, the end of a
; row, or a pair of bytes each of which is one of these.
; Destroys: AF, BC, DE
hp_put:
        cp HP_PAIRS_FROM
        jr nc,hp_pair
        dec a
        jr z,hp_row
        add a,31                ; 2 is the space
        push hl
        ld hl,hp_len
        ld e,(hl)
        inc (hl)
        ld d,0
        ld hl,d_buf
        add hl,de
        ld (hl),a
        pop hl
        ret
hp_pair:
        push hl
        sub HP_PAIRS_FROM
        ld l,a
        ld h,0
        add hl,hl
        ld de,hp_pairs
        add hl,de
        ld a,(hl)
        inc hl
        push hl
        call hp_put
        pop hl
        ld a,(hl)
        call hp_put
        pop hl
        ret

; The row that was put together is drawn, and the next one is begun.
hp_row:
        push hl
        ld a,(hp_len)
        ld b,a
        ld a,(hp_col)
        ld e,a
        add a,HP_WIDE
        ld d,a
        ld c,0
        ld hl,d_buf
        ld a,(hp_at)
        call sc_part
        ld hl,hp_at
        inc (hl)
        xor a
        ld (hp_len),a
        pop hl
        ret

        include 'help.inc'

msg_help:       defb 33,' A key: more. ESC: out. Up: back.'   ; 40 columns show the first 24
msg_marking:    defb 45,' Marking. COPY copies, CTRL-X cuts, ESC ends.'
msg_copied:     defb 33,' In the clipboard. CTRL-V pastes.'
msg_clip_full:  defb 42,' The clipboard is full: not all was taken.'
msg_find:       defb 7,' Find: '
msg_with:       defb 15,' Replace with: '
msg_not_found:  defb 11,' Not found.'
msg_replaced:   defb 10,' replaced.'
msg_line:       defb 13,' Go to line: '
msg_no_labels:  defb 24,' No labels in this text.'
msg_labels:     defb 42,' Labels. Up, down; RETURN goes; ESC stays.'
