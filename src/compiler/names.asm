; SuperBasic CPC compiler - names and labels
;
; They are in base memory, above the window the compiler runs in: from
; the compiler's tokens down, as they are met.
;
; An entry: the address of the next of its chain (0 at the end), the
; length of the name, the name in small letters, and then what is known
; of it: S_ for a variable or a constant, L_ for a label. A name with $ or
; ! at its end has it as part of the name. The entry's address, for the
; rest of the compiler, is that of what follows the name.
;
; There are sixteen chains of each kind: a name is in the one that the sum
; of its characters says.
;
; A name that is a procedure's own (a parameter, a LOCAL, a label written
; with a dot) has one more character at its end in the table: #80 and the
; number of the procedure. c_extra is that character, or 0, for c_find and
; c_add; c_name itself is always the name as it was written.

; c_take_name: the name of the token at IY -> c_name, in small letters.
; Destroys: AF, BC, DE, HL
c_take_name:
        ld l,(iy+K_VALUE)
        ld h,XBUF/256
        ld b,(iy+K_VALUE+1)
; c_set_name: the B characters at HL -> c_name, in small letters.
c_set_name:
        ld de,c_name
        ld a,b
        ld (de),a
        inc de
        ld c,0
ctn_char:
        ld a,(hl)
        inc hl
        cp 'A'
        jr c,ctn_put
        cp 'Z'+1
        jr nc,ctn_put
        or #20
ctn_put:
        ld (de),a
        inc de
        add a,c
        ld c,a
        djnz ctn_char
        ld a,c
        and 15
        add a,a
        ld (c_hash),a
        ret

; A = the last character of c_name. Destroys: F, HL
c_name_end:
        ld hl,c_name
        ld a,(hl)
        add a,l
        ld l,a
        jr nc,cne_at
        inc h
cne_at:
        ld a,(hl)
        ret

; c_find: look c_name up.
; In: HL = the sixteen chains
; Out: HL = the entry; or carry if there is none
; Destroys: AF, B, DE
c_find:
        ld a,(c_hash)
        add a,l
        ld l,a
        jr nc,cf_next
        inc h
cf_next:
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or h
        scf
        ret z
        push hl
        inc hl
        inc hl
        ld de,c_name
        ld a,(c_extra)
        or a
        ld a,(de)
        jr z,cf_length
        inc a
cf_length:
        cp (hl)
        jr nz,cf_other
        ld a,(de)
        ld b,a
cf_char:
        inc hl
        inc de
        ld a,(de)
        cp (hl)
        jr nz,cf_other
        djnz cf_char
        ld a,(c_extra)
        or a
        jr z,cf_found
        inc hl
        cp (hl)
        jr nz,cf_other
cf_found:
        inc hl
        pop de
        or a
        ret
cf_other:
        pop hl
        jr cf_next

; c_add: a new entry for c_name, at the head of its chain.
; In: HL = the sixteen chains, A = the bytes that follow the name
; Out: HL = the entry, those bytes zero
; Destroys: AF, BC, DE
c_add:
        ld c,a
        ld a,(c_hash)
        add a,l
        ld l,a
        jr nc,cad_chain
        inc h
cad_chain:
        push hl                 ; the chain
        ; Is there room above the window?
        ld a,(c_extra)
        or a
        ld a,(c_name)
        jr z,cad_size
        inc a
cad_size:
        add a,c
        add a,3
        ld e,a
        ld d,0
        ld hl,(c_heap)
        or a
        sbc hl,de
        ld a,h
        cp CMP_END/256
        jr c,c_names_full
        ld (c_heap),hl
        pop de                  ; DE = the chain, HL = the entry
        ld a,(de)
        ld (hl),a
        ld a,l
        ld (de),a
        inc hl
        inc de
        ld a,(de)
        ld (hl),a
        dec hl
        ld a,h
        ld (de),a
        inc hl
        inc hl
        ex de,hl
        ld hl,c_name
        ld a,(hl)
        inc a
        ld b,a
        push de                 ; where its length goes
cad_name:
        ld a,(hl)
        ld (de),a
        inc hl
        inc de
        djnz cad_name
        pop hl
        ld a,(c_extra)
        or a
        jr z,cad_plain
        ld (de),a
        inc de
        inc (hl)
cad_plain:
        ld h,d
        ld l,e
        ld b,c
        xor a
cad_zero:
        ld (de),a
        inc de
        djnz cad_zero
        ret
c_names_full:
        ld a,23
        jp c_error_line

; c_find_declared: c_name as a declaration would have it: the procedure's
; own if LOCAL is declaring it, else the program's.
; Out: as c_symbol_find
c_find_declared:
        ld a,(c_local)
        or a
        jr z,csy_global
        ld a,(c_scope)
        or #80
        jr csy_lookup

; c_symbol_find: the variable, constant or procedure that c_name is. In a
; procedure, a name of its own comes before one of the program's.
; Out: HL = its entry. Carry if it is not a name of this pass: then HL is
;      the entry it had in the first pass, or 0
; Destroys: AF, B, DE
c_symbol_find:
        ld a,(c_scope)
        or a
        jr z,csy_global
        or #80
        call csy_lookup
        ret nc
csy_global:
        xor a
; In: A = 0, or what makes the name a procedure's own
csy_lookup:
        ld (c_extra),a
        ld hl,c_symbol_heads
        call c_find
        jr c,csy_fixed
        ld a,(hl)
        inc a
        ret z                   ; always there
        ld a,(c_pass)
        cp (hl)
        ret z
        scf
        ret
csy_fixed:
        ld a,(c_extra)
        or a
        jr nz,csy_none
        ld hl,c_fixed_names
csy_next:
        ld a,(hl)
        or a
        jr z,csy_none
        push hl
        ld de,c_name
        ld a,(de)
        cp (hl)
        jr nz,csy_other
        ld b,a
csy_char:
        inc hl
        inc de
        ld a,(de)
        cp (hl)
        jr nz,csy_other
        djnz csy_char
        inc hl
        pop de
        or a
        ret
csy_other:
        pop hl
        ld a,(hl)
        add a,S_FIXED_SIZE+1
        add a,l
        ld l,a
        jr nc,csy_next
        inc h
        jr csy_next
csy_none:
        ld hl,0
        scf
        ret

; c_variable: the symbol of c_name, made as an integer, a fixed-point
; number or a string, as its end says, if it is new.
; Out: HL = its entry
; Destroys: AF, BC, DE
c_variable:
        call c_symbol_find
        ret nc
; In: HL = the entry of the first pass, or 0, as a lookup left it
cv_new:
        push hl
        call c_name_end
        pop hl
        cp '$'
        jr nz,cv_number
        ld a,KIND_STR
        ld bc,STRING_CAPACITY+1
        call c_declare_entry
        push hl
        ld de,S_FIRST
        add hl,de
        ld (hl),STRING_CAPACITY
        pop hl
        ret
cv_number:
        cp '!'
        ld a,KIND_FIX
        jr z,cv_declare
        ld a,KIND_INT
cv_declare:
        ld bc,2
        jr c_declare_entry

; c_declare: c_name is a variable from here on.
; In: A = its kind, BC = its bytes
; Out: HL = its entry, with its offset among the variables
; Destroys: AF, BC, DE
c_declare:
        push af
        push bc
        call c_find_declared
        pop bc
        pop de
        ld a,d
; In: HL = the entry of the first pass, or 0
c_declare_entry:
        push af
        ld a,h
        or l
        jr nz,cde_have
        push bc
        ld hl,c_symbol_heads
        ld a,S_SIZE
        call c_add
        pop bc
cde_have:
        pop af
        push hl
        ld e,a
        ld a,(c_pass)
        ld (hl),a
        inc hl
        ld (hl),e
        inc hl
        ld (hl),0
        inc hl
        call c_take_room
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),0
        inc hl
        ld (hl),0
        pop hl
        ret

; c_take_room: BC bytes among the variables.
; Out: DE = their offset. Destroys: AF, BC
c_take_room:
        push hl
        ld hl,(c_var_size)
        ld d,h
        ld e,l
        add hl,bc
        ld (c_var_size),hl
        pop hl
        ret nc
        ld a,1
        ld (c_over),a
        ret

; c_label_name: the name of a label goes to c_name, and is passed. With a
; dot before it, it is the label of that name of the procedure the line
; is in.
; Out: B = where the name is; c_extra is ready for c_label
; Destroys: AF, C, DE, HL
c_label_name:
        ld a,'.'
        call c_accept_sym
        ld a,0
        jr nz,cln_name
        ld a,(c_scope)
        or #80
cln_name:
        ld (c_extra),a
        jp c_expect_name

; c_label: the label that c_name is, made if it is new.
; In: c_extra, as c_label_name leaves it
; Out: HL = its entry; carry if it was made now
; Destroys: AF, BC, DE
c_label:
        ld hl,c_label_heads
        call c_find
        ret nc
        ld hl,c_label_heads
        ld a,L_SIZE
        call c_add
        scf
        ret

; c_use_label: c_name is a label used at the place B of the line.
; Out: HL = its entry
; Destroys: AF, BC, DE
c_use_label:
        push bc
        call c_label
        pop bc
        ret nc
        push hl
        ld de,L_LINE
        add hl,de
        ld de,(c_line)
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),b
        pop hl
        ret

; The names every program has: as entries, without the chain.
c_fixed_names:
        defb 4,'true',255,KIND_CONST,0
        defw -1,0
        defb 5,'false',255,KIND_CONST,0
        defw 0,0
        defb 6,'joy_up',255,KIND_CONST,0
        defw 1,0
        defb 8,'joy_down',255,KIND_CONST,0
        defw 2,0
        defb 8,'joy_left',255,KIND_CONST,0
        defw 4,0
        defb 9,'joy_right',255,KIND_CONST,0
        defw 8,0
        defb 9,'joy_fire2',255,KIND_CONST,0
        defw 16,0
        defb 8,'joy_fire',255,KIND_CONST,0
        defw 32,0
        defb 6,'key_up',255,KIND_CONST,0
        defw 0,0
        defb 9,'key_right',255,KIND_CONST,0
        defw 1,0
        defb 8,'key_down',255,KIND_CONST,0
        defw 2,0
        defb 8,'key_left',255,KIND_CONST,0
        defw 8,0
        defb 8,'key_copy',255,KIND_CONST,0
        defw 9,0
        defb 10,'key_return',255,KIND_CONST,0
        defw 18,0
        defb 9,'key_shift',255,KIND_CONST,0
        defw 21,0
        defb 8,'key_ctrl',255,KIND_CONST,0
        defw 23,0
        defb 9,'key_space',255,KIND_CONST,0
        defw 47,0
        defb 7,'key_esc',255,KIND_CONST,0
        defw 66,0
        defb 5,'key_q',255,KIND_CONST,0
        defw 67,0
        defb 5,'key_a',255,KIND_CONST,0
        defw 69,0
        defb 5,'key_o',255,KIND_CONST,0
        defw 34,0
        defb 5,'key_p',255,KIND_CONST,0
        defw 27,0
        defb 5,'key_z',255,KIND_CONST,0
        defw 71,0
        defb 5,'key_x',255,KIND_CONST,0
        defw 63,0
        defb 0
