; SuperBasic CPC IDE - files
;
; A program on disc is its stored lines, as they are in memory, in a
; file with a header: AMSDOS reads and writes such a file in one go, five
; times as fast as a character at a time. A file whose name ends in .TXT
; is plain text instead, lines that end with CR and LF, for whatever else
; reads text: it is turned into stored lines as it is read, and back into
; text as it is written. What a file is, is seen when it is opened.
;
; The whole text is at most 32K, and the window shows 16K of it. So a
; file is laid out in memory like this, with the first page of the text
; in the window:
;
;   below the window    f_low bytes: the last of the text (only when the
;                       room above is used up)
;   the window          the first 16K of the text
;   #8000 and up        f_high bytes: what follows them
;
; and where the file says it loads tells how much of it is below. The two
; pieces outside the window are copied to and from the second page of the
; text.

CAS_CATALOG     equ #BC9B
NAME_MOST       equ 12          ; NAME.EXT

; fl_unsaved: if the text has changes that are not on disc, ask whether
; they may be lost.
; Out: carry if they may not
fl_unsaved:
        ld a,(e_changed)
        or a
        ret z
        ld hl,msg_unsaved
        jp pr_sure

; CTRL-N: a new, empty text.
fl_new:
        call fl_unsaved
        ret c
        jp ed_empty

; f3: read a file in the place of the text.
fl_load:
        call fl_unsaved
        ret c
        call fl_offer
        ld hl,msg_load
        ld de,f_ask
        ld c,NAME_MOST
        call pr_ask
        ret c
        ld a,(f_ask)
        or a
        ret z
        ld de,FILE_BUFFER
        call fl_open_in
        jr c,fl_load_open
fl_load_none:
        ld hl,msg_no_file
        jp fl_failed
fl_load_open:
        call fl_stored
        push af
        ld hl,msg_loading
        call vw_say
        call t_new
        xor a
        ld (e_len),a
        ld (f_cut),a
        ld (f_skip),a
        ld (f_bad),a
        pop af
        jp c,fl_load_whole
fl_load_char:
        call CAS_IN_CHAR
        jr nc,fl_load_stopped
        cp #1A
        jr z,fl_load_end        ; the end of a text file
        cp 13
        jr z,fl_load_cr
        cp 10
        jr nz,fl_load_put
        ld a,(f_skip)
        or a
        jr z,fl_load_line
        xor a                   ; the LF of a CR LF
        ld (f_skip),a
        jr fl_load_char
fl_load_cr:
        ld a,1
        ld (f_skip),a
fl_load_line:
        call fl_line
        jr nc,fl_load_char
        jr fl_load_close        ; no room for more
fl_load_put:
        ld c,a
        xor a
        ld (f_skip),a
        ld a,c
        cp 9
        jr nz,fl_load_one
        ld c,' '                ; a tab is two spaces
        call fl_put
fl_load_one:
        call fl_put
        jr fl_load_char
fl_load_stopped:
        ; No more: the end of the file (#0F, or #1A in a text), or the disc
        ; could not be read. AMSDOS has said so on the screen, and been
        ; told to give up.
        and #7F
        cp #0F
        jr z,fl_load_end
        cp #1A
        jr z,fl_load_end
        ld a,1
        ld (f_bad),a
fl_load_end:
        ; A last line with no line end after it, or a file with no lines.
        ld a,(e_len)
        ld hl,(t_lines)
        or h
        or l
        jr z,fl_load_last
        ld a,(e_len)
        or a
        jr z,fl_load_close
fl_load_last:
        call fl_line
fl_load_close:
        call CAS_IN_CLOSE
fl_load_show:
        call ed_first
        ld a,(f_bad)
        or a
        jr nz,fl_load_bad
        ld hl,msg_loaded_cut
        ld a,(f_cut)
        or a
        jr nz,fl_load_part
        call fl_named
        ld hl,msg_loaded
        ld (v_message),hl
        ret
fl_load_bad:
        ld hl,msg_read_error
        call fl_failed
        ld hl,msg_read_error
fl_load_part:
        ; What is in memory is not the file: it loses the file's name, so
        ; that a save does not write it over the file without being told to.
        ld (v_message),hl
        xor a
        ld (f_name),a
        ret

; A character of the file, in C, joins the line being read.
fl_put:
        ld hl,e_len
        ld a,(hl)
        cp LINE_MOST
        jr z,fl_put_cut
        inc (hl)
        ld e,a
        ld d,0
        ld hl,e_buf
        add hl,de
        ld (hl),c
        ret
fl_put_cut:
        ld a,1
        ld (f_cut),a
        ret

; The line that was read becomes the last of the text.
; Out: carry if the text is full
fl_line:
        call t_free
        ld de,ROOM_LEAST
        or a
        sbc hl,de
        jr c,fl_line_full
fl_line_store:
        ld hl,e_buf
        ld a,(e_len)
        ld b,a
        call tk_tokenize
        jr nc,fl_line_stored
        ; It cannot be stored as it is: a character that may only be in a
        ; string becomes a question mark, a line too long loses its end.
        ld hl,f_cut
        ld (hl),1
        cp ERR_BAD_CHAR
        jr nz,fl_line_shorter
        ld b,0
        ld hl,e_buf
        add hl,bc
        ld (hl),'?'
        jr fl_line_store
fl_line_shorter:
        ld hl,e_len
        dec (hl)
        jr fl_line_store
fl_line_stored:
        call t_push_before
        ld hl,(t_lines)
        inc hl
        ld (t_lines),hl
        xor a
        ld (e_len),a
        ret
fl_line_full:
        ld a,1
        ld (f_cut),a
        scf
        ret

; The name asked for is the file's name from now on.
fl_named:
        ld hl,f_ask
        ld de,f_name
        ld bc,NAME_MOST+1
        ldir
        ret

; The file's name is what a question about a name offers.
fl_offer:
        ld hl,f_name
        ld de,f_ask
        ld bc,NAME_MOST+1
        ldir
        ret

; Something went wrong with a file: the screen may have a message of
; AMSDOS on it. Draw everything again, and say what.
; In:  HL = the message
fl_failed:
        push hl
        call sc_mode
        call vw_all
        pop hl
        ld (v_message),hl
        ret

; f2: write the text to a file.
fl_save:
        call fl_offer
        ld hl,msg_save
        ld de,f_ask
        ld c,NAME_MOST
        call pr_ask
        ret c
        ld a,(f_ask)
        or a
        ret z
        call ed_close
        ret c
        ld hl,msg_saving
        call vw_say
        call fl_plain
        jr z,fl_save_text
        call fl_tall
        jr c,fl_save_text       ; no room above the window for a whole text
        call fl_save_whole
        jr c,fl_save_done
        jr fl_save_failed
fl_save_text:
        call fl_name
        ld de,FILE_BUFFER
        call CAS_OUT_OPEN
        jr nc,fl_save_failed
        ld hl,0
        ld de,(t_gap)
        call fl_save_run        ; the lines before the gap
        jr nc,fl_save_abandon
        ld hl,(t_tail)
        ld de,TEXT_SIZE
        call fl_save_run        ; and those after it
        jr nc,fl_save_abandon
        call CAS_OUT_CLOSE
        jr nc,fl_save_abandon
fl_save_done:
        call fl_named
        xor a
        ld (e_changed),a
        call ed_open
        ld hl,msg_saved
        ld (v_message),hl
        ret
fl_save_abandon:
        call CAS_OUT_ABANDON
fl_save_failed:
        call ed_open
        ld hl,msg_not_saved
        jr fl_failed

; Write the lines from place HL up to place DE.
; Out: no carry if the disc refused
fl_save_run:
        ld (e_from),de
fl_save_line:
        ld de,(e_from)
        ld a,h
        cp d
        jr nz,fl_save_one
        ld a,l
        cp e
        scf
        ret z
fl_save_one:
        call t_fetch
        push hl
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        ld hl,d_buf
        inc b
        jr fl_save_next
fl_save_char:
        ld a,(hl)
        inc hl
        push hl
        push bc
        call CAS_OUT_CHAR
        pop bc
        pop hl
        jr nc,fl_save_stop
fl_save_next:
        djnz fl_save_char
        ld a,13
        call CAS_OUT_CHAR
        jr nc,fl_save_stop
        ld a,10
        call CAS_OUT_CHAR
        jr nc,fl_save_stop
        pop hl
        jr fl_save_line
fl_save_stop:
        pop hl
        or a
        ret

; --- a text read or written whole

; Z if the name asked for ends in .TXT.
; Destroys: AF, B, DE, HL
fl_plain:
        ld a,(f_ask)
        sub 4
        ret c
        ld e,a
        ld d,0
        ld hl,f_ask+1
        add hl,de
        ld de,fl_txt
        ld b,4
fl_plain_next:
        ld a,(de)
        xor (hl)
        and #DF                 ; capitals and small letters are the same
        ret nz
        inc hl
        inc de
        djnz fl_plain_next
        ret
fl_txt: defb '.TXT'

; Carry if the stack is not well above where a whole text may end: a
; machine with expansion ROMs that take more than 1K between them.
fl_tall:
        ld a,(ide_top+1)
        cp WHOLE_HIGH/256+2
        ret

; B and HL = the name asked for.
fl_name:
        ld a,(f_ask)
        ld b,a
        ld hl,f_ask+1
        ret

; Open the file asked for, to read it. DE = the 2K for AMSDOS.
fl_open_in:
        call fl_name
        jp CAS_IN_OPEN

; f_high and f_low for a text of HL bytes.
fl_split:
        ld de,-WINDOW
        add hl,de
        jr c,fl_split_more
        ld hl,0
fl_split_more:                  ; HL = what the first page does not hold
        ld de,-WHOLE_ABOVE
        add hl,de
        ld de,WHOLE_ABOVE
        jr c,fl_split_set       ; more than goes above: the rest below
        add hl,de
        ex de,hl
        ld hl,0
fl_split_set:
        ld (f_high),de
        ld (f_low),hl
        ret

; The two pieces of a whole text that are not in the window, between
; where a file has them and the second page of the text: to that page if
; f_skip is not 0.
fl_pieces:
        ld hl,WINDOW
        ld de,#8000
        ld bc,(f_high)
        call fl_piece
        ld hl,(f_high)
        ld de,WINDOW
        add hl,de
        ex de,hl
        ld bc,(f_low)
        or a
        sbc hl,bc
        ex de,hl
fl_piece:                       ; BC bytes: HL in the page, DE outside the window
        ld a,b
        or c
        ret z
        ld a,(f_skip)
        or a
        jr z,fl_piece_out
        ex de,hl
fl_piece_out:
        ld a,RAM_BANK7
        jp x_ldir

; The text is written as it is stored.
; Out: carry if it is on the disc
fl_save_whole:
        ld hl,(t_line)
        push hl
fl_whole_gather:                ; every line goes before the gap: the text is one run
        ld a,(t_tail+1)
        cp TEXT_SIZE/256
        jr z,fl_whole_one
        call t_step_on
        jr fl_whole_gather
fl_whole_one:
        ld hl,(t_gap)
        call fl_split
        xor a
        ld (f_skip),a
        call fl_pieces
        call fl_name
        ld de,WHOLE_BUFFER
        call CAS_OUT_OPEN
        jr nc,fl_whole_back
        ld a,RAM_BANK6
        ld (x_save+2),a         ; the page x_save has in the window
        ld hl,WINDOW
        ld de,(f_low)
        or a
        sbc hl,de
        ld de,(t_gap)
        ld bc,0                 ; RUN" of a text is a reset
        call x_save
        ld a,RAM_BASE
        ld (x_save+2),a
        jr nc,fl_whole_abandon
        call CAS_OUT_CLOSE
        jr c,fl_whole_back
fl_whole_abandon:
        call CAS_OUT_ABANDON
        or a
fl_whole_back:
        pop hl
        push af
        call t_goto             ; the cursor's line is the first after the gap again
        pop af
        ret

; fl_stored: is the file that was opened a text as it is stored?
; In:  A = its type, BC = its length, DE = where it loads
; Out: carry if it is; f_low, f_high and e_count (its length) are set
fl_stored:
        cp 2
        jr nz,fl_stored_no
        ld (e_count),bc
        ld hl,WINDOW
        or a
        sbc hl,de
        jr c,fl_stored_no
        ld (f_low),hl
        ld a,d
        cp WHOLE_LOW/256
        jr c,fl_stored_no
        ex de,hl
        add hl,bc
        jr c,fl_stored_no
        ld de,-#8000
        add hl,de
        jr c,fl_stored_high
        ld hl,(f_low)           ; all of it in the window: then none below
        ld a,h
        or l
        jr nz,fl_stored_no
fl_stored_high:
        ld (f_high),hl
        ld de,-WHOLE_ABOVE-1
        add hl,de
        ccf
        ret
fl_stored_no:
        or a
        ret

; The file that is open is read whole.
fl_load_whole:
        ld hl,(f_high)
        ld a,h
        or l
        jr z,fl_whole_fits
        call fl_tall
        jr c,fl_whole_bad
fl_whole_fits:
        ld hl,(f_low)
        ld de,FILE_BUFFER+#800-WINDOW-1
        add hl,de
        jr nc,fl_whole_read
        call CAS_IN_ABANDON     ; it comes down to where AMSDOS has its 2K: opened again, with them lower
        ld de,WHOLE_BUFFER
        call fl_open_in
        jr nc,fl_whole_bad
fl_whole_read:
        ld a,RAM_BANK6
        ld (x_save+2),a
        ld hl,CAS_IN_DIRECT
        ld (x_save+10),hl       ; what x_save calls
        ld hl,WINDOW
        ld de,(f_low)
        or a
        sbc hl,de
        call x_save
        ld hl,CAS_OUT_DIRECT
        ld (x_save+10),hl
        ld a,RAM_BASE
        ld (x_save+2),a
        push af
        call CAS_IN_CLOSE
        pop af
        jr nc,fl_whole_bad
        ld a,1
        ld (f_skip),a
        call fl_pieces
        ; Is it lines, one after the other, to its last byte?
        ld hl,0
        ld b,h
        ld c,l                  ; the lines
fl_whole_line:
        ld de,(e_count)
        or a
        sbc hl,de
        add hl,de
        jr z,fl_whole_ends
        jr nc,fl_whole_bad
        call t_peek
        cp 3
        jr c,fl_whole_bad
        ld e,a
        ld d,0
        add hl,de
        call t_peek             ; the length again
        cp e
        jr nz,fl_whole_bad
        inc hl
        inc bc
        jr fl_whole_line
fl_whole_ends:
        ld a,b
        or c
        jr z,fl_whole_bad
        ld (t_lines),bc
        ld (t_gap),hl
        jp fl_load_show
fl_whole_bad:
        call CAS_IN_ABANDON
        call ed_empty
        ld hl,msg_not_text
        jp fl_failed

; f4: the disc's catalogue, written by AMSDOS itself.
fl_catalogue:
        call sc_mode
        ld de,FILE_BUFFER
        call CAS_CATALOG
        ld hl,msg_key
        call vw_say
        call KM_WAIT_KEY
        call sc_mode
        jp vw_all

msg_unsaved:    defb 36,' Changes not saved. Lose them? (Y/N)'
msg_load:       defb 7,' Load: '
msg_save:       defb 7,' Save: '
msg_loading:    defb 11,' Loading...'
msg_saving:     defb 10,' Saving...'
msg_loaded:     defb 8,' Loaded.'
msg_loaded_cut: defb 37,' Loaded, but not all of it as it was.'
msg_saved:      defb 7,' Saved.'
msg_no_file:    defb 26,' No such file, or no disc.'
msg_read_error: defb 44,' Read error: only a part of it is in memory.'
msg_not_saved:  defb 29,' Not saved: the disc refused.'
msg_key:        defb 13,' Press a key.'
msg_not_text:   defb 34,' Not a text, or it cannot be read.'
