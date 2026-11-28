; SuperBasic CPC compiler - the lexer: one stored line -> tokens
;
; The whole line is turned into tokens before any of it is compiled, so an
; error in how a number or a name is written comes before any other of the
; line.

; c_scan: the stored line at XBUF -> the tokens at c_token_base.
; Destroys: AF, BC, DE, HL, IX
c_scan:
        ld hl,XBUF+2
        ld ix,(c_token_base)
cs_next:
        ld a,(hl)
        or a
        jp z,cs_end
        cp ' '
        jr nz,cs_token
        inc hl
        jr cs_next
cs_token:
        ld b,a
        ld a,l
        sub 2
        ld (ix+K_POS),a
        ld a,b
        cp #80
        jr c,cs_plain
        cp TK_REM
        jp z,cs_end
cs_symbol:
        ld (ix+K_KIND),K_SYM
        ld (ix+K_VALUE),a
        ld (ix+K_VALUE+1),#FF   ; which level of operator it is: not asked yet
        inc hl
cs_added:
        ld de,K_SIZE
        add ix,de
        jr cs_next
cs_plain:
        cp "'"
        jp z,cs_end
        cp '"'
        jr z,cs_string
        cp '&'
        jp z,cs_hex
        call c_is_digit
        jr c,cs_number
        cp '.'
        jr nz,cs_word
        inc hl
        ld a,(hl)
        dec hl
        call c_is_digit
        jr c,cs_number
        ld a,'.'
        jr cs_symbol
cs_word:
        call c_is_letter
        jp c,cs_name
        jr cs_symbol

; A string: up to the next quote, or the end of the line.
cs_string:
        inc hl
        ld (ix+K_VALUE),l
        ld b,0
cst_char:
        ld a,(hl)
        or a
        jr z,cst_end
        inc hl
        cp '"'
        jr z,cst_end
        inc b
        jr cst_char
cst_end:
        ld (ix+K_VALUE+1),b
        ld (ix+K_KIND),K_STR
        jp CS_ADDED

; A number. With a point in it, it is fixed point.
cs_number:
        xor a
        ld (cs_over),a
        ld de,0
csn_digit:
        ld a,(hl)
        call c_is_digit
        jr nc,csn_whole
        sub '0'
        push hl
        ld h,d
        ld l,e
        add hl,hl
        call c,cs_too_large
        ld d,h
        ld e,l
        add hl,hl
        call c,cs_too_large
        add hl,hl
        call c,cs_too_large
        add hl,de
        call c,cs_too_large
        ld e,a
        ld d,0
        add hl,de
        call c,cs_too_large
        ex de,hl
        pop hl
        inc hl
        jr csn_digit
csn_whole:
        cp '.'
        jr z,csn_fixed
        ld a,(cs_over)
        or a
        jp nz,cs_error_8
cs_add_number:
        ld (ix+K_KIND),K_NUM
        ld (ix+K_VALUE),e
        ld (ix+K_VALUE+1),d
        jp CS_ADDED

; The decimals, to the nearest sixteenth, a half going up: half of one
; more than 32 times the fraction. The fraction is doubled five times as
; the decimal digits it is, where it stands, and the bits of the answer
; are what comes out at its top each time.
csn_fixed:
        ld (cs_whole),de
        inc hl
        ld (cs_first),hl
        ld b,0
csf_count:
        ld a,(hl)
        call c_is_digit
        jr nc,csf_counted
        inc hl
        inc b
        jr csf_count
csf_counted:
        ld (cs_after),hl
        ld a,b
        ld (cs_count),a
        ld bc,#0500
csf_double:
        push bc
        ld hl,(cs_after)
        ld a,(cs_count)
        or a
        jr z,csf_bit            ; no decimals: no carry
        ld b,a
        or a
csf_digit:
        dec hl
        ld a,(hl)
        adc a,a                 ; twice the digit and the carry, and #60
        sub #60
        cp 10
        jr c,csf_small
        sub 10
        add a,'0'
        ld (hl),a
        scf
        jr csf_digit_done
csf_small:
        add a,'0'
        ld (hl),a
        or a
csf_digit_done:
        djnz csf_digit
csf_bit:
        pop bc
        rl c
        djnz csf_double
        ld a,c
        inc a
        srl a
        ld c,a                  ; the sixteenths: 0 to 16
        ld a,(cs_over)
        or a
        jr nz,cs_error_8
        ld hl,(cs_whole)
        ld a,h
        and #F0
        jr nz,cs_error_8
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld b,0
        add hl,bc
        jr c,cs_error_8
        bit 7,h
        jr nz,cs_error_8
        ld (ix+K_KIND),K_FIX
        ld (ix+K_VALUE),l
        ld (ix+K_VALUE+1),h
        ld hl,(cs_after)
        jp cs_added

cs_too_large:
        push af
        ld a,1
        ld (cs_over),a
        pop af
        ret
cs_error_8:
        ld a,8
cs_error:
        ld c,(ix+K_POS)
        jp c_error_at

; &1F, &H1F or &X101.
cs_hex:
        xor a
        ld (cs_over),a
        ld de,0
        inc hl
        ld a,(hl)
        or #20
        cp 'x'
        jr nz,csh_h
        inc hl
        ld a,(hl)
        dec hl
        cp '0'
        jr z,csh_binary
        cp '1'
        jr z,csh_binary
        jr csh_plain
csh_h:
        cp 'h'
        jr nz,csh_plain
        inc hl
        ld a,(hl)
        dec hl
        call c_hex_digit
        jr nc,csh_plain
        inc hl
csh_plain:
        ld a,(hl)
        call c_hex_digit
        ld a,1
        jp nc,CS_ERROR
csh_digit:
        ld a,(hl)
        call c_hex_digit
        jr nc,csh_done
        ld b,a
        ld a,d
        and #F0
        call nz,cs_too_large
        ex de,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,l
        or b
        ld l,a
        ex de,hl
        inc hl
        jr csh_digit
csh_binary:
        inc hl
csb_digit:
        ld a,(hl)
        cp '0'
        jr z,csb_bit
        cp '1'
        jr nz,csh_done
csb_bit:
        bit 7,d
        call nz,cs_too_large
        rra
        rl e
        rl d
        inc hl
        jr csb_digit
csh_done:
        ld a,(cs_over)
        or a
        jr nz,cs_error_8
        jp cs_add_number

; A name: letters, digits and _, then perhaps $, ! or %. The % says
; nothing a name without it does not, and is left out.
cs_name:
        ld (ix+K_VALUE),l
        ld b,0
csm_char:
        ld a,(hl)
        call c_is_letter
        jr c,csm_in
        call c_is_digit
        jr c,csm_in
        cp '_'
        jr nz,csm_end
csm_in:
        inc hl
        inc b
        jr csm_char
csm_end:
        ld a,b
        cp MAX_NAME+1
        ld a,4
        jp nc,CS_ERROR
        ld a,(hl)
        cp '$'
        jr z,csm_suffix
        cp '!'
        jr z,csm_suffix
        cp '%'
        jr nz,csm_done
        push hl                 ; a keyword with % is no name: the editor
        push bc                 ; has the keywords
        ld l,(ix+K_VALUE)
        ld h,XBUF/256
        ld e,b
        call x_keyword
        pop bc
        pop hl
        ld a,1
        jp c,cs_error
        inc hl
        jr csm_done
csm_suffix:
        inc hl
        inc b
csm_done:
        ld (ix+K_KIND),K_NAME
        ld (ix+K_VALUE+1),b
        jp cs_added

; The end of the line, which a comment is too.
cs_end:
        ld (ix+K_KIND),K_EOL
        ld a,(XBUF)
        sub 3
        ld (ix+K_POS),a
        ret

; Carry if A is a digit. Destroys: F
c_is_digit:
        cp '0'
        ccf
        ret nc
        cp '9'+1
        ret

; Carry if A is a letter. Destroys: F
c_is_letter:
        push bc
        ld b,a
        or #20
        cp 'a'
        ccf
        jr nc,cil_done
        cp 'z'+1
cil_done:
        ld a,b
        pop bc
        ret

; Carry, and A = its value, if A is a hexadecimal digit. Destroys: AF
c_hex_digit:
        call c_is_digit
        jr nc,chd_letter
        sub '0'
        scf
        ret
chd_letter:
        or #20
        cp 'a'
        ccf
        ret nc
        cp 'g'
        ret nc
        sub 'a'-10
        scf
        ret

; --- the parser's view of the tokens: IY is the one it is at ------------------

; Z if the token is the symbol or keyword A. Destroys: F
c_at_sym:
        push bc
        ld b,a
        ld a,(iy+K_KIND)
        cp K_SYM
        ld a,b
        pop bc
        ret nz
        cp (iy+K_VALUE)
        ret

; Z if the token was the symbol or keyword A: then it is passed.
; Destroys: F
c_accept_sym:
        call c_at_sym
        ret nz
; c_advance: pass the token. Destroys: nothing (Z as it was)
c_advance:
        push af
        ld a,(iy+K_KIND)
        or a
        jr z,cad_end
        push de
        ld de,K_SIZE
        add iy,de
        pop de
cad_end:
        pop af
        ret

; The token must be the symbol or keyword A, and is passed.
; Destroys: F
c_expect_sym:
        call c_accept_sym
        ret z
        jp c_syntax

; Z if the token is the end of the line. Destroys: AF
c_at_end:
        ld a,(iy+K_KIND)
        or a
        ret

; Z if the token ends a statement: the end of the line, a colon or ELSE.
; Destroys: AF
c_at_stop:
        ld a,(iy+K_KIND)
        or a
        ret z
        cp K_SYM
        ret nz
        ld a,(iy+K_VALUE)
        cp ':'
        ret z
        cp TK_ELSE
        ret

; The token must be a name: it goes to c_name, and is passed.
; Out: B = where it was. Destroys: AF, C, DE, HL
c_expect_name:
        ld a,(iy+K_KIND)
        cp K_NAME
        jp nz,c_syntax
        call c_take_name
        ld b,(iy+K_POS)
        jr c_advance
