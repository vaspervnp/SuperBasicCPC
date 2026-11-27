; SuperBasic CPC - the IDE
;
; The editor (and, from M5, what starts the compiler). It is loaded into
; extra page 0 and runs there, in the window at #4000-#7FFF with #C4
; selected. The source text is in extra pages 2 and 3, which appear in the
; same window: the IDE reaches it through two small routines in the system
; page (system.asm).
;
; Its stack is at the top of free base memory. While it runs, nothing else
; uses the base memory above the runtime, and #1C00-#1FFF, which belongs
; to the runtime of a running program, is free for buffers.

        include 'firmware.inc'

IDE_START       equ #4000
IDE_END         equ #8000

; Buffers in base memory, outside the window.
XBUF            equ #1F00       ; 256 bytes: one stored line, on its way in or out
KEPT            equ #1E00       ; 256 bytes: the open line as it was stored
FILE_BUFFER     equ #2000       ; 2K for AMSDOS while a file is open
CLIPBOARD       equ #2800       ; the lines cut or copied, up to CLIP_END
CLIP_END        equ #A000

; Where the system page routines go (system.asm).
SYS_CODE        equ #0080

NV_MOST         equ 128         ; labels the list of labels holds

        org IDE_START

; Entries, three bytes each.
ide_cold:       jp ed_cold      ; from the loader: a new, empty program
ide_keys:       jp ed_wait      ; go on waiting for a key (the tests come in here)

        include 'ide/system.asm'
        include 'ide/screen.asm'
        include 'ide/tokens.asm'
        include 'ide/text.asm'
        include 'ide/view.asm'
        include 'ide/edit.asm'
        include 'ide/prompt.asm'
        include 'ide/files.asm'
        include 'ide/tools.asm'
        include 'keywords.inc'

ide_code_end:

; Variables: in the bank, after the code, and not in the file. ed_cold
; clears them all.
        nocode
ide_vars:
        include 'ide/vars.inc'
ide_vars_end:
        align 256
sc_font:        defs 224*8      ; the matrices of characters 32 to 255
d_cls:          defs 256        ; for each character of a line of text, how it is drawn
ide_bank_end:
        code
        assert ide_bank_end<=IDE_END
