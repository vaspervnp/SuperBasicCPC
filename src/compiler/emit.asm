; SuperBasic CPC compiler - writing the program
;
; The first pass only counts; the second writes, into base memory through
; x_poke. Code goes up from PROGRAM_START; the DATA items and then the
; string literals follow it, each written where the first pass found that
; it starts.

; c_emit: one byte of code.
; In: A. Destroys: nothing
c_emit:
        push af
        push hl
        push bc
        ld hl,(c_here)
        ld c,a
        ld a,(c_pass)
        dec a
        ld a,c
        call nz,x_poke
        inc hl
        ld a,h
        cp #C0
        jr c,ce_room
        ; Past any memory there is: the first pass says so at its end.
        ld a,1
        ld (c_over),a
        ld hl,PROGRAM_START
ce_room:
        ld (c_here),hl
        pop bc
        pop hl
        pop af
        ret

; c_skip: BC bytes of code that the first pass does not need to see.
; Destroys: AF
c_skip:
        push hl
        ld hl,(c_here)
        add hl,bc
        jr c,csk_over
        ld a,h
        cp #C0
        jr c,csk_room
csk_over:
        ld a,1
        ld (c_over),a
        ld hl,PROGRAM_START
csk_room:
        ld (c_here),hl
        pop hl
        ret

; c_emit_op_word: an opcode and a word.
; In: A = the opcode, HL = the word. Destroys: AF
c_emit_op_word:
        call c_emit
; c_emit_word: In: HL. Destroys: AF
c_emit_word:
        ld a,l
        call c_emit
        ld a,h
        jr c_emit

; c_call: a call: of the runtime, of a subroutine, of a procedure. RETURN
; can make a jump of the last thing written if that is one (c_leave).
; In: HL = the address. Destroys: AF
c_call:
        ld a,#CD
        call C_EMIT_OP_WORD
        push hl
        ld hl,(c_here)
        ld (c_last_call),hl
        pop hl
        ret

; c_leave: RETURN, ENDPROC. If a CALL was written last and nothing comes
; here from elsewhere, the call becomes a jump: what it calls comes back
; for both.
; Destroys: AF, DE, HL
c_leave:
        ld hl,(c_last_call)
        ld de,(c_here)
        or a
        sbc hl,de
        ld a,#C9
        jp nz,c_emit
        ld (c_last_call),hl     ; 0: once only
        ld a,(c_pass)
        dec a
        ret z                   ; the first pass has written nothing
        ex de,hl
        dec hl
        dec hl
        dec hl
        ld a,#C3
        jp x_poke

; c_emits: the bytes that follow the call of this: how many, then they.
; Destroys: AF
c_emits:
        ex (sp),hl
        push bc
        ld b,(hl)
        inc hl
ces_byte:
        ld a,(hl)
        inc hl
        call c_emit
        djnz ces_byte
        pop bc
        ex (sp),hl
        ret

; c_emit_times: the byte A, B times (B is not 0).
; Destroys: AF, B
c_emit_times:
        call c_emit
        djnz c_emit_times
        ret

; c_data_byte, c_lit_byte: one byte among the DATA items, the literals.
; In: A. Destroys: F
c_data_byte:
        push hl
        ld hl,c_data_size
        jr cpb_byte
c_lit_byte:
        push hl
        ld hl,c_lit_size
cpb_byte:
        push de
        push bc
        push af
        ld e,(hl)
        inc hl
        ld d,(hl)               ; DE = how many so far
        inc de
        ld (hl),d
        dec hl
        ld (hl),e
        ld a,d
        or e
        jr nz,cpb_room
        inc a
        ld (c_over),a
cpb_room:
        dec de
        ld a,(c_pass)
        dec a
        jr z,cpb_done
        inc hl
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a                  ; HL = where they start
        add hl,de
        pop af
        push af
        call x_poke
cpb_done:
        pop af
        pop bc
        pop de
        pop hl
        ret

; --- the compiler's own labels ------------------------------------------------
;
; Numbered in the order they are made, which is the same in both passes.
; Their addresses are kept in base memory, among the names: 128 of them
; to a block of 256 bytes, taken when the first of them is made.
; c_inner_dir has the blocks.

; c_new_label: Out: HL = a new label. Destroys: AF, DE
c_new_label:
        ld hl,(c_inner_count)
        push hl
        inc hl
        ld (c_inner_count),hl
        ld a,(c_pass)
        dec a
        jr nz,cnw_done
        dec hl
        ld a,l
        and 127
        jr nz,cnw_done          ; its block is there
        add hl,hl               ; H = the number of the block
        ld a,h
        cp INNER_BLOCKS
        jp nc,c_names_full
        add a,a
        ld e,a
        ld d,0
        ld hl,(c_heap)
        dec h                   ; 256 bytes below the names
        ld a,h
        cp CMP_END/256
        jp c,c_names_full
        ld (c_heap),hl
        push hl
        ld hl,c_inner_dir
        add hl,de
        pop de
        ld (hl),e
        inc hl
        ld (hl),d
cnw_done:
        pop hl
        ret

; HL = where the address of label HL is kept. Destroys: AF, DE
c_inner_slot:
        ld a,l
        and 127
        add a,a
        ld e,a                  ; where in its block
        add hl,hl
        ld l,h                  ; the number of the block
        ld h,0
        add hl,hl
        ld a,e
        ld de,c_inner_dir
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld l,a
        ld h,0
        add hl,de
        ret

; c_place: label HL is here.
; Destroys: AF, DE, HL
c_place:
        ld de,0                 ; something comes here from elsewhere
        ld (c_last_call),de
        ld a,(c_pass)
        dec a
        ret nz
        call c_inner_slot
        ld de,(c_here)
        ld (hl),e
        inc hl
        ld (hl),d
        ret

; c_jump_inner: a jump to label HL.
; In: A = the opcode. Destroys: AF, DE, HL
c_jump_inner:
        push af
        call c_inner_slot
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        pop af
        jp C_EMIT_OP_WORD

; c_jump_flag: jump to label HL if the flag A holds.
; Destroys: AF, DE, HL
c_jump_flag:
        cp F_NEVER
        ret z
        call c_jp_code
        jr c_jump_inner

; A = the opcode of JP on the flag A (F_ALWAYS: JP). Destroys: F
c_jp_code:
        push hl
        ld hl,c_jp_codes
cjc_look:
        add a,l
        ld l,a
        jr nc,cjc_at
        inc h
cjc_at:
        ld a,(hl)
        pop hl
        ret
; A = the opcode of JR on the flag A. Destroys: F
c_jr_code:
        push hl
        ld hl,c_jr_codes
        jr cjc_look
c_jp_codes:     defb #CA,#C2,#DA,#D2,#C3,0,#EA,#E2      ; z, nz, c, nc, always, (never), pe, po
c_jr_codes:     defb #28,#20,#38,#30

; --- addresses ------------------------------------------------------------------

; c_address_of: the number an N_ADDR node stands for. In the first pass,
; any number.
; In: HL = the node. Out: HL. Destroys: AF, DE
c_address_of:
        push ix
        push hl
        pop ix
        NA_HL
        ld a,(ix+N_OP)
        or a
        jr nz,cao_var
        inc hl                  ; a label: its address, 0 until its line is met
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        jr cao_offset
cao_var:
        dec a
        jr nz,cao_literal
        call c_var_address
        jr cao_offset
cao_literal:
        dec a
        ld de,(c_lit_base)
        jr z,cao_base
        ld de,(c_data_base)
cao_base:
        add hl,de
cao_offset:
        NB_DE
        add hl,de
        pop ix
        ret

; c_var_address: HL = the address of the variable whose symbol is at HL.
; Destroys: AF, DE
c_var_address:
        inc hl
        inc hl
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld de,(c_var_base)
        add hl,de
        ret
