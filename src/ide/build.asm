; SuperBasic CPC IDE - compiling the program, and running it
;
; The compiler is in extra page 1 (src/compiler). It is told where the
; text is and how much memory there is, and says what it found, in the
; block at CP_BLOCK (shared.inc). A compiled program lies in base memory
; from #2000 up, where the clipboard was.

; f6: look for errors. f5: compile, and run.
bd_check:
        ld a,1
        jr bd_compile
bd_run:
        xor a
bd_compile:
        push af
        call ed_close
        pop bc
        ret c                   ; the line cannot be left as it is
        ld a,b
        ld (CP_MODE),a
        ld hl,msg_compiling
        call vw_say
        ld hl,(t_gap)
        ld (CP_GAP),hl
        ld hl,(t_tail)
        ld (CP_TAIL),hl
        ld hl,(ide_top)
        ld (CP_TOP),hl
        call x_compile
        ld bc,#0101             ; the compiler plays with the border
        call SCR_SET_BORDER
        ld a,(CP_ERROR)
        or a
        jr nz,bd_error
        ld a,(CP_MODE)
        or a
        jr nz,bd_checked
        ; Run it. It gets the screen as the firmware first has it, and ESC
        ; stops it when it waits for a frame.
        ld hl,CLIPBOARD
        ld (c_end),hl
        ld hl,0
        ld (c_lines),hl
        call SCR_INITIALISE
        call TXT_INITIALISE
        call GRA_INITIALISE
        ld a,1
        ld (rt_break),a
        ld hl,(ide_top)
        jp x_run

; No errors: say how long the program is.
bd_checked:
        call ed_open
        ld de,bd_text+1
        ld hl,msg_fine
        call vw_copy
        ld hl,(CP_END)
        ld bc,-PROGRAM_START
        add hl,bc
        call vw_number_out
        ld hl,msg_bytes
        call vw_copy
        jr bd_say

; An error: its words on the status line, the cursor where it is.
bd_error:
        ld de,bd_text+1
        ld a,' '
        ld (de),a
        inc de
        ld hl,XBUF
        call vw_copy
        call bd_length
        ld a,(CP_ERROR)
        cp 21                   ; AMSDOS has written on the screen
        call z,sc_mode
        call ed_open
        ld hl,(CP_LINE)
        ld a,h
        or l
        jr nz,bd_error_line
        inc hl
bd_error_line:
        call ed_jump
        ld a,(CP_POS)
        ld c,a
        inc a
        jr z,bd_error_shown     ; of the whole line
        ; The column: how long the line is as text up to that place of its
        ; stored form, which is in KEPT.
        ld hl,KEPT
        ld de,XBUF
        ld b,0
        inc bc
        inc bc
        ldir
        xor a
        ld (de),a
        ld a,(CP_POS)
        add a,3
        ld (XBUF),a
        ld hl,XBUF
        ld de,d_buf
        call tk_detokenize
        ld hl,e_len
        cp (hl)
        jr c,bd_error_column
        ld a,(hl)
bd_error_column:
        ld (e_col),a
        ld (e_want),a
        call vw_follow
bd_error_shown:
        ld hl,bd_text
        ld (v_message),hl
        ret
bd_say:
        call bd_length
        ld (v_message),hl
        ret
; The text in bd_text ends at DE: its length goes in front. Out: HL = it
bd_length:
        ld hl,bd_text
        ld a,e
        sub l
        dec a
        ld (hl),a
        ret

; ed_warm: the program has ended (or was stopped): its screen stays until
; a key is pressed, then the editor is as it was.
ed_warm:
        ld sp,(ide_top)
        xor a
        ld (rt_break),a
ed_warm_flush:
        call KM_READ_CHAR       ; what was typed while it ran is not ours
        jr c,ed_warm_flush
        call KM_WAIT_KEY
        call sc_mode
        call ed_open
        call vw_all
        jp ed_loop

msg_compiling:  defb 13,' Compiling...'
msg_fine:       defb 12,' No errors: '
msg_bytes:      defb 6,' bytes'
