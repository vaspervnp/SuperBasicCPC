; SuperBasic CPC - M0 memory probe, the part that runs inside bank #C4
;
; PROBE loads this file at #4000 with the bank selected and calls it.
; Code, texts, file name and file buffer are all inside the bank, as the
; editor's will be. It checks three things the IDE depends on:
;
;   RUN    the firmware prints a text for code running in a bank
;   FRAME  interrupts and frame flyback go on while a bank is selected
;   FILE   AMSDOS opens and reads a file whose name and buffer are in the bank

        include 'firmware.inc'

b_buffer equ #7000              ; 2K for CAS IN OPEN, still inside the bank

        org #4000

b_start:
        ld hl,b_txt_run
        call b_text

        ei
        ld b,25
b_frames:
        push bc
        call MC_WAIT_FLYBACK
        halt                    ; two interrupts: past the end of this flyback
        halt
        pop bc
        djnz b_frames
        ld hl,b_txt_frame
        call b_text

        ld hl,b_txt_file
        call b_text
        ld hl,b_name
        ld b,b_name_end-b_name
        ld de,b_buffer
        call CAS_IN_OPEN
        jr nc,b_bad
        ld hl,b_wanted
        ld b,b_wanted_end-b_wanted
b_compare:
        push hl
        push bc
        call CAS_IN_CHAR
        pop bc
        pop hl
        jr nc,b_close_bad
        cp (hl)
        jr nz,b_close_bad
        inc hl
        djnz b_compare
        call CAS_IN_CLOSE
        ld hl,b_txt_ok
        jr b_text

b_close_bad:
        call CAS_IN_ABANDON
b_bad:
        ld hl,b_txt_bad
; HL -> text ending in 0
b_text:
        ld a,(hl)
        or a
        ret z
        call TXT_OUTPUT
        inc hl
        jr b_text

b_txt_run:   defb 13,10,'RUN    code in bank C4 calls the firmware OK',0
b_txt_frame: defb 13,10,'FRAME  25 frames waited inside the bank OK',0
b_txt_file:  defb 13,10,'FILE   TEST.TXT read with name and buffer in the bank',0
b_txt_ok:    defb ' OK',0
b_txt_bad:   defb ' FAIL',0

b_name:      defb 'TEST.TXT'
b_name_end:

b_wanted:    defb 'SUPERBASIC'
b_wanted_end:
