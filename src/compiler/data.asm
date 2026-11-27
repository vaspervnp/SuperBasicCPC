; SuperBasic CPC compiler - data: DATA and READ, bytes in the code, pictures

st_data:
        ld a,(iy+K_KIND)
        cp K_STR
        jr nz,sda_number
        ld a,(iy+K_VALUE+1)     ; a string: its length, then it
        call c_data_byte
        or a
        jr z,sda_string_done
        ld b,a
        ld l,(iy+K_VALUE)
        ld h,XBUF/256
sda_char:
        ld a,(hl)
        inc hl
        call c_data_byte
        djnz sda_char
sda_string_done:
        call c_advance
        jr sda_next
sda_number:
        ld a,2
        call c_constant
        ld a,l
        call c_data_byte
        ld a,h
        call c_data_byte
sda_next:
        ld a,','
        call c_accept_sym
        jr z,st_data
        ret

st_read:
        ld hl,(c_node_base)
        ld (c_node_next),hl
        call c_target
        ld a,(hl)
        cp N_STRVAR
        jr nz,srd_number
        call c_string_target
        push hl
        ld hl,SB_READ_STR
        call c_call
        pop hl
        call c_store_string
        jr srd_next
srd_number:
        push ix
        push hl
        pop ix
        call c_is_direct
        jr nz,srd_far
        ld hl,SB_READ_INT
        call c_call
        NA_HL
        call c_address_of
        ld a,(ix+N_OP)
        cp KIND_BYTE
        ld a,#22                ; ld (nn),hl
        jr nz,srd_store
        ld a,#7D                ; ld a,l
        call c_emit
        ld a,#32                ; ld (nn),a
srd_store:
        call c_emit_op_word
        jr srd_done
srd_far:
        NA_HL
        call c_gen16
        ld a,#E5                ; push hl
        call c_emit
        ld hl,SB_READ_INT
        call c_call
        call c_emits
        defb 3,#EB,#E1,#73      ; ex de,hl / pop hl / ld (hl),e
        ld a,(ix+N_OP)
        cp KIND_BYTE
        jr z,srd_done
        call c_emits
        defb 2,#23,#72          ; inc hl / ld (hl),d
srd_done:
        pop ix
srd_next:
        ld a,','
        call c_accept_sym
        jr z,st_read
        ret

; RESTORE, or RESTORE label: READ goes on from the DATA after the label.
st_restore:
        ld hl,0
        ld a,(iy+K_KIND)
        cp K_NAME
        jr z,srs_label
        ld a,'.'
        call c_at_sym
        jr nz,srs_offset
srs_label:
        call c_label_name
        call c_use_label
        ld de,L_DATA
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
srs_offset:
        ld de,(c_data_base)
        add hl,de
        ld a,#21
        call c_emit_op_word
        ld hl,rt_data_ptr
        ld a,#22
        jp c_emit_op_word

; BYTES and INLINE: constants as bytes, where the statement is.
st_bytes:
        ld b,(iy+K_POS)
        push bc
        xor a
        call c_constant
        pop bc
        ld a,h
        or a
        jr z,sbt_byte
        inc a
        jr nz,sbt_large
        bit 7,l
        jr z,sbt_large
sbt_byte:
        ld a,l
        call c_emit
        ld a,','
        call c_accept_sym
        jr z,st_bytes
        ret
sbt_large:
        ld a,8
        jp c_error_b

; WORDS: constants and addresses as words.
st_words:
        ld a,1
        call c_constant
        call c_emit_word
        ld a,','
        call c_accept_sym
        jr z,st_words
        ret

; PIXELS mode, "row", "row"...: rows of a picture written as pens, a digit
; for each pixel, a dot for pen 0. PIXELSM: a dot is a hole, and every
; byte of the picture is two: what to keep of the screen, what to put.
st_pixelsm:
        ld a,1
        jr spx_start
st_pixels:
        xor a
spx_start:
        ld (st_flag),a
        ld b,(iy+K_POS)
        push bc
        xor a
        call c_constant
        pop bc
        ld a,h
        or a
        jr nz,sbt_large
        ld a,l
        cp 3
        jr nc,sbt_large
        ld (st_mode),a
spx_row:
        ld a,','
        call c_accept_sym
        ret nz
        ld a,(iy+K_KIND)
        cp K_STR
        jp nz,c_syntax
        ld l,(iy+K_VALUE)
        ld h,XBUF/256
        ld c,(iy+K_VALUE+1)     ; its length
        ld a,(iy+K_POS)
        ld (st_pos2),a
        call c_advance
        ; A whole number of bytes.
        ld a,(st_mode)
        ld e,1                  ; pixels in a byte, less one
        or a
        jr z,spx_whole
        ld e,3
        dec a
        jr z,spx_whole
        ld e,7
spx_whole:
        ld a,c
        or a
        jr z,spx_bad
        and e
        jr nz,spx_bad
spx_byte:
        ; E = pixels in a byte less one, C = pixels left, HL = the next
        push de
        inc e
        ld d,e                  ; the pixels of this byte
        ld e,0                  ; E = what to put; st_count = what to keep
        xor a
        ld (st_count),a
spx_pixel:
        ld a,(hl)
        inc hl
        push hl
        push bc
        cp '.'
        jr z,spx_hole
        cp ' '
        jr z,spx_hole
        call c_hex_digit
        jr nc,spx_bad
        ld b,a
        call spx_pens
        cp b
        jr c,spx_bad
        jr z,spx_bad
        ld a,b
        call spx_bits
        or e
        ld e,a
        jr spx_pixel_done
spx_hole:
        call spx_pens
        dec a                   ; a hole keeps every bit of its pixel
        call spx_bits
        ld hl,st_count
        or (hl)
        ld (hl),a
spx_pixel_done:
        pop bc
        pop hl
        dec c
        dec d
        jr nz,spx_pixel
        ld a,(st_flag)
        or a
        jr z,spx_put
        ld a,(st_count)
        call c_emit
spx_put:
        ld a,e
        call c_emit
        pop de
        ld a,c
        or a
        jr nz,spx_byte
        jp SPX_ROW
spx_bad:
        ld hl,st_pos2
        ld c,(hl)
        ld a,26
        jp c_error_at

; A = how many pens the mode has. Destroys: F
spx_pens:
        ld a,(st_mode)
        or a
        ld a,16
        ret z
        ld a,(st_mode)
        dec a
        ld a,4
        ret z
        ld a,2
        ret
; A = the bits of pen A in the pixel that D counts down to: the leftmost
; pixel of a byte when D is all its pixels.
; Destroys: F, B, C
spx_bits:
        ld c,0
        rra
        jr nc,spb_1
        set 7,c
spb_1:
        rra
        jr nc,spb_2
        set 3,c
spb_2:
        rra
        jr nc,spb_3
        set 5,c
spb_3:
        rra
        jr nc,spb_4
        set 1,c
spb_4:
        ; Shifted right by the pixel's number: all the pixels, less D.
        ld a,(st_mode)
        ld b,2
        or a
        jr z,spb_shift
        ld b,4
        dec a
        jr z,spb_shift
        ld b,8
spb_shift:
        ld a,b
        sub d
        ld b,a
        ld a,c
        ret z
spb_right:
        srl a
        djnz spb_right
        ret

; INCBIN "file": the bytes of a file, where the statement is. A file with
; a header (a binary file) gives the bytes its header says; one without,
; all its records.
st_incbin:
        ld a,(iy+K_KIND)
        cp K_STR
        jp nz,c_syntax
        ld l,(iy+K_VALUE)
        ld h,XBUF/256
        ld b,(iy+K_VALUE+1)
        ld c,(iy+K_POS)
        call c_advance
        push iy
        push bc
        ld de,(c_node_base)     ; 2K for AMSDOS: no tree is in the making
        call CAS_IN_OPEN
        pop de
        jr c,sib_open
        pop iy
        ld c,e
        ld a,21
        jp c_error_at
sib_open:
        cp #16
        jr z,sib_all
        ld a,(c_pass)
        dec a
        jr nz,sib_byte
        call c_skip             ; the first pass only wants its length
        call CAS_IN_ABANDON
        pop iy
        ret
sib_byte:
        ld a,b
        or c
        jr z,sib_close
        push bc
        call CAS_IN_CHAR
        pop bc
        jr c,sib_put
        cp #1A                  ; a byte that only looks like the end
        jr nz,sib_failed        ; the file is shorter than it said, or cannot be read
sib_put:
        call c_emit
        dec bc
        jr sib_byte
sib_all:
        call CAS_IN_CHAR
        jr c,sib_all_put
        cp #1A
        jr z,sib_all_put
        and #7F
        cp #0F                  ; the end of the file
        jr nz,sib_failed
sib_close:
        call CAS_IN_CLOSE
        pop iy
        ret
sib_all_put:
        call c_emit
        jr sib_all
sib_failed:
        call CAS_IN_ABANDON
        pop iy
        ld a,29
        jp c_error_line
