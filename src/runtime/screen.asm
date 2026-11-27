; SuperBasic CPC runtime - screen mode, colours, text cursor
;
; These go through the firmware. Arguments are integers in HL, DE, BC,
; of which only the low bytes are used.

; rt_mode: set screen mode HL (0, 1 or 2) and clear the screen.
; Destroys: AF, BC, DE, HL
rt_mode:
        ld a,l
        cp 3
        ret nc
        push af
        call SCR_SET_MODE       ; which puts the screen back where its memory starts
        call rt_scr_home
        pop af
        call rt_gfx_mode
        jp rt_sprites_forget

; rt_cls: clear the text window to the paper colour, cursor to the top left.
; Destroys: AF, BC, DE, HL
rt_cls:
        call TXT_CLEAR_WINDOW
        jp rt_sprites_forget

; rt_locate: move the text cursor to column HL, row DE, both from 1.
; Destroys: AF, HL
rt_locate:
        ld h,l
        ld l,e
        jp TXT_SET_CURSOR

; rt_pen: write text in pen HL.
; Destroys: AF, HL
rt_pen:
        ld a,l
        jp TXT_SET_PEN

; rt_paper: write text on paper HL.
; Destroys: AF, HL
rt_paper:
        ld a,l
        jp TXT_SET_PAPER

; rt_ink: give pen HL the colours DE and BC (the same for a steady colour).
; Destroys: AF, BC, DE, HL
rt_ink:
        ld a,l
        ld b,e
        jp SCR_SET_INK

; rt_border: give the border the colours HL and DE.
; Destroys: AF, BC, DE, HL
rt_border:
        ld b,l
        ld c,e
        jp SCR_SET_BORDER
