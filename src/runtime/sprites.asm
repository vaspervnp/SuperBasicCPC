; SuperBasic CPC runtime - sprites
;
; Sixteen sprites, numbered 0 to 15. A sprite is a masked picture at a
; place. rt_sprites draws them all: first it puts back what was behind
; each one drawn last time, the last drawn first, then it draws each
; sprite that is on, keeping what it covers.
;
; What a sprite covers is kept above the program's variables, in room
; taken the first time the sprite is drawn: as many bytes as its picture
; has screen bytes. A picture wider or higher than that, later, takes new
; room.

S_FLAGS         equ 0           ; bit 0: on; bit 1: drawn, its background kept
S_IMAGE         equ 1           ; word
S_X             equ 3           ; word
S_Y             equ 5           ; word
S_STORE         equ 7           ; word: where its background is kept
S_ROOM_W        equ 9           ; byte: the room there is for a picture this wide
S_ROOM_H        equ 10          ; byte: and this high
S_SCR           equ 11          ; word: the screen address of what is kept
S_W             equ 13          ; byte: bytes across of what is kept
S_H             equ 14          ; byte: its lines
S_LEFT          equ 15          ; byte: lines still to draw, while drawing
S_SIZE          equ 16
SPRITES         equ 16

; Work area, after that of blit.asm.
s_count         equ RT_GFX+60   ; byte: the sprites in use: the highest number, and one

; rt_sprite_entry: IX = the table entry of sprite A.
; Destroys: AF, DE
rt_sprite_entry:
        and SPRITES-1
        add a,a
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld ix,RT_SPRITE_TABLE
        add ix,de
        ret

; rt_sprite: sprite rt_arg0 is the picture HL at x = DE, y = BC, and on.
; Destroys: AF, DE, HL, IX
rt_sprite:
        call rt_pick
        push de
        push hl
        ld a,(rt_arg0)
        call rt_sprite_entry
        ld a,(rt_arg0)
        and SPRITES-1
        inc a
        ld hl,s_count
        cp (hl)
        jr c,rt_sprite_counted
        ld (hl),a
rt_sprite_counted:
        pop hl
        ld (ix+S_IMAGE),l
        ld (ix+S_IMAGE+1),h
        pop hl
        ld (ix+S_X),l
        ld (ix+S_X+1),h
        ld (ix+S_Y),c
        ld (ix+S_Y+1),b
        set 0,(ix+S_FLAGS)
        ret

; rt_spriteoff: sprite HL is off; rt_sprites takes it from the screen.
; Destroys: AF, DE, IX
rt_spriteoff:
        ld a,l
        call rt_sprite_entry
        res 0,(ix+S_FLAGS)
        ret

; rt_sprites_forget: the screen was cleared or redrawn: nothing that was
; kept is to be put back.
; Destroys: AF, B, DE, IX
rt_sprites_forget:
        ld ix,RT_SPRITE_TABLE
        ld de,S_SIZE
        ld b,SPRITES
rt_sprites_forget_one:
        res 1,(ix+S_FLAGS)
        add ix,de
        djnz rt_sprites_forget_one
        ret

; rt_sprites: draw the sprites.
; Destroys: AF, BC, DE, HL, IX
rt_sprites:
        ld a,(s_count)
        or a
        ret z
        ld b,a
        dec a
        call rt_sprite_entry    ; the last sprite in use
rt_sprites_back:
        bit 1,(ix+S_FLAGS)
        jr z,rt_sprites_back_next
        push bc
        ld l,(ix+S_STORE)
        ld h,(ix+S_STORE+1)
        ld e,(ix+S_SCR)
        ld d,(ix+S_SCR+1)
        ld b,(ix+S_H)
        ld c,(ix+S_W)
        call rt_put
        pop bc
        res 1,(ix+S_FLAGS)
rt_sprites_back_next:
        ld de,-S_SIZE
        add ix,de
        djnz rt_sprites_back

        ld ix,RT_SPRITE_TABLE
        ld a,(s_count)
        ld b,a
rt_sprites_draw:
        bit 0,(ix+S_FLAGS)
        jr z,rt_sprites_draw_next
        push bc
        call rt_sprite_draw
        pop bc
rt_sprites_draw_next:
        ld de,S_SIZE
        add ix,de
        djnz rt_sprites_draw
        jp rt_sound_now         ; and now the sound of the frame

; Draw the sprite at IX, keeping what it covers.
rt_sprite_draw:
        ld l,(ix+S_IMAGE)
        ld h,(ix+S_IMAGE+1)
        ld e,(ix+S_X)
        ld d,(ix+S_X+1)
        ld c,(ix+S_Y)
        ld b,(ix+S_Y+1)
        ld a,2
        call rt_clip
        ret c                   ; not on the screen
        ; Is there room for the whole picture's background?
        ld hl,b_iw
        ld a,(ix+S_ROOM_W)
        cp (hl)
        jr c,rt_sprite_more
        inc hl                  ; b_ih
        ld a,(ix+S_ROOM_H)
        cp (hl)
        jr nc,rt_sprite_room
rt_sprite_more:
        ld a,(b_iw)
        ld l,a
        ld h,0
        ld a,(b_ih)
        ld e,a
        ld d,0
        call rt_mul16
        ex de,hl                ; DE = the room wanted
        ld hl,(rt_heap)
        ld (ix+S_STORE),l
        ld (ix+S_STORE+1),h
        add hl,de
        ld b,h
        ld c,l                  ; BC = the heap after this
        inc h                   ; and a page to spare below the stack
        push de
        ex de,hl
        ld hl,0
        add hl,sp
        or a
        sbc hl,de
        pop de
        ret c                   ; no memory: the sprite is not drawn
        ld (rt_heap),bc
        ld a,(b_iw)
        ld (ix+S_ROOM_W),a
        ld a,(b_ih)
        ld (ix+S_ROOM_H),a
rt_sprite_room:
        ld hl,(b_scr)
        ld (ix+S_SCR),l
        ld (ix+S_SCR+1),h
        ld a,(b_h)
        ld (ix+S_H),a
        ld (ix+S_LEFT),a
        ld a,(b_w)
        ld (ix+S_W),a
        set 1,(ix+S_FLAGS)
        ex de,hl                ; DE = the screen address
        ld c,a
        ld b,(ix+S_H)
        ld a,(rt_scrolled)      ; over the place where a scrolled screen goes
        or a                    ; round, every sprite goes the way of a wide one
        call nz,rt_joins
        ex de,hl
        ld a,c
        jr c,rt_sprite_wide
        cp RUN_BYTES+1
        jr c,rt_sprite_narrow
rt_sprite_wide:
        ; A wide one: keep what it covers, then draw it.
        ex de,hl                ; DE = the screen address
        ld c,a
        ld b,(ix+S_H)
        ld l,(ix+S_STORE)
        ld h,(ix+S_STORE+1)
        call rt_grab
        jp rt_blitm_clipped

; Up to RUN_BYTES bytes across, which is nearly every sprite: each screen byte
; is read once, kept, and written with the picture over it. There is no
; counting across: the line is a run of RUN_BYTES copies of the instructions
; for one byte, entered that many copies before its end.
rt_sprite_narrow:
        ld l,a
        ld h,0
        ld d,h
        ld e,l
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,de               ; nine bytes of code for each screen byte
        ex de,hl
        ld hl,rt_sprite_run_end
        or a
        sbc hl,de
        ld (rt_sprite_enter+1),hl
        ld a,(b_skip)
        ld (rt_sprite_skip+1),a
        ld c,(ix+S_STORE)
        ld b,(ix+S_STORE+1)
        ld hl,(b_src)
        ld de,(b_scr)
rt_sprite_line:
        push de
rt_sprite_enter:
        jp 0
        repeat RUN_BYTES
        ld a,(de)
        ld (bc),a
        inc bc
        and (hl)
        inc hl
        or (hl)
        inc hl
        ld (de),a
        inc de
        rend
rt_sprite_run_end:
        pop de
rt_sprite_skip:
        ld a,0
        add a,l
        ld l,a
        jr nc,rt_sprite_down
        inc h
rt_sprite_down:
        ld a,d
        add a,8
        ld d,a
        and #38
        jr nz,rt_sprite_next
        ld a,e
        add a,SCREEN_BYTES
        ld e,a
        ld a,d
        adc a,SCREEN/256
        and #F7
        ld d,a
rt_sprite_next:
        dec (ix+S_LEFT)
        jp nz,rt_sprite_line
        ret

; rt_collide: HL = -1 if sprites HL and DE are both on and the boxes of
; their pictures overlap, else 0.
;
; Along one axis, with a and b the starts and la and lb the lengths, the
; boxes overlap when a - b + la - 1 is from 0 to la + lb - 2: one
; subtraction and one unsigned comparison.
; Destroys: AF, BC, DE, IX, IY
rt_collide:
        ld a,e
        push af
        ld a,l
        call rt_sprite_entry    ; IX = the first sprite
        pop af
        and SPRITES-1
        add a,a
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        ld iy,RT_SPRITE_TABLE
        add iy,de               ; IY = the second
        ld a,(ix+S_FLAGS)
        and (iy+S_FLAGS)
        rra
        jr nc,rt_collide_no     ; one of them is off
        ld l,(ix+S_IMAGE)
        ld h,(ix+S_IMAGE+1)
        ld c,(hl)
        inc hl
        ld b,(hl)               ; C = bytes across the first, B = its lines
        ld l,(iy+S_IMAGE)
        ld h,(iy+S_IMAGE+1)
        ld e,(hl)
        inc hl
        ld d,(hl)               ; E, D = the same of the second
        push de
        push bc
        ; Across, in pixels.
        ld a,(rt_xshift)
        ld b,a
        ld l,c
        ld h,0
        ld d,h
rt_collide_pixels:
        add hl,hl
        sla e
        rl d
        djnz rt_collide_pixels  ; HL, DE = the widths in pixels
        push hl
        add hl,de
        dec hl
        ex (sp),hl              ; on the stack: both widths less one
        dec hl
        ld e,(ix+S_X)
        ld d,(ix+S_X+1)
        add hl,de
        ld e,(iy+S_X)
        ld d,(iy+S_X+1)
        or a
        sbc hl,de
        pop de
        or a
        sbc hl,de
        pop bc
        pop de
        jr nc,rt_collide_no
        ; Down, in lines.
        ld l,b
        ld h,0
        ld e,d
        ld d,h                  ; HL, DE = the heights
        push hl
        add hl,de
        dec hl
        ex (sp),hl
        dec hl
        ld e,(ix+S_Y)
        ld d,(ix+S_Y+1)
        add hl,de
        ld e,(iy+S_Y)
        ld d,(iy+S_Y+1)
        or a
        sbc hl,de
        pop de
        or a
        sbc hl,de
        jr nc,rt_collide_no
        ld hl,-1
        ret
rt_collide_no:
        ld hl,0
        ret

; --- a picture at every pixel -------------------------------------------------
;
; A picture is drawn with its left edge on a byte. To stand at any pixel
; it is drawn from a set: the same masked picture as many times as a byte
; has pixels, each a pixel further to the right in a picture one byte
; wider. PRESHIFT makes the set; SPRITE and BLITM take the one of it that
; x asks for.
;
; A set: a 0 (no picture is 0 bytes wide), the bytes of one of its
; pictures as a word, then the pictures.

p_line          equ RT_GFX+78   ; byte: the bytes of a line of one of the pictures
p_lines         equ RT_GFX+79   ; byte: their lines
p_size          equ RT_GFX+80   ; word: the bytes of one
p_last          equ RT_GFX+82   ; byte: the bits of the last pixel of a byte
p_put           equ RT_GFX+83   ; byte: what the bytes to put in pass on to the right

; rt_pick: HL = the picture to draw at x = DE: HL itself, or if HL is a
; set, the one of the set for the pixel of its byte that x is.
; Destroys: AF
rt_pick:
        ld a,(hl)
        or a
        ret nz
        push bc
        inc hl
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        ld a,(rt_idxmask)
        and e
        jr z,rt_pick_done
rt_pick_on:
        add hl,bc
        dec a
        jr nz,rt_pick_on
rt_pick_done:
        pop bc
        ret

; rt_preshift: make at DE the set of the masked picture at HL, for the
; mode the screen is in. It takes 3 bytes and, for each pixel of a byte,
; 2 + 2 * (bytes across + 1) * lines.
; Destroys: AF, BC, DE, HL
rt_preshift:
        xor a
        ld (de),a
        inc de
        ld a,(hl)
        inc hl
        inc a
        ld c,a                  ; C = bytes across one of the set
        add a,a
        ld (p_line),a
        ld a,(hl)
        inc hl
        ld (p_lines),a
        push hl                 ; the rows of the picture
        ld b,a
        ld hl,2
        ld a,(p_line)
        push de
        ld e,a
        ld d,0
rt_preshift_size:
        add hl,de
        djnz rt_preshift_size
        ld (p_size),hl
        ex de,hl
        pop hl
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ; The first: the picture as it is, with a byte of nothing at the
        ; end of every line.
        ld (hl),c
        inc hl
        ld a,(p_lines)
        ld (hl),a
        inc hl
        ex de,hl
        pop hl
        ld b,a
rt_preshift_first:
        push bc
        ld a,(p_line)
        sub 2
        ld c,a
        ld b,0
        ldir
        ld a,#FF
        ld (de),a               ; keep the screen,
        inc de
        xor a
        ld (de),a               ; put in nothing
        inc de
        pop bc
        djnz rt_preshift_first
        ; The others: each is the one before it, a pixel to the right.
        ld a,(rt_pixmask)
        add a,a
        inc a
        ld (p_last),a
        ld a,(rt_idxmask)
rt_preshift_more:
        push af
        ld hl,(p_size)
        call rt_neg
        add hl,de               ; HL = the one before
        ldi
        ldi
        ld a,(p_lines)
        ld b,a
rt_preshift_line:
        push bc
        ld a,(p_line)
        srl a
        ld b,a
        ld a,(rt_pixmask)
        ld c,a                  ; at the left the screen is kept,
        xor a
        ld (p_put),a            ; and nothing is put in
rt_preshift_pair:
        ld a,c
        call rt_preshift_byte
        ld c,a
        ld a,(p_put)
        call rt_preshift_byte
        ld (p_put),a
        djnz rt_preshift_pair
        pop bc
        djnz rt_preshift_line
        pop af
        dec a
        jr nz,rt_preshift_more
        ret

; The byte at HL goes to DE a pixel to the right, with A in its first
; pixel; A = its last pixel, as the first of a byte.
rt_preshift_byte:
        push bc
        ld c,a
        ld a,(p_last)
        ld b,a
        cpl
        and (hl)
        srl a
        or c
        ld (de),a
        inc de
        ld a,(hl)
        inc hl
        and b
        ld c,a
        ld a,(rt_idxmask)
        ld b,a
        ld a,c
rt_preshift_roll:
        add a,a
        djnz rt_preshift_roll
        pop bc
        ret
