; SuperBasic CPC runtime - computed jumps, data, shifts

; rt_on_goto / rt_on_gosub: ON HL GOTO / GOSUB.
; After the CALL: a count byte (1 to 127), then that many addresses.
; HL = 1 goes to the first address, and so on; any other value goes on
; after the table. The GOSUB comes back to after the table as well.
; Destroys: AF, BC, DE, HL
rt_on_gosub:
        ld b,1
        jr rt_on
rt_on_goto:
        ld b,0
rt_on:
        ex de,hl                ; DE = the selector
        pop hl
        ld c,(hl)               ; C = the count
        inc hl                  ; HL = the table
        push hl
        ld a,c
        add a,a
        add a,l
        ld l,a
        jr nc,rt_on_after
        inc h
rt_on_after:
        ex (sp),hl              ; on the stack: after the table; HL = the table
        ld a,d
        or a
        ret nz                  ; out of range: on after the table
        ld a,e
        dec a
        cp c
        ret nc
        add a,a
        ld e,a
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        inc b
        dec b
        jr nz,rt_jphl           ; GOSUB: after the table is the return address
        pop de                  ; GOTO: nothing to come back to
        ; fall through

; rt_jphl: CALL this to call the code at HL.
rt_jphl:
        jp (hl)

; rt_read_int: HL = the next DATA item, a number.
; Destroys: AF, DE
rt_read_int:
        call rt_read_check
        ld hl,(rt_data_ptr)
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld (rt_data_ptr),hl
        ex de,hl
        ret

; rt_read_str: HL = the next DATA item, a string.
; Destroys: AF, DE
rt_read_str:
        call rt_read_check
        ld hl,(rt_data_ptr)
        push hl
        ld e,(hl)
        ld d,0
        inc hl
        add hl,de
        ld (rt_data_ptr),hl
        pop hl
        ret

; In a program that the editor runs, reading past the last DATA item is
; the error 52.
; Destroys: AF, DE, HL
rt_read_check:
        ld a,(rt_break)
        or a
        ret z
        ld hl,(rt_data_ptr)
        ld de,(rt_data_end)
        or a
        sbc hl,de
        ret c
        ld a,52
        jp rt_error

; rt_shl: HL = HL << DE. The count is taken from 0 to 15.
; Destroys: AF, B
rt_shl:
        ld a,e
        and 15
        ret z
        ld b,a
rt_shl_loop:
        add hl,hl
        djnz rt_shl_loop
        ret

; rt_shr: HL = HL >> DE, keeping the sign. The count is taken from 0 to 15.
; Destroys: AF, B
rt_shr:
        ld a,e
        and 15
        ret z
        ld b,a
rt_shr_loop:
        sra h
        rr l
        djnz rt_shr_loop
        ret
