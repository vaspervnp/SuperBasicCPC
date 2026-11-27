; SuperBasic CPC - examples/m1demo.sb compiled by hand
;
; This is what a compiler following docs/CODEGEN.md writes for that
; program, statement by statement, with no optimisation: the source line
; is the comment above each piece. It calls nothing but the jump table of
; the runtime, which is assembled in front of it, so the file made here is
; a whole stand-alone program for RUN"SB".

        include 'runtime/runtime.asm'

        org PROGRAM_START

; (start of every program: its variables are zero)
        ld hl,variables
        ld bc,variables_end-variables
        call SB_CLEAR

; mode 1
        ld hl,1
        call SB_MODE
; border 1
        ld hl,1
        ld de,1
        call SB_BORDER
; ink 0,1
        ld hl,0
        ld de,1
        ld bc,1
        call SB_INK
; ink 1,24
        ld hl,1
        ld de,24
        ld bc,24
        call SB_INK
; ink 2,20
        ld hl,2
        ld de,20
        ld bc,20
        call SB_INK
; ink 3,6
        ld hl,3
        ld de,6
        ld bc,6
        call SB_INK
; pen 1
        ld hl,1
        call SB_PEN
; locate 1,1
        ld hl,1
        ld de,1
        call SB_LOCATE
; print "SuperBasic CPC - M1 runtime core"
        call SB_PRINT_LIT
        defb 32,'SuperBasic CPC - M1 runtime core'
        call SB_NEWLINE

; pen 2
        ld hl,2
        call SB_PEN
; for i = 1 to 5
        ld hl,1
        ld (v_i),hl
        jp for1_test
for1_body:
;   locate 1, i + 2
        ld hl,(v_i)
        inc hl
        inc hl
        ex de,hl
        ld hl,1
        call SB_LOCATE
;   n = -i * 1000
        ld hl,(v_i)
        call SB_NEG
        ld de,1000
        call SB_MUL16
        ld (v_n),hl
;   print i; " * 7 = "; i * 7; "   "; n; " / 7 = "; n / 7; " rem "; n mod 7
        ld hl,(v_i)
        call SB_PRINT_INT
        call SB_PRINT_LIT
        defb 7,' * 7 = '
        ld hl,(v_i)
        ld de,7
        call SB_MUL16
        call SB_PRINT_INT
        call SB_PRINT_LIT
        defb 3,'   '
        ld hl,(v_n)
        call SB_PRINT_INT
        call SB_PRINT_LIT
        defb 7,' / 7 = '
        ld hl,(v_n)
        ld de,7
        call SB_DIV16
        call SB_PRINT_INT
        call SB_PRINT_LIT
        defb 5,' rem '
        ld hl,(v_n)
        ld de,7
        call SB_MOD16
        call SB_PRINT_INT
        call SB_NEWLINE
; next
        ld hl,(v_i)
        inc hl
        ld (v_i),hl
for1_test:
        ld de,(v_i)
        ld hl,5
        call SB_CMP16
        jp nc,for1_body

; locate 1,9
        ld hl,1
        ld de,9
        call SB_LOCATE
; print "rnd(100): ";
        call SB_PRINT_LIT
        defb 10,'rnd(100): '
; for i = 1 to 8
        ld hl,1
        ld (v_i),hl
        jp for2_test
for2_body:
;   print rnd(100); " ";
        ld hl,100
        call SB_RND
        call SB_PRINT_INT
        call SB_PRINT_LIT
        defb 1,' '
; next
        ld hl,(v_i)
        inc hl
        ld (v_i),hl
for2_test:
        ld de,(v_i)
        ld hl,8
        call SB_CMP16
        jp nc,for2_body

; t = time
        call SB_TIME
        ld (v_t),hl
; for i = 1 to 50
        ld hl,1
        ld (v_i),hl
        jp for3_test
for3_body:
;   frame
        call SB_FRAME
; next
        ld hl,(v_i)
        inc hl
        ld (v_i),hl
for3_test:
        ld de,(v_i)
        ld hl,50
        call SB_CMP16
        jp nc,for3_body
; d = time - t
        call SB_TIME
        ld de,(v_t)
        or a
        sbc hl,de
        ld (v_d),hl
; locate 1,11
        ld hl,1
        ld de,11
        call SB_LOCATE
; print "50 frames, time went on by "; d
        call SB_PRINT_LIT
        defb 27,'50 frames, time went on by '
        ld hl,(v_d)
        call SB_PRINT_INT
        call SB_NEWLINE

; gosub finish
        call l_finish
; :forever
l_forever:
; goto forever
        jp l_forever

; :finish
l_finish:
; locate 1,13
        ld hl,1
        ld de,13
        call SB_LOCATE
; pen 3
        ld hl,3
        call SB_PEN
; print "DONE"
        call SB_PRINT_LIT
        defb 4,'DONE'
        call SB_NEWLINE
; return
        ret

; (end of every program)
        jp SB_END

variables:
v_i:    defs 2
v_n:    defs 2
v_t:    defs 2
v_d:    defs 2
variables_end:
