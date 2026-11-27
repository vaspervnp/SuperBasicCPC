; SuperBasic CPC compiler - the nodes of the trees, and what can be asked
; of them
;
; A question about a node is answered with Z for yes.

; c_new: a new node.
; In: A = its type. Out: HL = the node, all else in it zero.
; Destroys: AF
c_new:
        push de
        push bc
        ld b,a
        ld hl,(c_node_next)
        ld de,(c_node_end)
        or a
        sbc hl,de
        jr nc,cn_full
        add hl,de
        ld (hl),b
        ld d,h
        ld e,l
        ld b,NODE_SIZE-1
        xor a
cn_zero:
        inc hl
        ld (hl),a
        djnz cn_zero
        inc hl
        ld (c_node_next),hl
        ex de,hl
        pop bc
        pop de
        ret
cn_full:
        ld a,27
        jp c_error_st

; c_new_const: a constant.
; In: HL = its value, A = 1 if it is fixed point. Out: HL = the node
; Destroys: AF
c_new_const:
        push de
        ex de,hl
        push af
        ld a,N_CONST
        call c_new
        pop af
        inc hl
        ld (hl),a
        dec hl
        call nd_set_a
        pop de
        ret

; nd_a, nd_b: DE = the word at N_A, at N_B of the node HL.
; Destroys: nothing else (the flags too are kept)
nd_a:
        push hl
        inc hl
        inc hl
        inc hl
        jr nd_get
nd_b:
        push hl
        inc hl
        inc hl
        inc hl
        inc hl
        inc hl
nd_get:
        ld e,(hl)
        inc hl
        ld d,(hl)
        pop hl
        ret

; nd_set_a, nd_set_b: the word at N_A, at N_B of the node HL is DE.
; Destroys: nothing
nd_set_a:
        push hl
        inc hl
        inc hl
        inc hl
        jr nd_set
nd_set_b:
        push hl
        inc hl
        inc hl
        inc hl
        inc hl
        inc hl
nd_set:
        ld (hl),e
        inc hl
        ld (hl),d
        pop hl
        ret

; A = the byte at N_OP of the node HL. Destroys: nothing else
nd_op:
        inc hl
        inc hl
        ld a,(hl)
        dec hl
        dec hl
        ret

; Z if the node HL is a string. Destroys: AF
c_is_string:
        ld a,(hl)
        cp N_STRLIT
        ret z
        cp N_STRVAR
        ret z
        cp N_CONCAT
        ret z
        cp N_CALL
        ret nz
        call nd_op
        cp TK_CHR_S
        ret c
        cp TK_MID_S+1
        jr nc,cis_number
        cp a                    ; Z
        ret
cis_number:
        or a
        ret

; Z if a register can be loaded with the node HL in one step.
; Destroys: AF
c_is_simple:
        ld a,(hl)
        cp N_CONST
        ret z
        cp N_ADDR
        ret z
; Z if the node HL is a number in memory at an address known now.
; Destroys: AF
c_is_direct:
        ld a,(hl)
        cp N_MEM
        ret nz
        push hl
        push de
        call nd_a
        ld a,(de)
        pop de
        pop hl
        cp N_ADDR
        ret

; Z if A can be loaded with the node HL in one step. Destroys: AF
c_is_simple8:
        ld a,(hl)
        cp N_CONST
        ret z
        jr c_is_direct

; Z if the value of the node HL is known to be from 0 to 255.
; Destroys: AF
c_is_byte:
        push bc
        push de
        push hl
        call cib
        pop hl
        pop de
        pop bc
        ret
cib:
        ld a,(hl)
        cp N_CONST
        jr nz,cib_mem
        inc hl
        ld a,(hl)               ; not fixed point,
        inc hl
        inc hl
        inc hl
        or (hl)                 ; and nothing in its high byte
        ret
cib_mem:
        cp N_MEM
        jr nz,cib_call
        call nd_op
        cp KIND_BYTE
        ret
cib_call:
        cp N_CALL
        jr nz,cib_bin
        call nd_op
        cp TK_PEEK
        ret z
        cp TK_LEN
        ret z
        cp TK_ASC
        ret z
        cp TK_JOY
        ret z
        cp TK_MAPGET
        ret
cib_bin:
        cp N_BIN
        ret nz
        call nd_op
        cp TK_AND
        jr nz,cib_or
        call nd_a               ; AND: either side
        push hl
        ex de,hl
        call cib
        pop hl
        ret z
cib_right:
        call nd_b
        ex de,hl
        jr cib
cib_or:
        cp TK_OR
        jr z,cib_both
        cp TK_XOR
        jr nz,cib_shift
cib_both:
        call nd_a               ; OR, XOR: both sides
        push hl
        ex de,hl
        call cib
        pop hl
        ret nz
        jr cib_right
cib_shift:
        cp '/'
        jr z,cib_shifted
        cp TK_SHR
        ret nz
cib_shifted:
        call c_shift_count      ; a byte shifted down
        jr c,cib_no
        call nd_a
        ex de,hl
        jr cib
cib_no:
        or 1
        ret

; Z if the value of the node HL is a truth: -1 or 0. Destroys: AF
c_is_bool:
        push bc
        push de
        push hl
        call cbo
        pop hl
        pop de
        pop bc
        ret
cbo:
        ld a,(hl)
        cp N_CMP
        ret z
        cp N_BIN
        jr nz,cbo_un
        call nd_op
        cp TK_AND
        jr z,cbo_both
        cp TK_OR
        ret nz
cbo_both:
        call nd_a
        push hl
        ex de,hl
        call cbo
        pop hl
        ret nz
        call nd_b
        ex de,hl
        jr cbo
cbo_un:
        cp N_UN
        ret nz
        call nd_op
        cp TK_NOT
        ret nz
        call nd_a
        ex de,hl
        jr cbo

; Z if anywhere in the node HL there is a joining of strings, or LEFT$,
; RIGHT$ or MID$: something that wants one of the runtime's two buffers.
; Destroys: AF, DE, HL
c_uses_buffers:
        ld a,1
        ld (c_hc_slices),a
        call c_has_concat
        push af
        xor a
        ld (c_hc_slices),a
        pop af
        ret

; Z if there is a joining of strings anywhere in the node HL.
; Destroys: AF, DE, HL
c_has_concat:
        ld a,(hl)
        cp N_CONCAT
        ret z
        cp N_CALL
        jr nz,chc_bin
        ld a,(c_hc_slices)
        or a
        jr z,chc_call
        call nd_op
        cp TK_LEFT_S
        jr c,chc_call
        cp TK_MID_S+1
        jr nc,chc_call
        cp a                    ; Z
        ret
chc_call:
        push hl
        ld de,N_EXTRA
        add hl,de
        ld a,(hl)
        pop hl
        or a
        jr z,chc_no
        dec a
        jr z,chc_one
chc_two:
        call nd_a
        push hl
        ex de,hl
        call c_has_concat
        pop hl
        ret z
        call nd_b
        ex de,hl
        jr c_has_concat
chc_bin:
        cp N_BIN
        jr z,chc_two
        cp N_CMP
        jr z,chc_two
        cp N_UN
        jr z,chc_one
        cp N_MEM
        jr z,chc_one
        cp N_STRVAR             ; an element of an array: its subscript
        jr nz,chc_no
        call nd_b
        ex de,hl
        jr c_has_concat
chc_no:
        or 1
        ret
chc_one:
        call nd_a
        ex de,hl
        jr c_has_concat

; c_power_of_two: A = n if HL is 2 to the n, n from 1 to 14; else carry.
; Destroys: F, B, HL
c_power_of_two:
        bit 7,h
        scf
        ret nz
        ld a,h
        or a
        jr nz,cpt_count
        ld a,l
        cp 2
        ret c
cpt_count:
        ld b,0
cpt_shift:
        srl h
        rr l
        jr c,cpt_one
        inc b
        jr cpt_shift
cpt_one:
        ld a,h
        or l
        scf
        ret nz
        ld a,b
        or a
        ret

; c_shift_count: for x / 2^n and x >> n with n a constant, A = n; else
; carry.
; In: HL = the N_BIN node. Destroys: F
c_shift_count:
        push hl
        push bc
        push de
        call nd_op
        ld c,a
        call nd_b
        ex de,hl
        ld a,(hl)
        cp N_CONST
        jr nz,csc_none
        call nd_a
        ld a,c
        cp '/'
        jr nz,csc_shift
        ex de,hl
        call c_power_of_two
        jr csc_done
csc_shift:
        cp TK_SHR
        jr nz,csc_none
        ld a,e
        and 15
        jr csc_done
csc_none:
        scf
csc_done:
        pop de
        pop bc
        pop hl
        ret

; c_mirror: the relation C the other way round: for the operands changing
; sides. Destroys: AF
c_mirror:
        ld a,c
        cp '<'
        jr nz,cmi_1
        ld c,'>'
        ret
cmi_1:
        cp '>'
        jr nz,cmi_2
        ld c,'<'
        ret
cmi_2:
        cp TK_LE
        jr nz,cmi_3
        ld c,TK_GE
        ret
cmi_3:
        cp TK_GE
        ret nz
        ld c,TK_LE
        ret

; Z if C is a relation. Destroys: AF
c_is_relation:
        ld a,c
        cp '='
        ret z
        cp '<'
        ret z
        cp '>'
        ret z
        cp TK_LE
        ret z
        cp TK_GE
        ret z
        cp TK_NE
        ret

; c_fold: the value of an operation on two constants, worked out by the
; runtime's own routines: what the program would get.
; In: C = the operation, HL, DE = the values
; Out: HL; carry if it is a division by zero
; Destroys: AF, BC, DE
c_fold:
        ld a,c
        cp '+'
        jr nz,cfo_1
        add hl,de
        or a
        ret
cfo_1:
        cp '-'
        jr nz,cfo_2
        or a
        sbc hl,de
        or a
        ret
cfo_2:
        cp '*'
        jr nz,cfo_3
        call SB_MUL16
        or a
        ret
cfo_3:
        cp TK_AND
        jr nz,cfo_4
        ld a,h
        and d
        ld h,a
        ld a,l
        and e
        ld l,a
        ret
cfo_4:
        cp TK_OR
        jr nz,cfo_5
        ld a,h
        or d
        ld h,a
        ld a,l
        or e
        ld l,a
        ret
cfo_5:
        cp TK_XOR
        jr nz,cfo_6
        ld a,h
        xor d
        ld h,a
        ld a,l
        xor e
        ld l,a
        ret
cfo_6:
        cp TK_SHL
        jr nz,cfo_7
        call SB_SHL
        or a
        ret
cfo_7:
        cp TK_SHR
        jr nz,cfo_8
        call SB_SHR
        or a
        ret
cfo_8:
        cp OP_FMUL
        jr nz,cfo_9
        call SB_FIXMUL
        or a
        ret
cfo_9:
        call c_is_relation
        jr z,cfo_relation
        ; What is left divides.
        ld a,d
        or e
        scf
        ret z
        ld a,c
        cp '/'
        jr nz,cfo_10
        call SB_DIV16
        or a
        ret
cfo_10:
        cp TK_MOD
        jr nz,cfo_11
        call SB_MOD16
        or a
        ret
cfo_11:
        call SB_FIXDIV
        or a
        ret
cfo_relation:
        push bc
        call SB_CMP16           ; Z if equal, carry if less
        pop bc
        ld hl,0
        ld a,c
        jr z,cfo_equal
        jr c,cfo_less
        cp '>'
        jr z,cfo_true
        cp TK_GE
        jr z,cfo_true
        cp TK_NE
        jr z,cfo_true
        or a
        ret
cfo_less:
        cp '<'
        jr z,cfo_true
        cp TK_LE
        jr z,cfo_true
        cp TK_NE
        jr z,cfo_true
        or a
        ret
cfo_equal:
        cp 61                   ; '=' (written as a number: RASM 3.2.5 loses its way here)
        jr z,cfo_true
        cp TK_LE
        jr z,cfo_true
        cp TK_GE
        jr z,cfo_true
        or a
        ret
cfo_true:
        dec hl
        or a
        ret
