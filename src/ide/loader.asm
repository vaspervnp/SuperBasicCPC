; SuperBasic CPC - the loader: SB.BIN, what RUN"SB starts
;
; It brings the ROMs back (the firmware has shut them down), loads the
; runtime to #0100, the editor into extra page 0 and the compiler into
; extra page 1, and enters the editor with its page in the window and the
; stack at the top of free memory.

;
; Assembled with KEY_SCRIPT defined it is SBT.BIN, for trying the editor
; in an emulator: the keys of ide/keys.inc (tools/idekeys.py writes it) are
; given to the editor as if they were typed, through the firmware's own
; KM WAIT KEY, and then the keyboard has its turn.

        include 'firmware.inc'

LOADER          equ #8000
BUFFER          equ #9000       ; 2K for AMSDOS while it reads
RUNTIME_AT      equ #0100
IDE_AT          equ #4000
KM_WAIT_KEY     equ #BB18
KL_TIME_PLEASE  equ #BD0D
        ifdef KS_HIGH
KS_AT           equ #A800       ; where the script of keys goes when a text of more than 16K is
                                ; read or written whole: that has its end from #8000 up
        else
KS_AT           equ #8800       ; where the script of keys goes
        endif

        org LOADER

        ; As the runtime's own start: AMSDOS again, on the drive it was on.
        ld hl,(AMSDOS_AREA)
        ld a,(hl)
        cp 2
        jr c,ld_drive
        xor a
ld_drive:
        push af
        ld de,#0040
        ld hl,FIRMWARE_TOP
        call KL_ROM_WALK
        ld (ld_top),hl
        pop af
        ld hl,(AMSDOS_AREA)
        ld (hl),a

        ld hl,ld_runtime
        ld de,RUNTIME_AT
        call ld_file
        jr nc,ld_failed
        ld bc,GA_PORT+RAM_BANK4
        out (c),c
        ld hl,ld_ide
        ld de,IDE_AT
        call ld_file
        jr nc,ld_failed
        ld bc,GA_PORT+RAM_BANK5
        out (c),c
        ld hl,ld_compiler
        ld de,IDE_AT
        call ld_file
        jr nc,ld_failed
        ld bc,GA_PORT+RAM_BANK4
        out (c),c
        ifdef KEY_SCRIPT
        ld hl,ks_image
        ld de,KS_AT
        ld bc,ks_image_end-ks_image
        ldir
        ld hl,KM_WAIT_KEY
        ld de,ks_firmware
        ld bc,3
        ldir                    ; the firmware's own entry is kept
        ld a,#C3
        ld (KM_WAIT_KEY),a
        ld hl,ks_key
        ld (KM_WAIT_KEY+1),hl
        endif
        ld hl,(ld_top)
        ld sp,hl
        jp IDE_AT               ; HL = the last free byte

ld_failed:
        ld bc,GA_PORT+RAM_BASE
        out (c),c
        ld hl,ld_message
ld_say:
        ld a,(hl)
        or a
        jr z,ld_stay
        call TXT_OUTPUT
        inc hl
        jr ld_say
        ; There is no BASIC to go back to: the runtime may lie where it
        ; works, and a return resets the machine with the message still
        ; unread. It stays on the screen.
ld_stay:
        jr ld_stay

; Load the file whose name (8 characters) is at HL to DE.
; Out: no carry if it could not be
ld_file:
        push de
        ld b,8
        ld de,BUFFER
        call CAS_IN_OPEN
        pop hl
        ret nc
        call CAS_IN_DIRECT
        push af
        call CAS_IN_CLOSE
        pop af
        ret

ld_top:         defw 0
ld_runtime:     defb 'SBRT.BIN'
ld_ide:         defb 'SBED.BIN'
ld_compiler:    defb 'SBCP.BIN'
ld_message:     defb 13,10,'SuperBasic cannot start: SBRT.BIN,',13,10    ; lines of a screen 40 across
                defb 'SBED.BIN or SBCP.BIN is missing or',13,10
                defb 'cannot be read. Reset the machine.',13,10,0

        ifdef KEY_SCRIPT
; What stands in for KM WAIT KEY: the next key of the script. It lies in
; the middle of free memory, where a short clipboard, the compiler (which
; works at the top) and a small program that is run all leave it alone.
;   1      note the time
;   2      the frames since then, as digits, are the next keys
;   3      no more keys, ever: the screen stays as it is
;   0      the end: the keyboard from here on

ks_image:
        org KS_AT,$
ks_key:
        push hl
        push de
        push bc
ks_next:
        ld hl,(ks_digits)
        ld a,(hl)
        or a
        jr z,ks_script
        inc hl
        ld (ks_digits),hl
        jr ks_done
ks_script:
        ld hl,(ks_where)
        ld a,(hl)
        or a
        jr z,ks_end
        inc hl
        ld (ks_where),hl
        cp 1
        jr z,ks_note
        cp 3
        jr z,ks_hold
        cp 2
        jr nz,ks_done
        ; The time since it was noted, in fiftieths, as digits.
        call KL_TIME_PLEASE
        ld de,(ks_time)
        or a
        sbc hl,de
        ld de,6
        call ks_divide          ; 300 ticks a second: six to a frame
        ld de,ks_number+5
        ld b,5
ks_digit:
        ld c,0
        push bc
        ld bc,-10
        ld a,-1
ks_tenth:
        inc a
        add hl,bc
        jr c,ks_tenth
        sbc hl,bc               ; A = HL / 10, HL = the rest
        pop bc
        push af
        ld a,l
        add a,'0'
        dec de
        ld (de),a
        pop af
        ld l,a
        ld h,0
        djnz ks_digit
        ld (ks_digits),de
        jr ks_next
ks_hold:
        halt
        jr ks_hold
ks_note:
        call KL_TIME_PLEASE
        ld (ks_time),hl
        jr ks_next
; HL = HL / DE, by taking away.
ks_divide:
        ld bc,-1
ks_divide_more:
        inc bc
        or a
        sbc hl,de
        jr nc,ks_divide_more
        ld h,b
        ld l,c
        ret
ks_done:
        pop bc
        pop de
        pop hl
        scf
        ret
ks_end:
        ld hl,ks_firmware
        ld de,KM_WAIT_KEY
        ld bc,3
        ldir
        pop bc
        pop de
        pop hl
        jp KM_WAIT_KEY
ks_firmware:    defs 3
ks_time:        defw 0
ks_digits:      defw ks_number+5
ks_number:      defs 5
                defb 0
ks_where:        defw ks_keys
ks_keys:
        include 'keys.inc'
        defb 0
        org $
ks_image_end:
        endif
