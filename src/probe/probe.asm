; SuperBasic CPC - M0 memory probe
;
; Checks, on the machine itself, what the memory map in docs/MEMORY.md
; relies on. Run with RUN"PROBE"; every line it prints is one finding.
;
;   ENTRY  registers the firmware hands to a program started with RUN"
;   ROMS   memory left after KL ROM WALK has brought AMSDOS back
;   BANKS  the base page and the four extra pages hold separate bytes
;   LOAD   AMSDOS loads PROBEBNK.BIN straight into bank #C4
;   (three lines printed by that file, running inside the bank)
;   BASE   the base page under the window was never written
;
; Assemble with -DPROBE_TOP=0xB0FF to offer AMSDOS the memory up to #B0FF
; instead of the #ABFF that BASIC leaves it.

        include 'firmware.inc'

        ifndef PROBE_TOP
PROBE_TOP equ #ABFF
        endif

WINDOW      equ #4000           ; #4000-#7FFF, where the extra pages appear
IO_BUFFER   equ #9000           ; 2K for CAS IN OPEN, outside the window
FILL        equ #A5
AMSDOS_AREA equ #BE7D           ; -> AMSDOS workspace; its first byte is the drive

        macro SHOW label,variable
        ld hl,{label}
        call p_text
        ld hl,({variable})
        call p_hex16
        mend

        org #8000

p_start:
        ld (p_entry_sp),sp
        ld (p_entry_hl),hl
        ld (p_entry_de),de
        ld (p_entry_bc),bc

        ld a,2
        call SCR_SET_MODE
        ld hl,p_txt_title
        call p_text

; --- ENTRY
        SHOW p_txt_entry,p_entry_bc
        SHOW p_txt_de,p_entry_de
        SHOW p_txt_hl,p_entry_hl
        SHOW p_txt_sp,p_entry_sp

; --- ROMS: RUN" leaves the background ROMs shut down.
        ld hl,(AMSDOS_AREA)
        ld a,(hl)
        cp 2
        jr c,p_drive_ok
        xor a
p_drive_ok:
        push af
        ld de,#0040
        ld hl,PROBE_TOP
        ld (p_walk_top),hl
        call KL_ROM_WALK
        ld (p_walk_de),de
        ld (p_walk_hl),hl
        pop af
        ld hl,(AMSDOS_AREA)
        ld (hl),a

        SHOW p_txt_roms,p_walk_top
        SHOW p_txt_de,p_walk_de
        SHOW p_txt_hl,p_walk_hl
        SHOW p_txt_area,AMSDOS_AREA

; --- BANKS
        ld hl,WINDOW
        ld de,WINDOW+1
        ld bc,#3FFF
        ld (hl),FILL
        ldir

        ld a,RAM_BANK4
p_sign:
        ld b,#7F
        ld c,a
        out (c),c
        ld (WINDOW),a
        inc a
        cp RAM_BANK7+1
        jr nz,p_sign

        ld hl,p_found
        ld a,RAM_BASE
        call p_read_sign
        ld a,RAM_BANK4
        call p_read_sign
        ld a,RAM_BANK5
        call p_read_sign
        ld a,RAM_BANK6
        call p_read_sign
        ld a,RAM_BANK7
        call p_read_sign
        ld bc,GA_PORT+RAM_BASE
        out (c),c

        ld hl,p_txt_banks
        call p_text
        ld hl,p_found
        ld b,5
p_show_signs:
        ld a,(hl)
        call p_hex8
        ld a,' '
        call TXT_OUTPUT
        inc hl
        djnz p_show_signs

        ld hl,p_found
        ld de,p_wanted
        ld b,5
p_compare_signs:
        ld a,(de)
        cp (hl)
        jr nz,p_banks_bad
        inc hl
        inc de
        djnz p_compare_signs
        call p_ok
        jr p_load
p_banks_bad:
        call p_bad
        jp p_finish             ; no extra memory: nothing more to try

; --- LOAD
p_load:
        ld hl,p_txt_load
        call p_text
        ld bc,GA_PORT+RAM_BANK4
        out (c),c
        ld hl,p_name
        ld b,p_name_end-p_name
        ld de,IO_BUFFER
        call CAS_IN_OPEN
        jr nc,p_load_bad
        ld (p_length),bc
        ld hl,WINDOW
        call CAS_IN_DIRECT
        jr nc,p_load_bad
        call CAS_IN_CLOSE
        ld hl,(p_length)
        call p_hex16
        call p_ok

        call WINDOW             ; the code in the bank prints three lines
        jr p_base

p_load_bad:
        call CAS_IN_ABANDON
        call p_bad

; --- BASE
p_base:
        ld bc,GA_PORT+RAM_BASE
        out (c),c
        ld hl,p_txt_base
        call p_text
        ld hl,WINDOW
        ld bc,#4000
p_check_base:
        ld a,(hl)
        cp FILL
        jr nz,p_base_bad
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,p_check_base
        call p_ok
        jr p_finish
p_base_bad:
        call p_hex16            ; the first address that changed
        call p_bad

p_finish:
        ld hl,p_txt_done
        call p_text
p_halt:
        jr p_halt

; A = RAM configuration; its byte at WINDOW goes to (HL), HL moves on.
p_read_sign:
        ld b,#7F
        ld c,a
        out (c),c
        ld a,(WINDOW)
        ld (hl),a
        inc hl
        ret

p_ok:
        ld hl,p_txt_ok
        jr p_text
p_bad:
        ld hl,p_txt_bad
; HL -> text ending in 0
p_text:
        ld a,(hl)
        or a
        ret z
        call TXT_OUTPUT
        inc hl
        jr p_text

p_hex16:
        ld a,h
        call p_hex8
        ld a,l
p_hex8:
        push af
        rrca
        rrca
        rrca
        rrca
        call p_nibble
        pop af
p_nibble:
        and #0F
        add a,#90
        daa
        adc a,#40
        daa
        jp TXT_OUTPUT

p_txt_title: defb 'SuperBasic CPC memory probe',13,10,13,10,0
p_txt_entry: defb 'ENTRY  BC=',0
p_txt_roms:  defb 13,10,'ROMS   top=',0
p_txt_de:    defb ' DE=',0
p_txt_hl:    defb ' HL=',0
p_txt_sp:    defb ' SP=',0
p_txt_area:  defb ' AMSDOS=',0
p_txt_banks: defb 13,10,'BANKS  C0 C4 C5 C6 C7 = ',0
p_txt_load:  defb 13,10,'LOAD   PROBEBNK.BIN into C4, length ',0
p_txt_base:  defb 13,10,'BASE   #4000-#7FFF untouched ',0
p_txt_ok:    defb ' OK',0
p_txt_bad:   defb ' FAIL',0
p_txt_done:  defb 13,10,13,10,'DONE',0

p_name:      defb 'PROBEBNK.BIN'
p_name_end:

p_wanted:    defb FILL,RAM_BANK4,RAM_BANK5,RAM_BANK6,RAM_BANK7
p_found:     defs 5

p_entry_bc:  defw 0
p_entry_de:  defw 0
p_entry_hl:  defw 0
p_entry_sp:  defw 0
p_walk_top:  defw 0
p_walk_de:   defw 0
p_walk_hl:   defw 0
p_length:    defw 0
