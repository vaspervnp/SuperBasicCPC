; SuperBasic CPC IDE - what the editor and the compiler share

IDE_START       equ #4000       ; the editor, in extra page 0 (#C4)
COMPILER        equ #4000       ; the compiler, in extra page 1 (#C5)
RUN_ENTRY       equ RUNTIME_START+3  ; the runtime's SB_RUN

TEXT_SIZE       equ #8000       ; the source text: extra pages 2 and 3
WINDOW          equ #4000

; Buffers in base memory, outside the window. The 1.5K below a program
; belongs to the runtime of a running program, and is free while none runs.
XBUF            equ PROGRAM_START-256   ; 256 bytes: one stored line, on its way in or out
KEPT            equ PROGRAM_START-512   ; 256 bytes: the open line as it was stored

; The routines of the system page (system.asm puts them there).
SYS_CODE        equ #0080
x_ldir          equ SYS_CODE            ; A = a page: LDIR with it in the window
x_home          equ SYS_CODE+9          ; byte: the page of the code that is running
x_peek          equ SYS_CODE+14         ; A = a page: A = (HL) with it in the window
x_poke          equ SYS_CODE+21         ; write A to HL in base memory
x_switch        equ SYS_CODE+29         ; A = a page: its code runs from here on
x_compile       equ SYS_CODE+34         ; from the editor: call the compiler
x_run           equ SYS_CODE+46         ; from the editor: run the program; HL = top of memory
x_keyword       equ SYS_CODE+65         ; from the compiler: carry if the E characters at HL are a keyword
x_save          equ SYS_CODE+82         ; from the editor: write HL, DE bytes, entered at BC, as a file

; What the editor tells the compiler, and what it is told.
CP_BLOCK        equ #00E0
CP_GAP          equ CP_BLOCK+0  ; word: the text is the places before this one,
CP_TAIL         equ CP_BLOCK+2  ; word: and those from this one on
CP_TOP          equ CP_BLOCK+4  ; word: the last free byte of base memory
CP_MODE         equ CP_BLOCK+6  ; byte: 0 compile; 1 only look for errors; 5 make the file of a program built to
                                ; disc where the runtime and the program lie (CP_LINE = where it is entered,
                                ; CP_FILE = its bytes); 6 put them back
CP_ERROR        equ CP_BLOCK+7  ; byte: 0, or the number of the error (its words are at XBUF)
CP_POS          equ CP_BLOCK+8  ; byte: where in the body of the line; #FF: the whole line
CP_LINE         equ CP_BLOCK+9  ; word: the line of the error
CP_END          equ CP_BLOCK+11 ; word: the first byte after the program
CP_VARS         equ CP_BLOCK+13 ; word: the bytes of its variables
CP_FILE         equ CP_BLOCK+15 ; word: 0, or the line of a file that was included in which the error is
