; SuperBasic CPC IDE - the text
;
; The text is stored lines (docs/TOKENS.md), each followed by one more
; byte with its length again, so that the lines can be walked backwards.
;
; The lines lie in two runs with the free room between them: those before
; the line the cursor is on from place 0 up to t_gap, the rest from t_tail
; up to the end. Moving the cursor a line takes one line across the gap,
; and a new line costs no moving at all.
;
; The line the cursor is on is the first after the gap - or, while the
; editor has it open as text, in neither run (edit.asm).

; t_new: no lines at all.
; Destroys: HL
t_new:
        ld hl,0
        ld (u_have),hl          ; and no line to bring back
        ld (t_gap),hl
        ld (t_lines),hl
        ld hl,TEXT_SIZE
        ld (t_tail),hl
        ld hl,1
        ld (t_line),hl
        ret

; t_free: HL = the free bytes.
; Destroys: AF, DE
t_free:
        ld hl,(t_tail)
        ld de,(t_gap)
        or a
        sbc hl,de
        ret

; The size in the text of the stored line in XBUF, into BC; its length
; again is put after it.
t_record:
        ld a,(XBUF)
        ld l,a
        ld h,XBUF/256
        ld (hl),a
        ld c,a
        ld b,0
        inc bc
        ret

; t_push_after: the stored line in XBUF becomes the first after the gap.
; Destroys: AF, BC, DE, HL
t_push_after:
        call t_record
        ld hl,(t_tail)
        or a
        sbc hl,bc
        ld (t_tail),hl
        ld de,XBUF
        jp t_write

; t_push_before: the stored line in XBUF becomes the last before the gap.
; Destroys: AF, BC, DE, HL
t_push_before:
        call t_record
        ld hl,(t_gap)
        push hl
        add hl,bc
        ld (t_gap),hl
        pop hl
        ld de,XBUF
        jp t_write

; t_pop_after: take the first line after the gap, into XBUF.
; Destroys: AF, BC, DE, HL
t_pop_after:
        ld hl,(t_tail)
        call t_fetch
        ld (t_tail),hl
        ret

; t_pop_before: take the last line before the gap, into XBUF.
; Destroys: AF, BC, DE, HL
t_pop_before:
        ld hl,(t_gap)
        call t_back
        ld (t_gap),hl
        ; fall through

; t_fetch: the stored line at place HL, into XBUF.
; Out: HL = the place of the line after it
; Destroys: AF, BC, DE
t_fetch:
        call t_peek
        ld c,a
        ld b,0
        push hl
        push bc
        ld de,XBUF
        call t_read
        pop bc
        pop hl
        inc bc
        add hl,bc
        ret

; t_back: HL = the place of the line before the one at place HL.
; Destroys: AF
t_back:
        push bc
        dec hl
        call t_peek
        ld c,a
        ld b,0
        or a
        sbc hl,bc
        pop bc
        ret

; t_step_back: the gap moves a line towards the start: the cursor's line
; is the one before. There must be one.
; t_step_on: the other way.
; Destroys: AF, BC, DE, HL
t_step_back:
        call t_pop_before
        call t_push_after
        ld hl,(t_line)
        dec hl
        ld (t_line),hl
        ret
t_step_on:
        call t_pop_after
        call t_push_before
        ld hl,(t_line)
        inc hl
        ld (t_line),hl
        ret

; t_goto: the cursor's line becomes line HL (from 1 to t_lines).
; Destroys: AF, BC, DE, HL
t_goto:
        ex de,hl
t_goto_step:
        ld hl,(t_line)
        or a
        sbc hl,de
        ret z
        push de
        jr c,t_goto_on
        call t_step_back
        pop de
        jr t_goto_step
t_goto_on:
        call t_step_on
        pop de
        jr t_goto_step
