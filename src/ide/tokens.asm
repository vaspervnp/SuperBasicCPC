; SuperBasic CPC IDE - a line of text to its stored form, and back
;
; docs/TOKENS.md is what this does, and tools/sbtokens.py is the same in
; Python: the tests hold the two to the same bytes. The keyword tables
; are written from src/tokens.def (keywords.inc).

ERR_BAD_CHAR    equ 2
ERR_TOO_LONG    equ 3
BODY_MOST       equ 252         ; bytes of a body: a stored line is 255 at most

; ed_asked: what the compiler asks of the editor, through x_keyword.
; In:  A = the length of a name at HL: carry if it is a keyword.
;      A = 0: the D characters at HL become a stored line at XBUF, as
;      tk_tokenize has it
ed_asked:
        or a
        jp nz,kw_find
        ld b,d
        ; fall through

; tk_tokenize: the stored form of a line of text, at XBUF.
; In:  HL = the text, B = its length
; Out: carry if it cannot be stored: A = ERR_BAD_CHAR or ERR_TOO_LONG,
;      C = how far into the text
; Destroys: AF, BC, DE, HL
;
; Inside: HL = the next character, B = characters left, DE = where the
; next byte of the body goes, C = room left in the body.
tk_tokenize:
        ld (tk_sp),sp
        ld (tk_text),hl
        ; Blanks at the end are dropped.
        ld e,b
        ld d,0
        add hl,de
tk_trim:
        ld a,b
        or a
        jr z,tk_trimmed
        dec hl
        ld a,(hl)
        cp ' '
        jr z,tk_trim_one
        cp 9
        jr nz,tk_trimmed
tk_trim_one:
        dec b
        jr tk_trim
tk_trimmed:
        ld hl,(tk_text)
        ; Blanks at the start are counted: a tab is two.
        ld c,0
tk_indent:
        ld a,b
        or a
        jr z,tk_indented
        ld a,(hl)
        cp ' '
        jr z,tk_indent_one
        cp 9
        jr nz,tk_indented
        inc c
        jp z,tk_long
tk_indent_one:
        inc c
        jp z,tk_long
        inc hl
        dec b
        jr tk_indent
tk_indented:
        ld a,c
        ld (XBUF+1),a
        ld de,XBUF+2
        ld c,BODY_MOST

tk_next:
        ld a,b
        or a
        jp z,tk_done
        ld a,(hl)
        cp '"'
        jr z,tk_string
        cp 39
        jr z,tk_rest
        cp '&'
        jr z,tk_amp
        call tk_is_letter
        jp c,tk_name
        cp 9
        jr z,tk_one
        cp ' '
        jp c,tk_bad
        cp #7F
        jp nc,tk_bad
        cp '<'
        jp z,tk_symbol
        cp '>'
        jp z,tk_symbol
tk_one:
        call tk_take
        jr tk_next

; A string: as it is, to the quote that ends it or to the end of the line.
tk_string:
        call tk_take
tk_string_more:
        ld a,b
        or a
        jp z,tk_done
        ld a,(hl)
        cp '"'
        push af
        call tk_take
        pop af
        jr nz,tk_string_more
        jr tk_next

; A comment, or what follows REM: the rest of the line as it is.
tk_rest:
        ld a,b
        or a
        jp z,tk_done
        call tk_take
        jr tk_rest

; &: a number if hexadecimal digits follow, or H and hexadecimal digits,
; or X and binary digits. Its letters are then not names.
tk_amp:
        ld a,b
        cp 2
        jr c,tk_one
        inc hl
        ld a,(hl)
        dec hl
        call tk_is_hex
        jr c,tk_amp_hex
        and #DF                 ; a letter in upper case
        cp 'X'
        jr z,tk_amp_x
        cp 'H'
        jr nz,tk_one
        call tk_third
        call tk_is_hex
        jr nc,tk_one
        call tk_take            ; the &; the H goes with the digits' loop
        call tk_take
        jr tk_amp_digits
tk_amp_hex:
        call tk_take
tk_amp_digits:
        ld a,b
        or a
        jp z,tk_done
        ld a,(hl)
        call tk_is_hex
        jp nc,tk_next
        call tk_take
        jr tk_amp_digits
tk_amp_x:
        call tk_third
        call tk_is_bin
        jr nc,tk_one
        call tk_take
        call tk_take
tk_amp_bits:
        ld a,b
        or a
        jp z,tk_done
        ld a,(hl)
        call tk_is_bin
        jp nc,tk_next
        call tk_take
        jr tk_amp_bits

; A = the character two on from HL, or 0 if the line ends before it.
tk_third:
        ld a,b
        cp 3
        ld a,0
        ret c
        inc hl
        inc hl
        ld a,(hl)
        dec hl
        dec hl
        ret

; A name: letters, digits and _, then one of $ % ! if it is there. The
; whole of it may be a keyword.
tk_name:
        push de
        push hl
        ld e,0                  ; its length
        ld d,b                  ; characters left, counted down
tk_name_scan:
        inc hl
        inc e
        dec d
        jr z,tk_name_end
        ld a,(hl)
        call tk_is_name_char
        jr c,tk_name_scan
        cp '$'
        jr z,tk_name_mark
        cp '%'
        jr z,tk_name_mark
        cp '!'
        jr nz,tk_name_end
tk_name_mark:
        inc e
tk_name_end:
        pop hl
        ld a,e
        ld (tk_length),a
        pop de
        call kw_find
        jr c,tk_keyword
        ld a,(tk_length)
tk_name_copy:
        push af
        call tk_take
        pop af
        dec a
        jr nz,tk_name_copy
        jp tk_next
tk_keyword:
        push af
        call tk_emit_one
        ld a,(tk_length)
        push bc
        ld c,a
        ld b,0
        add hl,bc
        pop bc
        neg
        add a,b
        ld b,a
        pop af
        cp KW_REM
        jp z,tk_rest
        jp tk_next

; < or >: with the character after it, perhaps one of the symbols.
tk_symbol:
        ld a,b
        cp 2
        jp c,tk_one
        push de
        ld de,kw_symbols
tk_symbol_try:
        ld a,(de)
        or a
        jr z,tk_symbol_none
        push de
        inc de
        ld a,(de)
        cp (hl)
        jr nz,tk_symbol_other
        inc de
        inc hl
        ld a,(de)
        cp (hl)
        dec hl
        jr nz,tk_symbol_other
        inc de
        ld a,(de)               ; its token
        pop de
        pop de
        call tk_emit_one
        inc hl
        inc hl
        dec b
        dec b
        jp tk_next
tk_symbol_other:
        pop de
        inc de
        inc de
        inc de
        inc de
        jr tk_symbol_try
tk_symbol_none:
        pop de
        jp tk_one

tk_done:
        ld a,BODY_MOST+3
        sub c
        ld (XBUF),a
        xor a
        ld (de),a
        ret

tk_long:
        ld a,ERR_TOO_LONG
        jr tk_fail
tk_bad:
        ld a,ERR_BAD_CHAR
tk_fail:
        ld sp,(tk_sp)
        ld de,(tk_text)
        or a
        sbc hl,de
        ld c,l
        scf
        ret

; tk_take: the character at HL goes to the body as it is.
tk_take:
        ld a,(hl)
        inc hl
        dec b
        cp 9
        jr nz,tk_emit_one
        ld a,' '                ; a tab is two spaces
        call tk_emit_one
        ld a,' '
; tk_emit_one: A goes to the body.
tk_emit_one:
        inc c
        dec c
        jr z,tk_long
        ld (de),a
        inc de
        dec c
        ret

; Kinds of character. Carry if A is of the kind; A is kept.
tk_is_letter:
        cp 'A'
        jr c,tk_is_not
        cp 'Z'+1
        ret c
        cp 'a'
        jr c,tk_is_not
        cp 'z'+1
        ret
tk_is_not:
        or a
        ret
tk_is_digit:
        cp '0'
        jr c,tk_is_not
        cp '9'+1
        ret
tk_is_name_char:
        call tk_is_letter
        ret c
        call tk_is_digit
        ret c
        cp '_'
        scf
        ret z
        or a
        ret
tk_is_hex:
        call tk_is_digit
        ret c
        cp 'A'
        jr c,tk_is_not
        cp 'F'+1
        ret c
        cp 'a'
        jr c,tk_is_not
        cp 'f'+1
        ret
tk_is_bin:
        cp '0'
        scf
        ret z
        cp '1'
        scf
        ret z
        or a
        ret

; tk_lower: A in lower case, if it is a capital letter.
tk_lower:
        cp 'A'
        ret c
        cp 'Z'+1
        ret nc
        add a,32
        ret

; kw_find: is a name a keyword?
; In:  HL = the name, which starts with a letter; A = its length
; Out: carry and A = its token if it is
; Keeps: BC, DE, HL
kw_find:
        push hl
        push bc
        push de
        ld c,a
        ld a,(hl)
        call tk_lower
        sub 'a'
        add a,a
        ld e,a
        ld d,0
        push hl
        ld hl,kw_letters
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)               ; DE = the keywords with that first letter
        pop hl
        ld a,d
        or e
        jr z,kw_find_none
kw_find_entry:
        ld a,(de)
        or a
        jr z,kw_find_none
        cp c
        jr nz,kw_find_other
        push hl
        push de
        inc de
        ld b,c
kw_find_compare:
        ld a,(hl)
        call tk_lower
        ex de,hl
        cp (hl)
        ex de,hl
        jr nz,kw_find_differ
        inc hl
        inc de
        djnz kw_find_compare
        ld a,(de)               ; the token
        pop de
        pop hl
        scf
        jr kw_find_done
kw_find_differ:
        pop de
        pop hl
kw_find_other:
        ld a,(de)
        add a,2
        add a,e
        ld e,a
        jr nc,kw_find_entry
        inc d
        jr kw_find_entry
kw_find_none:
        or a
kw_find_done:
        pop de
        pop bc
        pop hl
        ret

; tk_detokenize: the text of a stored line, keywords in lower case.
; In:  HL = the stored line, DE = where the text goes (255 bytes)
; Out: A = B = its length; text past 255 characters is left out.
;      d_cls has, for each character, 0, KEYWORD or QUOTED
; Destroys: C, DE, HL
tk_detokenize:
        inc hl
        ld b,(hl)               ; the indent
        inc hl
        ld c,0                  ; characters written
        xor a
        ld (tk_state),a
        ld (tk_class),a
        inc b
        jr tk_detok_indent
tk_detok_space:
        ld a,' '
        call tk_detok_put
tk_detok_indent:
        djnz tk_detok_space
tk_detok_next:
        ld a,(hl)
        inc hl
        or a
        jr z,tk_detok_done
        ld b,a
        ld a,(tk_state)
        or a
        jr nz,tk_detok_inside
        ld a,b
        cp #80
        jr nc,tk_detok_token
        cp '"'
        jr nz,tk_detok_not_quote
        ld a,1                  ; in a string
        ld (tk_state),a
        ld a,QUOTED
        ld (tk_class),a
        jr tk_detok_plain
tk_detok_not_quote:
        cp 39
        jr nz,tk_detok_plain
tk_detok_raw:
        ld a,2                  ; in a comment
        ld (tk_state),a
        ld (tk_class),a         ; QUOTED is 2 too
tk_detok_plain:
        ld a,b
        call tk_detok_put
        jr tk_detok_next
tk_detok_inside:
        dec a
        jr nz,tk_detok_plain
        ld a,b
        cp '"'
        jr nz,tk_detok_plain
        call tk_detok_put       ; the quote that ends the string
        xor a
        ld (tk_state),a
        ld (tk_class),a
        jr tk_detok_next
tk_detok_token:
        cp KW_REM
        jr nz,tk_detok_spell
        ld a,2
        ld (tk_state),a
        ld a,b
tk_detok_spell:
        push af
        ld a,KEYWORD
        ld (tk_class),a
        pop af
        push hl
        push de
        sub #80
        add a,a
        ld e,a
        ld d,0
        ld hl,kw_index
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ex de,hl                ; HL = the keyword's entry
        pop de
        ld a,h
        or l
        jr z,tk_detok_spelled   ; no keyword has this value
        ld b,(hl)
tk_detok_letter:
        inc hl
        ld a,(hl)
        call tk_detok_put
        djnz tk_detok_letter
tk_detok_spelled:
        ld a,(tk_state)
        and 2                   ; after REM, a comment; else plain again
        ld (tk_class),a
        pop hl
        jp tk_detok_next
tk_detok_done:
        ld a,c
        ld b,a
        ret
; A character of the text; with it, in d_cls, the way it is to be drawn
; where there are colours.
tk_detok_put:
        inc c
        jr z,tk_detok_full
        ld (de),a
        inc de
        push hl
        ld h,d_cls/256
        ld l,c
        dec l
        ld a,(tk_class)
        ld (hl),a
        pop hl
        ret
tk_detok_full:
        dec c
        ret
