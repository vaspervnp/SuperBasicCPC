; SuperBasic CPC compiler - procedures
;
; proc name(a, b!, c$, byte d) ... endproc. A procedure is a symbol of kind
; KIND_PROC, with its number, and a label of the same name where its code
; is. Its parameters are variables like any others, with a place of their
; own, known by the name and the number of the procedure; so are the names
; that LOCAL declares.

; c_find_procs: before the first pass, the lines that begin with PROC:
; the procedures and their parameters are known from the first line on, so
; a call can come before the procedure and still store each argument as
; what its parameter is.
c_find_procs:
        ld hl,0
        ld (c_line),hl
        ld (c_text_at),hl
cfp_line:
        call c_next_line
        jp c,cfp_end
        ld a,(XBUF+2)
        cp TK_PROC
        jr nz,cfp_line
        call c_scan
        ld iy,(c_token_base)
        call c_advance
        call c_new_name
        ld hl,c_proc_count
        ld a,(hl)
        cp MAX_PROCEDURES
        ld a,23
        jp nc,c_error_b
        inc (hl)
        ld hl,c_symbol_heads
        ld a,S_SIZE
        call c_add
        ld (hl),255             ; always there
        inc hl
        ld (hl),KIND_PROC
        inc hl
        ld (cp_proc),hl         ; how many parameters: none yet
        ld de,S_FIRST-S_DIMS
        add hl,de
        ld (cp_last),hl         ; where the first is to be noted
        or a
        sbc hl,de
        inc hl
        ld a,(c_proc_count)
        ld (hl),a
        ld (c_scope),a
        ld a,'('
        call c_accept_sym
        jr nz,cfp_done
        ld a,')'
        call c_accept_sym
        jr z,cfp_done
        ld a,1
        ld (c_local),a
cfp_param:
        ld a,TK_BYTE
        call c_accept_sym
        ld a,0
        jr nz,cfp_kind
        inc a
cfp_kind:
        ld (st_flag),a          ; 1: a byte
        call c_new_name
        push hl
        call c_name_end
        pop hl
        ld c,a
        ld a,(st_flag)
        or a
        jr z,cfp_plain
        ld a,c
        cp '$'
        jr z,cfp_mismatch
        cp '!'
        jr z,cfp_mismatch
        ld a,KIND_BYTE
        ld bc,1
        call c_declare_entry
        jr cfp_declared
cfp_mismatch:
        ld a,7
        jp c_error_b
cfp_plain:
        call cv_new             ; what the end of its name says
cfp_declared:
        ld (hl),255
        ex de,hl
        ld hl,(cp_proc)
        inc (hl)
        ld hl,(cp_last)         ; the procedure has the first, and each the next
        ld (hl),e
        inc hl
        ld (hl),d
        ld hl,S_SECOND
        add hl,de
        ld (cp_last),hl
        ld a,','
        call c_accept_sym
        jr z,cfp_param
        ld a,')'
        call c_expect_sym
cfp_done:
        xor a
        ld (c_local),a
        ld (c_scope),a
        jp cfp_line
cfp_end:
        ld hl,(c_var_size)
        ld (c_var_start),hl
        ret

; name arguments: a statement that begins with the name of a procedure.
; Each argument is stored in its parameter as it is worked out, and then
; the procedure is called.
; In: HL = the procedure's symbol; the token is its name
c_call_proc:
        ld a,(iy+K_POS)
        ld (c_st_pos),a
        push iy                 ; the name: wanted again at the end
        call c_advance
        inc hl
        inc hl
        ld a,(hl)
        ld (cp_left),a
        ld de,S_FIRST-S_DIMS
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (cp_param),hl
        call c_at_stop
        jr z,ccp_counted
ccp_argument:
        ld hl,cp_left
        ld a,(hl)
        or a
        jr z,ccp_wrong
        dec (hl)
        ld hl,(c_node_base)
        ld (c_node_next),hl
        ld hl,(cp_param)
        push hl
        inc hl
        ld a,(hl)
        dec hl
        cp KIND_STR
        jr z,ccp_string
        call c_mem_of
        jr ccp_value
ccp_string:
        call c_str_of
ccp_value:
        push hl
        call c_expression
        pop de
        call cas_store
        pop hl                  ; each parameter has the next
        ld de,S_SECOND
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld (cp_param),hl
        ld a,','
        call c_accept_sym
        jr z,ccp_argument
ccp_counted:
        ld a,(cp_left)
        or a
        jr nz,ccp_wrong
        call c_check
        pop hl
        call c_retake
        xor a
        ld (c_extra),a
        ld a,(c_st_pos)
        ld b,a
        call c_use_label
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        jp c_call
ccp_wrong:
        ld a,13
        jp c_error_st

; PROC name(parameters): first on its line, and inside nothing. What
; comes down to the procedure goes round it.
st_proc:
        ld a,(c_st_pos)
        ld hl,c_block_count
        or (hl)
        ld a,28
        jp nz,c_error_st
        call c_expect_name
        push bc                 ; where the name is
        xor a
        call csy_lookup
        ld de,S_VALUE
        add hl,de
        ld a,(hl)
        push af                 ; its number
        ld a,'('
        call c_accept_sym
        jr nz,spc_header
spc_skip:                       ; the parameters are known already
        ld a,')'
        call c_accept_sym
        jr z,spc_header
        call c_advance
        jr spc_skip
spc_header:
        call c_new_label
        push hl
        ld a,TK_PROC
        call c_open_block
        pop hl
        ld (ix+B_L1),l
        ld (ix+B_L1+1),h
        ld a,#C3
        call c_jump_inner
        pop af
        pop bc
        push af
        xor a
        ld (c_extra),a
        call c_define_label
        pop af
        ld (c_scope),a
        ret

st_endproc:
        ld a,TK_PROC
        call c_block
        ld a,#C9
        call c_emit
        ld l,(ix+B_L1)
        ld h,(ix+B_L1+1)
        call c_place
        xor a
        ld (c_scope),a
        jp c_close_block

; EVERY n GOSUB name, AFTER n GOSUB name: the frames in HL, the subroutine
; in DE.
st_every:
        ld hl,SB_EVERY
        jr ste_timer
st_after:
        ld hl,SB_AFTER
ste_timer:
        push hl
        call c_expression
        call c_integer_st
        push hl
        ld a,TK_GOSUB
        call c_expect_sym
        call c_label_operand
        ex (sp),hl              ; the frames; and the subroutine is kept
        call c_gen16
        pop hl
        ld a,#11                ; ld de,nn
        call c_emit_op_word
        pop hl
        jp c_call

; LOAD name$, address and SAVE name$, address, length. The numbers are
; worked out first and kept on the stack, so that nothing can be in the
; way of the name: it comes last, in HL.
st_load:
        call sfi_name
        push hl
        call sfi_number
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        pop hl
        call c_gen_string
        ld a,#D1                ; pop de
        call c_emit
        ld hl,SB_LOAD
        jp c_call
st_save:
        call sfi_name
        push hl
        call sfi_number
        push hl
        ld a,','
        call c_expect_sym
        call sfi_number
        ex (sp),hl              ; the address; and the length is kept
        call c_gen16
        ld a,#E5
        call c_emit
        pop hl
        call c_gen16
        ld a,#E5
        call c_emit
        pop hl
        call c_gen_string
        call c_emits
        defb 2,#D1,#C1          ; pop de / pop bc
        ld hl,SB_SAVE
        jp c_call
; The name of a file, and the comma after it. Out: HL = its node
sfi_name:
        call c_expression
        call c_is_string
        ld a,7
        jp nz,c_error_st
        ld a,','
        jp c_expect_sym
; A number as an integer. Out: HL = its node
sfi_number:
        call c_expression
        jp c_integer_st

; LOCAL names, LOCAL BYTE names, LOCAL DIM arrays: variables of the
; procedure's own.
st_local:
        ld a,(c_scope)
        or a
        ld a,28
        jp z,c_error_st
        ld a,1
        ld (c_local),a
        ld a,TK_BYTE
        call c_accept_sym
        jr nz,slo_dim
        call st_byte
        jr slo_done
slo_dim:
        ld a,TK_DIM
        call c_accept_sym
        jr nz,slo_name
        call st_dim
        jr slo_done
slo_name:
        call c_new_name
        call cv_new
        ld a,','
        call c_accept_sym
        jr z,slo_name
slo_done:
        xor a
        ld (c_local),a
        ret
