; SuperBasic CPC - the IDE
;
; The editor (and, from M5, what starts the compiler). It is loaded into
; extra page 0 and runs there, in the window at #4000-#7FFF with #C4
; selected. The source text is in extra pages 2 and 3, which appear in the
; same window: the IDE reaches it through two small routines in the system
; page (system.asm).
;
; Its stack is at the top of free base memory. While it runs, nothing else
; uses the base memory above the runtime, and the 1.5K below a program,
; which belongs to the runtime of a running program, is free for buffers.

        include 'firmware.inc'
        include 'runtime/sysvars.inc'
        include 'ide/shared.inc'
        include 'entries.inc'

IDE_END         equ #8000

; Buffers in base memory, outside the window (shared.inc has XBUF and KEPT).
FILE_BUFFER     equ PROGRAM_START       ; 2K for AMSDOS while a file is open
CLIPBOARD       equ PROGRAM_START+#800  ; the lines cut or copied, up to CLIP_END:
CLIP_END        equ #9700
U_LINE          equ CLIP_END    ; 256 bytes: the line CTRL-D took last, for CTRL-Z.
                                ; Above them the compiler keeps its tokens and trees

NV_MOST         equ 128         ; labels the list of labels holds

        org IDE_START

; Entries, three bytes each.
ide_cold:       jp ed_cold      ; from the loader: a new, empty program
ide_keys:       jp ed_wait      ; go on waiting for a key (the tests come in here)
ide_warm:       jp ed_warm      ; from a program that has ended
ide_keyword:    jp ed_asked     ; for the compiler: is a name a keyword? and: store this line

        include 'ide/system.asm'
        include 'ide/textio.asm'
        include 'ide/screen.asm'
        include 'ide/tokens.asm'
        include 'ide/text.asm'
        include 'ide/view.asm'
        include 'ide/edit.asm'
        include 'ide/prompt.asm'
        include 'ide/files.asm'
        include 'ide/tools.asm'
        include 'ide/build.asm'
        include 'keywords.inc'

ide_code_end:

; Variables: in the bank, after the code, and not in the file. ed_cold
; clears them all.
        nocode
ide_vars:
        include 'ide/vars.inc'
ide_vars_end:
; What must lie on a page of its own is at the end of the bank, so that
; the code can grow up to it without jumping a page.
IDE_PAGES       equ IDE_END-#408
        assert ide_vars_end<=IDE_PAGES
        org IDE_PAGES
sc_shape:       defs 8          ; the matrix of a character above 127, while it is drawn
sc_font:        defs 96*8       ; the matrices of characters 32 to 127: three pages
d_cls:          defs 256        ; for each character of a line of text, how it is drawn: a page
ide_bank_end:
        assert (sc_font&255)==0 && (d_cls&255)==0
        code
        assert ide_bank_end<=IDE_END
