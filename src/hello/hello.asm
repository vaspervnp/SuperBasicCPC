; SuperBasic CPC - M0 "hello"
;
; Loaded with RUN"SB" at #0100, the address planned for the runtime library.
; That it runs at all shows a binary can load and execute below #4000.

        include 'firmware.inc'

        org #0100

start:
        ld a,2
        call SCR_SET_MODE
        ld hl,message
next_char:
        ld a,(hl)
        or a
        jr z,done
        call TXT_OUTPUT
        inc hl
        jr next_char
done:
        jr done

message:
        defb 'SuperBasic CPC',13,10
        defb 'M0: running from #0100',13,10,0
