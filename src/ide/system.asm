; SuperBasic CPC IDE - the routines of the system page
;
; The editor, the compiler and the pages of the text all appear in the same
; window at #4000. What must be done with another page there - copying the
; text, writing a compiled program into base memory, going from the editor
; to the compiler and to the running program - is done by these few
; routines in the system page, which every page shares (shared.inc has
; their addresses). x_home is the page whose code is running: the routines
; put it back in the window before they return.

; sys_install: copy the routines to the system page.
; Destroys: BC, DE, HL
sys_install:
        ld hl,x_image
        ld de,SYS_CODE
        ld bc,x_image_end-x_image
        ldir
        ret

x_image:
        org SYS_CODE,$
; x_ldir: LDIR with the page A in the window.
xi_ldir:
        push bc
        ld b,GA_PORT/256
        out (c),a
        pop bc
        ldir
; x_back: the page of the running code again.
; Destroys: BC
xi_back:
        ld bc,GA_PORT+RAM_BANK4         ; the page is x_home
        out (c),c
        ret
; x_peek: A = the byte at HL with the page A in the window.
xi_peek:
        ld b,GA_PORT/256
        out (c),a
        ld a,(hl)
        jr xi_back
; x_poke: write A to HL in base memory.
xi_poke:
        ld bc,GA_PORT+RAM_BASE
        out (c),c
        ld (hl),a
        jr xi_back
; x_switch: the code of page A runs from here on.
xi_switch:
        ld (x_home),a
        jr xi_back
; x_compile: call the compiler, from the editor.
xi_compile:
        ld a,RAM_BANK5
        call xi_switch
        call COMPILER
        ld a,RAM_BANK4
        jr xi_switch
; x_run: run the compiled program, from the editor.
; In: HL = the last free byte of base memory
xi_run:
        ld bc,GA_PORT+RAM_BASE
        out (c),c
        ld de,xi_done
        jp RUN_ENTRY
; Where the program's END comes: back to the editor.
xi_done:
        ld a,RAM_BANK4
        call xi_switch
        jp IDE_START+6
; x_keyword: from the compiler: is the name at HL, of E characters, a
; keyword? Carry if it is. The editor has the list.
xi_keyword:
        ld a,RAM_BANK4
        call xi_switch
        ld a,e
        call IDE_START+9
        push af
        ld a,RAM_BANK5
        call xi_switch
        pop af
        ret
; x_save: from the editor: CAS OUT DIRECT of a binary file, with base
; memory in the window.
xi_save:
        push bc
        ld bc,GA_PORT+RAM_BASE
        out (c),c
        pop bc
        ld a,2
        call CAS_OUT_DIRECT
        jr xi_back
        org $
x_image_end:
        assert xi_ldir==x_ldir && xi_back+1==x_home && xi_peek==x_peek && xi_poke==x_poke
        assert xi_switch==x_switch && xi_compile==x_compile && xi_run==x_run && xi_keyword==x_keyword && xi_save==x_save
        assert SYS_CODE+x_image_end-x_image<=CP_BLOCK
