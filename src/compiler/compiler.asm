; SuperBasic CPC - the compiler on the CPC
;
; It is loaded into extra page 1 and runs there, in the window at
; #4000-#7FFF with #C5 selected. It reads the stored lines of the source
; text from extra pages 2 and 3 and writes the program into base memory
; from #2000 up, through the routines of the system page (ide/system.asm).
;
; It is tools/sbcompiler.py over again, routine for routine, and must give
; the same bytes: the tests compile every program with both. Like that one
; it builds a small tree for one expression at a time and writes the code
; statement by statement, twice over: the first pass finds where
; everything lies, the second writes the same code with the addresses in.
;
; What it keeps, and where:
;   names and labels, in chains by their sum   from c_tables up, in this page
;   the addresses of its own labels            from the end of the page down
;   the tokens of the line being compiled      1K at the top of base memory,
;   the trees of one statement                 2K above them,
;   its stack                                  and 1.5K above those
; So a program can be compiled if it ends 4.5K below the top of memory.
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
STRING_CAPACITY equ 40
STACK_ROOM      equ 256         ; what a program needs above its variables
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
N_STRVAR        equ 9   ;               the symbol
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
S_VALUE         equ 3           ; word: its offset among the variables; a constant's value
S_FIRST         equ 5           ; word: the first dimension; byte: a string's capacity
S_SECOND        equ 7           ; word: the second dimension
S_SIZE          equ 9
S_FIXED_SIZE    equ 7           ; of the names every program has
KIND_CONST      equ 0
KIND_INT        equ 1
KIND_FIX        equ 2
KIND_BYTE       equ 3
KIND_STR        equ 4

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

; c_compile: compile the text. CP_BLOCK (ide/shared.inc) says what and
; where, and takes the answer.
c_compile:
        ld a,(CP_MODE)
        cp 4
        jp z,c_lookup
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
        ld hl,c_tables
        ld (c_heap),hl
        ld hl,CMP_END
        ld (c_inner_low),hl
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
        xor a
        ld (CP_ERROR),a
        ld a,(CP_MODE)
        and 2
        ld (c_debug),a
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
        ld (c_var_base),hl
        ld (CP_END),hl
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
        ld bc,-21               ; the runtime keeps 22 bytes at the top
        add hl,bc
        or a
        sbc hl,de
        jr c,cc_large
        ; What the compiler keeps up there must stay whole while it writes.
        ld hl,(c_token_base)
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
; Out: CP_ERROR = 1 if the program has no such name. Else CP_POS = its
;      kind (KIND_), CP_END = its address, CP_MODE = its dimensions,
;      CP_LINE and CP_VARS = the first and the second. For a constant
;      CP_POS has bit 7 set, and CP_END is its value
c_lookup:
        ld hl,XBUF
        ld a,(hl)
        or a
        jr z,clu_none
        cp MAX_NAME+2
        jr nc,clu_none
        ld b,a
        inc hl
        call c_set_name
        call c_symbol_find
        jr c,clu_none
        push hl
        pop ix
        ld l,(ix+S_VALUE)
        ld h,(ix+S_VALUE+1)
        ld a,(ix+S_KIND)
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
        ld de,0                 ; a string's capacity is not a dimension
        ld (CP_LINE),de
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
        ld hl,0
        ld (c_var_size),hl
        ld (c_data_size),hl
        ld (c_lit_size),hl
        ld (c_inner_count),hl
        ld (c_line),hl
        ld (c_text_at),hl
        xor a
        ld (c_block_count),a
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
        or a
        ret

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
        ld a,c
        ld (CP_POS),a
        ld hl,(c_line)
        ld (CP_LINE),hl
        ; Its words, with their length in front, to XBUF.
        ld hl,c_messages
cea_find:
        dec b
        jr z,cea_found
cea_skip:
        ld a,(hl)
        inc hl
        or a
        jr nz,cea_skip
        jr cea_find
cea_found:
        ld de,XBUF+1
        ld b,0
cea_copy:
        ld a,(hl)
        or a
        jr z,cea_copied
        ld (de),a
        inc hl
        inc de
        inc b
        jr cea_copy
cea_copied:
        ld a,b
        ld (XBUF),a
        ld sp,(c_sp)
        ret

c_messages:
        defb 'Syntax error',0
        defb 'Bad character',0
        defb 'Line too long',0
        defb 'Name too long',0
        defb 'Unknown label',0
        defb 'Label defined twice',0
        defb 'Type mismatch',0
        defb 'Number too large',0
        defb 'Not a constant',0
        defb 'Defined twice',0
        defb 'Not an array',0
        defb 'Wrong number of subscripts',0
        defb 'Wrong number of arguments',0
        defb 'No block to end here',0
        defb 'Block not closed',0
        defb 'Exit outside a loop',0
        defb 'Too many nested blocks',0
        defb 'Cannot assign',0
        defb 'Division by zero',0
        defb 'Step is zero',0
        defb 'File not found',0
        defb 'Program too large',0
        defb 'Too many names',0
        defb 'String expression too complex',0
        defb 'Not in this version yet',0
        defb 'Bad picture row',0
        defb 'Expression too complex',0

c_code_end:

; --- variables: in the page, after the code, and not in the file -------------

        nocode
c_sp:           defs 2          ; the stack as the compiler was entered
c_vars:
t_page:         defs 1          ; textio.asm
t_rest:         defs 2
c_pass:         defs 1
c_debug:        defs 1          ; not 0: the program is for the editor, and checked as it runs
c_line:         defs 2          ; the number of the line being compiled, from 1
c_last_line:    defs 2          ; the last line that is not empty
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
c_inner_low:    defs 2          ; the lowest byte their addresses take
c_heap:         defs 2          ; the first free byte above the names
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
c_tables:                       ; names and labels, up to c_inner_low
        code
        assert c_tables<CMP_END-1024
