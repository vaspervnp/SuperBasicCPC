; SuperBasic CPC compiler - expressions: tokens -> a tree
;
; What is known now is worked out now: an operation on two constants is a
; constant, an address and a constant an address. Fixed point and integers
; are sorted out here as well, so the code that is written later only
; sees the operations it has to do.

; c_expression: Out: HL = the tree.
; Destroys: AF, BC, DE
c_expression:
        ld a,(c_depth)
        inc a
        ld (c_depth),a
        cp MAX_DEPTH+1
        ld a,27
        jp nc,c_fail
        xor a
        call c_binary
        ld a,(c_depth)
        dec a
        ld (c_depth),a
        ret

; The operators and the level of each: 0 is the loosest. The ones met
; most come first, and before them what most often ends an operand and
; is no operator.
c_op_levels:
        defb ',',#FE,')',#FE,':',#FE
        defb '+',6,'-',6,'=',4,'*',8,'<',4,'>',4,'/',8
        defb TK_AND,2,TK_OR,1,TK_NE,4,TK_LE,4,TK_GE,4
        defb TK_MOD,7,TK_SHL,5,TK_SHR,5,TK_XOR,0,0
LEVELS          equ 9
LEVEL_NOT       equ 3

; c_binary: the operations of level A and tighter.
; Out: HL = the tree
c_binary:
        push af                 ; the level asked for
        cp LEVEL_NOT+1
        jr nc,cb_first
        call cb_not             ; NOTs, and what they are done to: all that binds tighter
        jr cb_more
cb_first:
        call c_unary
; An operator of that level or a tighter one takes what was read as its
; left side, and as its right side all that binds tighter than itself.
; (Each level is not gone through for each operand: that took a fifth of
; the compiler's time.)
cb_more:
        ld a,(iy+K_KIND)
        cp K_SYM
        jr nz,cb_done
        ld a,(iy+K_VALUE+1)
        cp #FF
        call z,clo_find         ; its level: found once, kept with the token
        cp #FE
        jr z,cb_done            ; no operator
        pop bc
        push bc                 ; B = the level asked for
        cp b
        jr c,cb_done            ; looser: it belongs to whoever asked
        ld c,(iy+K_VALUE)
        ld b,(iy+K_POS)
        call c_advance
        push hl
        push bc
        inc a
        call c_binary
        pop bc
        pop de
        call c_make_bin
        jr cb_more
cb_done:
        pop af
        ret

; NOT, any number of them: the innermost is done first.
cb_not:
        ld b,0
cbn_count:
        ld a,TK_NOT
        call c_at_sym
        jr nz,cbn_operand
        ld c,(iy+K_POS)
        call c_advance
        inc b
        jr cbn_count
cbn_operand:
        push bc
        ld a,LEVEL_NOT+1
        call c_binary
        pop bc
        ld a,TK_NOT
; Do the operation A, B times, on HL. C = where the last of them is.
cb_apply:
        inc b
cba_next:
        dec b
        ret z
        push bc
        push af
        ld b,c
        call c_make_un
        pop af
        pop bc
        jr cba_next

; A minus sign, any number of them, and what they stand before.
c_unary:
        ld b,0
cu_count:
        ld a,'-'
        call c_at_sym
        jr nz,cu_operand
        ld c,(iy+K_POS)
        call c_advance
        inc b
        jr cu_count
cu_operand:
        push bc
        call c_primary
        pop bc
        ld a,'-'
        jr cb_apply

; The level of the symbol at IY as an operator, or #FE: looked up, and
; kept with the token.
; Out: A = it
; Destroys: F, C
clo_find:
        push hl
        ld c,(iy+K_VALUE)
        ld hl,c_op_levels
clo_look:
        ld a,(hl)
        inc hl
        or a
        jr z,clo_none
        cp c
        ld a,(hl)
        inc hl
        jr nz,clo_look
        jr clo_found
clo_none:
        ld a,#FE                ; no operator
clo_found:
        ld (iy+K_VALUE+1),a
        pop hl
        ret

; A number, a string, brackets, the address of a label, a function, a
; name.
c_primary:
        ld a,(iy+K_KIND)
        ld b,(iy+K_POS)
        cp K_NUM
        jr nz,cpr_fix
        xor a
cpr_number:
        ld l,(iy+K_VALUE)
        ld h,(iy+K_VALUE+1)
        call c_advance
        jp c_new_const
cpr_fix:
        cp K_FIX
        jr nz,cpr_string
        ld a,1
        jr cpr_number
cpr_string:
        cp K_STR
        jr nz,cpr_name
        ld a,N_STRLIT
        call c_new
        ld e,(iy+K_VALUE)
        ld d,(iy+K_VALUE+1)
        call nd_set_a
        jp c_advance
cpr_name:
        cp K_NAME
        jp z,c_parse_name
        cp K_SYM
        jp nz,c_syntax
        ld a,(iy+K_VALUE)
        cp '('
        jr nz,cpr_label
        call c_advance
        call c_expression
        ld a,')'
        jp c_expect_sym
cpr_label:
        cp '@'
        jr nz,cpr_function
        call c_advance
        ld a,(iy+K_KIND)
        cp K_NAME
        jr nz,cpr_label_name
        ld a,(iy+K_SIZE+K_KIND)
        cp K_SYM
        jr nz,cpr_label_name
        ld a,(iy+K_SIZE+K_VALUE)
        cp '('
        jr nz,cpr_label_name
        ; @name(i): where an element of an array is.
        ld b,(iy+K_POS)
        push bc
        call c_parse_name
        pop bc
        ld a,(hl)
        cp N_MEM
        jr nz,cpr_string_at
        call nd_a
        ex de,hl
        ret
cpr_string_at:
        cp N_STRVAR
        ld a,11
        jp nz,c_error_b
        call nd_b
        ex de,hl
        ret
cpr_label_name:
        call c_label_name
        call c_use_label
        ex de,hl
        ld a,N_ADDR
        call c_new              ; N_OP is 0: a label
        jp nd_set_a
cpr_function:
        ld c,a
        call c_function_limits
        jp nc,c_parse_function
        ld a,c
        call c_is_later
        ld a,25
        jp z,c_fail
        jp c_syntax

; The functions: the token, the fewest arguments, the most.
c_functions:
        defb TK_ABS,1,1, TK_SGN,1,1, TK_MIN,2,2, TK_MAX,2,2, TK_RND,1,1, TK_TIME,0,0
        defb TK_PEEK,1,1, TK_DPEEK,1,1, TK_LEN,1,1, TK_ASC,1,1
        defb TK_CHR_S,1,1, TK_STR_S,1,1, TK_HEX_S,1,2, TK_INKEY_S,0,0
        defb TK_INT,1,1, TK_SIN,1,2, TK_COS,1,2, TK_KEY,1,1, TK_JOY,1,1
        defb TK_COLLIDE,2,2, TK_MAPGET,2,2
        defb TK_VAL,1,1, TK_LEFT_S,2,2, TK_RIGHT_S,2,2, TK_MID_S,2,3
        defb 0

; Carry if C is not a function; else D = its fewest arguments, E = its
; most. Destroys: AF, HL
c_function_limits:
        ld hl,c_functions
cfl_next:
        ld a,(hl)
        or a
        scf
        ret z
        cp c
        jr z,cfl_found
        inc hl
        inc hl
        inc hl
        jr cfl_next
cfl_found:
        inc hl
        ld d,(hl)
        inc hl
        ld e,(hl)
        or a
        ret

; Z if the token A is of a part of the language this compiler does not
; have yet. Destroys: F
        assert TK_MUSIC-TK_ENV==11
        assert TK_MID_S-TK_CHR_S==6     ; c_is_string (nodes.asm) counts on it
c_is_later:
        cp TK_INCLUDE           ; which is taken before the lines are compiled: not here
        ret

; A function and its arguments.
; In: C = the function, B = where it is, D, E = its fewest and most
;     arguments; the token is still the function
c_parse_function:
        call c_advance
        push bc
        ld b,0
        ld a,e
        or a
        jr z,cpf_counted
        ld a,'('
        call c_accept_sym
        jr nz,cpf_counted
cpf_argument:
        push de
        push bc
        call c_expression
        pop bc
        pop de
        push hl
        inc b
        ld a,','
        call c_accept_sym
        jr z,cpf_argument
        ld a,')'
        call c_expect_sym
cpf_counted:
        ld a,b
        cp d
        jp c,CPF_WRONG
        ld a,e
        cp b
        jp c,CPF_WRONG
        ld hl,0
        ld (pf_third),hl
        ld d,h
        ld e,l
        ld a,b
        or a
        jr z,cpf_have
        dec a
        jr z,cpf_one
        dec a
        jr z,cpf_two
        pop hl
        ld (pf_third),hl
cpf_two:
        pop de
cpf_one:
        pop hl
cpf_have:
        ld a,b
        pop bc
        ld (pf_count),a
        ld (mb_left),hl
        ld (mb_right),de
        ld a,c
        ld (mb_op),a
        ld a,b
        ld (mb_pos),a
        ; A string where a number is wanted, or the other way.
        ld a,(pf_count)
        or a
        jr z,cpf_typed
        call c_is_string
        ld b,0
        jr nz,cpf_first
        inc b
cpf_first:
        ld a,c                  ; these want a string first
        assert TK_ASC-TK_LEN==1
        assert TK_VAL-TK_LEN==2
        cp TK_LEN
        jr c,cpf_number
        cp TK_VAL+1
        jr c,cpf_wants
        cp TK_LEFT_S
        jr c,cpf_number
        cp TK_MID_S+1
        jr c,cpf_wants
cpf_number:
        inc b
cpf_wants:
        dec b
        jp nz,cmb_mismatch
        ld a,(pf_count)
        dec a
        jr z,cpf_typed
        ex de,hl
        call c_is_string
        jp z,cmb_mismatch
        ld hl,(pf_third)
        ld a,h
        or l
        jr z,cpf_typed
        call c_is_string
        jp z,cmb_mismatch
cpf_typed:
        ld a,(mb_op)
        cp TK_INT
        jr nz,cpf_not_int
        ld hl,(mb_left)
        jp c_to_int
cpf_not_int:
        cp TK_ABS
        jp z,cpf_size
        cp TK_MIN
        jp z,cpf_size
        cp TK_MAX
        jp z,cpf_size
        cp TK_SGN
        jp z,cpf_sgn
        cp TK_SIN
        jp z,cpf_sine
        cp TK_COS
        jp z,cpf_sine
        cp TK_LEN
        jp z,CPF_CALL
        cp TK_ASC
        jp z,CPF_CALL
        cp TK_STR_S
        jp z,CPF_CALL
        cp TK_VAL
        jp z,cpf_call
        assert TK_MID_S-TK_LEFT_S==2
        cp TK_LEFT_S
        jr c,cpf_integers
        cp TK_MID_S+1
        jp c,cpf_slice
cpf_integers:
        ; The rest take integers.
        ld hl,(mb_left)
        ld a,h
        or l
        call nz,c_to_int
        ld (mb_left),hl
        ld hl,(mb_right)
        ld a,h
        or l
        call nz,c_to_int
        ld (mb_right),hl
; Out: HL = the N_CALL node
cpf_call:
        ld a,N_CALL
        call c_new
        ld de,(mb_left)
        call nd_set_a
        ld de,(mb_right)
        call nd_set_b
        inc hl
        inc hl
        ld a,(mb_op)
        ld (hl),a
        dec hl
        dec hl
        push hl
        ld de,N_EXTRA
        add hl,de
        ld a,(pf_count)
        ld (hl),a
        pop hl
        ret
; LEFT$, RIGHT$, MID$. They give their string in a buffer of their own,
; and what says how much of it must not want that buffer, nor the one
; strings are joined in.
cpf_slice:
        ld hl,(mb_right)
        call c_uses_buffers
        jr z,cpf_complex
        ld hl,(pf_third)
        ld a,h
        or l
        jr z,cpf_slice_make
        call c_uses_buffers
        jr z,cpf_complex
cpf_slice_make:
        ld hl,(mb_right)
        call c_to_int
        ld (mb_right),hl
        ld a,2
        ld (pf_count),a
        call cpf_call
        ex de,hl
        ld hl,(pf_third)
        ld a,h
        or l
        ex de,hl
        ret z
        ; MID$ with a length: what is left from a place on, and of that
        ; the first so many.
        ld (mb_left),hl
        ex de,hl
        call c_to_int
        ld (mb_right),hl
        ld a,TK_LEFT_S
        ld (mb_op),a
        jp cpf_call
cpf_complex:
        ld a,24
        jp cmb_error

cpf_wrong:
        ld a,b                  ; the arguments are in the way of the place
        or a
        jr z,cpf_wrong_at
cpf_wrong_drop:
        pop hl
        djnz cpf_wrong_drop
cpf_wrong_at:
        pop bc
        ld a,13
        jp c_error_b

; ABS, MIN, MAX: of fixed point, fixed point; of constants, a constant.
cpf_size:
        ld hl,(mb_left)
        inc hl
        ld b,(hl)
        ld hl,(mb_right)
        ld a,h
        or l
        ld a,b
        jr z,cpfs_fixed
        inc hl
        or (hl)
cpfs_fixed:
        ld (pf_fixed),a
        or a
        jr z,cpfs_typed
        ld hl,(mb_left)
        call cmb_to_fixed
        ld (mb_left),hl
        ld hl,(mb_right)
        ld a,h
        or l
        jr z,cpfs_typed
        call cmb_to_fixed
        ld (mb_right),hl
cpfs_typed:
        ld hl,(mb_left)
        ld a,(hl)
        cp N_CONST
        jr nz,cpfs_call
        ld hl,(mb_right)
        ld a,h
        or l
        jr z,cpfs_const
        ld a,(hl)
        cp N_CONST
        jr nz,cpfs_call
cpfs_const:
        ld hl,(mb_left)
        call nd_a
        ex de,hl
        ld a,(mb_op)
        cp TK_ABS
        jr nz,cpfs_two
        call SB_ABS
        jr cpfs_value
cpfs_two:
        push hl
        ld hl,(mb_right)
        call nd_a
        pop hl
        cp TK_MIN
        jr nz,cpfs_max
        call SB_MIN
        jr cpfs_value
cpfs_max:
        call SB_MAX
cpfs_value:
        ld a,(pf_fixed)
        jp c_new_const
cpfs_call:
        call cpf_call
        ld a,(pf_fixed)
        inc hl
        ld (hl),a
        dec hl
        ret

; SGN of a constant is a constant.
cpf_sgn:
        ld hl,(mb_left)
        ld a,(hl)
        cp N_CONST
        jp nz,CPF_CALL
        call nd_a
        ex de,hl
        call SB_SGN
        xor a
        jp c_new_const

; SIN, COS: of an angle, and fixed point; with a second argument, that
; many times the sine, and as the second argument is.
cpf_sine:
        ld hl,(mb_left)
        call c_to_int
        ld (mb_left),hl
        call cpf_call
        ld a,(pf_count)
        dec a
        ld a,1
        jr z,cpfn_fixed
        push hl
        ld hl,(mb_right)
        inc hl
        ld a,(hl)
        pop hl
cpfn_fixed:
        inc hl
        ld (hl),a
        dec hl
        ret

; c_to_int: a fixed-point value as an integer: its whole part, rounded
; down.
; In: HL = the node. Out: HL. Destroys: AF, DE
c_to_int:
        inc hl
        ld a,(hl)
        dec hl
        or a
        ret z
        ld a,(hl)
        cp N_CONST
        jr nz,cti_node
        call nd_a
        ld a,4
cti_shift:
        sra d
        rr e
        dec a
        jr nz,cti_shift
        call nd_set_a
        inc hl
        ld (hl),0
        dec hl
        ret
cti_node:
        push hl
        ld hl,4
        xor a
        call c_new_const
        ex de,hl
        ld a,N_BIN
        call c_new
        call nd_set_b
        pop de
        call nd_set_a
        inc hl
        inc hl
        ld (hl),TK_SHR
        dec hl
        dec hl
        ret

; c_to_fixed: an integer as fixed point.
; In: HL = the node, B = the place for an error. Out: HL
; Destroys: AF, DE
c_to_fixed:
        inc hl
        ld a,(hl)
        dec hl
        or a
        ret nz
        ld a,(hl)
        cp N_CONST
        jr nz,ctf_node
        call nd_a
        push hl
        ld hl,2048
        add hl,de
        ld a,h
        and #F0
        pop hl
        ld a,8
        jp nz,c_error_b         ; not from -2048 to 2047
        ex de,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ex de,hl
        call nd_set_a
        inc hl
        ld (hl),1
        dec hl
        ret
ctf_node:
        push hl
        ld hl,16
        xor a
        call c_new_const
        ex de,hl
        ld a,N_BIN
        call c_new
        call nd_set_b
        pop de
        call nd_set_a
        inc hl
        ld (hl),1
        inc hl
        ld (hl),'*'
        dec hl
        dec hl
        ret

; c_integer_st, c_number_st: the node HL must be a number; c_integer_st
; gives a fixed-point one as an integer. An error is at the statement.
; Destroys: AF, B, DE
c_integer_st:
        call c_number_st
        jp C_TO_INT
c_number_st:
        ld a,(c_st_pos)
        ld b,a
; In: B = the place for an error
c_number_b:
        call c_is_string
        ret nz
        ld a,7
; c_error_b: error A at the place B.
c_error_b:
        ld c,b
        jp c_error_at

; A name: a constant, a variable or an element of an array.
; The token is the name.
c_parse_name:
        call c_take_name
        ld b,(iy+K_POS)
        call c_advance
; In: c_name, B = where it is
c_parse_named:
        push bc
        call c_variable
        pop bc
        push hl
        inc hl
        ld c,(hl)               ; its kind
        inc hl
        ld e,(hl)               ; its dimensions
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a                  ; its value
        ld a,c
        or a
        jr nz,cpn_variable
        pop af                  ; a constant
        ld a,e
        jp c_new_const
cpn_variable:
        pop hl
        ld a,c
        cp KIND_PROC            ; a procedure has no value
        ld a,7
        jp z,c_error_b
        ld a,'('
        call c_at_sym
        jr nz,cpn_plain
        ld a,e
        or a
        ld a,11
        jp z,C_ERROR_B
        jr c_parse_element
cpn_plain:
        ld a,e
        or a
        ld a,12
        jp nz,C_ERROR_B
        ld a,c
        cp KIND_STR
        jr nz,c_mem_of
; c_str_of: the node of the string variable whose symbol is HL.
; Out: HL = the node. Destroys: AF, DE
c_str_of:
        call c_addr_node
; c_str_at: a string in memory.
; In: DE = the node of its address, HL = its symbol
c_str_at:
        push de
        ex de,hl
        ld a,N_STRVAR
        call c_new
        call nd_set_a
        pop de
        jp nd_set_b

; DE = a node for the address of the variable whose symbol is HL.
; Destroys: AF
c_addr_node:
        push hl
        ex de,hl
        ld a,N_ADDR
        call c_new
        call nd_set_a
        inc hl
        inc hl
        ld (hl),A_VAR
        dec hl
        dec hl
        ex de,hl
        pop hl
        ret

; c_mem_of: the node of the variable whose symbol is HL.
; Out: HL = the node. Destroys: AF, C, DE
c_mem_of:
        call c_addr_node
; c_mem_at: a number in memory.
; In: DE = the node of its address, HL = its symbol
c_mem_at:
        push hl
        inc hl
        ld c,(hl)
        ld a,N_MEM
        call c_new
        call nd_set_a
        pop de
        call nd_set_b
        inc hl
        ld a,c
        cp KIND_FIX
        jr nz,cma_kind
        ld (hl),1
cma_kind:
        inc hl
        ld (hl),c
        dec hl
        dec hl
        ret

; An element of an array: its address is the array's and what the
; subscripts come to.
; In: HL = the symbol, B = where the name is; the token is the bracket
c_parse_element:
        call c_advance
        push hl
        push bc
        ld c,0
cpe_subscript:
        push bc
        call c_expression
        pop bc
        call c_number_b
        call c_to_int
        push hl
        inc c
        ld a,','
        call c_accept_sym
        jr z,cpe_subscript
        ld a,')'
        call c_expect_sym
        ld a,c
        cp 3
        ld a,12
        jp nc,C_ERROR_B
        ld de,0
        ld a,c
        dec a
        jr z,cpe_one
        pop de
cpe_one:
        pop hl
        ld (pe_first),hl
        ld (pe_second),de
        ld a,c
        pop bc
        ld c,a
        ld a,b
        ld (pe_pos),a
        pop hl
        ld (pe_symbol),hl
        inc hl
        inc hl
        ld a,(hl)
        cp c
        ld a,12
        jp nz,c_error_b
        ld a,(c_debug)
        or a
        jr z,cpe_bounded
        ; For the editor: a subscript worked out as the program runs is
        ; checked against its dimension.
        push bc
        inc hl
        inc hl
        inc hl                  ; the first dimension
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        ld hl,(pe_first)
        call cpe_bound
        ld (pe_first),hl
        pop hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld hl,(pe_second)
        ld a,h
        or l
        call nz,cpe_bound
        ld (pe_second),hl
        pop bc
cpe_bounded:
        dec c
        jr z,cpe_index
        ; Two subscripts: the first runs fastest.
        ld hl,(pe_symbol)
        ld de,S_FIRST
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        inc hl
        xor a
        call c_new_const
        ld de,(pe_second)
        ld c,'*'
        call cpe_make
        ex de,hl
        ld hl,(pe_first)
        ld c,'+'
        call cpe_make
        ld (pe_first),hl
cpe_index:
        ld hl,(pe_symbol)
        inc hl
        ld a,(hl)
        cp KIND_BYTE
        jr z,cpe_address
        ld hl,2
        cp KIND_STR
        jr nz,cpe_size
        ld hl,(pe_symbol)       ; a string: its capacity and one
        ld de,S_SECOND
        add hl,de
        ld l,(hl)
        ld h,0
        inc hl
cpe_size:
        xor a
        call c_new_const
        ld de,(pe_first)
        ld c,'*'
        call cpe_make
        ld (pe_first),hl
cpe_address:
        ld a,N_ADDR
        call c_new
        ld de,(pe_symbol)
        call nd_set_a
        inc hl
        inc hl
        ld (hl),A_VAR
        dec hl
        dec hl
        ld de,(pe_first)
        ld c,'+'
        call cpe_make
        ex de,hl
        ld hl,(pe_symbol)
        inc hl
        ld a,(hl)
        dec hl
        cp KIND_STR
        jp z,c_str_at
        jp c_mem_at
; HL = the subscript HL, kept from 0 to DE if it is not a constant.
cpe_bound:
        ld a,(hl)
        cp N_CONST
        ret z
        push hl
        ex de,hl
        inc hl
        xor a
        call c_new_const
        ex de,hl
        ld a,N_CALL
        call c_new
        call nd_set_b
        pop de
        call nd_set_a
        inc hl
        inc hl
        ld (hl),OP_BOUND
        dec hl
        dec hl
        push hl
        ld de,N_EXTRA
        add hl,de
        ld (hl),2
        pop hl
        ret
cpe_make:
        ld a,(pe_pos)
        ld b,a
; c_make_bin: an operation on two trees.
; In: C = the operation, B = where it is, DE = left, HL = right
; Out: HL = the tree
; Destroys: AF, BC, DE
c_make_bin:
        ld (mb_right),hl
        ld (mb_left),de
        ld a,c
        ld (mb_op),a
        ld a,b
        ld (mb_pos),a
        xor a
        ld (mb_fixed),a
        call c_is_string
        jr z,cmb_strings
        ex de,hl
        call c_is_string
        jr nz,cmb_numbers
cmb_strings:
        ld hl,(mb_left)
        call c_is_string
        jp nz,cmb_mismatch
        ld hl,(mb_right)
        call c_is_string
        jp nz,cmb_mismatch
        ld a,(mb_op)
        cp '+'
        jr nz,cmb_string_cmp
        ; Joined: one more part of what is joined already, or two parts.
        ld hl,(mb_right)
        call c_has_concat
        ld a,24
        jp z,cmb_error
        ld a,N_PART
        call c_new
        ld de,(mb_right)
        call nd_set_a
        ld (mb_right),hl
        ld hl,(mb_left)
        ld a,(hl)
        cp N_CONCAT
        jr z,cmb_append
        ld a,N_PART
        call c_new
        ld de,(mb_left)
        call nd_set_a
        ex de,hl
        ld a,N_CONCAT
        call c_new
        call nd_set_a
        call nd_set_b
cmb_append:
        call nd_b               ; the last part so far
        push hl
        ex de,hl
        ld de,(mb_right)
        call nd_set_b
        pop hl
        jp nd_set_b
cmb_string_cmp:
        ld c,a
        call c_is_relation
        jp nz,cmb_mismatch
        jp cmb_cmp

cmb_numbers:
        ld hl,(mb_left)
        inc hl
        ld a,(hl)
        ld hl,(mb_right)
        inc hl
        or (hl)
        jr z,cmb_typed
        ; Fixed point with an integer: the integer is made fixed point,
        ; except where multiplying or dividing by it is all that is wanted.
        ld a,(mb_op)
        ld c,a
        cp '+'
        jr z,cmb_both
        cp '-'
        jr z,cmb_both
        call c_is_relation
        jr z,cmb_both
        ld a,c
        cp '*'
        jr nz,cmb_divide
        ld hl,(mb_left)
        inc hl
        ld a,(hl)
        ld hl,(mb_right)
        inc hl
        and (hl)
        jr z,cmb_fixed
        ld a,OP_FMUL
        ld (mb_op),a
        jr cmb_fixed
cmb_divide:
        cp '/'
        jp nz,cmb_mismatch
        ld hl,(mb_right)
        inc hl
        ld a,(hl)
        or a
        jr z,cmb_fixed
        ld hl,(mb_left)
        call cmb_to_fixed
        ld (mb_left),hl
        ld a,OP_FDIV
        ld (mb_op),a
        jr cmb_fixed
cmb_both:
        ld hl,(mb_left)
        call cmb_to_fixed
        ld (mb_left),hl
        ld hl,(mb_right)
        call cmb_to_fixed
        ld (mb_right),hl
cmb_fixed:
        ld a,(mb_op)
        ld c,a
        call c_is_relation
        jr z,cmb_typed
        ld a,1
        ld (mb_fixed),a
cmb_typed:
        ; Two constants: their value.
        ld hl,(mb_left)
        ld a,(hl)
        cp N_CONST
        jr nz,cmb_address
        ld hl,(mb_right)
        ld a,(hl)
        cp N_CONST
        jr nz,cmb_address
        call nd_a
        push de
        ld hl,(mb_left)
        call nd_a
        ex de,hl
        pop de
        ld a,(mb_op)
        ld c,a
        call c_fold
        ld a,19
        jp c,CMB_ERROR
        ld a,(mb_fixed)
        jp c_new_const
cmb_address:
        ; An address and a constant: an address.
        ld a,(mb_fixed)
        or a
        jr nz,cmb_relation
        ld a,(mb_op)
        cp '+'
        jr z,cmb_address_left
        cp '-'
        jr nz,cmb_relation
cmb_address_left:
        ld hl,(mb_left)
        ld a,(hl)
        cp N_ADDR
        jr nz,cmb_address_right
        ld hl,(mb_right)
        ld a,(hl)
        cp N_CONST
        jr nz,cmb_address_right
        call nd_a
        ld a,(mb_op)
        cp '-'
        jr nz,cmb_address_add
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
cmb_address_add:
        ld hl,(mb_left)
cmb_address_set:                ; the offset of the address HL grows by DE
        ld b,d
        ld c,e
        call nd_b
        ex de,hl
        add hl,bc
        ex de,hl
        jp nd_set_b
cmb_address_right:
        ld a,(mb_op)
        cp '+'
        jr nz,cmb_relation
        ld hl,(mb_right)
        ld a,(hl)
        cp N_ADDR
        jr nz,cmb_relation
        ld hl,(mb_left)
        ld a,(hl)
        cp N_CONST
        jr nz,cmb_relation
        call nd_a
        ld hl,(mb_right)
        jr cmb_address_set
cmb_relation:
        ld a,(mb_op)
        ld c,a
        call c_is_relation
        jr nz,cmb_node
cmb_cmp:
        ld a,N_CMP
        jr cmb_make
cmb_node:
        ld a,N_BIN
cmb_make:
        call c_new
        ld de,(mb_left)
        call nd_set_a
        ld de,(mb_right)
        call nd_set_b
        inc hl
        ld a,(mb_fixed)
        ld (hl),a
        inc hl
        ld a,(mb_op)
        ld (hl),a
        dec hl
        dec hl
        ret
cmb_to_fixed:
        ld a,(mb_pos)
        ld b,a
        jp c_to_fixed
cmb_mismatch:
        ld a,7
cmb_error:
        ld hl,mb_pos
        ld c,(hl)
        jp c_error_at

; c_make_un: minus or NOT of a tree.
; In: A = '-' or TK_NOT, B = where it is, HL = the operand
; Out: HL = the tree
; Destroys: AF, BC, DE
c_make_un:
        ld c,a
        call c_number_b
        ld a,c
        cp TK_NOT
        jr nz,cmu_typed
        inc hl
        ld a,(hl)
        dec hl
        or a
        ld a,7
        jp nz,c_error_b
cmu_typed:
        ld a,(hl)
        cp N_CONST
        jr nz,cmu_node
        call nd_a
        ld a,c
        cp TK_NOT
        jr z,cmu_not
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
        jp nd_set_a
cmu_not:
        ld a,e
        cpl
        ld e,a
        ld a,d
        cpl
        ld d,a
        jp nd_set_a
cmu_node:
        push hl
        inc hl
        ld b,(hl)
        ld a,N_UN
        call c_new
        inc hl
        ld (hl),b
        inc hl
        ld (hl),c
        dec hl
        dec hl
        pop de
        jp nd_set_a

; c_constant: an expression that must be known now. Its nodes are given
; back.
; In: A = what else may be: bit 0 an address, bit 1 fixed point
; Out: HL = its value
; Destroys: AF, BC, DE
c_constant:
        ld c,a
        ld b,(iy+K_POS)
        ld hl,(c_node_next)
        push hl
        push bc
        call c_expression
        pop bc
        ld a,(hl)
        cp N_CONST
        jr nz,cco_address
        inc hl
        ld a,(hl)
        dec hl
        or a
        jr z,cco_value
        bit 1,c
        ld a,7
        jp z,c_error_b
cco_value:
        call nd_a
        ex de,hl
cco_done:
        pop de
        ld (c_node_next),de
        ret
cco_address:
        cp N_ADDR
        jr nz,cco_not
        bit 0,c
        jr z,cco_not
        call c_address_of
        jr cco_done
cco_not:
        ld a,9
        jp c_error_b
