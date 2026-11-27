; SuperBasic CPC runtime - LOAD and SAVE
;
; A file of the disc into memory, memory into a file of the disc. AMSDOS
; wants 2K to work in while a file is open: it gets them just below the
; stack, where nothing of the program is, if the program has left that
; much free.

FILE_BUFFER     equ 2048
FILE_STACK      equ 512         ; left between the buffer and the stack

; rt_load: the file named by string HL goes to memory from DE on: all of
; it. A file with a header (a binary file) as it is; one without, byte by
; byte to its end.
; Destroys: AF, BC, DE, HL
rt_load:
        push de
        call rt_file_buffer
        jr c,rt_load_none
        call CAS_IN_OPEN
        pop hl
        jr nc,rt_file_error
        cp #16
        jr z,rt_load_bytes
        call CAS_IN_DIRECT
        jr nc,rt_load_abandon
        jp CAS_IN_CLOSE
rt_load_bytes:
        call CAS_IN_CHAR
        jr c,rt_load_byte
        cp #1A                  ; a byte that only looks like the end
        jr z,rt_load_byte
        and #7F
        cp #0F                  ; the end of the file;
        jp z,CAS_IN_CLOSE
        jr rt_load_abandon      ; anything else: the disc could not be read
rt_load_byte:
        ld (hl),a
        inc hl
        jr rt_load_bytes
rt_load_abandon:
        call CAS_IN_ABANDON
        jr rt_file_error
rt_load_none:
        pop de
        ; fall through

; A file could not be read or written. A program the editor runs ends
; with error 55; one on its own goes on.
rt_file_error:
        ld a,(rt_break)
        or a
        ret z
        ld a,55
        jp rt_error

; rt_save: DE bytes of memory from BC on go to the file named by string
; HL, a binary file.
; Destroys: AF, BC, DE, HL
rt_save:
        push bc
        push de
        call rt_file_buffer
        jr c,rt_save_none
        call CAS_OUT_OPEN
        pop de
        pop hl
        jr nc,rt_file_error
        ld bc,0                 ; it is not a program: no entry
        ld a,2
        call CAS_OUT_DIRECT
        jr nc,rt_save_abandon
        call CAS_OUT_CLOSE
        ret c
rt_save_abandon:
        call CAS_OUT_ABANDON
        jr rt_file_error
rt_save_none:
        pop de
        pop bc
        jr rt_file_error

; In: HL = a string, the name of a file
; Out: HL = its characters, B = how many, DE = 2K for AMSDOS; or carry if
;      the program has not left room for them below the stack
; Destroys: AF
rt_file_buffer:
        ld b,(hl)
        inc hl
        push hl
        ld hl,-(FILE_BUFFER+FILE_STACK)
        add hl,sp
        ld de,(rt_heap)
        or a
        sbc hl,de
        add hl,de               ; the carry stays: the buffer would begin below what is in use
        ex de,hl
        pop hl
        ret
