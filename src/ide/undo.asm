; SuperBasic CPC IDE - taking back what was done (CTRL-Z)
;
; Whatever changes the stored text leaves a note of how to put it back:
;
;   N_WAS   line N was this stored line before it was changed
;   N_OUT   this stored line was taken out, and was line N
;   N_IN    so many lines were put in at line N
;
; A key may leave several (RETURN: the line was changed, and one was put
; in), and they are a step: the first of them is marked, and CTRL-Z takes
; notes back from the last one down to a marked one. What is typed on the
; open line leaves no note until the line is closed; before a key that
; does more than that to the text, it is made a step of its own.
;
; The notes are one after the other in base memory under the window, 4K
; of them. Each has what was done at both ends, so that they can be
; walked either way:
;
;   what, line (2), the stored line and its length again, what
;   N_IN, line (2), how many (2), N_IN
;
; When they are full, the steps that start in the lower half go. A step
; that is larger than all the room (a block of more than 4K, cut) cannot
; be taken back: it is in the clipboard.

N_IN            equ 1
N_WAS           equ 2
N_OUT           equ 3

; u_forget: nothing can be taken back.
; Destroys: HL
u_forget:
        ld hl,U_BASE
        ld (u_top),hl
        ret

; u_commit: the open line as it is now is what it goes back to: if it was
; changed, that is a step of its own.
; Destroys: AF, BC, DE, HL, XBUF
u_commit:
        ld a,(e_dirty)
        or a
        ret z
        call ed_settled
        ret c                   ; it cannot be stored as it is
        ret z
        call u_was
        call ed_hold
        ld a,1
        ld (u_step),a
        ret

; ed_settle: the open line, as it would be stored now, is what it goes
; back to - if it can be stored.
; Destroys: AF, BC, DE, HL, XBUF
ed_settle:
        call ed_settled
        ret c
        jp ed_hold

; The open line in XBUF, as it would be stored.
; Out: carry if it cannot be stored; else Z if that is what KEPT has
ed_settled:
        ld hl,e_buf
        ld a,(e_len)
        ld b,a
        call tk_tokenize
        ret c
; Z if the stored line in XBUF is the one in KEPT; no carry.
u_same:
        ld hl,XBUF
        ld de,KEPT
        ld b,(hl)
u_same_next:
        ld a,(de)
        cp (hl)
        jr nz,u_same_not
        inc hl
        inc de
        djnz u_same_next
u_same_not:
        scf
        ccf                     ; no carry, and Z as it is
        ret

; u_was: a note that the cursor's line was what KEPT has.
; Destroys: AF, BC, DE, HL
u_was:
        ld de,(t_line)
        ld a,N_WAS
        ld hl,KEPT
        ; fall through

; u_note: a note about a stored line.
; In:  A = N_WAS or N_OUT, DE = the line's number, HL = the stored line
;      (outside the window)
; Destroys: AF, BC, DE, HL
u_note:
        ld (u_rec),a
        ld (u_rec+1),de
        ld (u_from),hl
        ld e,(hl)
        ld d,0
        ld hl,5
        add hl,de
        ex de,hl
        call u_room
        ret c
        ex de,hl
        ld hl,(u_from)
        ld c,(hl)
        ld b,0
        push bc
        ld a,RAM_BASE
        call x_ldir
        pop bc
        ex de,hl
        ld a,c
        call u_put              ; its length again
u_note_end:
        ld a,(u_rec)
        call u_put
        ld (u_top),hl
        ret

; u_lines: a note that BC lines were put in at line DE.
; Destroys: AF, BC, DE, HL
u_lines:
        ld a,N_IN
        ld (u_rec),a
        ld (u_rec+1),de
        push bc
        ld de,6
        call u_room
        pop de
        ret c
        ld a,e
        call u_put
        ld a,d
        call u_put
        jr u_note_end

; u_room: room for a note of DE bytes, and its first three bytes written.
; Out: HL = where the rest of it goes; carry if there is no note: the step
;      is larger than all the room
; Destroys: AF, BC
u_room:
        ld a,(u_step)
        cp 2
        scf
        ret z
        ld hl,(u_top)
        push hl
        add hl,de
        ld a,h
        pop hl
        cp U_END/256
        jr nc,u_drop
        ; What was done, marked if a step starts with it; then the line.
        ld a,(u_step)
        rrca
        ld b,a
        xor a
        ld (u_step),a
        ld a,(u_rec)
        or b
        ld (u_rec),a
        call u_put
        ld a,(u_rec+1)
        call u_put
        ld a,(u_rec+2)
        ; fall through
u_put:
        call x_poke
        inc hl
        or a
        ret
; The oldest steps go: all that start in the lower half.
u_drop:
        push de
        ld hl,(u_rec)
        push hl
        ld hl,(u_rec+2)
        push hl
        ld hl,U_BASE
u_drop_next:
        ld de,(u_top)
        or a
        sbc hl,de
        add hl,de
        jr nc,u_drop_all
        call u_fetch
        ld a,h
        cp (U_BASE+U_END)/512
        jr c,u_drop_on
        ld a,(u_rec)
        rla
        jr c,u_drop_here        ; a step starts here: it is the oldest from now on
u_drop_on:
        call u_size
        add hl,de
        jr u_drop_next
u_drop_here:
        ex de,hl
        ld hl,(u_top)
        or a
        sbc hl,de
        ld b,h
        ld c,l
        ex de,hl
        ld de,U_BASE
        ld a,RAM_BASE
        call x_ldir
        ex de,hl
        jr u_drop_done
u_drop_all:
        ld a,(u_step)
        or a
        jr nz,u_drop_none
        ld a,2                  ; in the middle of a step: no more notes of it
        ld (u_step),a
u_drop_none:
        ld hl,U_BASE
u_drop_done:
        ld (u_top),hl
        pop hl
        ld (u_rec+2),hl
        pop hl
        ld (u_rec),hl
        pop de
        jp u_room

; The first five bytes of the note at HL, into u_rec.
; Destroys: AF, BC, DE
u_fetch:
        push hl
        ld de,u_rec
        ld bc,5
        ld a,RAM_BASE
        call x_ldir
        pop hl
        ret

; DE = the size of the note whose start is in u_rec.
; Destroys: AF
u_size:
        ld de,6
        ld a,(u_rec)
        and 3
        dec a
        ret z                   ; N_IN
        ld a,(u_rec+3)
        add a,5
        ld e,a
        ret nc
        inc d
        ret

; CTRL-Z: what was typed on the cursor's line since the cursor came to it
; goes; if nothing was, the last step is taken back.
ed_undo:
        ld a,(e_dirty)
        or a
        jr z,ed_undo_step
        call ed_settled
        jr c,ed_undo_typed
        jr z,ed_undo_clean
ed_undo_typed:
        ld hl,KEPT
        ld de,XBUF
        ld a,(hl)
        ld c,a
        ld b,0
        ldir
        call ed_open_this
        xor a
        call vw_tail
        jp ed_column
ed_undo_clean:
        xor a
        ld (e_dirty),a
ed_undo_step:
        ld hl,(u_top)
        ld de,-U_BASE
        add hl,de
        ld a,h
        or l
        jr nz,ed_undo_some
        ld hl,msg_no_undo
        ld (v_message),hl
        ret
ed_undo_some:
        call ed_close
ed_undo_note:
        ; The last note: its last two bytes tell where it starts.
        ld hl,(u_top)
        dec hl
        dec hl
        ld de,u_rec+3
        ld bc,2
        ld a,RAM_BASE
        call x_ldir
        ld a,(u_rec+4)
        ld (u_rec),a
        call u_size
        ld hl,(u_top)
        or a
        sbc hl,de
        ld (u_top),hl
        call u_fetch
        push hl
        ld hl,(u_rec+1)
        call t_goto
        pop hl
        ld a,(u_rec)
        and 3
        dec a
        jr z,ed_undo_in
        dec a
        push af
        jr nz,ed_undo_put
        push hl
        call t_pop_after        ; the line as it is now goes
        pop hl
ed_undo_put:
        inc hl
        inc hl
        inc hl
        ld a,(u_rec+3)
        ld c,a
        ld b,0
        ld de,XBUF
        ld a,RAM_BASE
        call x_ldir
        call t_push_after
        pop af
        jr z,ed_undo_done
        ld bc,1                 ; a line more
        jr ed_undo_count
ed_undo_in:
        ld bc,(u_rec+3)
ed_undo_out:
        push bc
        call t_pop_after
        pop bc
        dec bc
        ld a,b
        or c
        jr nz,ed_undo_out
        ld hl,(u_rec+3)
        xor a
        sub l
        ld c,a
        sbc a,a
        sub h
        ld b,a                  ; so many lines fewer
ed_undo_count:
        ld hl,(t_lines)
        add hl,bc
        ld (t_lines),hl
ed_undo_done:
        ld a,(u_rec)
        rla
        jr nc,ed_undo_note      ; down to the note the step started with
        ld a,1
        ld (e_changed),a
        ; The cursor goes to the line of that note, or to the last line.
        ld hl,(t_lines)
        ld de,(u_rec+1)
        or a
        sbc hl,de
        add hl,de
        jr c,ed_undo_show
        ex de,hl
ed_undo_show:
        jp ed_jump_to
