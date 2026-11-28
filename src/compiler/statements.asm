; SuperBasic CPC compiler - lines and statements

; c_compile_line: the line whose tokens are in c_tokens.
c_compile_line:
        ld iy,(c_token_base)
        xor a
        ld (c_else_stops),a
        ld (c_depth),a
        ld a,':'
        call c_at_sym
        jr nz,ccl_checked
        ; A label: here is where it is.
        call c_advance
        call c_label_name
        call c_define_label
        call c_at_end
        ret z
        jr ccl_checked

; c_define_label: the label c_name is here.
; In: c_extra, as c_label_name leaves it; B = where the name is
c_define_label:
        push bc
        call c_label
        pop bc
        ld de,0                 ; something comes here from elsewhere
        ld (c_last_call),de
        ld a,(c_pass)
        dec a
        ret nz
        ld a,(hl)
        or a
        ld a,6
        jp nz,c_error_b
        ld (hl),1
        inc hl
        ld de,(c_here)
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld de,(c_data_size)
        ld (hl),e
        inc hl
        ld (hl),d
        ret

ccl_checked:
        ; For the editor, a line says which it is as it starts. Not a
        ; line of data: no code may come before that.
        ld a,(c_debug)
        or a
        jr z,c_statements
        ld a,(iy+K_KIND)
        or a
        jr z,c_statements
        cp K_SYM
        jr nz,ccl_call
        ld a,(iy+K_VALUE)
        cp TK_DATA
        jr z,c_statements
        cp TK_BYTES
        jr z,c_statements
        cp TK_INLINE
        jr z,c_statements
        cp TK_WORDS
        jr z,c_statements
        cp TK_INCBIN
        jr z,c_statements
        cp TK_PIXELS
        jr z,c_statements
        cp TK_PIXELSM
        jr z,c_statements
ccl_call:
        ld hl,(c_line)
        ld a,#21                ; ld hl,line / ld (rt_at_line),hl
        call c_emit_op_word
        ld hl,rt_at_line
        ld a,#22
        call c_emit_op_word
; c_statements: statements with colons between them, up to the end of the
; line, or up to ELSE when c_else_stops says so.
c_statements:
        call stm_stop
        call nz,c_statement
        ld a,':'
        call c_accept_sym
        jr z,c_statements
        call stm_end
        ret z
        jp c_syntax
; Z if the token is a colon or ends the statements.
stm_stop:
        ld a,':'
        call c_at_sym
        ret z
stm_end:
        call c_at_end
        ret z
        ld a,(c_else_stops)
        or a
        jr z,stm_goes_on
        ld a,TK_ELSE
        jp c_at_sym
stm_goes_on:
        inc a
        ret

; c_statement: one statement.
c_statement:
        ld hl,(c_node_base)
        ld (c_node_next),hl
        ld a,(iy+K_KIND)
        cp K_NAME
        jr nz,stm_keyword
        ld a,(c_proc_count)
        or a
        jp z,c_assignment
        call c_take_name        ; the name of a procedure calls it
        call c_symbol_find
        jp c,c_assignment
        inc hl
        ld a,(hl)
        dec hl
        cp KIND_PROC
        jp z,c_call_proc
        jp c_assignment
stm_keyword:
        cp K_SYM
        jp nz,c_syntax
        ld c,(iy+K_VALUE)
        ld a,(iy+K_POS)
        ld (c_st_pos),a
        call c_advance
        ld hl,c_commands
stm_command:
        ld a,(hl)
        or a
        jr z,stm_others
        cp c
        jp z,c_command
        inc hl
        inc hl
        inc hl
        inc hl
        inc hl
        jr stm_command
stm_others:
        ld hl,c_handlers
stm_handler:
        ld a,(hl)
        or a
        jr z,stm_unknown
        inc hl
        cp c
        jr z,stm_found
        inc hl
        inc hl
        jr stm_handler
stm_found:
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        jp (hl)
stm_unknown:
        ld a,c
        call c_is_later
        ld a,25
        jp z,c_error_st
        ld a,1
        jp c_error_st

; The commands that are one call of the runtime: the keyword, the entry,
; the fewest arguments and the most.
        macro COMMAND token,entry,fewest,most
        defb {token}
        defw {entry}
        defb {fewest},{most}
        mend
c_commands:
        COMMAND TK_MODE,SB_MODE,1,1
        COMMAND TK_CLS,SB_CLS,0,0
        COMMAND TK_LOCATE,SB_LOCATE,2,2
        COMMAND TK_PEN,SB_PEN,1,1
        COMMAND TK_PAPER,SB_PAPER,1,1
        COMMAND TK_INK,SB_INK,2,3
        COMMAND TK_BORDER,SB_BORDER,1,2
        COMMAND TK_FRAME,SB_FRAME,0,0
        COMMAND TK_PAUSE,SB_PAUSE,1,1
        COMMAND TK_PLOT,SB_PLOT,3,3
        COMMAND TK_LINE,SB_LINE,5,5
        COMMAND TK_FILL,SB_FILL,5,5
        COMMAND TK_BLIT,SB_BLIT,3,3
        COMMAND TK_BLITM,SB_BLITM,3,3
        COMMAND TK_BLITX,SB_BLITX,3,3
        COMMAND TK_SPRITE,SB_SPRITE,4,4
        COMMAND TK_SPRITEOFF,SB_SPRITEOFF,1,1
        COMMAND TK_SPRITES,SB_SPRITES,0,0
        COMMAND TK_TILESET,SB_TILESET,3,3
        COMMAND TK_TILE,SB_TILE,3,3
        COMMAND TK_DRAWMAP,SB_DRAWMAP,3,3
        COMMAND TK_SOUND,SB_SOUND,3,4
        COMMAND TK_ENV,SB_ENV,5,5
        COMMAND TK_SFX,SB_SFX,2,2
        COMMAND TK_MUSIC,SB_MUSIC,1,1
        COMMAND TK_SCROLL,SB_SCROLL,2,2
        COMMAND TK_PRESHIFT,SB_PRESHIFT,2,2
        COMMAND TK_FLIP,SB_FLIP,0,0
        COMMAND TK_BANK,SB_BANK,5,5
        defb 0

; The other statements: the keyword and what compiles it.
        macro HANDLER token,routine
        defb {token}
        defw {routine}
        mend
c_handlers:
        HANDLER TK_LET,c_assignment
        HANDLER TK_IF,st_if
        HANDLER TK_ELSE,st_else
        HANDLER TK_ELSEIF,st_elseif
        HANDLER TK_ENDIF,st_endif
        HANDLER TK_FOR,st_for
        HANDLER TK_NEXT,st_next
        HANDLER TK_WHILE,st_while
        HANDLER TK_WEND,st_wend
        HANDLER TK_REPEAT,st_repeat
        HANDLER TK_UNTIL,st_until
        HANDLER TK_EXIT,st_exit
        HANDLER TK_GOTO,st_goto
        HANDLER TK_GOSUB,st_gosub
        HANDLER TK_RETURN,st_return
        HANDLER TK_END,st_end
        HANDLER TK_ON,st_on
        HANDLER TK_PRINT,st_print
        HANDLER TK_CONST,st_const
        HANDLER TK_BYTE,st_byte
        HANDLER TK_DIM,st_dim
        HANDLER TK_DATA,st_data
        HANDLER TK_READ,st_read
        HANDLER TK_RESTORE,st_restore
        HANDLER TK_BYTES,st_bytes
        HANDLER TK_INLINE,st_bytes
        HANDLER TK_WORDS,st_words
        HANDLER TK_INCBIN,st_incbin
        HANDLER TK_PIXELS,st_pixels
        HANDLER TK_PIXELSM,st_pixelsm
        HANDLER TK_POKE,st_poke
        HANDLER TK_DPOKE,st_dpoke
        HANDLER TK_CALL,st_call
        HANDLER TK_RANDOMIZE,st_randomize
        HANDLER TK_PROC,st_proc
        HANDLER TK_ENDPROC,st_endproc
        HANDLER TK_LOCAL,st_local
        HANDLER TK_EVERY,st_every
        HANDLER TK_AFTER,st_after
        HANDLER TK_LOAD,st_load
        HANDLER TK_SAVE,st_save
        defb 0

; --- assignment ---------------------------------------------------------------

; c_target: where an assignment, READ or FOR stores.
; Out: HL = the node: an N_MEM or an N_STRVAR
c_target:
        call c_expect_name
        push bc
        call c_parse_named
        pop bc
        ld a,(hl)
        cp N_CONST
        ret nz
        ld a,18
        jp c_error_b

; name = value. The token is the name.
c_assignment:
        ld a,(iy+K_POS)
        ld (c_st_pos),a
        call c_target
        push hl
        ld a,'='
        call c_expect_sym
        call c_expression
        pop de
; In: DE = the target, HL = the value
cas_store:
        call c_is_string
        ld b,0
        jr nz,cas_value
        inc b
cas_value:
        ex de,hl
        call c_is_string
        ld a,0
        jr nz,cas_target
        inc a
cas_target:
        cp b
        ld a,7
        jp nz,c_error_st
        call c_suited
; c_store: code that puts a value where the target is.
; In: HL = the target, DE = the value
c_store:
        ld a,(hl)
        cp N_STRVAR
        jr nz,cso_number
        call c_string_target
        push hl
        ex de,hl
        call c_gen_string
        pop hl
; c_store_string: code that copies the string at HL to where a string
; variable is.
; In: HL = its node, for which c_string_target was called before the
;     string was worked out
c_store_string:
        call c_str_direct
        jr nz,css_far
        push hl
        call nd_b
        ex de,hl
        call c_address_of
        ld a,#11                ; ld de,variable
        call c_emit_op_word
        pop hl
        jr css_copy
css_far:
        ld a,#D1                ; pop de
        call c_emit
css_copy:
        call nd_a
        ex de,hl
        inc hl
        inc hl
        ld a,(hl)               ; an array has its dimension first,
        ld de,S_FIRST-S_DIMS    ; and then the capacity
        or a
        jr z,css_capacity
        ld de,S_SECOND-S_DIMS
css_capacity:
        add hl,de
        ld a,#3E                ; ld a,capacity
        call c_emit
        ld a,(hl)
        call c_emit
        ld hl,SB_STR_COPY
        jp c_call

; c_string_target: before the string that goes there is worked out: code
; for where an element of an array is, if that must be worked out too.
; In: HL = the N_STRVAR node. Destroys: AF
c_string_target:
        call c_str_direct
        ret z
        push hl
        push de
        call nd_b
        ex de,hl
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        pop de
        pop hl
        ret
cso_number:
        push ix
        push hl
        pop ix                  ; IX = the target
        push de
        ld a,(ix+N_OP)
        cp KIND_BYTE
        jr z,cso_byte
        call c_is_direct
        jr nz,cso_word_far
        pop hl
        call c_gen16
        NA_HL
        call c_address_of
        ld a,#22                ; ld (nn),hl
        call c_emit_op_word
        pop ix
        ret
cso_word_far:
        NA_HL
        call c_gen16            ; the address
        pop hl
        pop ix
; The word that the node HL is, to the address the code has in HL.
c_store_word_at_hl:
        call c_is_simple
        jr nz,csw_long
        ld a,1
        call c_load
        jr csw_store
csw_long:
        ld a,#E5                ; push hl
        call c_emit
        call c_gen16
        call c_emits
        defb 2,#EB,#E1          ; ex de,hl / pop hl
csw_store:
        call c_emits
        defb 3,#73,#23,#72      ; ld (hl),e / inc hl / ld (hl),d
        ret
cso_byte:
        call c_is_direct
        jr nz,cso_byte_far
        pop de
        push de
        call c_step_of
        jr c,cso_byte_plain
        ld b,#34                ; inc (hl)
        cp 1
        jr z,cso_byte_step
        inc b                   ; dec (hl)
        cp 255
        jr nz,cso_byte_plain
cso_byte_step:
        pop de
        push bc
        NA_HL
        call c_address_of
        ld a,#21                ; ld hl,nn
        call c_emit_op_word
        pop af
        call c_emit
        pop ix
        ret
cso_byte_plain:
        pop hl
        call c_gen8
        NA_HL
        call c_address_of
        ld a,#32                ; ld (nn),a
        call c_emit_op_word
        pop ix
        ret
cso_byte_far:
        NA_HL
        call c_gen16
        pop hl
        pop ix
; The byte that the node HL is, to the address the code has in HL.
c_store_byte_at_hl:
        ld a,(hl)
        cp N_CONST
        jr nz,csb_simple
        ld a,#36                ; ld (hl),n
        call c_emit
        inc hl
        inc hl
        inc hl
        ld a,(hl)
        jp c_emit
csb_simple:
        call c_is_simple8
        jr nz,csb_long
        call c_load_a
        ld a,#77                ; ld (hl),a
        jp c_emit
csb_long:
        ld a,#E5
        call c_emit
        call c_gen8
        call c_emits
        defb 2,#E1,#77
        ret

; c_suited: the value as the target wants it: fixed point or not.
; In: HL = the target, DE = the value. Out: DE = the value
; Destroys: AF, B
c_suited:
        ld a,(c_st_pos)
        ld b,a
; In: B = the place for an error
c_suited_b:
        call c_is_string
        ret z
        push hl
        inc hl
        ld a,(hl)
        ex de,hl
        or a
        jr z,csu_int
        call c_to_fixed
        jr csu_done
csu_int:
        call c_to_int
csu_done:
        ex de,hl
        pop hl
        ret

; c_step_of: for `v = v + k` and `v = v - k`, k.
; In: HL = the target, a variable; DE = the value
; Out: A = the low byte of k if k is 1 or -1; else carry
; Destroys: BC, DE, F
c_step_of:
        push hl
        push ix
        push de
        pop ix                  ; IX = the value
        ld a,(ix+N_TYPE)
        cp N_BIN
        jr nz,csp_none
        ld a,(ix+N_OP)
        cp '+'
        jr z,csp_sum
        cp '-'
        jr nz,csp_none
csp_sum:
        ex de,hl                ; DE = the target
        NA_HL                   ; HL = the left of the value
        call c_is_direct
        jr nz,csp_none
        ; The same symbol?
        push hl
        push de
        call nd_b
        ld b,d
        ld c,e
        pop hl
        call nd_b
        ex de,hl
        or a
        sbc hl,bc
        pop bc                  ; BC = the left of the value; DE = the target
        jr nz,csp_none
        ; At the same offset?
        ex de,hl
        call nd_a
        ex de,hl
        call nd_b               ; DE = the offset of the target
        push de
        ld h,b
        ld l,c
        call nd_a
        ex de,hl
        call nd_b
        pop hl
        or a
        sbc hl,de
        jr nz,csp_none
        NB_HL                   ; the right of the value
        call gb_const_of
        jr nz,csp_none
        ld a,(ix+N_OP)
        cp '-'
        jr nz,csp_k
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
csp_k:
        ld a,d                  ; 1 or -1?
        or a
        jr nz,csp_minus
        ld a,e
        cp 1
        jr nz,csp_none
        jr csp_done
csp_minus:
        and e
        inc a
        jr nz,csp_none
        ld a,255
csp_done:
        pop ix
        pop hl
        or a
        ret
csp_none:
        pop ix
        pop hl
        scf
        ret

; --- jumps ----------------------------------------------------------------------

; A name that is a label. Out: HL = its address, as far as it is known
c_label_operand:
        call c_label_name
        call c_use_label
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; c_check: for the editor: where a program may go round again, the
; runtime looks at ESC and at the stack.
; Destroys: AF
c_check:
        ld a,(c_debug)
        or a
        ret z
        push hl
        ld hl,SB_DEBUG
        call c_call
        pop hl
        ret

st_goto:
        call c_label_operand
        call c_check
        ld a,#C3
        jp c_emit_op_word

st_gosub:
        call c_label_operand
        call c_check
        jp c_call

st_return:
        jp c_leave

st_end:
        ld hl,SB_END
        ld a,#C3
        jp c_emit_op_word

; ON n GOTO a, b, c: a call of the runtime, then how many and where to.
st_on:
        call c_expression
        call c_integer_st
        push hl
        ld a,TK_GOTO
        call c_accept_sym
        ld de,SB_ON_GOTO
        jr z,son_entry
        ld a,TK_GOSUB
        call c_expect_sym
        ld de,SB_ON_GOSUB
son_entry:
        push de
        ld (st_tokens),iy
        ld c,0
son_count:
        push bc
        call c_label_name
        call c_use_label
        pop bc
        inc c
        ld a,','
        call c_accept_sym
        jr z,son_count
        ld a,c
        ld (st_count),a
        pop de
        pop hl
        push de
        call c_check
        call c_gen16
        pop hl
        call c_call
        ld a,(st_count)
        call c_emit
        push iy
        ld iy,(st_tokens)
        ld a,(st_count)
        ld b,a
son_word:
        push bc
        call c_label_operand
        call c_emit_word
        pop bc
        ld a,','
        call c_accept_sym
        djnz son_word
        pop iy
        ret

; --- text, screen, memory ---------------------------------------------------------

st_print:
        ld a,1
        ld (st_flag),a          ; a new line after it all
spr_item:
        call c_at_stop
        jr z,spr_end
        ld a,';'
        call c_accept_sym
        jr nz,spr_value
        xor a
        ld (st_flag),a
        jr spr_item
spr_value:
        ld hl,(c_node_base)
        ld (c_node_next),hl
        call c_expression
        ld a,1
        ld (st_flag),a
        ld a,(hl)
        cp N_STRLIT
        jr nz,spr_string
        push hl
        ld hl,SB_PRINT_LIT
        call c_call
        pop hl
        call nd_a               ; E = where it starts, D = its length
        ld a,d
        call c_emit
        or a
        jr z,spr_next
        ld b,a
        ld l,e
        ld h,XBUF/256
spr_char:
        ld a,(hl)
        inc hl
        call c_emit
        djnz spr_char
        jr spr_next
spr_string:
        call c_is_string
        jr nz,spr_number
        call c_gen_string
        ld hl,SB_PRINT_STR
        call c_call
        jr spr_next
spr_number:
        push hl
        call c_gen16
        pop hl
        inc hl
        ld a,(hl)
        or a
        ld hl,SB_PRINT_INT
        jr z,spr_call
        ld hl,SB_PRINT_FIX
spr_call:
        call c_call
spr_next:
        ld a,';'
        call c_at_sym
        jr z,spr_item
        call c_at_stop
        jp nz,c_syntax
spr_end:
        ld a,(st_flag)
        or a
        ret z
        ld hl,SB_NEWLINE
        jp c_call

; c_command_arguments: the arguments of a statement: integers, with
; commas between them.
; In: D = the fewest there may be, E = the most
; Out: c_args = their nodes, A = c_argc = how many
c_command_arguments:
        ld b,0
        call c_at_stop
        jr z,cca_counted
cca_argument:
        push de
        push bc
        call c_expression
        call c_integer_st
        pop bc
        pop de
        ld a,b
        cp 5
        jr nc,cca_next
        push de
        ex de,hl
        ld hl,c_args
        add a,a
        add a,l
        ld l,a
        jr nc,cca_put
        inc h
cca_put:
        ld (hl),e
        inc hl
        ld (hl),d
        pop de
cca_next:
        inc b
        ld a,','
        call c_accept_sym
        jr z,cca_argument
cca_counted:
        ld a,b
        cp d
        jr c,cca_wrong
        ld a,e
        cp b
        jr c,cca_wrong
        ld a,b
        ld (c_argc),a
        ret
cca_wrong:
        ld a,13
        jp c_error_st

; A command of the runtime.
; In: HL = its entry in c_commands, C = its keyword
c_command:
        cp TK_FLIP
        jr nz,cc_entry
        ld (c_flip),a           ; a second screen at #4000: the variables go above it
cc_entry:
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push de                 ; the runtime's entry
        push bc
        ld d,(hl)
        inc hl
        ld e,(hl)
        call c_command_arguments
        pop bc
        ld b,a
        ld a,c
        cp TK_SOUND
        jr nz,ccm_arguments
        ld a,b
        cp 3
        jr nz,ccm_arguments
        ld hl,0                 ; no time given: until changed
        xor a
        call c_new_const
        ld (c_args+6),hl
        ld b,4
        ld a,b
        ld (c_argc),a
ccm_arguments:
        push bc
        ld a,b
        or a
        call nz,c_arguments
        pop bc
        ld a,c
        cp TK_INK
        jr nz,ccm_border
        ld a,b
        cp 2
        jr nz,ccm_call
        call c_emits            ; one colour: both the same
        defb 2,#42,#4B          ; ld b,d / ld c,e
        jr ccm_call
ccm_border:
        cp TK_BORDER
        jr nz,ccm_call
        dec b
        jr nz,ccm_call
        call c_emits
        defb 2,#54,#5D          ; ld d,h / ld e,l
ccm_call:
        pop hl
        jp c_call

st_randomize:
        ld de,#0001
        call c_command_arguments
        or a
        jr z,sra_time
        ld hl,(c_args)
        call c_gen16
        jr sra_call
sra_time:
        ld hl,SB_TIME
        call c_call
sra_call:
        ld hl,SB_RANDOMIZE
        jp c_call

st_poke:
        ld de,#0202
        call c_command_arguments
        ld hl,(c_args)
        ld de,(c_args+2)
        ld a,(hl)
        cp N_CONST
        jr nz,spo_far
        push hl
        ex de,hl
        call c_gen8
        pop hl
        call nd_a
        ex de,hl
        ld a,#32                ; ld (nn),a
        jp c_emit_op_word
spo_far:
        push de
        call c_gen16
        pop hl
        jp c_store_byte_at_hl

st_dpoke:
        ld de,#0202
        call c_command_arguments
        ld hl,(c_args)
        ld de,(c_args+2)
        ld a,(hl)
        cp N_CONST
        jr nz,sdp_far
        push hl
        ex de,hl
        call c_gen16
        pop hl
        call nd_a
        ex de,hl
        ld a,#22                ; ld (nn),hl
        jp c_emit_op_word
sdp_far:
        push de
        call c_gen16
        pop hl
        jp c_store_word_at_hl

st_call:
        ld de,#0101
        call c_command_arguments
        ld hl,(c_args)
        ld a,(hl)
        cp N_CONST
        jr nz,sca_address
        call nd_a
        ex de,hl
        jp c_call
sca_address:
        cp N_ADDR
        jr nz,sca_far
        call c_address_of
        jp c_call
sca_far:
        call c_gen16
        ld hl,SB_JPHL
        jp c_call

; --- declarations -----------------------------------------------------------------

; A name that is not yet one of the program's. It goes to c_name.
; Out: B = where it is
c_new_name:
        call c_expect_name
        push bc
        call c_find_declared
        pop bc
        ret c
        ld a,10
        jp c_error_b

; c_retake: the name of the token HL goes to c_name again.
c_retake:
        push iy
        push hl
        pop iy
        call c_take_name
        pop iy
        ret

st_const:
        push iy                 ; the name
        call c_new_name
        call c_name_end
        cp '$'
        ld a,7
        jp z,c_error_b
        ld a,'='
        call c_expect_sym
        ld b,(iy+K_POS)
        push bc
        call c_expression
        pop bc
        ld a,(hl)
        cp N_CONST
        ld a,9
        jp nz,c_error_b
        inc hl
        ld c,(hl)               ; 1 if fixed point
        call nd_a_from_1
        pop hl
        push de
        push bc
        call c_retake
        call c_find_declared
        ld a,h
        or l
        jr nz,sco_have
        ld hl,c_symbol_heads
        ld a,S_SIZE
        call c_add
sco_have:
        pop bc
        pop de
        ld a,(c_pass)
        ld (hl),a
        inc hl
        ld (hl),KIND_CONST
        inc hl
        ld (hl),c
        inc hl
        ld (hl),e
        inc hl
        ld (hl),d
        ret
; DE = the word at N_A of the node whose N_FIXED is at HL.
nd_a_from_1:
        inc hl
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ret

st_byte:
        call c_new_name
        call c_name_end
        cp '$'
        jr z,sby_wrong
        cp '!'
        jr z,sby_wrong
        ld a,KIND_BYTE
        ld bc,1
        call c_declare
        ld a,','
        call c_accept_sym
        jr z,st_byte
        ret
sby_wrong:
        ld a,7
        jp c_error_b

st_dim:
        ld a,TK_BYTE
        call c_accept_sym
        ld a,0
        jr nz,sdi_kind
        inc a
sdi_kind:
        ld (st_flag),a          ; 1: an array of bytes
sdi_name:
        push iy                 ; the name
        call c_new_name
        ld a,b
        ld (st_pos2),a
        call c_name_end
        ld (st_mode),a          ; how the name ends
        ld c,a
        ld a,(st_flag)
        or a
        jr z,sdi_typed
        ld a,c
        cp '!'
        jp z,sdi_mismatch
        cp '$'
        jp z,sdi_mismatch
sdi_typed:
        ld a,c
        cp '$'
        jp nz,sdi_array
        ; A string with a capacity of its own, an array of strings, or
        ; both: name$ * 20, name$(9), name$(9) * 20.
        ld hl,#FFFF
        ld (sd_first),hl        ; not an array
        ld a,'('
        call c_accept_sym
        jr nz,sdi_capacity
        xor a
        call c_constant
        ld (sd_first),hl
        ld a,','
        call c_at_sym
        ld a,12
        jp z,sdi_error
        ld a,')'
        call c_expect_sym
        ld hl,(sd_first)
        bit 7,h
        jp nz,sdi_large
sdi_capacity:
        ld hl,STRING_CAPACITY
        ld (st_word),hl
        ld a,'*'
        call c_accept_sym
        jr nz,sdi_no_capacity
        xor a
        call c_constant
        ld a,h
        or a
        jp nz,sdi_large
        or l
        jp z,sdi_large
        ld (st_word),hl
        jr sdi_string
sdi_no_capacity:
        ld hl,(sd_first)
        inc hl
        ld a,h
        or l
        jp z,c_syntax           ; neither
sdi_string:
        ld hl,(sd_first)
        inc hl                  ; how many strings
        ld a,h
        or l
        jr nz,sdi_strings
        inc hl
sdi_strings:
        ex de,hl
        ld hl,(st_word)
        inc hl
        call c_mul_check
        jp c,sdi_too_much
        ld (sd_second),hl       ; the bytes of them all
        pop hl
        call c_retake
        ld bc,(sd_second)
        ld a,KIND_STR
        call c_declare
        push hl
        pop ix
        ld a,(st_word)
        ld (ix+S_FIRST),a
        ld hl,(sd_first)
        inc hl
        ld a,h
        or l
        jp z,sdi_next
        dec hl
        ld (ix+S_DIMS),1
        ld (ix+S_FIRST),l
        ld (ix+S_FIRST+1),h
        ld a,(st_word)
        ld (ix+S_SECOND),a
        jp sdi_next
sdi_mismatch:
        ld a,7
        jp SDI_ERROR
sdi_large:
        ld a,8
sdi_error:
        ld hl,st_pos2
        ld c,(hl)
        jp c_error_at
sdi_array:
        ld a,'('
        call c_expect_sym
        xor a
        call c_constant
        ld (sd_first),hl
        ld hl,0
        ld (sd_second),hl
        ld a,1
        ld (st_count),a
        ld a,','
        call c_accept_sym
        jr nz,sdi_closed
        xor a
        call c_constant
        ld (sd_second),hl
        ld a,2
        ld (st_count),a
sdi_closed:
        ld a,')'
        call c_expect_sym
        ld hl,(sd_first)
        bit 7,h
        jr nz,sdi_large
        inc hl
        ex de,hl
        ld hl,(sd_second)
        bit 7,h
        jr nz,sdi_large
        inc hl
        call c_mul_check        ; the elements
        jr c,sdi_too_much
        ld a,(st_flag)
        or a
        jr nz,sdi_sized
        add hl,hl               ; two bytes each
        jr c,sdi_too_much
sdi_sized:
        ld (st_word),hl
        pop hl
        call c_retake
        ld a,(st_flag)
        or a
        ld a,KIND_BYTE
        jr nz,sdi_declare
        ld a,(st_mode)
        cp '!'
        ld a,KIND_FIX
        jr z,sdi_declare
        ld a,KIND_INT
sdi_declare:
        ld bc,(st_word)
        call c_declare
        push hl
        inc hl
        inc hl
        ld a,(st_count)
        ld (hl),a
        ld de,S_FIRST-S_DIMS
        add hl,de
        ld de,(sd_first)
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld de,(sd_second)
        ld (hl),e
        inc hl
        ld (hl),d
        pop hl
sdi_next:
        ld a,','
        call c_accept_sym
        jp z,sdi_name
        ret
sdi_too_much:
        ld a,22
        jp SDI_ERROR

; c_mul_check: HL = HL * DE, both unsigned; carry if it passes 65535.
; Destroys: AF, BC, DE
c_mul_check:
        ld b,h
        ld c,l
        ld hl,0
        ld a,16
cmk_bit:
        add hl,hl
        ret c
        ex de,hl
        add hl,hl
        ex de,hl
        jr nc,cmk_next
        add hl,bc
        ret c
cmk_next:
        dec a
        jr nz,cmk_bit
        ret
