; SuperBasic CPC - the compiler on the CPC
;
; It is loaded into extra page 1 and runs there, in the window at
; #4000-#7FFF with #C5 selected. It reads the stored lines of the source
; text from extra pages 2 and 3 and writes the program into base memory
; from PROGRAM_START up, through the routines of the system page (ide/system.asm).
;
; It is tools/sbcompiler.py over again, routine for routine, and must give
; the same bytes: the tests compile every program with both. Like that one
; it builds a small tree for one expression at a time and writes the code
; statement by statement, twice over: the first pass finds where
; everything lies, the second writes the same code with the addresses in.
;
; What it keeps, and where:
;   its stack                                  1.5K at the top of base memory
;   the trees of one statement                 2K below it,
;   the tokens of the line being compiled      1K below those,
;   names and labels, in chains by their sum,  and from there down, but not
;   and the addresses of its own labels        into the window: 6.6K at most
; So a program can be compiled if it ends 4.5K below the top of memory, and
; what its names need below that.
; A name is never taken out: the second pass finds the names of the first
; and takes them as its own one by one, as it meets them.
;
; Registers. IY is the token the parser is at. A routine that writes code
; for a tree has the tree's node in IX, and gives IX back as it got it.
; The alternate registers are the firmware's: never used.

        include 'firmware.inc'
        include 'runtime/sysvars.inc'
        include 'ide/shared.inc'
        include 'tokens.inc'
        include 'entries.inc'

CMP_END         equ #8000

NODE_SIZE       equ 8
POOL_SIZE       equ 2048        ; the trees of one statement: 256 nodes
TOKENS_SIZE     equ 256*K_SIZE  ; the tokens of one line

MAX_NAME        equ 31
MAX_BLOCKS      equ 16
MAX_DEPTH       equ 16          ; brackets inside brackets
MAX_PROCEDURES  equ 127
INNER_BLOCKS    equ 16          ; of 128 labels of the compiler's own
STRING_CAPACITY equ 40
STACK_ROOM      equ 256         ; what a program needs above its variables
SECOND_SCREEN   equ #4000       ; the 16K where FLIP has its other screen
OWN_STACK       equ 1536        ; what the compiler needs above the program

; A token: four bytes.
K_KIND          equ 0
K_VALUE         equ 1           ; a symbol or keyword: its byte. A number: the word.
                                ; A name or a string: the low byte of where it
                                ; starts in XBUF, then its length
K_POS           equ 3           ; where it is in the body of the line
K_SIZE          equ 4
K_EOL           equ 0
K_SYM           equ 1           ; a character, or the token of a keyword
K_NAME          equ 2
K_NUM           equ 3
K_FIX           equ 4           ; a number with a point: sixteenths
K_STR           equ 5

; A node of a tree: eight bytes.
N_TYPE          equ 0
N_FIXED         equ 1           ; 1: the value is fixed point
N_OP            equ 2           ; see below
N_A             equ 3           ; word
N_B             equ 5           ; word
N_EXTRA         equ 7
;                 N_OP                  N_A                     N_B
N_CONST         equ 1   ;               the value
N_ADDR          equ 2   ; A_ kind       what it is the address of   an offset
N_MEM           equ 3   ; KIND_         the node of the address  the symbol
N_UN            equ 4   ; '-', TK_NOT    the operand
N_BIN           equ 5   ; the operation left                    right
N_CMP           equ 6   ; the relation  left                    right
N_CALL          equ 7   ; the function  the first argument      the second (N_EXTRA: how many)
N_STRLIT        equ 8   ;               where it starts in XBUF, its length
N_STRVAR        equ 9   ;               the symbol              the node of its address
N_CONCAT        equ 10  ;               the first N_PART        the last
N_PART          equ 11  ;               a string                the next N_PART, or 0

; An operation is the character or the token that asks for it, or:
OP_FMUL         equ 1           ; fixed point times fixed point
OP_FDIV         equ 2
OP_BOUND        equ 3           ; as a function: a subscript and what it must stay below

A_LABEL         equ 0           ; N_A: the label's entry
A_VAR           equ 1           ; N_A: the symbol's entry
A_LITERAL       equ 2           ; N_A: an offset among the string literals
A_DATA          equ 3           ; N_A: an offset among the DATA items

; A symbol: what follows its name in the table.
S_PASS          equ 0           ; the pass it was last declared in; 255: always there
S_KIND          equ 1
S_DIMS          equ 2           ; 0 not an array, or 1 or 2. Of a constant: 1 if fixed point
S_VALUE         equ 3           ; word: its offset among the variables; a constant's value;
                                ; a procedure's number
S_FIRST         equ 5           ; word: the first dimension; byte: a string's capacity;
                                ; the first parameter of a procedure (S_DIMS: how many)
S_SECOND        equ 7           ; word: the second dimension; of a parameter, the next one;
                                ; byte: the capacity of the strings of an array
S_SIZE          equ 9
S_FIXED_SIZE    equ 7           ; of the names every program has
KIND_CONST      equ 0
KIND_INT        equ 1
KIND_FIX        equ 2
KIND_BYTE       equ 3
KIND_STR        equ 4
KIND_PROC       equ 5

; A label: what follows its name.
L_KNOWN         equ 0           ; 1 once its line was met in the first pass
L_ADDRESS       equ 1           ; word
L_DATA          equ 3           ; word: how many bytes of DATA lie before it
L_LINE          equ 5           ; word: where it was first used, if before its line
L_POS           equ 7
L_SIZE          equ 8

; The flag that holds when a comparison is true. One more or less is its
; opposite.
F_Z             equ 0
F_NZ            equ 1
F_C             equ 2
F_NC            equ 3
F_ALWAYS        equ 4
F_NEVER         equ 5
F_PE            equ 6       ; a signed sum overflowed,
F_PO            equ 7       ; or did not

; HL, DE = fields of the node at IX.
        macro NA_HL
        ld l,(ix+N_A)
        ld h,(ix+N_A+1)
        mend
        macro NB_HL
        ld l,(ix+N_B)
        ld h,(ix+N_B+1)
        mend
        macro NA_DE
        ld e,(ix+N_A)
        ld d,(ix+N_A+1)
        mend
        macro NB_DE
        ld e,(ix+N_B)
        ld d,(ix+N_B+1)
        mend

        org COMPILER

; The entry: three bytes.
cmp_compile:    jp c_compile

        include 'ide/textio.asm'
        include 'compiler/emit.asm'
        include 'compiler/lexer.asm'
        include 'compiler/names.asm'
        include 'compiler/nodes.asm'
        include 'compiler/parse.asm'
        include 'compiler/gen.asm'
        include 'compiler/gen8.asm'
        include 'compiler/statements.asm'
        include 'compiler/flow.asm'
        include 'compiler/data.asm'
        include 'compiler/procs.asm'

; c_compile: compile the text. CP_BLOCK (ide/shared.inc) says what and
; where, and takes the answer.
c_compile:
        ld a,(CP_MODE)
        cp 4
        jp z,c_lookup
        cp 5
        jp z,pk_do              ; pack.asm: the file of a program built to disc,
        cp 6
        jp z,pk_undo            ; and everything back where it was
        ld (c_sp),sp
        ld hl,c_vars
        ld bc,c_vars_end-c_vars
cc_clear:
        ld (hl),0
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,cc_clear
        ld hl,(c_sp)
        ld bc,-OWN_STACK
        add hl,bc
        ld (c_node_end),hl
        ld bc,-POOL_SIZE
        add hl,bc
        ld (c_node_base),hl
        ld bc,-TOKENS_SIZE
        add hl,bc
        ld (c_token_base),hl
        ld (c_heap),hl          ; the names go down from there
        xor a
        ld (CP_ERROR),a
        ld l,a
        ld h,a
        ld (CP_FILE),hl
        ld a,(CP_MODE)
        and 2
        ld (c_debug),a
        call c_find_procs
        ld a,1
        call c_run_pass
        call c_labels_known

        ; Where everything lies.
        ld a,(c_over)
        or a
        jr nz,cc_large
        ld hl,(c_here)
        ld (c_data_base),hl
        ld de,(c_data_size)
        add hl,de
        jr c,cc_large
        ld (c_lit_base),hl
        ld de,(c_lit_size)
        add hl,de
        jr c,cc_large
        ld (CP_END),hl
        ld a,(c_flip)
        or a
        jr z,cc_vars
        ld de,SECOND_SCREEN+1   ; FLIP has its other screen there: the program ends below it,
        or a
        sbc hl,de
        jr nc,cc_large
        ld hl,SECOND_SCREEN+#4000       ; and its variables start above it
cc_vars:
        ld (c_var_base),hl
        ld de,(c_var_size)
        ld (c_var_final),de
        ld (CP_VARS),de
        add hl,de
        jr c,cc_large
        ld de,STACK_ROOM
        add hl,de
        jr c,cc_large
        ex de,hl                ; DE = where the program's stack must not come
        ld hl,(CP_TOP)
        ld bc,-42               ; the runtime keeps 43 bytes at the top
        add hl,bc
        or a
        sbc hl,de
        jr c,cc_large
        ; What the compiler keeps up there must stay whole while it writes.
        ld hl,(c_heap)
        ld de,(c_var_base)
        or a
        sbc hl,de
        jr c,cc_large
        ld a,(CP_MODE)
        rra
        ret c                   ; only looking for errors: there are none
        ld a,2
        jp c_run_pass
cc_large:
        ld hl,(c_last_line)
        ld (c_line),hl
        ld a,22
        jp c_error_line

; c_lookup: the editor asks, after a program has been compiled and run,
; where a variable is. Its name is at XBUF, a length byte first.
; "proc.name" asks for a parameter or a LOCAL of the procedure proc.
; Out: CP_ERROR = 1 if the program has no such name. Else CP_POS = its
;      kind (KIND_), CP_END = its address, CP_MODE = its dimensions,
;      (of an array of strings CP_VARS = the capacity of each),
;      CP_LINE and CP_VARS = the first and the second. For a constant
;      CP_POS has bit 7 set, and CP_END is its value
c_lookup:
        xor a
        ld (c_scope),a          ; a name of the program's, unless a procedure is named
        ; The names lie above the program. If what it took as it ran has
        ; reached them, they are no longer to be believed.
        ld hl,(c_heap)
        ld de,(rt_heap)
        or a
        sbc hl,de
        jp c,clu_none
        ld hl,XBUF
        ld a,(hl)
        or a
        jp z,clu_none
        cp MAX_NAME+2
        jp nc,clu_none
        ld b,a
        inc hl
        ; "proc.name" is a parameter or a LOCAL of that procedure.
        ld d,h
        ld e,l                  ; DE = where it starts
        ld c,b
clu_dot:
        ld a,(hl)
        cp '.'
        jr z,clu_own
        inc hl
        djnz clu_dot
        ex de,hl
        ld b,c
        jr clu_name
clu_own:
        ld a,c
        sub b                   ; the length of the procedure's name
        jp z,clu_none
        push hl                 ; the dot, and B = what there is from it on
        push bc
        ld b,a
        ex de,hl
        call c_set_name
        call c_symbol_find
        pop bc
        pop de
        jp c,clu_none
        inc hl
        ld a,(hl)               ; S_KIND
        cp KIND_PROC
        jr nz,clu_none
        inc hl
        inc hl
        ld a,(hl)               ; S_VALUE: its number
        ld (c_scope),a
        ex de,hl
        inc hl
        dec b
        jr z,clu_none
clu_name:
        call c_set_name
        call c_symbol_find
        jr c,clu_none
        push hl
        pop ix
        ld l,(ix+S_VALUE)
        ld h,(ix+S_VALUE+1)
        ld a,(ix+S_KIND)
        cp KIND_PROC
        jr z,clu_none
        or a
        jr nz,clu_variable
        ld a,(ix+S_DIMS)        ; a constant: an integer, or fixed point
        add a,#81
        ld b,0
        jr clu_found
clu_variable:
        ld de,(c_var_base)
        add hl,de
        ld b,(ix+S_DIMS)
        ld e,(ix+S_FIRST)
        ld d,(ix+S_FIRST+1)
        ld (CP_LINE),de
        ld e,(ix+S_SECOND)
        ld d,(ix+S_SECOND+1)
        ld (CP_VARS),de
        cp KIND_STR
        jr nz,clu_found
        inc b
        dec b
        jr nz,clu_strings
        ld de,0                 ; a string's capacity is not a dimension
        ld (CP_LINE),de
        jr clu_found
clu_strings:                    ; an array of strings: its one dimension, and the capacity of each
        ld d,0
        ld (CP_VARS),de         ; (E is the low byte of S_SECOND)
clu_found:
        ld (CP_POS),a
        ld (CP_END),hl
        ld a,b
        ld (CP_MODE),a
        xor a
        ld (CP_ERROR),a
        ret
clu_none:
        ld a,1
        ld (CP_ERROR),a
        ret

; c_run_pass: go through the text once.
; In: A = 1 or 2
c_run_pass:
        ld (c_pass),a
        ld hl,PROGRAM_START
        ld (c_here),hl
        ld hl,(c_var_start)
        ld (c_var_size),hl
        ld hl,0
        ld (c_data_size),hl
        ld (c_lit_size),hl
        ld (c_inner_count),hl
        ld (c_line),hl
        ld (c_text_at),hl
        ld (c_last_call),hl
        xor a
        ld (c_keep_carry),a
        ld (c_block_count),a
        ld (c_scope),a
        ld (c_local),a
        ; Every program begins by clearing its variables and pointing READ
        ; at the first DATA item.
        ld hl,(c_var_base)
        ld a,#21
        call c_emit_op_word
        ld hl,(c_var_final)
        ld a,#01
        call c_emit_op_word
        ld hl,SB_CLEAR
        call c_call
        ld hl,(c_data_base)
        ld a,#21
        call c_emit_op_word
        ld hl,rt_data_ptr
        ld a,#22
        call c_emit_op_word
        ld a,(c_debug)
        or a
        jr z,crp_line
        ld hl,(c_lit_base)      ; for the editor: and where they end
        ld a,#21
        call c_emit_op_word
        ld hl,rt_data_end
        ld a,#22
        call c_emit_op_word
crp_line:
        call c_next_line
        jr c,crp_end
        call c_progress
        call c_scan
        call c_compile_line
        jr crp_line
crp_end:
        ld a,(c_block_count)
        or a
        jr z,crp_closed
        call c_block_top        ; IX = the block left open
        ld l,(ix+B_LINE)
        ld h,(ix+B_LINE+1)
        ld (c_line),hl
        ld c,(ix+B_POS)
        ld a,15
        jp c_error_at
crp_closed:
        ld hl,SB_END
        ld a,#C3
        jp c_emit_op_word

; c_next_line: the next stored line of the text, to XBUF.
; Out: carry if there are no more
c_next_line:
        ld a,(c_inc)
        or a
        jp nz,cnl_file
        ld hl,(c_text_at)
        ld de,(CP_GAP)
        or a
        sbc hl,de
        add hl,de
        jr nz,cnl_here
        ld hl,(CP_TAIL)
cnl_here:
        ld a,h
        cp TEXT_SIZE/256
        ccf
        ret c
        call t_peek             ; its length
        ld c,a
        ld b,0
        push hl
        push bc
        ld de,XBUF
        call t_read
        pop bc
        pop hl
        add hl,bc
        inc hl                  ; past the length that follows it
        ld (c_text_at),hl
        ld hl,(c_line)
        inc hl
        ld (c_line),hl
        ld a,c
        cp 4
        ccf
        ret nc                  ; an empty line
        ld (c_last_line),hl
        ld a,(XBUF+2)
        cp TK_INCLUDE
        jr z,cnl_include
        or a
        ret

; INCLUDE "FILE", and nothing else in the line: the lines of that file come
; next, each read from the disc and stored by the editor's own routine. All
; of them count as the line of the INCLUDE. AMSDOS wants 2K while the file
; is open: it gets them below the names, the first time.
cnl_include:
        ld hl,XBUF+3
        call cnl_blank
        cp '"'
        jp nz,cnl_wrong
        inc hl
        push hl
        ld b,0
cnl_name:
        ld a,(hl)
        inc hl
        or a
        jr z,cnl_wrong
        cp '"'
        jr z,cnl_named
        inc b
        jr cnl_name
cnl_named:
        call cnl_blank
        or a
        jr nz,cnl_wrong
        ld hl,(c_inc_room)
        ld a,h
        or l
        jr nz,cnl_open
        ld hl,(c_heap)
        ld de,-2048
        add hl,de
        ld (c_heap),hl
        ld (c_inc_room),hl
        ld a,h
        cp #80                  ; below that is the window, which is not base memory
        ld a,22
        jr c,cnl_failed
cnl_open:
        ex de,hl
        pop hl                  ; HL = the name, B = its length, DE = the 2K
        call CAS_IN_OPEN
        ld c,a                  ; what kind of file it is
        ld a,21
        jp nc,cnl_failed
        ld a,1
        ld (c_inc),a            ; a file is open from here on
        call cnl_form
        ld a,29
        jp c,cnl_failed
        ld a,1
; The next line of the file. c_inc is 2 once the file has ended.
cnl_file:
        dec a
        jp nz,cnl_close
        ld hl,(c_inc_line)
        inc hl
        ld (c_inc_line),hl
        ld a,(c_inc_form)
        or a
        jp nz,cnl_stored
        ld hl,KEPT
        ld d,a
cnl_char:
        push hl
        push de
        call CAS_IN_CHAR
        pop de
        pop hl
        jr nc,cnl_ended
        cp #1A                  ; the end of a text, however AMSDOS hands it over
        jr z,cnl_last
        cp 10
        jr z,cnl_char
        cp 13
        jr z,cnl_store
        ld (hl),a
        inc hl
        inc d
        jr nz,cnl_char
        ld a,3
cnl_failed:
        jp c_error_line
cnl_wrong:
        ld a,1
        jr cnl_failed
cnl_ended:
        cp #1A
        jr z,cnl_last
        and #7F
        cp #0F
        ld a,29                 ; it cannot be read
        jr nz,cnl_failed
cnl_last:
        ld a,2
        ld (c_inc),a
        ld a,d
        or a
        jr z,cnl_close          ; (what came after the last CR is a line too)
cnl_store:
        ld hl,KEPT
        ld e,0
        call x_keyword          ; the editor stores the D characters at HL, at XBUF
        jr c,cnl_failed
        or a
        ret
cnl_close:
        call CAS_IN_CLOSE
        xor a
        ld (c_inc),a
        ld l,a
        ld h,a
        ld (c_inc_line),hl
        jp c_next_line
; cnl_form: is the file that was opened text, or a text as the editor
; writes it? That is a file with a header that loads at #4000: its stored
; lines. One that loads a little lower is a text of more than 26K, which
; has its last lines first.
; In:  C = the file's type, DE = where it loads
; Out: c_inc_form; carry if it is such a large text
cnl_form:
        xor a
        ld (c_inc_form),a
        ld a,c
        cp 2
        jr nz,cnl_form_text
        ld a,d
        cp WINDOW/256
        jr z,cnl_form_whole
        jr nc,cnl_form_text
        cp #26
        jr c,cnl_form_text
        scf
        ret
cnl_form_whole:
        ld a,e
        or a
        ret nz
        inc a
        ld (c_inc_form),a
        ret
cnl_form_text:
        or a
        ret
; The next line of a file of stored lines, into XBUF: its length, the
; rest of it, its length again.
cnl_stored:
        call cnl_byte
        jr c,cnl_stored_line
        and #7F
        cp #0F
        jp z,cnl_close          ; the file ends where a line would start
cnl_unread:
        ld a,29
        jp c_error_line
cnl_stored_line:
        cp 3
        jr c,cnl_unread
        ld hl,XBUF
        ld (hl),a
        ld b,a
        dec b
cnl_stored_byte:
        inc hl
        call cnl_byte
        jr nc,cnl_unread
        ld (hl),a
        djnz cnl_stored_byte
        call cnl_byte
        jr nc,cnl_unread
        ld hl,XBUF
        cp (hl)
        jr nz,cnl_unread
        or a
        ret
; A byte of a file of stored lines. #1A is one of them: AMSDOS hands it
; over as the end of a text, and goes on reading after it.
; Out: no carry at the end of the file, or if the disc cannot be read
; Destroys: F
cnl_byte:
        push hl
        push bc
        call CAS_IN_CHAR
        pop bc
        pop hl
        ret c
        cp #1A
        scf
        ret z
        or a
        ret
; A = the first character from HL on that is not a space.
cnl_blank:
        ld a,(hl)
        cp ' '
        ret nz
        inc hl
        jr cnl_blank

; c_progress: a sign of life, every sixteen lines: the border changes.
c_progress:
        ld a,(c_line)
        ld b,a
        and 15
        ret nz
        ld a,b
        and 16
        ld bc,#0101
        jr z,cpr_set
        ld bc,#0B0B
cpr_set:
        jp SCR_SET_BORDER

; c_labels_known: every label that was used has its line, or the error is
; at the first one that was used and has not.
c_labels_known:
        ld hl,#FFFF
        ld (c_best),hl
        ld ix,c_label_heads
        ld b,16
clk_chain:
        ld l,(ix+0)
        ld h,(ix+1)
clk_entry:
        ld a,h
        or l
        jr z,clk_next
        push hl
        ld e,(hl)
        inc hl
        ld d,(hl)               ; DE = the next of the chain
        inc hl
        ld a,(hl)               ; the length of the name
        inc a
        add a,l
        ld l,a
        jr nc,clk_label
        inc h
clk_label:                      ; HL = what follows the name
        ld a,(hl)
        or a
        jr nz,clk_known
        push de
        ld de,L_LINE
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(hl)               ; DE = the line, A = where in it
        ld hl,(c_best)
        or a
        sbc hl,de
        jr c,clk_later
        jr nz,clk_earlier
        ld hl,c_best_pos
        cp (hl)
        jr nc,clk_later
clk_earlier:
        ld (c_best),de
        ld (c_best_pos),a
clk_later:
        pop de
clk_known:
        pop hl
        ex de,hl
        jr clk_entry
clk_next:
        inc ix
        inc ix
        djnz clk_chain
        ld hl,(c_best)
        ld a,h
        and l
        inc a
        ret z                   ; none
        ld (c_line),hl
        ld a,(c_best_pos)
        ld c,a
        ld a,5
        jp c_error_at

; --- errors -----------------------------------------------------------------
;
; An error ends the compiling there and then: the stack goes back to what
; it was when the compiler was entered.

; c_syntax: a syntax error at the token the parser is at.
c_syntax:
        ld a,1
; c_fail: error A at the token the parser is at.
c_fail:
        ld c,(iy+K_POS)
        jr c_error_at
; c_error_st: error A at the statement being compiled.
c_error_st:
        ld hl,c_st_pos
        ld c,(hl)
        jr c_error_at
; c_error_line: error A, of the whole line.
c_error_line:
        ld c,#FF
; c_error_at: error A at the place C in the body of the line.
c_error_at:
        ld (CP_ERROR),a
        ld b,a
        ld a,(c_inc)
        or a
        jr z,cea_place
        ld c,#FF                ; in a file that was included: the line of its INCLUDE
        push bc
        call CAS_IN_ABANDON
        pop bc
cea_place:
        ld a,c
        ld (CP_POS),a
        ld hl,(c_line)
        ld (CP_LINE),hl
        ld hl,(c_inc_line)      ; 0 outside a file
        ld (CP_FILE),hl
        ld sp,(c_sp)
        ret

        include 'compiler/pack.asm'

c_code_end:

; --- variables: in the page, after the code, and not in the file -------------

        nocode
c_sp:           defs 2          ; the stack as the compiler was entered
; pack.asm
pk_used:        defs 2          ; the bits of the parts the program reaches
pk_size:        defs 2          ; the bytes of the program
pk_room:        defs 2          ; where the free room is
pk_xe:          defs 2          ; where the hole after the program ends
pk_from:        defs 2
pk_piece_at:    defs 2
pk_piece_size:  defs 2
pk_pieces_end:  defs 2
pk_steps_end:   defs 2
pk_steps:       defs 6*PK_STEPS_MOST    ; each step: where a piece was, how long it is, where the hole ended
c_vars:
t_page:         defs 1          ; textio.asm
t_rest:         defs 2
c_pass:         defs 1
c_debug:        defs 1          ; not 0: the program is for the editor, and checked as it runs
c_line:         defs 2          ; the number of the line being compiled, from 1
c_last_line:    defs 2          ; the last line that is not empty
c_flip:         defs 1          ; FLIP is used
c_inc:          defs 1          ; 1: the lines come from a file that was included; 2: it has ended
c_inc_line:     defs 2          ; the line of that file that is being compiled, from 1; 0 outside one
c_inc_form:     defs 1          ; not 0 if the file is stored lines, not text
c_inc_room:     defs 2          ; the 2K AMSDOS has for such a file, once there was one
c_text_at:      defs 2          ; the place in the text of the next line
c_here:         defs 2          ; where the next byte of code goes
c_over:         defs 1          ; the program has outgrown the memory
c_data_size:    defs 2          ; the DATA items so far,
c_data_base:    defs 2          ; and where they start: these two together
c_lit_size:     defs 2          ; the string literals so far,
c_lit_base:     defs 2          ; and where they start: these two together
c_var_size:     defs 2          ; the variables so far
c_var_base:     defs 2
c_var_final:    defs 2          ; all the variables, as the first pass found
c_inner_count:  defs 2          ; the compiler's own labels so far
c_inner_dir:    defs 2*INNER_BLOCKS     ; where their addresses are kept, in base memory
c_heap:         defs 2          ; the lowest byte of the names and of those, in base memory
c_symbol_heads: defs 32         ; the chains of the names,
c_label_heads:  defs 32         ; and of the labels
c_best:         defs 2
c_best_pos:     defs 1
c_token_base:   defs 2          ; the tokens of the line
c_node_base:    defs 2          ; the nodes: from here,
c_node_end:     defs 2          ; up to here;
c_node_next:    defs 2          ; the next free one
c_depth:        defs 1          ; brackets inside brackets
c_st_pos:       defs 1          ; where the statement being compiled starts
c_else_stops:   defs 1          ; ELSE ends the statements being compiled
c_name:         defs MAX_NAME+2 ; a length, then a name in small letters
c_hash:         defs 1          ; twice the number of its chain
c_extra:        defs 1          ; 0, or what the table has after a name of a procedure's own
c_scope:        defs 1          ; the number of the procedure the line is in, or 0
c_local:        defs 1          ; not 0: the names being declared are the procedure's own
c_proc_count:   defs 1          ; the procedures of the program
c_last_call:    defs 2          ; emit.asm: c_here after a CALL, while that is the last thing written and nothing comes there
c_keep_carry:   defs 1          ; gen.asm: a comparison is wanted as a value, with its answer in the carry
c_var_start:    defs 2          ; the bytes of their parameters: the variables start with them
c_hc_slices:    defs 1          ; nodes.asm: LEFT$, RIGHT$ and MID$ count as joined strings
cp_left:        defs 1          ; procs.asm: parameters still without a value
cp_param:       defs 2          ; the next of them
cp_proc:        defs 2
cp_last:        defs 2          ; the parameter before the one being declared
c_block_count:  defs 1
c_blocks:       defs MAX_BLOCKS*B_SIZE
c_args:         defs 10         ; the arguments of a command: nodes,
c_argc:         defs 1          ; and how many (it follows them)
cs_over:        defs 1          ; lexer.asm
cs_whole:       defs 2
cs_first:       defs 2
cs_after:       defs 2
cs_count:       defs 1
mb_left:        defs 2          ; parse.asm
mb_right:       defs 2
mb_op:          defs 1
mb_pos:         defs 1
mb_fixed:       defs 1
pf_count:       defs 1
pf_third:       defs 2
pf_fixed:       defs 1
pe_first:       defs 2
pe_second:      defs 2
pe_symbol:      defs 2
pe_pos:         defs 1
st_flag:        defs 1          ; statements.asm, flow.asm, data.asm
st_count:       defs 1
st_mode:        defs 1
st_word:        defs 2
st_tokens:      defs 2
st_pos2:        defs 1
sd_first:       defs 2
sd_second:      defs 2
fo_var:         defs 2          ; FOR: the node of the variable,
fo_symbol:      defs 2          ; its symbol,
fo_kind:        defs 1          ; and its kind
fo_first:       defs 2
fo_last:        defs 2
fo_step:        defs 2
fo_limit:       defs 2
fo_hidden:      defs S_SIZE     ; what stands for the symbol of the kept last value
c_vars_end:
        code
        assert c_vars_end<=CMP_END
