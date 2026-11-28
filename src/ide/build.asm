; SuperBasic CPC IDE - compiling the program, running it, building it
;
; The compiler is in extra page 1 (src/compiler). It is told where the
; text is and how much memory there is, and says what it found, in the
; block at CP_BLOCK (shared.inc). A compiled program lies in base memory
; from PROGRAM_START up, where the clipboard was.

MODE_CHECK      equ 1           ; CP_MODE: only look for errors
MODE_DEBUG      equ 2           ; for the editor to run: checked as it runs
MODE_LOOKUP     equ 4           ; no compiling: where is the variable named at XBUF?
WHAT_MOST       equ 30

; bd_compile: compile the text.
; In:  A = the mode
; Out: Z if there is no error: the cursor's line is then still closed.
;      If there is one it is shown, and the cursor is on it
bd_compile:
        push af
        xor a
        ld (bd_ran),a
        call ed_close
        pop bc
        jr nc,bd_closed
        or 1                    ; the line cannot be left as it is
        ret
bd_closed:
        bit 0,b
        call z,u_forget         ; the program is written where the notes for CTRL-Z are (f6 writes none)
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
        ret z
        ; An error: its words on the status line, the cursor where it is.
        ld b,a
        ld hl,bd_errors
bd_error_find:
        dec b
        jr z,bd_error_found
bd_error_skip:
        ld a,(hl)
        inc hl
        or a
        jr nz,bd_error_skip
        jr bd_error_find
bd_error_found:
        ld de,bd_text+1
        ld a,' '
bd_error_copy:
        ld (de),a
        inc de
        ld a,(hl)
        inc hl
        or a
        jr nz,bd_error_copy
        ld hl,(CP_FILE)         ; in a file that was included: which of its lines
        ld a,h
        or l
        jr z,bd_error_said
        push hl
        ld hl,msg_file_line
        call vw_copy
        pop hl
        call vw_number_out
bd_error_said:
        call bd_length
        ld a,(CP_ERROR)
        cp 21                   ; a file: AMSDOS has written on the screen
        jr z,bd_error_wipe
        cp 29
bd_error_wipe:
        call z,sc_mode
        call ed_open
        ld hl,(CP_LINE)
        call bd_go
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
        or 1
        ret

; The cursor to line HL (to the first if HL is 0).
bd_go:
        ld a,h
        or l
        jr nz,bd_go_there
        inc hl
bd_go_there:
        jp ed_jump

; The text in bd_text ends at DE: its length goes in front. Out: HL = it
bd_length:
        ld hl,bd_text
        ld a,e
        sub l
        dec a
        ld (hl),a
        ret

; f6: look for errors, and say how long the program is.
bd_check:
        ld a,MODE_CHECK
        call bd_compile
        ret nz
        call ed_open
        ld hl,msg_fine
bd_say_size:
        ld de,bd_text+1
        call vw_copy
        ld hl,(CP_END)
        ld bc,-PROGRAM_START
        add hl,bc
bd_say_bytes:
        call vw_number_out
        ld hl,msg_bytes
        call vw_copy
        call bd_length
        ld (v_message),hl
        ret

; f5: compile, and run. The program is checked as it runs, gets the
; screen as the firmware first has it, and comes back to ed_warm.
bd_run:
        ld a,MODE_DEBUG
        call bd_compile
        ret nz
        call bd_forget
        call SCR_INITIALISE
        call TXT_INITIALISE
        call GRA_INITIALISE
        ld a,1
        ld (rt_break),a
        ld hl,(ide_top)
        jp x_run

; The clipboard was where the program now is.
bd_forget:
        ld hl,CLIPBOARD
        ld (c_end),hl
        ld hl,0
        ld (c_lines),hl
        ret

; ed_warm: the program has come back. If it ended, its screen stays until
; a key is pressed; if it was stopped, or at fault, the cursor goes to the
; line it was at and the status line says why.
ed_warm:
        ld sp,(ide_top)
        xor a
        ld (rt_break),a
        inc a
        ld (bd_ran),a
ed_warm_flush:
        call KM_READ_CHAR       ; what was typed while it ran is not ours
        jr c,ed_warm_flush
        ld a,(rt_err)
        or a
        jr nz,ed_warm_fault
        call KM_WAIT_KEY
        call sc_mode
        call ed_open
        call vw_all
        jp ed_loop
ed_warm_fault:
        cp 53
        jr nz,ed_warm_show
        xor a                   ; the stack has been through the compiler's
        ld (bd_ran),a           ; names: no asking what a variable holds
ed_warm_show:
        call sc_mode
        call ed_open
        ld hl,(rt_at_line)
        call bd_go
        ld a,(rt_err)
        sub 50
        ld hl,msg_faults
        jr z,ed_warm_say
        ld b,a
ed_warm_next:
        ld e,(hl)
        ld d,0
        add hl,de
        inc hl
        djnz ed_warm_next
ed_warm_say:
        ld (v_message),hl
        jp ed_loop

; f9: build the program: compiled with no checks, and written with the
; parts of the runtime it uses as one file that RUN"NAME starts. What
; lays that file out is in the compiler's page (compiler/pack.asm): it
; makes the file where the runtime and the program lie, and when the file
; is written it puts them back.
bd_build:
        ld hl,msg_build
        ld de,bd_name
        ld c,NAME_MOST
        call pr_ask
        ret c
        ld hl,bd_name
        ld a,(hl)
        or a
        ret z
        ld b,a
bd_build_dot:
        inc hl
        ld a,(hl)
        cp '.'
        jr z,bd_build_named
        djnz bd_build_dot
        ld a,(bd_name)
        cp 9
        jr nc,bd_build_named
        add a,4                 ; no ending given: .BIN
        ld (bd_name),a
        inc hl
        ld (hl),'.'
        inc hl
        ld (hl),'B'
        inc hl
        ld (hl),'I'
        inc hl
        ld (hl),'N'
bd_build_named:
        xor a
        call bd_compile
        ret nz
        call bd_forget
        ld hl,msg_saving
        call vw_say
        ld hl,(ide_top)         ; 2K for AMSDOS: above the program, below
        ld de,-4000             ; the stack
        add hl,de
        ex de,hl
        ld a,(bd_name)
        ld b,a
        ld hl,bd_name+1
        call CAS_OUT_OPEN
        jr nc,bd_build_failed
        ld a,5
        call bd_pack            ; the file is made where the runtime and the program lie
        ld de,(CP_FILE)
        push de
        ld bc,(CP_LINE)
        ld hl,RUNTIME_START
        call x_save
        push af
        ld a,6
        call bd_pack            ; and they are whole again
        pop af
        pop de
        jr nc,bd_build_abandon
        push de
        call CAS_OUT_CLOSE
        pop de
        jr nc,bd_build_abandon
        push de
        call ed_open
        ld hl,msg_built
        ld de,bd_text+1
        call vw_copy
        pop hl
        jp bd_say_bytes
bd_build_abandon:
        call CAS_OUT_ABANDON
bd_build_failed:
        call ed_open
        ld hl,msg_not_saved
        jp fl_failed

bd_pack:
        ld (CP_MODE),a
        jp x_compile

; CTRL-W: what a variable holds, after the program has run. The compiler
; still has the names, the memory still has the values.
bd_watch:
        ld a,(bd_ran)
        or a
        ld hl,msg_not_run
        jp z,bd_watch_say
        xor a
        ld (bd_what),a
        ld hl,msg_value
        ld de,bd_what
        ld c,WHAT_MOST
        call pr_ask
        ret c
        ; The name, up to a bracket, goes to the compiler.
        ld hl,bd_what
        ld a,(hl)
        or a
        ret z
        ld b,a
        ld de,XBUF+1
        ld c,0
bd_watch_name:
        inc hl
        ld a,(hl)
        cp '('
        jr z,bd_watch_named
        cp ' '
        jr z,bd_watch_skip
        ld (de),a
        inc de
        inc c
bd_watch_skip:
        djnz bd_watch_name
bd_watch_named:
        ld a,c
        ld (XBUF),a
        ; The subscripts, if any: numbers.
        ld de,0
        ld (bd_first),de
        ld (bd_second),de
        ld c,0                  ; how many
        ld a,b
        or a
        jr z,bd_watch_ask
        dec b
        call bd_watch_number
        ld (bd_first),de
        inc c
        cp ','
        jr nz,bd_watch_ask
        call bd_watch_number
        ld (bd_second),de
        inc c
bd_watch_ask:
        push bc
        ld a,MODE_LOOKUP
        ld (CP_MODE),a
        call x_compile
        pop bc
        ld a,(CP_ERROR)
        or a
        ld hl,msg_no_name
        jp nz,bd_watch_say
        ld a,(CP_MODE)          ; its dimensions
        cp c
        ld hl,msg_subscripts
        jp nz,bd_watch_say
        ; Within its dimensions?
        ld hl,(CP_LINE)
        ld de,(bd_first)
        or a
        sbc hl,de
        jp c,bd_watch_outside
        ld hl,(CP_VARS)
        ld de,(bd_second)
        or a
        sbc hl,de
        jp c,bd_watch_outside
        ; Where it is: the second subscript counts whole rows.
        ld hl,(CP_LINE)
        inc hl
        call SB_MUL16
        ld de,(bd_first)
        add hl,de
        ld a,(CP_POS)
        and 7
        cp 3
        jr z,bd_watch_at
        cp 4
        jr z,bd_watch_strings
        add hl,hl
        jr bd_watch_at
bd_watch_strings:               ; of an array of strings each takes its capacity and a byte
        ld a,(CP_MODE)
        or a
        jr z,bd_watch_at
        ld de,(CP_VARS)
        inc de
        call SB_MUL16
bd_watch_at:
        ld de,(CP_END)
        add hl,de
        ld (bd_first),hl        ; its address, or a constant's value
        ; " name = "
        ld de,bd_text+1
        ld a,' '
        ld (de),a
        inc de
        ld hl,bd_what
        call vw_copy
        ld hl,msg_is
        call vw_copy
        ld a,(CP_POS)
        ld c,a
        and 7
        cp 4
        jr z,bd_watch_string
        ld hl,(bd_first)
        bit 7,c
        jr nz,bd_watch_number_out       ; a constant: that is its value
        push de
        push bc
        ld a,RAM_BASE
        call x_peek
        ld e,a
        ld d,0
        pop bc
        ld a,c
        cp 3
        jr z,bd_watch_got       ; a byte
        inc hl
        ld a,RAM_BASE
        push bc
        call x_peek
        pop bc
        ld d,a
bd_watch_got:
        ex de,hl
        pop de
bd_watch_number_out:
        ld a,c
        and 7
        cp 2
        jr z,bd_watch_fixed
        call vw_number_out
        jr bd_watch_done
bd_watch_fixed:
        push de
        call SB_STR_FIX
        pop de
        call vw_copy
        jr bd_watch_done
bd_watch_string:
        ld a,'"'
        ld (de),a
        inc de
        ld hl,(bd_first)
        push de
        ld a,RAM_BASE
        call x_peek
        pop de
        cp 21
        jr c,bd_watch_length
        ld a,20                 ; the start of a long one
bd_watch_length:
        or a
        jr z,bd_watch_quote
        ld b,a
bd_watch_char:
        inc hl
        push bc
        push de
        ld a,RAM_BASE
        call x_peek
        pop de
        pop bc
        ld (de),a
        inc de
        djnz bd_watch_char
bd_watch_quote:
        ld a,'"'
        ld (de),a
        inc de
bd_watch_done:
        call bd_length
bd_watch_say:
        ld (v_message),hl
        ret
bd_watch_outside:
        ld hl,msg_outside
        jr bd_watch_say
; A number of the answer: HL is before its first digit, B characters are
; left after that one. Out: DE = it, A = the character that ended it (0 at
; the end of the answer)
bd_watch_number:
        ld de,0
bd_watch_digit:
        ld a,b
        or a
        ret z
        dec b
        inc hl
        ld a,(hl)
        cp ' '
        jr z,bd_watch_digit
        sub '0'
        cp 10
        jr nc,bd_watch_ended
        push hl
        ld h,d
        ld l,e
        add hl,hl
        add hl,hl
        add hl,de
        add hl,hl               ; ten times
        ld e,a
        ld d,0
        add hl,de
        ex de,hl
        pop hl
        jr bd_watch_digit
bd_watch_ended:
        add a,'0'
        ret

; The words of the compiler's errors, from 1 on.
bd_errors:
        defb 'Syntax error',0
        defb 'Bad character',0
        defb 'Line too long',0
        defb 'Name too long',0
        defb 'Unknown label',0
        defb 'Label defined twice',0
        defb 'Type mismatch',0
        defb 'Number too large',0
        defb 'Not a constant',0
        defb 'Defined twice',0
        defb 'Not an array',0
        defb 'Wrong number of subscripts',0
        defb 'Wrong number of arguments',0
        defb 'No block to end here',0
        defb 'Block not closed',0
        defb 'Exit outside a loop',0
        defb 'Too many nested blocks',0
        defb 'Cannot assign',0
        defb 'Division by zero',0
        defb 'Step is zero',0
        defb 'File not found',0
        defb 'Program too large',0
        defb 'Too many names',0
        defb 'String expression too complex',0
        defb 'Not in this version yet',0
        defb 'Bad picture row',0
        defb 'Expression too complex',0
        defb 'Procedure in the wrong place',0
        defb 'Cannot read the file',0

msg_compiling:  defb 13,' Compiling...'
msg_fine:       defb 12,' No errors: '
msg_built:      defb 8,' Built: '
msg_bytes:      defb 6,' bytes'
msg_file_line:  defb 12,': file line '
msg_build:      defb 11,' Build as: '
msg_value:      defb 11,' Value of: '
msg_is:         defb 3,' = '
msg_not_run:    defb 23,' Run the program first.'
msg_no_name:    defb 30,' The program has no such name.'
msg_subscripts: defb 26,' Not that many subscripts.'
msg_outside:    defb 24,' Subscript out of range.'
msg_faults:
        defb 23,' Subscript out of range'
        defb 17,' Division by zero'
        defb 12,' Out of data'
        defb 11,' Stack full'
        defb 9,' Stopped.'
        defb 30,' Cannot read or write the file'
        defb 29,' Banks 1 to 4 hold the editor'
