; SuperBasic CPC tracker - the three routines that reach the disc
;
; tracker.sb has these bytes in BYTES lines, and tests/test_tracker.py
; holds the two to each other. SuperBasic's own LOAD and SAVE cannot tell
; a program on its own that the disc refused, nor how long a file is
; before it is in memory; these can.
;
; Each routine stands alone and runs wherever it lies: the only address of
; the program's in it is that of the block the program gives it, which the
; program puts in when it starts (the word at +4 of each routine).
;
; The block:
;   +0  out: 0 done, 1 no such file or no disc, 2 not a file with a header
;       or too long, 3 the disc could not be read or written
;   +1  the length of the name
;   +2  the bytes of the file: read, they come back; written, they are given
;   +4  2K for AMSDOS
;   +6  where the file's bytes are, or go
;   +8  the most bytes there is room for
;   +10 the name; for the catalogue, a line that is written under it
;
; The firmware's routines for files may leave anything in IX, so the block's
; address is kept on the stack across each of them.

        include 'firmware.inc'
CAS_CATALOG     equ #BC9B

P_STATE         equ 0
P_NAMED         equ 1
P_BYTES         equ 2
P_ROOM          equ 4
P_DATA          equ 6
P_MOST          equ 8
P_NAME          equ 10

        org 0

; A file into memory, if it is one with a header and there is room.
tk_load:
        push ix
        ld ix,0                 ; (the block)
        push ix
        pop hl
        ld de,P_NAME
        add hl,de
        ld b,(ix+P_NAMED)
        ld e,(ix+P_ROOM)
        ld d,(ix+P_ROOM+1)
        push ix
        call CAS_IN_OPEN
        pop ix
        ld e,1
        jr nc,tk_load_done      ; no such file
        ld e,2
        cp 2
        jr nz,tk_load_abandon   ; not a file with a header
        ld (ix+P_BYTES),c
        ld (ix+P_BYTES+1),b
        ld l,(ix+P_MOST)
        ld h,(ix+P_MOST+1)
        or a
        sbc hl,bc
        jr c,tk_load_abandon    ; too long
        ld l,(ix+P_DATA)
        ld h,(ix+P_DATA+1)
        push ix
        call CAS_IN_DIRECT
        pop ix
        ld e,3
        jr nc,tk_load_abandon
        push ix
        call CAS_IN_CLOSE
        pop ix
        ld e,0
        jr tk_load_done
tk_load_abandon:
        push de
        push ix
        call CAS_IN_ABANDON
        pop ix
        pop de
tk_load_done:
        ld (ix+P_STATE),e
        pop ix
        ret
tk_load_end:

; Memory into a file.
tk_save:
        push ix
        ld ix,0                 ; (the block)
        push ix
        pop hl
        ld de,P_NAME
        add hl,de
        ld b,(ix+P_NAMED)
        ld e,(ix+P_ROOM)
        ld d,(ix+P_ROOM+1)
        push ix
        call CAS_OUT_OPEN
        pop ix
        ld a,1
        jr nc,tk_save_done
        ld l,(ix+P_DATA)
        ld h,(ix+P_DATA+1)
        ld e,(ix+P_BYTES)
        ld d,(ix+P_BYTES+1)
        ld bc,0
        ld a,2
        push ix
        call CAS_OUT_DIRECT
        pop ix
        jr nc,tk_save_abandon
        push ix
        call CAS_OUT_CLOSE
        pop ix
        ld a,0
        jr c,tk_save_done
tk_save_abandon:
        push ix
        call CAS_OUT_ABANDON
        pop ix
        ld a,3
tk_save_done:
        ld (ix+P_STATE),a
        pop ix
        ret
tk_save_end:

; The catalogue of the disc, written by AMSDOS itself, and under it the
; line that is in the block as a name is for the others: the firmware has
; its own place on the screen for what it writes, which the program's
; PRINT knows nothing of.
tk_catalogue:
        push ix
        ld ix,0                 ; (the block)
        ld e,(ix+P_ROOM)
        ld d,(ix+P_ROOM+1)
        push ix
        call CAS_CATALOG
        pop ix
        ld b,(ix+P_NAMED)
        inc b
        jr tk_catalogue_next
tk_catalogue_char:
        ld a,(ix+P_NAME)
        inc ix
        call TXT_OUTPUT
tk_catalogue_next:
        djnz tk_catalogue_char
        pop ix
        ret
tk_catalogue_end:
