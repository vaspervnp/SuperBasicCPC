; SuperBasic CPC IDE - questions on the status line

; pr_ask: ask for a line of text.
; In:  HL = the question (a length byte, then the characters),
;      DE = the answer: a length byte and room for C characters. What is
;           there is offered, to be changed or taken as it is.
; Out: carry if ESC was pressed; else the answer is in its place
; Destroys: AF, BC, DE, HL
pr_ask:
        ld (p_question),hl
        ld (p_answer),de
        ld a,c
        ld (p_most),a
pr_ask_show:
        ; The question, then as much of the end of the answer as fits,
        ; then the cursor.
        ld hl,(p_question)
        ld de,d_buf
        call vw_copy
        ld hl,(p_question)
        ld a,(sc_hidden)
        dec a
        sub (hl)
        ld b,a                  ; columns for the answer
        ld hl,(p_answer)
        ld a,(hl)
        inc hl
        cp b
        jr c,pr_ask_all
        sub b
        ld c,a
        ld a,b
        ld b,0
        add hl,bc               ; pass what does not fit
pr_ask_all:
        or a
        jr z,pr_ask_cursor
        ld c,a
        ld b,0
        ldir
pr_ask_cursor:
        ld a,'_'
        ld (de),a
        inc de
        ld hl,-d_buf
        add hl,de
        ld b,l
        ld hl,d_buf
        call vw_status_row
        call KM_WAIT_KEY
        ld hl,(p_answer)
        cp #FC
        scf
        ret z
        cp #0D
        ret z                   ; the carry is clear
        cp #7F
        jr z,pr_ask_delete
        cp #10
        jr z,pr_ask_clear
        cp ' '
        jr c,pr_ask_show
        cp #7F
        jr c,pr_ask_char
        cp #A0
        jr c,pr_ask_show
        cp #E0
        jr nc,pr_ask_show
pr_ask_char:
        ld c,a
        ld a,(p_most)
        cp (hl)
        jr z,pr_ask_show        ; full
        inc (hl)
        ld e,(hl)
        ld d,0
        add hl,de
        ld (hl),c
        jr pr_ask_show
pr_ask_delete:
        ld a,(hl)
        or a
        jr z,pr_ask_show
        dec (hl)
        jr pr_ask_show
pr_ask_clear:
        ld (hl),0
        jr pr_ask_show

; pr_sure: ask a question that Y answers.
; In:  HL = the question
; Out: carry unless Y was pressed
; Destroys: AF, BC, DE, HL
pr_sure:
        call vw_say
        call KM_WAIT_KEY
        and #DF
        cp 'Y'
        ret z
        scf
        ret

; pr_number: the number an answer holds.
; In:  HL = the answer (a length byte, then digits)
; Out: HL = the number; carry if it is not one, or is 0 or above 32767
; Destroys: AF, BC, DE
pr_number:
        ld b,(hl)
        inc hl
        ex de,hl
        ld hl,0
        ld a,b
        or a
        scf
        ret z
pr_number_digit:
        ld a,h
        cp 13
        ccf
        ret c                   ; ten times this would not fit
        ld a,(de)
        inc de
        sub '0'
        ret c
        cp 10
        ccf
        ret c
        push de
        ld d,h
        ld e,l
        add hl,hl
        add hl,hl
        add hl,de
        add hl,hl               ; times ten
        ld e,a
        ld d,0
        add hl,de
        pop de
        bit 7,h
        scf
        ret nz
        djnz pr_number_digit
        ld a,h
        or l
        scf
        ret z
        or a
        ret
