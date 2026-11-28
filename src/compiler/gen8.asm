; SuperBasic CPC compiler - code for bytes, strings and conditions

; c_gen8: code that leaves the low 8 bits of the value of a tree in A.
; In: HL = the node. Destroys: AF, BC, DE, HL
c_gen8:
        push ix
        push hl
        pop ix
        call g8
        pop ix
        ret
g8:
        call c_is_simple8
        jp z,c_load_a
        ld a,(ix+N_TYPE)
        cp N_MEM
        jr nz,g8_un
g8_at:
        NA_HL
        call c_gen16
        ld a,#7E                ; ld a,(hl)
        jp c_emit
g8_un:
        cp N_UN
        jr nz,g8_bin_node
        call c_is_bool          ; NOT of a truth goes the long way: its
        jr z,g8_long            ; jumps are shorter
        NA_HL
        call c_gen8
        ld a,(ix+N_OP)
        cp '-'
        ld a,#2F                ; cpl
        jp nz,c_emit
        call c_emits
        defb 2,#ED,#44          ; neg
        ret
g8_bin_node:
        cp N_BIN
        jr nz,g8_call
        call g8_bin
        ret nc
        jr g8_long
g8_call:
        cp N_CALL
        jr nz,g8_long
        ld a,(ix+N_OP)
        cp TK_PEEK
        jr z,g8_at
        cp TK_LEN
        jr nz,g8_asc
        NA_HL
        call c_gen_string
        ld a,#7E
        jp c_emit
g8_asc:
        cp TK_ASC
        jr nz,g8_joy
        NA_HL
        call c_gen_string
        ld hl,SB_ASC
        call c_call
        jr g8_low
g8_joy:
        cp TK_JOY
        jr z,g8_in_hl
        cp TK_MAPGET
        jr nz,g8_long
g8_in_hl:
        call g_call
        jr g8_low
g8_long:
        ; Nothing that comes here is known to fit a byte, so g16 does not
        ; come back through here.
        push ix
        pop hl
        call g16
g8_low:
        ld a,#7D                ; ld a,l
        jp c_emit

; c_load_a: load A with a constant or a variable.
; In: HL = the node
c_load_a:
        ld a,(hl)
        cp N_CONST
        jr nz,cla_memory
        inc hl
        inc hl
        inc hl
        ld a,(hl)
        or a
        ld b,a
        ld a,#AF                ; xor a
        jp z,c_emit
        ld a,#3E                ; ld a,n
        call c_emit
        ld a,b
        jp c_emit
cla_memory:
        call nd_a
        ex de,hl
        call c_address_of
        ld a,#3A                ; ld a,(nn)
        jp c_emit_op_word

; c_operand8: an 8-bit operation of A with a constant or a variable.
; In: A = 0 ADD, 1 SUB, 2 AND, 3 OR, 4 XOR, 5 CP; HL = the node
c_operand8:
        ld c,a
        ld b,0
        ld a,(hl)
        cp N_CONST
        jr nz,co8_memory
        inc hl
        inc hl
        inc hl
        ld e,(hl)
        ld a,c
        cp 2
        jr nc,co8_immediate
        ld a,e
        dec a
        jr nz,co8_not_one
        ld a,c                  ; one more, one less
        add a,#3C               ; inc a, dec a
        jp c_emit
co8_not_one:
        ld a,e
        inc a
        jr nz,co8_immediate
        ld a,#3D
        sub c                   ; 255 more is one less
        jp c_emit
co8_immediate:
        ld hl,co8_with_n
        add hl,bc
        ld a,(hl)
        call c_emit
        ld a,e
        jp c_emit
co8_memory:
        call nd_a
        ex de,hl
        push bc
        call c_address_of
        pop bc
        ld a,#21                ; ld hl,nn
        call c_emit_op_word
        ld hl,co8_with_hl
        add hl,bc
        ld a,(hl)
        jp c_emit
co8_with_n:     defb #C6,#D6,#E6,#F6,#EE,#FE
co8_with_hl:    defb #86,#96,#A6,#B6,#AE,#BE
co8_with_b:     defb #80,#90,#A0,#B0,#A8

; An operation with an 8-bit form.
; In: IX = the N_BIN node. Out: carry if it has none
g8_bin:
        ld a,(ix+N_OP)
        ld c,0
        cp '+'
        jr z,g8b_arithmetic
        inc c
        cp '-'
        jr z,g8b_arithmetic
        inc c
        cp TK_AND
        jr z,g8b_arithmetic
        inc c
        cp TK_OR
        jr z,g8b_arithmetic
        inc c
        cp TK_XOR
        jp nz,g8b_shifts
g8b_arithmetic:
        push bc
        NB_HL
        call c_is_simple8
        jr nz,g8b_left
        NA_HL
        call c_gen8
        pop bc
        ld a,c
        NB_HL
        call c_operand8
        or a
        ret
g8b_left:
        NA_HL
        call c_is_simple8
        jr nz,g8b_both
        pop bc
        push bc
        dec c
        jr z,g8b_from           ; a subtraction: its order matters
        NB_HL
        call c_gen8
        pop bc
        ld a,c
        NA_HL
        call c_operand8
        or a
        ret
g8b_from:
        NB_HL
        call c_gen8
        ld a,#47                ; ld b,a
        call c_emit
        NA_HL
        call c_load_a
        ld a,#90                ; sub b
        call c_emit
        pop bc
        or a
        ret
g8b_both:
        NB_HL
        call c_gen8
        ld a,#F5                ; push af
        call c_emit
        NA_HL
        call c_gen8
        ld a,#C1                ; pop bc
        call c_emit
        pop bc
        ld b,0
        ld hl,co8_with_b
        add hl,bc
        ld a,(hl)
        call c_emit
        or a
        ret
g8b_shifts:
        call gb_right_const
        jr nz,g8b_none
        ld a,(ix+N_OP)
        cp TK_SHL
        jr nz,g8b_times
        ld a,e
        and 15
        jr g8b_double
g8b_times:
        cp '*'
        jr nz,g8b_divide
        ex de,hl
        call c_power_of_two
        jr c,g8b_none
g8b_double:
        push af
        NA_HL
        call c_gen8
        pop af
        cp 8
        jr nc,g8b_zero
        or a
        ret z
        ld b,a
        ld a,#87                ; add a,a
        call c_emit_times
        or a
        ret
g8b_zero:
        ld a,#AF                ; xor a
        call c_emit
        or a
        ret
g8b_divide:
        cp '/'
        jr z,g8b_down
        cp TK_SHR
        jr nz,g8b_none
g8b_down:
        NA_HL
        call c_is_byte
        jr nz,g8b_none
        push ix
        pop hl
        call c_shift_count
        jr c,g8b_none
        push af
        NA_HL
        call c_gen8
        pop af
        cp 8
        jr nc,g8b_zero
        or a
        ret z
        ld b,a
g8b_srl:
        call c_emits
        defb 2,#CB,#3F          ; srl a
        djnz g8b_srl
        or a
        ret
g8b_none:
        scf
        ret

; --- strings: the address in HL -----------------------------------------------

; c_gen_string: code that leaves the address of a string in HL.
; In: HL = the node. Destroys: AF, BC, DE, HL
c_gen_string:
        push ix
        push hl
        pop ix
        call gs
        pop ix
        ret
gs:
        ld a,(ix+N_TYPE)
        cp N_STRLIT
        jr nz,gs_variable
        call c_literal
gs_address:
        ld a,#21                ; ld hl,nn
        jp c_emit_op_word
gs_variable:
        cp N_STRVAR
        jr nz,gs_joined
        NB_HL                   ; where it is: known now, or worked out
        jp c_gen16
gs_joined:
        cp N_CONCAT
        jr nz,gs_function
        NA_HL                   ; the first part
        ld de,SB_STR_START
gs_part:
        push de
        push hl
        call nd_a
        ex de,hl
        call c_gen_string
        pop hl
        ex (sp),hl
        call c_call
        pop hl
        call nd_b
        ex de,hl
        ld de,SB_STR_ADD
        ld a,h
        or l
        jr nz,gs_part
        ret
gs_function:
        ld a,(ix+N_OP)
        cp TK_INKEY_S
        ld hl,SB_INKEY
        jp z,c_call
        cp TK_CHR_S
        jr nz,gs_str
        NA_HL
        call c_gen16
        ld hl,SB_STR_CHR
        jp c_call
gs_str:
        cp TK_STR_S
        jr nz,gs_hex
        NA_HL
        push hl
        call c_gen16
        pop hl
        inc hl
        ld a,(hl)
        or a
        ld hl,SB_STR_INT
        jp z,c_call
        ld hl,SB_STR_FIX
        jp c_call
gs_hex:
        cp TK_HEX_S
        jr nz,gs_slice
        NA_HL
        ld (c_args),hl
        NB_HL
        ld a,h
        or l
        jr nz,gs_hex_digits
        inc hl                  ; no digits given: one at least
        xor a
        call c_new_const
gs_hex_digits:
        ld (c_args+2),hl
        ld a,2
        ld (c_argc),a
        call c_arguments
        ld hl,SB_STR_HEX
        jp c_call
; LEFT$, RIGHT$, MID$: the string in HL, how much of it in DE.
gs_slice:
        NA_HL
        call c_gen_string
        NB_HL
        call c_is_simple
        jr nz,gs_slice_long
        ld a,1
        call c_load
        jr gs_slice_call
gs_slice_long:
        ld a,#E5                ; push hl
        call c_emit
        NB_HL
        call c_gen16
        call c_emits
        defb 2,#EB,#E1          ; ex de,hl / pop hl
gs_slice_call:
        ld a,(ix+N_OP)
        ld hl,SB_STR_LEFT
        cp TK_LEFT_S
        jp z,c_call
        ld hl,SB_STR_RIGHT
        cp TK_RIGHT_S
        jp z,c_call
        ld hl,SB_STR_MID
        jp c_call

; c_literal: a string literal goes among the literals.
; In: HL = the N_STRLIT node. Out: HL = its address
; Destroys: AF, BC, DE
c_literal:
        call nd_a               ; E = where it starts in XBUF, D = its length
        ld hl,(c_lit_size)
        ld bc,(c_lit_base)
        add hl,bc
        push hl
        ld a,d
        call c_lit_byte
        or a
        jr z,cli_done
        ld b,a
        ld l,e
        ld h,XBUF/256
cli_byte:
        ld a,(hl)
        inc hl
        call c_lit_byte
        djnz cli_byte
cli_done:
        pop hl
        ret

; c_string_operand: the address of a literal or of a string variable.
; In: HL = the node. Out: HL
; Destroys: AF, BC, DE
c_string_operand:
        ld a,(hl)
        cp N_STRLIT
        jr z,c_literal
        call nd_b
        ex de,hl
        jp c_address_of

; Z if the node HL is a string literal, or a string variable at an address
; known now. Destroys: AF
c_str_plain:
        ld a,(hl)
        cp N_STRLIT
        ret z
        cp N_STRVAR
        ret nz
; Z if the string variable of the node HL is at an address known now: not
; an element of an array with a subscript to work out.
c_str_direct:
        push hl
        push de
        call nd_b
        ld a,(de)
        pop de
        pop hl
        cp N_ADDR
        ret

; --- conditions -----------------------------------------------------------------

; c_gen_cond: code that jumps to a label if the truth of a tree is as
; wanted, and goes on if not.
; In: HL = the node, DE = the label, A = 1 to jump when true, 0 when false
; Destroys: AF, BC, DE, HL
c_gen_cond:
        push ix
        push hl
        pop ix
        call gcd
        pop ix
        ret
gcd:
        ld c,a
        ld a,(ix+N_TYPE)
        cp N_CONST
        jr nz,gcd_bool
        ld a,(ix+N_A)
        or (ix+N_A+1)
        jr z,gcd_known
        ld a,1
gcd_known:
        cp c
        ret nz
        ex de,hl
        ld a,#C3
        jp c_jump_inner
gcd_bool:
        call c_is_bool
        jr nz,gcd_value
        ld a,(ix+N_TYPE)
        cp N_UN
        jr nz,gcd_both
        NA_HL
        ld a,c
        xor 1
        jr c_gen_cond
gcd_both:
        cp N_BIN
        jr nz,gcd_compare
        ; AND jumps out on the first false, OR on the first true.
        ld b,0
        ld a,(ix+N_OP)
        cp TK_OR
        jr nz,gcd_decides
        inc b
gcd_decides:
        ld a,c
        cp b
        jr nz,gcd_skip
        push bc
        push de
        NA_HL
        call c_gen_cond
        pop de
        pop bc
        NB_HL
        ld a,c
        jr c_gen_cond
gcd_skip:
        push bc
        push de
        call c_new_label
        pop de
        pop bc
        push hl                 ; past the second
        push bc
        push de
        ex de,hl
        NA_HL
        ld a,b
        call c_gen_cond
        pop de
        pop bc
        NB_HL
        ld a,c
        call c_gen_cond
        pop hl
        jp c_place
gcd_compare:
        push bc
        push de
        call g_cmp
        pop hl
        pop bc
        dec c
        jr z,gcd_flag
        xor 1                   ; wanted false: the opposite flag
gcd_flag:
        jp c_jump_flag
gcd_value:
        push bc
        push de
        push ix
        pop hl
        call c_is_byte
        jr nz,gcd_word
        call g8
        ld a,#B7                ; or a
        call c_emit
        jr gcd_zero
gcd_word:
        call g16
        call c_emits
        defb 2,#7C,#B5          ; ld a,h / or l
gcd_zero:
        pop hl
        pop bc
        ld a,c
        or a
        ld a,#C2                ; jp nz
        jp nz,c_jump_inner
        ld a,#CA                ; jp z
        jp c_jump_inner

; Compare; A = the flag that holds when the comparison is true.
; In: IX = the N_CMP node
g_cmp:
        NA_HL
        call c_is_string
        jp z,g_cmp_strings
        NB_DE
        ld c,(ix+N_OP)
        ld a,(hl)
        cp N_CONST
        jr nz,gcm_sides
        ld a,(de)
        cp N_CONST
        jr z,gcm_sides
        ex de,hl                ; the constant on the right
        call c_mirror
gcm_sides:
        call c_is_byte
        jp nz,G_CMP_INTEGERS
        ex de,hl
        call c_is_byte
        ex de,hl
        jp nz,G_CMP_INTEGERS

; Two bytes.
; In: C = the relation, HL = left, DE = right
g_cmp_bytes:
        ld a,(de)
        cp N_CONST
        jr nz,gcb_variable
        push hl
        ex de,hl
        call nd_a
        ld b,e                  ; the constant
        pop hl
        ld a,c
        cp '='
        jr z,gcb_equal
        cp TK_NE
        jr nz,gcb_order
gcb_equal:
        push bc
        ld a,b
        or a
        jr nz,gcb_equal_cp
        call c_gen8
        ld a,#B7                ; or a
        call c_emit
        jr gcb_equal_done
gcb_equal_cp:
        call gcb_cp
gcb_equal_done:
        pop bc
        jp c_flag_of
gcb_order:
        cp '>'
        jr z,gcb_above
        cp TK_LE
        jr nz,gcb_below
gcb_above:                      ; x > k is x >= k+1
        ld a,b
        inc a
        jr nz,gcb_above_more
        ld a,c
        cp '>'
        ld a,F_NEVER
        ret z
        ld a,F_ALWAYS
        ret
gcb_above_more:
        ld b,a
        ld a,c
        cp '>'
        ld c,TK_GE
        jr z,gcb_below
        ld c,'<'
gcb_below:
        ld a,b
        or a
        jr nz,gcb_compare
        ld a,c
        cp '<'
        ld a,F_NEVER
        ret z
        ld a,F_ALWAYS
        ret
gcb_compare:
        push bc
        call gcb_cp
        pop bc
        jp c_flag_of
; The left in A, compared with the constant B.
gcb_cp:
        push bc
        call c_gen8
        pop bc
        ld a,#FE                ; cp n
        call c_emit
        ld a,b
        jp c_emit
gcb_variable:
        ld a,c
        cp '>'
        jr z,gcb_swap
        cp TK_LE
        jr nz,gcb_bytes
gcb_swap:
        ex de,hl
        call c_mirror
gcb_bytes:
        push bc
        call c_cmp8
        pop bc
; A = the flag of the relation C after a comparison: C is =, <>, < or >=.
c_flag_of:
        ld a,c
        cp '='
        ld a,F_Z
        ret z
        ld a,c
        cp TK_NE
        ld a,F_NZ
        ret z
        ld a,c
        cp '<'
        ld a,F_C
        ret z
        ld a,F_NC
        ret

; c_cmp8: the flags of first - second, as bytes.
; In: HL = first, DE = second
c_cmp8:
        push hl
        push de
        ex de,hl
        call c_is_simple8
        jr nz,c8_first
        pop de
        pop hl
        push de
        call c_gen8
        pop hl
        ld a,5
        jp c_operand8
c8_first:
        pop de
        pop hl
        push hl
        push de
        call c_is_simple8
        jr nz,c8_both
        pop hl
        call c_gen8
        ld a,#47                ; ld b,a
        call c_emit
        pop hl
        call c_load_a
        ld a,#B8                ; cp b
        jp c_emit
c8_both:
        pop hl
        call c_gen8
        ld a,#F5                ; push af
        call c_emit
        pop hl
        call c_gen8
        call c_emits
        defb 2,#C1,#B8          ; pop bc / cp b
        ret

; Two integers.
; In: C = the relation, HL = left, DE = right
g_cmp_integers:
        ld a,c
        cp '='
        jr z,gci_equal
        cp TK_NE
        jr nz,gci_order
gci_equal:
        push bc
        push hl
        push de
        ex de,hl
        call gb_const_of
        jr nz,gci_equal_pair
        ld a,d
        or e
        jr nz,gci_equal_pair
        pop de
        pop hl
        call c_gen16
        call c_emits
        defb 2,#7C,#B5          ; ld a,h / or l
        jr gci_equal_done
gci_equal_pair:
        pop de
        pop hl
        ld a,1
        call c_pair
        call c_emits
        defb 3,#B7,#ED,#52      ; or a / sbc hl,de
gci_equal_done:
        pop bc
        jp C_FLAG_OF
gci_order:
        push bc
        push hl
        push de
        ex de,hl
        call gb_const_of
        jr nz,gci_variable
        pop hl
        pop hl
        pop bc
        ld a,c
        cp '>'
        jr z,gci_above
        cp TK_LE
        jr nz,gci_constant
gci_above:                      ; x > k is x >= k+1
        ld a,d
        cp #7F
        jr nz,gci_above_more
        ld a,e
        inc a
        jr nz,gci_above_more
        ld a,c
        cp '>'
        ld a,F_NEVER
        ret z
        ld a,F_ALWAYS
        ret
gci_above_more:
        inc de
        ld a,c
        cp '>'
        ld c,TK_GE
        jr z,gci_constant
        ld c,'<'
gci_constant:
        push bc
        push de
        call c_gen16
        pop hl
        call c_hl_below
        pop bc
        ld b,a
        ld a,c
        cp '<'
        ld a,b
        ret z
        xor 1
        ret
gci_variable:
        pop de
        pop hl
        pop bc
        ld a,c
        cp '>'
        jr z,gci_swap
        cp TK_LE
        jr nz,gci_pair
gci_swap:
        ex de,hl
        call c_mirror
gci_pair:
        push bc
        xor a
        call c_pair
        call c_signed_compare
        pop bc
        jp c_flag_of

; c_hl_below: compare HL with a constant, signed.
;
; HL + (32768 - k), as signed numbers, goes over the top exactly when
; HL >= k, if k is above 0; and HL + (-32768 - k) goes under the bottom
; exactly when HL < k, if k is below 0. The two sums are the same 16 bits,
; and ADC HL says in P/V whether it overflowed: one addition, against two
; for the comparison through the carry. Where the value of the comparison
; is wanted (c_keep_carry) the carry is kept, for JR.
; In: HL = the constant. Out: A = the flag for HL below it
c_hl_below:
        ld a,h
        cp #80
        jr nz,chb_zero
        ld a,l
        or a
        ld a,F_NEVER
        ret z
chb_zero:
        ld a,h
        or l
        jr nz,chb_compare
        call c_emits
        defb 2,#CB,#7C          ; bit 7,h
        ld a,F_NZ
        ret
chb_compare:
        ld a,(c_keep_carry)
        or a
        jr nz,chb_carry
        push hl
        ex de,hl
        ld hl,#8000
        sbc hl,de               ; (OR has cleared the carry)
        ld a,#11                ; ld de,32768 - k
        call c_emit_op_word
        call c_emits
        defb 3,#B7,#ED,#5A      ; or a / adc hl,de
        pop hl
        bit 7,h
        ld a,F_PE               ; below 0: an overflow says HL is below it
        ret nz
        inc a                   ; above 0: no overflow does
        ret
chb_carry:
        call c_emits
        defb 5,#7C,#EE,#80,#67,#11      ; ld a,h / xor 128 / ld h,a / ld de,
        ld a,h
        xor #80
        ld h,a
        call c_emit_word
        call c_emits
        defb 2,#ED,#52          ; sbc hl,de
        ld a,F_C
        ret

; Carry if HL < DE, signed: with the sign bits turned over, the order of
; signed numbers is that of unsigned ones.
c_signed_compare:
        call c_emits
        defb 10,#7C,#EE,#80,#67,#7A,#EE,#80,#57,#ED,#52
        ret

; Two strings.
; In: IX = the N_CMP node
g_cmp_strings:
        ld c,(ix+N_OP)
        NA_HL
        NB_DE
        ld a,c
        cp '>'
        jr z,gst_swap
        cp TK_LE
        jr nz,gst_sides
gst_swap:
        ex de,hl
        call c_mirror
gst_sides:
        push bc
        ex de,hl
        call c_str_plain
        ex de,hl
        jr nz,gst_left
gst_right:
        push de
        call c_gen_string
        pop hl
        call c_string_operand
        ld a,#11                ; ld de,nn
        call c_emit_op_word
        jr gst_call
gst_left:
        call c_str_plain
        jr z,gst_left_simple
        ld a,(de)
        cp N_STRVAR
        jr nz,gst_far_left
        ; The right is an element of an array: where it is, first.
        push hl
        ex de,hl
        call nd_b
        ex de,hl
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        pop hl
        call c_gen_string
        ld a,#D1                ; pop de
        call c_emit
        jr gst_call
gst_far_left:
        ld a,(hl)
        cp N_STRVAR
        ld a,24                 ; both would want the same buffer
        jp nz,c_error_line
        push de
        call nd_b
        ex de,hl
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        pop hl
        call c_gen_string
        call c_emits
        defb 2,#EB,#E1          ; ex de,hl / pop hl
        jr gst_call
gst_left_simple:
        push hl
        ex de,hl
        call c_gen_string
        ld a,#EB                ; ex de,hl
        call c_emit
        pop hl
        call c_string_operand
        ld a,#21                ; ld hl,nn
        call c_emit_op_word
gst_call:
        ld hl,SB_STR_CMP
        call c_call
        pop bc
        jp c_flag_of
