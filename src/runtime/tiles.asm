; SuperBasic CPC runtime - tiles and the map
;
; Tile pictures are all of one size and lie one after the other with no
; header: tile n is at pictures + n * width * height. A map is one byte
; for each cell, row after row; cell (0, 0) is the top left of the screen.

; Work area, after that of sprites.asm.
t_col           equ RT_GFX+56   ; byte
t_row           equ RT_GFX+57   ; byte
t_cell          equ RT_GFX+58   ; word: the place in the map

; rt_tileset: the tile pictures are at HL, each DE bytes across and BC
; lines down.
; Destroys: AF, BC, DE, HL
rt_tileset:
        ld (rt_tiles),hl
        ld a,e
        ld (rt_tile_w),a
        ld a,c
        ld (rt_tile_h),a
        ld l,c
        ld h,0
        ld d,h
        call rt_mul16
        ld (rt_tile_size),hl
        ret

; rt_drawmap: the map is at HL, DE cells across and BC down; draw it all.
; Destroys: AF, BC, DE, HL, IX
rt_drawmap:
        ld (rt_map),hl
        ld a,e
        ld (rt_map_cols),a
        ld a,c
        ld (rt_map_rows),a
        call rt_sprites_forget
        ld hl,(rt_map)
        ld (t_cell),hl
        xor a
        ld (t_row),a
rt_drawmap_row:
        xor a
        ld (t_col),a
rt_drawmap_cell:
        ld hl,(t_cell)
        ld a,(hl)
        inc hl
        ld (t_cell),hl
        ld hl,(t_col)           ; L = column, H = row
        call rt_tile_draw
        ld hl,t_col
        inc (hl)
        ld a,(rt_map_cols)
        cp (hl)
        jr nz,rt_drawmap_cell
        ld hl,t_row
        inc (hl)
        ld a,(rt_map_rows)
        cp (hl)
        jr nz,rt_drawmap_row
        ret

; The address of map cell column L, row E, if there is a map and the cell
; is in it. Out: HL = the address, carry if there is none.
; Destroys: AF, BC, DE
rt_map_cell:
        ld a,h
        or d
        jr nz,rt_map_cell_none  ; a column or row above 255
        ld bc,(rt_map)
        ld a,b
        or c
        jr z,rt_map_cell_none
        ld a,(rt_map_cols)
        ld d,a
        ld a,l
        cp d
        jr nc,rt_map_cell_none
        ld a,(rt_map_rows)
        ld h,a
        ld a,e
        cp h
        jr nc,rt_map_cell_none
        push hl                 ; L = the column
        ld l,e
        ld h,0
        ld e,d
        ld d,h
        call rt_mul16           ; row * cells across
        pop de
        ld d,0
        add hl,de
        ld de,(rt_map)
        add hl,de
        or a
        ret
rt_map_cell_none:
        scf
        ret

; rt_mapget: HL = the tile at map cell column HL, row DE; 0 outside the map.
; Destroys: AF, BC, DE
rt_mapget:
        call rt_map_cell
        ld a,0
        jr c,rt_mapget_done
        ld a,(hl)
rt_mapget_done:
        ld l,a
        ld h,0
        ret

; rt_tile: draw tile BC at cell column HL, row DE, and note it in the map
; if the cell is in one.
; Destroys: AF, BC, DE, HL
rt_tile:
        ld a,h
        or d
        ret nz
        ld a,c
        ld h,e                  ; L = column, H = row
        push hl
        push af
        ld e,h
        ld h,0
        ld d,h
        call rt_map_cell
        pop bc                  ; B = the tile
        jr c,rt_tile_unmapped
        ld (hl),b
rt_tile_unmapped:
        ld a,b
        pop hl
        ; fall through

; Draw tile A at cell column L, row H. A cell not wholly on the screen
; is left out.
; Destroys: AF, BC, DE, HL
rt_tile_draw:
        push af
        push hl
        ; The line: row * lines, and it must end on the screen.
        ld e,h
        ld d,0
        ld a,(rt_tile_h)
        ld c,a
        call rt_mul_small
        ld e,c
        ld d,0
        push hl
        add hl,de
        ld de,SCREEN_LINES+1
        or a
        sbc hl,de
        pop hl
        jr nc,rt_tile_draw_off
        call rt_line_address
        ex (sp),hl              ; HL = column and row; the line address is kept
        ; The byte column: column * bytes across.
        ld e,l
        ld d,0
        ld a,(rt_tile_w)
        ld c,a
        call rt_mul_small
        ld e,c
        ld d,0
        push hl
        add hl,de
        ld de,SCREEN_BYTES+1
        or a
        sbc hl,de
        pop de                  ; DE = the byte column
        pop hl                  ; HL = the line address
        jr nc,rt_tile_draw_off2
        add hl,de
        call rt_scr_shift
        ex (sp),hl              ; the screen address is kept; H = the tile
        ; The picture: tiles + tile * size.
        ld a,h
        ld de,(rt_tile_size)
        call rt_mul_small
        ld de,(rt_tiles)
        add hl,de
        pop de                  ; HL = picture, DE = screen
        ld bc,(rt_tile_w)       ; C = bytes across, B = lines
        jp rt_put               ; as a sprite's background goes back
rt_tile_draw_off:
        pop hl
rt_tile_draw_off2:
        pop af
        ret

; rt_mul_small: HL = A * DE. It stops when no bits of A are left, so it
; is quick for the small numbers of tiles: sizes, columns, rows.
; Destroys: AF, DE
rt_mul_small:
        ld hl,0
rt_mul_small_bit:
        srl a
        jr nc,rt_mul_small_next
        add hl,de
rt_mul_small_next:
        ret z                   ; ADD HL leaves the Z of the shift alone
        ex de,hl
        add hl,hl
        ex de,hl
        jr rt_mul_small_bit
