; SuperBasic CPC IDE - files
;
; A program on disc is plain text: lines that end with CR and LF. It is
; turned into stored lines as it is read, and back into text as it is
; written.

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
        ld b,a
        ld hl,f_ask+1
        ld de,FILE_BUFFER
        call CAS_IN_OPEN
        jr c,fl_load_open
        ld hl,msg_no_file
        jp fl_failed
fl_load_open:
        ld hl,msg_loading
        call vw_say
        call t_new
        xor a
        ld (e_len),a
        ld (f_cut),a
        ld (f_skip),a
        ld (f_bad),a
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
        ld a,(f_ask)
        ld b,a
        ld hl,f_ask+1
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
msg_read_error: defb 43,' Read error: only a part of it is in memory.'
msg_not_saved:  defb 29,' Not saved: the disc refused.'
msg_key:        defb 13,' Press a key.'
