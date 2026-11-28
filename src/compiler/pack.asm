; SuperBasic CPC - the file of a program built to disc (f9)
;
; tools/sbpack.py over again, byte for byte: the file has the parts of the
; runtime the program can reach, the program, and a few bytes that put
; them where they belong when the file is run. That file's comment says
; how it is laid out, and parts.inc (tools/sbparts.py) which parts there
; are and what reaches them.
;
; AMSDOS writes a file from one piece of memory, so the file is made where
; the runtime and the program lie, from #0100 up, and they are put back
; when it is written: the editor calls the compiler's page with CP_MODE 5
; before it writes, and with 6 after. Nothing of the runtime is lost in
; between, though its parts are not where they belong:
;
;   the program moves down over the 1.7K between the runtime and itself,
;   which leaves a hole of 128 bytes after it (the file's last bytes go
;   there) and 1.5K free after that;
;   then each run of parts that the file has not got, from the last to the
;   first, changes places with all that follows it up to the hole: 1.5K of
;   it at a time goes to the free room, what follows moves down, and the
;   1.5K comes back after it.
;
; Every such step is written down, and CP_MODE 6 takes them back from the
; last. All of it is done with the copy of the system page, which sees
; base memory whole.

RET_CODE        equ #C9
JP_CODE         equ #C3
LDIR_SECOND     equ #B0         ; the second byte of LDIR,
LDDR_SECOND     equ #B8         ; and of LDDR
PK_MOVER_AT     equ #0080       ; where the mover runs, in the built program
PK_COPIED       equ 120         ; what the start copies there: the mover, its pieces, and more
PK_HOLE         equ 128
PK_FREE         equ PROGRAM_START-PK_RUNTIME_END-PK_HOLE
PK_PIECES_MOST  equ 12          ; the program, and nine parts that may be missing make ten pieces at most
PK_STEPS_MOST   equ 24

; CP_MODE 5: the file is made.
; In:  CP_END = the first byte after the program
; Out: CP_LINE = where the file is entered, CP_FILE = its bytes, from #0100
pk_do:
        ; Which parts the program reaches: every word of it that is the
        ; address of an entry of the jump table gives that entry's parts.
        ; The program is looked at 256 bytes at a time, outside the window.
        ld hl,0
        ld (pk_used),hl
        ld hl,PROGRAM_START
pk_scan:
        ex de,hl
        ld hl,(CP_END)
        or a
        sbc hl,de               ; the bytes from here on
        jr c,pk_scanned
        ld a,h
        or a
        jr nz,pk_scan_page
        ld a,l
        cp 2
        jr c,pk_scanned
        ld b,h
        ld c,l
        jr pk_scan_copy
pk_scan_page:
        ld bc,257               ; a byte more: the word that starts at the last
        dec h
        ld a,h
        or l
        jr nz,pk_scan_copy
        dec bc
pk_scan_copy:
        push de                 ; where this piece starts
        push bc
        ex de,hl
        ld de,KEPT
        ld a,RAM_BASE
        call x_ldir
        pop bc
        dec bc                  ; so many words
        ld hl,KEPT
pk_scan_word:
        ld e,(hl)
        inc hl
        ld d,(hl)
        push hl
        push bc
        ld hl,-RUNTIME_START
        add hl,de
        ld de,-3*PK_ENTRIES
        add hl,de
        jr c,pk_scan_next       ; not in the table
        ld de,3*PK_ENTRIES
        add hl,de
        ld c,0
pk_scan_third:
        ld a,h
        or l
        jr z,pk_scan_entry
        ld de,-3
        add hl,de
        jr nc,pk_scan_next      ; in the middle of an entry
        inc c
        jr pk_scan_third
pk_scan_entry:
        ld b,0
        ld hl,pk_masks
        add hl,bc
        add hl,bc
        ld de,pk_used
        ld a,(de)
        or (hl)
        ld (de),a
        inc hl
        inc de
        ld a,(de)
        or (hl)
        ld (de),a
pk_scan_next:
        pop bc
        pop hl
        dec bc
        ld a,b
        or c
        jr nz,pk_scan_word
        pop hl
        inc h
        jr pk_scan
pk_scanned:
        ; The jumps into parts that are not kept become RET.
        ld c,RET_CODE
        call pk_jump_set
        ; The pieces of the file, from the last to the first: for each,
        ; where its last byte belongs and how long it is. The program is
        ; the last.
        ld ix,pk_pieces
        ld hl,(CP_END)
        ld de,PROGRAM_START
        call pk_piece
        ld iy,pk_parts_end      ; from the last part down
        ld hl,0                 ; the address after the run that is open, or 0
pk_part:
        call pk_kept
        jr nz,pk_part_kept
        ; Not kept: the run that was open ends where the next part started.
        ld a,h
        or l
        jr z,pk_part_next
        ld e,(iy+0)
        ld d,(iy+1)
        call pk_piece
        ld hl,0
        jr pk_part_next
pk_part_kept:
        ld a,h
        or l
        jr nz,pk_part_next
        ld l,(iy+0)
        ld h,(iy+1)             ; a run opens: it ends where the next part starts
pk_part_next:
        call pk_part_down
        jr nz,pk_part
        ld de,RUNTIME_START     ; the first part is always kept: its run ends the list
        call pk_piece
        xor a
        ld (ix+0),a
        ld (ix+1),a
        ld (ix+2),a
        ld (ix+3),a
        ld bc,4
        add ix,bc
        ld (pk_pieces_end),ix
        ; The program moves down to follow the runtime.
        ld hl,(CP_END)
        ld de,-PK_FREE
        add hl,de
        ld (pk_room),hl
        ld hl,(CP_END)
        ld de,-PROGRAM_START
        add hl,de
        ld (pk_size),hl
        ld b,h
        ld c,l
        ld hl,PROGRAM_START
        ld de,PK_RUNTIME_END
        call pk_ldir
        ld hl,PK_HOLE
        add hl,de
        ld (pk_xe),hl           ; the end of the hole after it
        ; Each run of parts that are not kept, from the last down, changes
        ; places with what follows it.
        ld ix,pk_steps
        ld iy,pk_parts_end
        ld hl,0
pk_run_part:
        call pk_kept
        jr nz,pk_run_kept
        ld a,h
        or l
        jr nz,pk_run_next
        ld l,(iy+0)
        ld h,(iy+1)             ; a run of them opens
        jr pk_run_next
pk_run_kept:
        ld a,h
        or l
        jr z,pk_run_next
        ld e,(iy+0)
        ld d,(iy+1)             ; the run is from DE up to HL
        call pk_run
        ld hl,0
pk_run_next:
        call pk_part_down
        jr nz,pk_run_part
        ld (pk_steps_end),ix
        ; The start and the mover follow the program, with two addresses
        ; filled in, and the pieces follow the mover.
        ld hl,(pk_xe)
        ld de,-PK_HOLE
        add hl,de
        ld (CP_LINE),hl
        ld de,pk_mover-pk_start
        add hl,de
        ld (pk_start+2),hl      ; the start's LD HL: the mover, in the file
        ld hl,(CP_LINE)
        dec hl
        ld (pk_mover+1),hl      ; the mover's LD HL: the last byte of the program, in the file
        ld hl,(CP_LINE)
        ld de,pk_start
pk_tail:
        ld a,(de)
        call x_poke
        inc hl
        inc de
        push hl
        ld hl,(pk_pieces_end)
        or a
        sbc hl,de
        pop hl
        jr nz,pk_tail
        ld de,-RUNTIME_START
        add hl,de
        ld (CP_FILE),hl
        ret

; NZ if the part before the one IY is at is kept.
; Destroys: AF, DE
pk_kept:
        ld e,(iy-2)
        ld d,(iy-1)             ; its bit
        ld a,d
        or e
        jr z,pk_kept_always
        ld a,(pk_used)
        and e
        ld e,a
        ld a,(pk_used+1)
        and d
        or e
        ret
pk_kept_always:
        inc a
        ret

; IY goes to the part before. Z if there is none.
; Destroys: AF, DE
pk_part_down:
        ld de,-4
        add iy,de
        push hl
        push iy
        pop hl
        ld de,-pk_parts
        add hl,de
        ld a,h
        or l
        pop hl
        ret

; A piece that ends before HL and starts at DE joins the list at IX.
pk_piece:
        or a
        sbc hl,de
        ld (ix+2),l
        ld (ix+3),h
        add hl,de
        dec hl
        ld (ix+0),l
        ld (ix+1),h
        ld de,4
        add ix,de
        ret

; The parts from DE up to HL are not kept: they go after what follows them,
; a piece of PK_FREE bytes at most at a time, the last of them first.
pk_run:
        or a
        sbc hl,de
        ld (pk_from),de
pk_run_piece:
        ld a,h
        or l
        ret z
        push hl
        ld de,-PK_FREE
        add hl,de
        pop hl
        ld b,h
        ld c,l
        jr nc,pk_run_all        ; what is left of the run fits the free room
        ld bc,PK_FREE
pk_run_all:
        or a
        sbc hl,bc
        push hl                 ; what is left after this piece
        ex de,hl
        ld hl,(pk_from)
        add hl,de               ; where the piece starts
        ld (ix+0),l
        ld (ix+1),h
        ld (ix+2),c
        ld (ix+3),b
        ld de,(pk_xe)
        ld (ix+4),e
        ld (ix+5),d
        ld de,6
        add ix,de
        ; The piece to the free room; what follows it, up to the end of
        ; the hole, down over it; the piece back after that.
        ld (pk_piece_at),hl
        ld (pk_piece_size),bc
        ld de,(pk_room)
        call pk_ldir
        ex de,hl
        ld hl,(pk_xe)
        or a
        sbc hl,de
        ld b,h
        ld c,l
        ex de,hl
        ld de,(pk_piece_at)
        call pk_ldir
        ld hl,(pk_room)
        ld bc,(pk_piece_size)
        call pk_ldir
        ld hl,(pk_xe)
        ld bc,(pk_piece_size)
        or a
        sbc hl,bc
        ld (pk_xe),hl
        pop hl
        jr pk_run_piece

; Copy BC bytes from HL to DE in base memory, the lowest first.
pk_ldir:
        ld a,b
        or c
        ret z
        ld a,RAM_BASE
        jp x_ldir
; The same, the highest first: HL and DE are the last bytes.
pk_lddr:
        ld a,b
        or c
        ret z
        ld a,LDDR_SECOND
        ld (x_ldir+7),a
        ld a,RAM_BASE
        call x_ldir
        ld a,LDIR_SECOND
        ld (x_ldir+7),a
        ret

; C = RET_CODE: the jumps into parts that are not kept become RET.
; C = JP_CODE: they are all jumps again.
pk_jump_set:
        ld hl,pk_jumps
        ld b,PK_JUMP_COUNT
pk_jump_next:
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push de                 ; where the jump is
        ld a,(pk_used)
        and (hl)
        ld e,a
        inc hl
        ld a,(pk_used+1)
        and (hl)
        inc hl
        or e
        pop de
        ld a,JP_CODE
        jr nz,pk_jump_put       ; its part is kept
        ld a,c
pk_jump_put:
        ld (de),a
        djnz pk_jump_next
        ret

; CP_MODE 6: everything goes back where it was, the last step first.
pk_undo:
        ld ix,(pk_steps_end)
pk_undo_step:
        push ix
        pop hl
        ld de,-pk_steps
        add hl,de
        ld a,h
        or l
        jr z,pk_undo_program
        ld de,-6
        add ix,de
        ld l,(ix+4)
        ld h,(ix+5)
        ld c,(ix+2)
        ld b,(ix+3)
        or a
        sbc hl,bc               ; where the piece is now
        push hl
        ld de,(pk_room)
        call pk_ldir
        pop hl
        ld e,(ix+0)
        ld d,(ix+1)
        push hl
        or a
        sbc hl,de
        ld b,h
        ld c,l                  ; the bytes that are before it, and were after it
        pop hl
        dec hl
        ld e,(ix+4)
        ld d,(ix+5)
        dec de
        call pk_lddr
        ld hl,(pk_room)
        ld e,(ix+0)
        ld d,(ix+1)
        ld c,(ix+2)
        ld b,(ix+3)
        call pk_ldir
        jr pk_undo_step
pk_undo_program:
        ld bc,(pk_size)
        ld hl,PK_RUNTIME_END-1
        add hl,bc
        ex de,hl
        ld hl,(CP_END)
        dec hl
        ex de,hl
        call pk_lddr
        ld c,JP_CODE
        jp pk_jump_set

; What the file is entered at. It lies after the program, wherever that
; ends; the mover is copied to where nothing else is.
pk_start:
        di
        ld hl,0                 ; (the mover, in the file)
        ld de,PK_MOVER_AT
        ld bc,PK_COPIED
        ldir
        jp PK_MOVER_AT
pk_mover:
        org PK_MOVER_AT,$
        ld hl,0                 ; (the last byte of the program, in the file)
        ld sp,pk_mover_pieces
pk_mover_next:
        pop de                  ; where the piece's last byte belongs,
        pop bc                  ; and how long the piece is
        ld a,b
        or c
        jr z,pk_mover_done
        lddr
        jr pk_mover_next
pk_mover_done:
        ld sp,#C000             ; the firmware's stack, empty
        ei
        jp RUNTIME_START
pk_mover_pieces:
        org $
        assert pk_mover_pieces-PK_MOVER_AT+4*(PK_PIECES_MOST+1)<=PK_COPIED
        assert pk_mover_pieces-PK_MOVER_AT+pk_mover-pk_start+4*(PK_PIECES_MOST+1)<=PK_HOLE
; The pieces, which follow the mover in the file: they are in the file of
; the compiler as so many zeros.
pk_pieces:      defs 4*(PK_PIECES_MOST+1)

        include 'parts.inc'
