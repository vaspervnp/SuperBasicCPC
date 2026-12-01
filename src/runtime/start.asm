; SuperBasic CPC runtime - start-up, exit, the frame counter

; A few bytes the firmware must reach whatever the ROM state, so they
; cannot stay down here under the lower ROM. They are copied to the top
; of free memory, in the central 32K, and the stack starts below them.
RT_C_BLOCK      equ 0           ; frame flyback block for KL NEW FRAME FLY
RT_C_TICK       equ 12          ; the event routine
RT_C_COUNT      equ 30          ; word: frames since start-up
RT_C_SHAPE      equ 32          ; the routine that copies a character's shape out of the lower ROM
RT_CENTRAL_SIZE equ 43

; rt_start: entry for RUN". The firmware has shut the background ROMs
; down; bring them back (AMSDOS among them), keeping the current drive.
rt_start:
        ld hl,(AMSDOS_AREA)
        ld a,(hl)
        cp 2
        jr c,rt_start_drive
        xor a
rt_start_drive:
        push af
        ld de,SYS_PAGE
        ld hl,FIRMWARE_TOP
        call KL_ROM_WALK
        ex de,hl                ; DE = last free byte
        pop af
        ld hl,(AMSDOS_AREA)
        ld (hl),a
        xor a
        ld (rt_break),a         ; a program on its own is not stopped
        ex de,hl
        ld de,rt_reset
        ; fall through

; rt_run: entry when the ROMs are already set up (from the IDE).
; In:  HL = last free byte, DE = where END goes
rt_run:
        ld (rt_mem_top),hl
        ld (rt_exit),de
        xor a
        ld (rt_err),a
        ld de,1-RT_CENTRAL_SIZE
        add hl,de               ; HL = the central area
        ld sp,hl

        push hl
        ex de,hl
        ld hl,rt_central_image
        ld bc,RT_CENTRAL_SIZE
        ldir
        pop ix                  ; IX = the central area

        push ix
        pop hl
        ld de,RT_C_COUNT
        add hl,de               ; HL = the counter
        ld (rt_time_ptr),hl
        ld (ix+RT_C_TICK+1),l
        ld (ix+RT_C_TICK+2),h
        ld (ix+RT_C_TICK+5),l
        ld (ix+RT_C_TICK+6),h

        ; What the drawing routines, the text, BANK and the sprites keep is
        ; all zero. (A program on its own has no zeros from its file here.)
        ld hl,RT_GFX
        ld bc,RT_SPRITE_TABLE-RT_GFX+SPRITES*S_SIZE
        call rt_clear_bytes
        push ix
        pop hl
        ld de,RT_C_TICK
        add hl,de
        push hl
        call rt_opt_quiet       ; before the first frame comes for it
        pop de                  ; DE = the event routine
        push ix
        pop hl                  ; HL = the frame flyback block
        ld bc,#8100             ; asynchronous event, near address
        call KL_NEW_FRAME_FLY

        ld hl,RT_SEED_DEFAULT
        ld (rt_seed),hl
        call rt_gfx_init        ; the firmware starts in mode 1
        ld hl,0
        ld (rt_map),hl
        ld (rt_tiles),hl
        ld hl,RT_TIMERS
        ld bc,RT_TIMERS_SIZE
        call rt_clear_bytes
        xor a
        ld (rt_page),a
        ; the text goes on where the firmware's is, in its colours
        call TXT_GET_CURSOR
        dec h
        dec l
        ld (x_row),hl
        call TXT_GET_PEN
        ld (x_pen),a
        call TXT_GET_PAPER
        ld (x_paper),a
        call rt_text_stale
        jp PROGRAM_START

; What goes to the central area. The two addresses in the routine are
; filled in by rt_run. Every frame it counts, and has the display chip
; told of a SCROLL and the sound played: that is down here, so the lower
; ROM is put out of the way for it.
rt_central_image:
        defs RT_C_TICK-RT_C_BLOCK
        ld hl,(0)
        inc hl
        ld (0),hl
        call KL_L_ROM_DISABLE
        push af
        call rt_flyback
        pop af
        jp KL_ROM_RESTORE
        defw 0
        call KL_L_ROM_ENABLE    ; HL = the shape, DE = where it goes
        ld bc,8
        ldir
        jp KL_ROM_RESTORE
rt_central_image_end:
        assert rt_central_image_end-rt_central_image==RT_CENTRAL_SIZE

; rt_flyback: what the interrupt has done at every frame flyback. If
; SCROLL has moved the screen, the display chip is told now, well before
; the frame begins; then the sound is played. But not in a program with
; sprites: the time from the flyback to the top of the screen is theirs,
; and SPRITES plays the frame's sound when it has drawn them (rt_sound_due,
; rt_sound_now). If it has not come to that by the next flyback, the sound
; is played then.
; BANK may have another 16K in the window just now: the tune is not in it.
; Destroys: AF, BC, DE, HL
rt_flyback:
        ld hl,rt_flyback_work
rt_in_main:
        ld a,(k_now)
        or a
        jr z,rt_in_main_go
        ld bc,GA_PORT_HIGH*256+RAM_MAIN
        out (c),c
        call rt_in_main_go
        ld a,(k_now)
        ld b,GA_PORT_HIGH
        out (c),a
        ret
rt_in_main_go:
        jp (hl)
rt_flyback_work:
        ld a,(rt_scr_due)
        or a
        jr z,rt_flyback_sound
        xor a
        ld (rt_scr_due),a
        ld hl,(rt_scr_offset)
        call SCR_SET_OFFSET
rt_flyback_sound:
        ld a,(s_count)
        or a
        jr z,rt_opt_sound       ; no sprites: the sound now
        ld hl,rt_sound_due
        ld a,(hl)
        ld (hl),1
        or a
        ret z                   ; SPRITES has played the last frame's
        jr rt_opt_sound         ; it has not: now

; rt_sound_now: the end of SPRITES: the frame's sound, if it is still to be
; played. rt_sound_due goes to 0 first: a flyback that comes while the
; sound is played leaves it alone.
; Destroys: AF, BC, DE, HL
rt_sound_now:
        ld hl,rt_sound_due
        xor a
        or (hl)
        ret z
        ld (hl),0
        ld hl,rt_opt_sound
        jr rt_in_main

; Three jumps into parts of the runtime that a program built to disc may
; be without (tools/sbparts.py finds which parts a program needs): in a
; file that has not got the part, the jump is a RET.
rt_opt_sound:   jp rt_sound_frame       ; a frame has passed: the sound is played
rt_opt_quiet:   jp rt_sound_init        ; no voice plays, the chip is silent
rt_opt_sprites: jp rt_sprites_forget    ; the screen was cleared: no sprite is on it

; rt_end: the END statement, and the end of the program text.
rt_end:
        call rt_one_screen
        call rt_text_sync       ; what comes after the program is written after its text
        ld hl,(rt_mem_top)
        ld de,1-RT_CENTRAL_SIZE
        add hl,de
        call KL_DEL_FRAME_FLY
        call rt_opt_quiet
        ld hl,(rt_exit)
        jp (hl)

; rt_debug: a program compiled for the editor calls this wherever it may
; go round again: before a jump, a GOSUB, and the end of a loop. The
; stack is looked at, and ESC once a frame.
; Destroys: AF, B, HL
rt_debug:
        ld a,(rt_heap+1)        ; the stack must stay well above what the
        add a,2                 ; program keeps in memory
        ld b,a
        ld hl,0
        add hl,sp
        ld a,h
        cp b
        ld a,53
        jr c,rt_error
        ld hl,(rt_time_ptr)
        ld a,(hl)
        ld hl,rt_seen
        cp (hl)
        ret z
        ld (hl),a
        ld a,KEY_ESC
        call KM_TEST_KEY
        ret z
        ld a,54
        jr rt_error

; rt_bound: a subscript in a program compiled for the editor: HL must be
; below DE, both taken as unsigned.
; Destroys: F
rt_bound:
        or a
        sbc hl,de
        add hl,de
        ret c
        ld a,50
        ; fall through

; rt_error: a fault in a program that the editor runs. The program ends,
; and the editor finds the fault in rt_err and its line in rt_at_line.
; In: A = the number of the error
rt_error:
        ld (rt_err),a
        ld hl,(rt_mem_top)
        ld de,1-RT_CENTRAL_SIZE
        add hl,de
        ld sp,hl                ; whatever the stack had come to
        jr rt_end

; A program on its own has nothing to return to.
rt_reset:
        rst 0

; rt_clear: a program's variables are zero at start-up, and what lies
; above them is free for the runtime.
; In:  HL = first byte, BC = length
; Destroys: AF, BC, DE, HL
rt_clear:
        push hl
        add hl,bc
        ld (rt_heap),hl
        pop hl
        ; fall through

; rt_clear_bytes: fill BC bytes at HL with zero.
; Destroys: AF, BC, DE, HL
rt_clear_bytes:
        ld a,b
        or c
        ret z
        ld (hl),0
        dec bc
        ld a,b
        or c
        ret z
        ld d,h
        ld e,l
        inc de
        ldir
        ret

; rt_frame: wait for the next frame flyback.
; Destroys: AF, BC, DE, HL
rt_frame:
        ld hl,(rt_time_ptr)
        ld a,(hl)
rt_frame_wait:
        halt
        cp (hl)
        jr z,rt_frame_wait
rt_frame_passed:
        ld a,(rt_break)
        or a
        jr z,rt_frame_done
        ld a,KEY_ESC            ; run from the editor: ESC stops it here
        call KM_TEST_KEY
        jr z,rt_frame_done
        ld a,54
        jr rt_error
rt_frame_done:
        jp rt_timers_run

; rt_pause: wait HL frames.
; Destroys: AF, BC, DE, HL
rt_pause:
        ld a,h
        or l
        ret z
        push hl
        call rt_frame
        pop hl
        dec hl
        jr rt_pause

; rt_time: HL = frames since start-up (wraps at 65536).
; Destroys: AF
rt_time:
        ld hl,(rt_time_ptr)
        di
        ld a,(hl)
        inc hl
        ld h,(hl)
        ei
        ld l,a
        ret
