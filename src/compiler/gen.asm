; SuperBasic CPC compiler - code for expressions: the value in HL
;
; docs/CODEGEN.md says what is written for what. These routines follow
; tools/sbcompiler.py choice for choice.

; c_gen16: code that leaves the value of a tree in HL.
; In: HL = the node. Destroys: AF, BC, DE, HL
c_gen16:
        push ix
        push hl
        pop ix
        call g16
        pop ix
        ret
; In: IX = HL = the node
g16:
        call c_is_simple
        jr nz,g16_truth
        xor a
        jp c_load
g16_truth:
        ld a,(ix+N_TYPE)
        cp N_CMP
        jp z,c_truth
        cp N_UN
        jr nz,g16_byte_call
        call c_is_bool
        jp z,c_truth
g16_byte_call:
        ld a,(ix+N_TYPE)
        cp N_CALL
        jr nz,g16_byte
        ld a,(ix+N_OP)
        cp TK_JOY
        jp z,g_call             ; a byte, but it comes in HL
        cp TK_MAPGET
        jp z,g_call
g16_byte:
        call c_is_byte
        jr nz,g16_mem
        call c_gen8
        call c_emits
        defb 3,#6F,#26,0        ; ld l,a / ld h,0
        ret
g16_mem:
        ld a,(ix+N_TYPE)
        cp N_MEM
        jr nz,g16_un
        NA_HL
        call c_gen16
c_emit_fetch:
        call c_emits
        defb 4,#7E,#23,#66,#6F  ; ld a,(hl) / inc hl / ld h,(hl) / ld l,a
        ret
g16_un:
        cp N_UN
        jr nz,g16_bin
        NA_HL
        call c_gen16
        ld a,(ix+N_OP)
        cp '-'
        jr z,c_negate
        call c_emits
        defb 6,#7C,#2F,#67,#7D,#2F,#6F
        ret
g16_bin:
        cp N_BIN
        jp z,g_bin
        cp N_CALL
        jp z,g_call
        ld a,7
        jp c_error_st

; HL = -HL
c_negate:
        call c_emits
        defb 6,#AF,#95,#6F,#9F,#94,#67
        ret

; c_load: load HL, DE or BC with a simple operand.
; In: A = 0, 1 or 2 for HL, DE, BC; HL = the node
; Destroys: AF, BC, DE, HL
c_load:
        push ix
        push hl
        pop ix
        ld c,a
        ld b,0
        ld a,(ix+N_TYPE)
        cp N_MEM
        jr z,cl_memory
        cp N_CONST
        jr nz,cl_address
        NA_HL
        jr cl_word
cl_address:
        push bc
        call c_address_of
        pop bc
cl_word:
        push hl
        ld hl,cl_immediate
        add hl,bc
        ld a,(hl)
        pop hl
        call c_emit_op_word
        pop ix
        ret
cl_memory:
        NA_HL
        push bc
        call c_address_of
        pop bc
        ld a,c
        or a
        ld a,#2A
        jr z,cl_memory_word
        ld a,#ED
        call c_emit
        ld a,c
        dec a
        ld a,#5B
        jr z,cl_memory_word
        ld a,#4B
cl_memory_word:
        call c_emit_op_word
        ld a,(ix+N_OP)
        cp KIND_BYTE
        jr nz,cl_done
        ld hl,cl_high
        add hl,bc
        ld a,(hl)
        call c_emit
        xor a
        call c_emit
cl_done:
        pop ix
        ret
cl_immediate:   defb #21,#11,#01
cl_high:        defb #26,#16,#06

; A comparison as a value: -1 or 0.
; In: IX = the node
c_truth:
        ld a,(ix+N_TYPE)
        cp N_CMP
        jr nz,ct_long
        ld a,(c_keep_carry)     ; a JR follows: the answer in the carry, not as an overflow
        push af
        ld a,1
        ld (c_keep_carry),a
        call g_cmp
        ld c,a
        pop af
        ld (c_keep_carry),a
        ld a,c
        push af
        call c_emits
        defb 3,#21,0,0          ; ld hl,0: leaves the flags alone
        pop af
        cp F_NEVER
        ret z
        cp F_ALWAYS
        jr z,ct_true
        xor 1                   ; the flag when it is false
        call c_jr_code
        call c_emit
        ld a,1
        call c_emit
ct_true:
        ld a,#2B                ; dec hl
        jp c_emit
ct_long:
        call c_new_label        ; when false; the one after it, when done
        push hl
        call c_new_label
        pop de
        push de
        push ix
        pop hl
        xor a
        call c_gen_cond
        call c_emits
        defb 3,#21,#FF,#FF
        pop hl
        push hl
        inc hl
        ld a,#C3
        call c_jump_inner
        pop hl
        push hl
        call c_place
        call c_emits
        defb 3,#21,0,0
        pop hl
        inc hl
        jp c_place

; c_pair: work out two operands: HL = left, DE = right, or the other way
; round if the operation does not mind.
; In: HL = left, DE = right, A = 1 if it does not mind
c_pair:
        push af
        push de
        push hl
        ex de,hl
        call c_is_simple
        jr nz,cpa_left
        pop hl
        call c_gen16
        pop hl
        pop af
        ld a,1
        jp c_load
cpa_left:
        pop hl
        push hl
        call c_is_simple
        jr nz,cpa_both
        pop bc
        pop hl
        push bc
        call c_gen16
        pop hl
        pop af
        or a
        jr z,cpa_ordered
        ld a,1
        jp c_load
cpa_ordered:
        ld a,#EB                ; ex de,hl
        call c_emit
        xor a
        jp c_load
cpa_both:
        pop hl
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        pop hl
        call c_gen16
        pop af
        or a
        ld a,#D1                ; pop de
        jp nz,c_emit
        call c_emits
        defb 2,#EB,#E1          ; ex de,hl / pop hl
        ret

; c_add_constant: HL = HL + the constant HL.
c_add_constant:
        ld a,h
        or a
        jr nz,cac_negative
        ld a,l
        or a
        ret z
        cp 4
        jr nc,cac_far
        ld b,a
        ld a,#23                ; inc hl
        jp c_emit_times
cac_negative:
        inc a
        jr nz,cac_far
        ld a,l
        cp #FD
        jr c,cac_far
        neg
        ld b,a
        ld a,#2B                ; dec hl
        jp c_emit_times
cac_far:
        ld a,#11                ; ld de,nn / add hl,de
        call c_emit_op_word
        ld a,#19
        jp c_emit

; c_multiply_constant: HL = HL * the constant HL.
c_multiply_constant:
        ld a,h
        or l
        jr nz,cmc_size
        call c_emits
        defb 3,#21,0,0
        ret
cmc_size:
        push hl
        bit 7,h
        jr z,cmc_positive
        xor a
        sub l
        ld l,a
        sbc a,a
        sub h
        ld h,a
cmc_positive:
        ld a,h
        or a
        jr z,cmc_small
        pop hl
        ld a,#11
        call c_emit_op_word
        ld hl,SB_MUL16
        jp c_call
cmc_small:
        ld c,l
        ld a,l
        dec a
        and c
        jr z,cmc_shifts
        call c_emits            ; not a power of two: shift and add
        defb 2,#54,#5D          ; ld d,h / ld e,l
cmc_shifts:
        ld b,8
cmc_top:
        sla c
        jr c,cmc_found
        djnz cmc_top
cmc_found:
        dec b
        jr z,cmc_sign
cmc_bit:
        ld a,#29                ; add hl,hl
        call c_emit
        sla c
        jr nc,cmc_next
        ld a,#19                ; add hl,de
        call c_emit
cmc_next:
        djnz cmc_bit
cmc_sign:
        pop hl
        bit 7,h
        ret z
        jp c_negate

; c_logic_constant: AND, OR, XOR of HL with a constant, a byte at a time.
; In: A = the operation, HL = the constant
c_logic_constant:
        ld d,a
        push hl
        ld e,l
        ld bc,#7D6F             ; ld a,l ... ld l,a
        ld h,#2E                ; ld l,n
        call clc_half
        pop hl
        ld e,h
        ld bc,#7C67
        ld h,#26
clc_half:
        ld a,d
        cp TK_AND
        jr nz,clc_or
        ld a,e
        inc a
        ret z
        dec a
        jr z,clc_set
        ld l,#E6
        jr clc_operate
clc_or:
        cp TK_OR
        jr nz,clc_xor
        ld a,e
        or a
        ret z
        inc a
        jr z,clc_set
        ld l,#F6
        jr clc_operate
clc_xor:
        ld a,e
        or a
        ret z
        inc a
        ld l,#EE
        jr nz,clc_operate
        ld a,b
        call c_emit
        ld a,#2F                ; cpl
        call c_emit
        ld a,c
        jp c_emit
clc_operate:
        ld a,b
        call c_emit
        ld a,l
        call c_emit
        ld a,e
        call c_emit
        ld a,c
        jp c_emit
clc_set:
        ld a,h
        call c_emit
        ld a,e
        jp c_emit

; Z if the right, the left operand of the node IX is a constant: then DE =
; its value. Destroys: AF, HL
gb_right_const:
        NB_HL
        jr gb_const_of
gb_left_const:
        NA_HL
; Z if the node HL is a constant: then DE = its value. Destroys: AF, HL
gb_const_of:
        ld a,(hl)
        cp N_CONST
        ret nz
        inc hl
        inc hl
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ret

; The operands of the node IX, as c_pair leaves them. A = 1 if either way
; round will do.
gb_pair:
        NA_HL
        NB_DE
        jp c_pair

; An operation.
; In: IX = the N_BIN node
g_bin:
        ld a,(ix+N_OP)
        cp '+'
        jr z,gb_add
        cp '-'
        jr z,gb_sub
        cp '*'
        jr z,gb_mul
        cp '/'
        jp z,gb_div
        ld hl,SB_MOD16
        cp TK_MOD
        jp z,GB_ORDERED_CALL
        ld hl,SB_FIXMUL
        cp OP_FMUL
        jp z,GB_EITHER_CALL
        ld hl,SB_FIXDIV
        cp OP_FDIV
        jp z,GB_ORDERED_CALL
        cp TK_SHL
        jp z,gb_shl
        cp TK_SHR
        jp z,gb_shr
        jp gb_logic

gb_add:
        call gb_right_const
        jr nz,gba_left
        push de
        NA_HL
gba_constant:
        call c_gen16
        pop hl
        jp c_add_constant
gba_left:
        call gb_left_const
        jr nz,gba_pair
        push de
        NB_HL
        jr gba_constant
gba_pair:
        ld a,1
        call gb_pair
        ld a,#19                ; add hl,de
        jp c_emit

gb_sub:
        call gb_right_const
        jr nz,gbs_pair
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
        push de
        NA_HL
        jr gba_constant
gbs_pair:
        xor a
        call gb_pair
        call c_emits
        defb 3,#B7,#ED,#52      ; or a / sbc hl,de
        ret

gb_mul:
        call gb_right_const
        jr nz,gbm_left
        push de
        NA_HL
gbm_constant:
        call c_gen16
        pop hl
        jp c_multiply_constant
gbm_left:
        call gb_left_const
        jr nz,gbm_pair
        push de
        NB_HL
        jr gbm_constant
gbm_pair:
        ld hl,SB_MUL16
; Both operands, either way round, and a call of HL.
gb_either_call:
        push hl
        ld a,1
        call gb_pair
        pop hl
        jp c_call
; Both operands, left in HL, and a call of HL.
gb_ordered_call:
        push hl
        xor a
        call gb_pair
        pop hl
        jp c_call

gb_div:
        push ix
        pop hl
        call c_shift_count
        ld hl,SB_DIV16
        jp c,GB_ORDERED_CALL
        push af
        NA_HL
        call c_gen16
        call c_emits
        defb 2,#CB,#7C          ; bit 7,h: a negative number is cut towards zero
        pop af
        push af
        dec a
        jr nz,gbd_far
        call c_emits
        defb 3,#28,1,#23        ; jr z,$+3 / inc hl
        jr gbd_shift
gbd_far:
        call c_emits
        defb 3,#28,4,#11        ; jr z,$+6 / ld de,n-1 / add hl,de
        call gb_right_const
        dec de
        ex de,hl
        call c_emit_word
        ld a,#19
        call c_emit
gbd_shift:
        pop af
; c_shift_right: HL shifted right A times, the sign kept.
c_shift_right:
        or a
        ret z
        ld b,a
csr_once:
        call c_emits
        defb 4,#CB,#2C,#CB,#1D  ; sra h / rr l
        djnz csr_once
        ret

gb_shl:
        call gb_right_const
        ld hl,SB_SHL
        jp nz,GB_ORDERED_CALL
        push de
        NA_HL
        call c_gen16
        pop de
        ld a,e
        and 15
        ret z
        ld b,a
        ld a,#29                ; add hl,hl
        jp c_emit_times

gb_shr:
        call gb_right_const
        ld hl,SB_SHR
        jp nz,GB_ORDERED_CALL
        push de
        NA_HL
        call c_gen16
        pop de
        ld a,e
        and 15
        jr c_shift_right

; AND, OR, XOR.
gb_logic:
        call gb_right_const
        jr nz,gbl_left
        push de
        NA_HL
gbl_constant:
        call c_gen16
        pop hl
        ld a,(ix+N_OP)
        jp c_logic_constant
gbl_left:
        call gb_left_const
        jr nz,gbl_pair
        push de
        NB_HL
        jr gbl_constant
gbl_pair:
        ld a,1
        call gb_pair
        ld a,(ix+N_OP)
        ld b,#A2                ; and d
        cp TK_AND
        jr z,gbl_bytes
        ld b,#B2                ; or d
        cp TK_OR
        jr z,gbl_bytes
        ld b,#AA                ; xor d
gbl_bytes:
        ld a,#7C                ; ld a,h
        call c_emit
        ld a,b
        call c_emit
        call c_emits
        defb 2,#67,#7D          ; ld h,a / ld a,l
        ld a,b
        inc a                   ; ... e
        call c_emit
        ld a,#6F                ; ld l,a
        jp c_emit

; A function that gives a number.
; In: IX = the N_CALL node
g_call:
        ld a,(ix+N_OP)
        ld hl,SB_TIME
        cp TK_TIME
        jp z,c_call
        ld hl,SB_MIN
        cp TK_MIN
        jp z,gb_either_call
        ld hl,SB_MAX
        cp TK_MAX
        jp z,gb_either_call
        ld hl,SB_COLLIDE
        cp TK_COLLIDE
        jp z,gb_either_call
        ld hl,SB_MAPGET
        cp TK_MAPGET
        jp z,gb_ordered_call
        ld hl,SB_BOUND
        cp OP_BOUND
        jp z,gb_ordered_call
        ld hl,SB_ABS
        cp TK_ABS
        jr z,gc_one
        ld hl,SB_SGN
        cp TK_SGN
        jr z,gc_one
        ld hl,SB_RND
        cp TK_RND
        jr z,gc_one
        ld hl,SB_KEY
        cp TK_KEY
        jr z,gc_one
        ld hl,SB_JOY
        cp TK_JOY
        jr z,gc_one
        ld hl,SB_SIN
        cp TK_SIN
        jr z,gc_sine
        ld hl,SB_COS
        cp TK_COS
        jr z,gc_sine
        cp TK_VAL
        jr z,gc_val
        cp TK_DPEEK
        ld a,7
        jp nz,c_error_st
        NA_HL
        call c_gen16
        jp c_emit_fetch
gc_one:
        push hl
        NA_HL
        call c_gen16
        pop hl
        jp c_call
gc_val:
        NA_HL
        call c_gen_string
        ld hl,SB_VAL
        jp c_call
gc_sine:
        call gc_one             ; the sine times 256
        ld a,(ix+N_EXTRA)
        dec a
        ld a,4
        jp z,c_shift_right      ; as fixed point
        NB_HL
        call c_is_simple
        jr nz,gc_scale_long
        ld a,#EB                ; ex de,hl
        call c_emit
        xor a
        call c_load
        jr gc_scale
gc_scale_long:
        ld a,#E5                ; push hl
        call c_emit
        call c_gen16
        ld a,#D1                ; pop de
        call c_emit
gc_scale:
        ld hl,SB_SCALE
        jp c_call

; c_arguments: the arguments of a runtime call, in HL, DE and BC: the
; last three, that is; the first of four or five go to memory.
; In: c_args = the nodes, c_argc = how many (1 to 5)
c_arguments:
        push ix
        ld hl,-14
        add hl,sp
        ld sp,hl
        push hl
        pop ix                  ; 0-9 the nodes, 10 how many, 11 which are
        ex de,hl                ; not simple, 12 the last such, 13 a count
        ld hl,c_args
        ld bc,11
        ldir
        ld (ix+13),0
car_first:
        ld a,(ix+10)
        sub 3
        jr c,car_registers
        jr z,car_registers
        ld b,a
        ld a,(ix+13)
        cp b
        jr nc,car_move
        call car_node
        call c_gen16
        ld a,(ix+13)
        add a,a
        add a,rt_arg0
        ld l,a
        ld h,0
        ld a,#22                ; ld (rt_argN),hl
        call c_emit_op_word
        inc (ix+13)
        jr car_first
car_move:                       ; the last three become the first
        push ix
        pop hl
        ld d,h
        ld e,l
        ld a,b
        add a,a
        add a,l
        ld l,a
        jr nc,car_move_from
        inc h
car_move_from:
        ld bc,6
        ldir
        ld (ix+10),3
car_registers:
        ld (ix+11),0
        ld (ix+12),#FF
        ld (ix+13),0
car_scan:
        ld a,(ix+13)
        cp (ix+10)
        jr nc,car_scanned
        call car_node
        call c_is_simple
        jr z,car_scan_next
        ld a,(ix+13)
        ld (ix+12),a
        call car_bit
        ld a,(ix+11)
        or c
        ld (ix+11),a
car_scan_next:
        inc (ix+13)
        jr car_scan
car_scanned:
        ld a,(ix+12)
        inc a
        jr z,car_simple
        ; All but the last of those that are not simple are worked out
        ; and kept on the stack.
        ld (ix+13),0
car_push:
        ld a,(ix+13)
        cp (ix+12)
        jr nc,car_last
        call car_bit
        and (ix+11)
        jr z,car_push_next
        ld a,(ix+13)
        call car_node
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
car_push_next:
        inc (ix+13)
        jr car_push
car_last:
        ld a,(ix+12)
        call car_node
        call c_gen16
        ld a,(ix+12)
        dec a
        jr nz,car_last_bc
        ld a,#EB                ; ex de,hl
        call c_emit
        jr car_pops
car_last_bc:
        dec a
        jr nz,car_pops
        call c_emits
        defb 2,#44,#4D          ; ld b,h / ld c,l
car_pops:
        ld a,(ix+12)
car_pop:
        or a
        jr z,car_simple
        dec a
        ld (ix+13),a
        call car_bit
        and (ix+11)
        jr z,car_pop_next
        ld a,(ix+13)
        or a
        ld a,#E1                ; pop hl
        jr z,car_pop_emit
        ld a,#D1                ; pop de
car_pop_emit:
        call c_emit
car_pop_next:
        ld a,(ix+13)
        jr car_pop
car_simple:
        ld (ix+13),0
car_load:
        ld a,(ix+13)
        cp (ix+10)
        jr nc,car_done
        call car_node
        call c_is_simple
        jr nz,car_load_next
        ld a,(ix+13)
        call c_load
car_load_next:
        inc (ix+13)
        jr car_load
car_done:
        ld hl,14
        add hl,sp
        ld sp,hl
        pop ix
        ret
; HL = the node of argument A.
car_node:
        add a,a
        push ix
        pop hl
        add a,l
        ld l,a
        jr nc,car_node_at
        inc h
car_node_at:
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret
; C = A = the bit of argument (ix+13).
car_bit:
        ld a,(ix+13)
        ld c,1
        or a
        jr z,car_bit_done
        ld c,2
        dec a
        jr z,car_bit_done
        ld c,4
car_bit_done:
        ld a,c
        ret
