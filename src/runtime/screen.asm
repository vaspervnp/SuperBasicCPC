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
        call rt_one_screen
        pop af
        push af
        call SCR_SET_MODE       ; which puts the screen back where its memory starts
        call rt_scr_home
        call rt_text_home
        pop af
        call rt_gfx_mode
        jp rt_sprites_forget

; rt_cls: clear the text window to the paper colour, cursor to the top left.
; Destroys: AF, BC, DE, HL
; With two screens (FLIP) it is the one drawn on that is cleared, and that
; is not the one the firmware knows.
rt_cls:
        ld a,(x_two)
        or a
        jr z,rt_cls_one
        ld a,(x_paper)
        call SCR_INK_ENCODE     ; A = that ink in every pixel of a byte
        ld c,a
        ld a,(rt_page)
        xor #C0
        ld h,a
        ld d,a
        ld l,0
        ld e,1
        ld (hl),c
        ld bc,#3FFF
        ldir
        jr rt_cls_done
rt_cls_one:
        call TXT_CLEAR_WINDOW
rt_cls_done:
        call rt_text_home
        jp rt_sprites_forget

; rt_locate: move the text cursor to column HL, row DE, both from 1.
; Destroys: AF, HL
rt_locate:
        ld h,l
        ld l,e
        dec h
        dec l
        ld (x_row),hl           ; the runtime's own cursor: the firmware is told when it is asked for something
        ret

; rt_pen: write text in pen HL.
; Destroys: AF, HL
rt_pen:
        ld a,l
        ld (x_pen),a
        call TXT_SET_PEN
        jp rt_text_stale

; rt_paper: write text on paper HL.
; Destroys: AF, HL
rt_paper:
        ld a,l
        ld (x_paper),a
        call TXT_SET_PAPER
        jp rt_text_stale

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

; rt_flip: what was drawn is shown, and what is drawn from now on goes to
; the other screen: the one at #C000 and the one at #4000 take turns. The
; first FLIP shows nothing new: it copies the screen to the second one, so
; that both start the same. What the sprites kept is of the screen
; that was drawn on: it is not put back on this one.
; Destroys: AF, B, DE, HL, IX
rt_flip:
        ld hl,x_two
        ld a,(hl)
        or a
        jr nz,rt_flip_on
        inc (hl)                ; the first FLIP: the second screen starts as the first is
        ld hl,#C000
        ld de,#4000
        ld b,d
        ld c,e
        ldir
rt_flip_on:
        ld hl,rt_page
        ld a,(hl)
        xor #80
        ld (hl),a
        xor #40                 ; the page that was drawn on
        call SCR_SET_BASE
        jp rt_sprites_forget

; rt_one_screen: the screen at #C000 is shown and drawn on, as before any
; FLIP: MODE asks for it, and the end of the program.
; Destroys: AF, HL
rt_one_screen:
        xor a
        ld (rt_page),a
        ld (x_two),a
        ld a,#C0
        jp SCR_SET_BASE
