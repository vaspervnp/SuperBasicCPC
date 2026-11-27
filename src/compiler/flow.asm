; SuperBasic CPC compiler - decisions and loops
;
; A block that is open has an entry in c_blocks: what it is, where it was
; opened, and the compiler's labels that its end will need.

B_KIND          equ 0           ; the keyword that opened it
B_LINE          equ 1           ; word
B_POS           equ 3
B_L1            equ 4           ; IF: where to when false (#FFFF after ELSE)
                                ; WHILE, REPEAT: the top. FOR: the body
B_L2            equ 6           ; IF: the end (#FFFF until it is wanted)
                                ; WHILE, REPEAT: the end. FOR: the test
B_L3            equ 8           ; FOR: the end
B_SYMBOL        equ 10          ; FOR: the variable
B_CONST         equ 12          ; FOR: 1 if the last value is a constant
B_LAST          equ 13          ; FOR: that constant, or the offset of the
                                ; variable the last value is kept in
B_STEP          equ 15          ; FOR: word
B_SIZE          equ 17

; IX = the innermost open block. Destroys: AF, DE, HL
c_block_top:
        ld a,(c_block_count)
        dec a
; IX = block A.
c_block_at:
        ld l,a
        ld h,0
        ld d,h
        ld e,l
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de
        ld de,c_blocks
        add hl,de
        push hl
        pop ix
        ret

; c_open_block: a new block, opened by the statement being compiled.
; In: A = its kind. Out: IX = it
; Destroys: AF, C, DE, HL
c_open_block:
        ld c,a
        ld a,(c_block_count)
        cp MAX_BLOCKS
        ld a,17
        jp nc,c_error_st
        ld a,(c_block_count)
        inc a
        ld (c_block_count),a
        dec a
        call c_block_at
        ld (ix+B_KIND),c
        ld hl,(c_line)
        ld (ix+B_LINE),l
        ld (ix+B_LINE+1),h
        ld a,(c_st_pos)
        ld (ix+B_POS),a
        ret

; c_block: the innermost block, which must be of kind A.
; Out: IX = it
c_block:
        ld c,a
        ld a,(c_block_count)
        or a
        jr z,cbl_none
        call c_block_top
        ld a,(ix+B_KIND)
        cp c
        ret z
cbl_none:
        ld a,14
        jp c_error_st

; The innermost block is closed.
c_close_block:
        ld hl,c_block_count
        dec (hl)
        ret

; --- IF -----------------------------------------------------------------------

st_if:
        call c_expression
        call c_number_st
        push hl
        ld a,TK_THEN
        call c_expect_sym
        pop hl
        call c_at_end
        jr nz,sif_line
        ; Nothing after THEN: a block, up to ENDIF.
        push hl
        call c_new_label
        pop de
        push hl
        ex de,hl
        xor a
        call c_gen_cond
        ld a,TK_IF
        call c_open_block
        pop hl
        ld (ix+B_L1),l
        ld (ix+B_L1+1),h
        ld (ix+B_L2),#FF
        ld (ix+B_L2+1),#FF
        ret
sif_line:
        ; IF c THEN GOTO name, alone on its line: one jump, taken when true.
        ld a,TK_GOTO
        call c_at_sym
        jr nz,sif_statements
        ld a,(iy+K_SIZE+K_KIND)
        cp K_NAME
        jr nz,sif_statements
        ld a,(iy+2*K_SIZE+K_KIND)
        or a
        jr nz,sif_statements
        push hl
        call c_advance
        call c_label_operand
        ex de,hl
        pop hl
        call c_check
        jr c_cond_to_address
sif_statements:
        ld a,(c_else_stops)
        push af
        push hl
        call c_new_label
        pop de
        push hl                 ; where to when false
        ex de,hl
        xor a
        call c_gen_cond
        ld a,1
        ld (c_else_stops),a
        call c_statements
        ld a,TK_ELSE
        call c_accept_sym
        jr nz,sif_done
        call c_new_label        ; the end
        pop de
        push hl
        push de
        ld a,#C3
        call c_jump_inner
        pop hl
        call c_place
        call c_statements
sif_done:
        pop hl
        call c_place
        pop af
        ld (c_else_stops),a
        ret

; c_cond_to_address: code that jumps to an address of the program if a
; condition is true.
; In: HL = the node, DE = the address
c_cond_to_address:
        ld a,(hl)
        cp N_CMP
        jr nz,cta_long
        push de
        push ix
        push hl
        pop ix
        call g_cmp
        pop ix
        pop hl
        cp F_NEVER
        ret z
        call c_jp_code
        jp c_emit_op_word
cta_long:
        push de
        push hl
        call c_new_label
        pop de
        push hl                 ; past the jump
        ex de,hl
        xor a
        call c_gen_cond
        pop de
        pop hl
        push de
        ld a,#C3
        call c_emit_op_word
        pop hl
        jp c_place

; HL = the label of the end of the IF block IX, made if there is none yet.
sif_end_label:
        ld l,(ix+B_L2)
        ld h,(ix+B_L2+1)
        ld a,h
        and l
        inc a
        ret nz
        call c_new_label
        ld (ix+B_L2),l
        ld (ix+B_L2+1),h
        ret

; The IF block IX must not have had its ELSE yet. Out: HL = where to when
; false
sif_otherwise:
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        ld a,h
        and l
        inc a
        ret nz
        ld a,14
        jp c_error_st

st_elseif:
        ld a,TK_IF
        call c_block
        call sif_otherwise
        push hl
        call sif_end_label
        ld a,#C3
        call c_jump_inner
        pop hl
        call c_place
        call c_expression
        call c_number_st
        push hl
        ld a,TK_THEN
        call c_expect_sym
        call c_at_end
        jp nz,c_syntax
        call c_new_label
        push hl
        call c_block_top
        pop hl
        ld (ix+B_L1),l
        ld (ix+B_L1+1),h
        ex de,hl
        pop hl
        xor a
        jp c_gen_cond

st_else:
        ld a,TK_IF
        call c_block
        call sif_otherwise
        push hl
        call sif_end_label
        ld a,#C3
        call c_jump_inner
        pop hl
        call c_place
        ld (ix+B_L1),#FF
        ld (ix+B_L1+1),#FF
        ret

st_endif:
        ld a,TK_IF
        call c_block
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        ld a,h
        and l
        inc a
        call nz,c_place
        ld l,(ix+B_L2)
        ld h,(ix+B_L2+1)
        ld a,h
        and l
        inc a
        call nz,c_place
        jp c_close_block

; --- WHILE, REPEAT, EXIT --------------------------------------------------------

st_while:
        call c_new_label        ; the top; the one after it, the end
        push hl
        call c_new_label
        pop hl
        push hl
        call c_place
        call c_expression
        call c_number_st
        pop de
        push de
        inc de
        xor a
        call c_gen_cond
        ld a,TK_WHILE
swh_open:
        call c_open_block
        pop hl
        ld (ix+B_L1),l
        ld (ix+B_L1+1),h
        inc hl
        ld (ix+B_L2),l
        ld (ix+B_L2+1),h
        ret

st_wend:
        ld a,TK_WHILE
        call c_block
        call c_check
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        ld a,#C3
        call c_jump_inner
swe_end:
        ld l,(ix+B_L2)
        ld h,(ix+B_L2+1)
        call c_place
        jp c_close_block

st_repeat:
        call c_new_label
        push hl
        call c_new_label
        pop hl
        push hl
        call c_place
        ld a,TK_REPEAT
        jr swh_open

st_until:
        ld a,TK_REPEAT
        call c_block
        call c_check
        call c_expression
        call c_number_st
        push hl
        call c_block_top
        pop hl
        ld e,(ix+B_L1)
        ld d,(ix+B_L1+1)
        xor a
        call c_gen_cond
        jr swe_end

st_exit:
        ld a,(iy+K_KIND)
        cp K_SYM
        jp nz,c_syntax
        ld a,(iy+K_VALUE)
        cp TK_FOR
        jr z,sex_kind
        cp TK_WHILE
        jr z,sex_kind
        cp TK_REPEAT
        jp nz,c_syntax
sex_kind:
        ld c,a
        call c_advance
        ld a,(c_block_count)
sex_look:
        or a
        ld b,a
        ld a,16
        jp z,c_error_st
        ld a,b
        dec a
        push af
        push bc
        call c_block_at
        pop bc
        ld a,(ix+B_KIND)
        cp c
        jr z,sex_found
        pop af
        jr sex_look
sex_found:
        pop af
        ld l,(ix+B_L2)
        ld h,(ix+B_L2+1)
        ld a,c
        cp TK_FOR
        jr nz,sex_jump
        ld l,(ix+B_L3)
        ld h,(ix+B_L3+1)
sex_jump:
        ld a,#C3
        jp c_jump_inner

; --- FOR ----------------------------------------------------------------------

st_for:
        call c_target
        ld a,(hl)
        cp N_STRVAR
        jp z,sfo_mismatch
        call c_is_direct
        jp nz,sfo_mismatch
        call nd_b               ; its symbol
        ld (fo_var),hl
        ld (fo_symbol),de
        inc de
        ld a,(de)
        ld (fo_kind),a
        inc de
        ld a,(de)
        or a
        jp nz,sfo_mismatch      ; an element of an array will not do
        ld a,'='
        call c_expect_sym
        call sfo_value
        ld (fo_first),de
        ld a,TK_TO
        call c_expect_sym
        call sfo_value
        ld (fo_last),de
        ld hl,1
        ld a,(fo_kind)
        cp KIND_FIX
        jr nz,sfo_one
        ld l,16
sfo_one:
        ld (fo_step),hl
        ld a,TK_STEP
        call c_accept_sym
        jr nz,sfo_stepped
        ld b,(iy+K_POS)
        push bc
        call c_expression
        pop bc
        ld a,(hl)
        cp N_CONST
        ld a,9
        jp nz,c_error_b
        inc hl
        ld a,(hl)
        dec hl
        or a
        jr z,sfo_step_typed
        ld a,(fo_kind)
        cp KIND_FIX
        ld a,7
        jp nz,c_error_b
sfo_step_typed:
        ex de,hl
        ld hl,(fo_var)
        push bc
        call c_suited_b
        pop bc
        ex de,hl
        call nd_a
        ld (fo_step),de
        ld a,d
        or e
        ld a,20
        jp z,c_error_b
sfo_stepped:
        ld a,(fo_kind)
        cp KIND_BYTE
        jr nz,sfo_limit
        ; A byte counts by less than 256, to a byte.
        ld hl,(fo_step)
        ld de,255
        add hl,de
        ld de,-511
        add hl,de
        jp c,SFO_LARGE
        ld hl,(fo_last)
        ld a,(hl)
        cp N_CONST
        jr nz,sfo_limit
        call c_is_byte
        jp nz,SFO_LARGE
sfo_limit:
        ; A last value that is not a constant is worked out once and kept
        ; in a variable of the compiler's own.
        ld hl,(fo_last)
        ld a,(hl)
        cp N_CONST
        jr z,sfo_first
        ld bc,2
        ld a,(fo_kind)
        cp KIND_BYTE
        jr nz,sfo_room
        dec bc
sfo_room:
        call c_take_room
        ld (fo_limit),de
        ld hl,fo_hidden+S_KIND
        ld (hl),a
        inc hl
        ld (hl),0
        inc hl
        ld (hl),e
        inc hl
        ld (hl),d
        ld hl,fo_hidden
        call c_mem_of
        ld de,(fo_last)
        call c_store
sfo_first:
        ; The first value goes to the variable and stays in HL (or A):
        ; the test at NEXT starts from there.
        ld hl,(fo_first)
        ld a,(fo_kind)
        cp KIND_BYTE
        jr nz,sfo_first_word
        call c_gen8
        ld a,#32                ; ld (nn),a
        jr sfo_first_store
sfo_first_word:
        call c_gen16
        ld a,#22                ; ld (nn),hl
sfo_first_store:
        push af
        ld hl,(fo_symbol)
        call c_var_address
        pop af
        call c_emit_op_word
        call c_new_label        ; the body; then the test; then the end
        push hl
        call c_new_label
        call c_new_label
        ; If both ends are constants and the first is not past the last,
        ; the body runs once at least: no jump to the test.
        ld hl,(fo_first)
        call gb_const_of
        jr nz,sfo_test
        push de
        ld hl,(fo_last)
        call gb_const_of
        pop hl                  ; HL = the first, DE = the last
        jr nz,sfo_test
        ld a,(fo_step+1)
        rla
        jr c,sfo_down
        ex de,hl                ; going up: not if the last is below the first
sfo_down:
        call SB_CMP16
        jr nc,sfo_body
sfo_test:
        pop hl
        push hl
        inc hl
        ld a,#C3
        call c_jump_inner
sfo_body:
        pop hl
        push hl
        call c_place
        ld a,TK_FOR
        call c_open_block
        pop hl
        ld (ix+B_L1),l
        ld (ix+B_L1+1),h
        inc hl
        ld (ix+B_L2),l
        ld (ix+B_L2+1),h
        inc hl
        ld (ix+B_L3),l
        ld (ix+B_L3+1),h
        ld hl,(fo_symbol)
        ld (ix+B_SYMBOL),l
        ld (ix+B_SYMBOL+1),h
        ld hl,(fo_step)
        ld (ix+B_STEP),l
        ld (ix+B_STEP+1),h
        ld hl,(fo_last)
        call gb_const_of
        ld a,1
        jr z,sfo_last
        ld de,(fo_limit)
        xor a
sfo_last:
        ld (ix+B_CONST),a
        ld (ix+B_LAST),e
        ld (ix+B_LAST+1),d
        ret
sfo_mismatch:
        ld a,7
        jp c_error_st
sfo_large:
        ld a,8
        jp c_error_st
; A number, as the variable of the FOR wants it. Out: DE = the node
sfo_value:
        call c_expression
        call c_number_st
        ex de,hl
        ld hl,(fo_var)
        jp c_suited

st_next:
        ld a,TK_FOR
        call c_block
        ld a,(iy+K_KIND)
        cp K_NAME
        jr nz,sne_code
        call c_expect_name
        push bc
        call c_symbol_find
        pop bc
        jr c,sne_other
        ld e,(ix+B_SYMBOL)
        ld d,(ix+B_SYMBOL+1)
        or a
        sbc hl,de
        jr z,sne_code
sne_other:
        ld a,14
        jp c_error_b
sne_code:
        call c_check
        ld l,(ix+B_SYMBOL)
        ld h,(ix+B_SYMBOL+1)
        push hl
        call c_var_address
        ld (st_word),hl         ; where the variable is
        pop hl
        inc hl
        ld a,(hl)
        cp KIND_BYTE
        jp nz,sne_word
        ; A byte.
        ld hl,(st_word)
        ld a,#3A                ; ld a,(nn)
        call c_emit_op_word
        ld a,(ix+B_STEP+1)
        rla
        ld a,(ix+B_STEP)
        ld b,#C6                ; add a,n
        jr nc,sne_byte_step
        neg
        ld b,#D6                ; sub n
sne_byte_step:
        ld c,a
        ld a,b
        call c_emit
        ld a,c
        call c_emit
        ld hl,(st_word)
        ld a,#32                ; ld (nn),a
        call c_emit_op_word
        call sne_end_label      ; past 255 or below 0: over
        ld a,#DA
        call c_jump_inner
        call sne_test_here
        ld a,(ix+B_CONST)
        or a
        jr z,sne_byte_kept
        ld c,(ix+B_LAST)
        ld a,(ix+B_STEP+1)
        rla
        jr c,sne_byte_down
        ld a,c
        inc a
        jr z,sne_always
        ld c,a
        ld b,#DA                ; on while below last + 1
        jr sne_byte_cp
sne_byte_down:
        ld a,c
        or a
        jr z,sne_always
        ld b,#D2                ; on while not below last
sne_byte_cp:
        ld a,#FE                ; cp n
        call c_emit
        ld a,c
        call c_emit
        ld a,b
        jr sne_body_jump
sne_byte_kept:
        call sne_kept_address
        ld a,#21                ; ld hl,nn / cp (hl)
        call c_emit_op_word
        ld a,#BE
        call c_emit
        ld a,(ix+B_STEP+1)
        rla
        ld a,#D2
        jr c,sne_body_jump
        ld a,#DA
        call sne_jump_body
        ld a,#CA
sne_body_jump:
        call sne_jump_body
        jp sne_close
sne_always:
        ld a,#C3
        jr sne_body_jump

sne_word:
        ld hl,(st_word)
        ld a,#2A                ; ld hl,(nn)
        call c_emit_op_word
        ld l,(ix+B_STEP)
        ld h,(ix+B_STEP+1)
        call c_add_constant
        ld hl,(st_word)
        ld a,#22                ; ld (nn),hl
        call c_emit_op_word
        call sne_test_here
        ld a,(ix+B_CONST)
        or a
        jr z,sne_word_kept
        ld l,(ix+B_LAST)
        ld h,(ix+B_LAST+1)
        ld a,(ix+B_STEP+1)
        rla
        jr c,sne_word_down
        ; On while v <= last: v < last + 1.
        ld a,h
        cp #7F
        jr nz,sne_word_up
        ld a,l
        inc a
        jr z,sne_always
sne_word_up:
        inc hl
        call c_hl_below
        jr sne_word_flag
sne_word_down:
        call c_hl_below         ; on while v >= last
        xor 1
sne_word_flag:
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        call c_jump_flag
        jr sne_close
sne_word_kept:
        ld a,(ix+B_STEP+1)
        rla
        jr c,sne_word_kept_down
        ld a,#EB                ; on unless last < v
        call c_emit
        call sne_kept_address
        ld a,#2A
        call c_emit_op_word
        jr sne_word_compare
sne_word_kept_down:
        ld a,#ED                ; on unless v < last
        call c_emit
        call sne_kept_address
        ld a,#5B
        call c_emit_op_word
sne_word_compare:
        call c_signed_compare
        ld a,#D2
        call sne_jump_body
sne_close:
        call sne_end_label
        call c_place
        jp c_close_block

; HL = the label of the end of the FOR block IX.
sne_end_label:
        ld l,(ix+B_L3)
        ld h,(ix+B_L3+1)
        ret
; The test of the FOR block IX is here.
sne_test_here:
        ld l,(ix+B_L2)
        ld h,(ix+B_L2+1)
        jp c_place
; A jump, of opcode A, to the body of the FOR block IX.
sne_jump_body:
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        jp c_jump_inner
; HL = the address of the variable the last value is kept in.
sne_kept_address:
        ld l,(ix+B_LAST)
        ld h,(ix+B_LAST+1)
        ld de,(c_var_base)
        add hl,de
        ret
