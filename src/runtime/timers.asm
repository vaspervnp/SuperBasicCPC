; SuperBasic CPC runtime - EVERY and AFTER
;
; Eight timers. Each has a subroutine of the program, the frame at which
; it is next due, and the frames between its calls (none: it is called
; once). The frames are counted by the interrupt, but the subroutines are
; called from FRAME (and so from PAUSE), when the program is between two
; statements: neither the runtime nor the firmware can be entered a second
; time from an interrupt.

TIMERS          equ 8
T_SUB           equ 0           ; word: the subroutine; 0: the timer is free
T_DUE           equ 2           ; word: the frame it is due at
T_PERIOD        equ 4           ; word: frames between calls; 0: once
TIMER_SIZE      equ 6
RT_TIMER_USED   equ RT_TIMERS+TIMERS*TIMER_SIZE         ; byte: a timer was started
RT_TIMER_BUSY   equ RT_TIMER_USED+1                     ; byte: their subroutines are being called
RT_TIMERS_SIZE  equ TIMERS*TIMER_SIZE+2

; rt_every: from HL frames from now on, every HL frames, call the
; subroutine at DE. No frames: no longer.
; Destroys: AF, BC, DE, HL
rt_every:
        ld b,h
        ld c,l
        jr rt_timer_set

; rt_after: HL frames from now, call the subroutine at DE, once. No
; frames: not at all.
; Destroys: AF, BC, DE, HL
rt_after:
        ld bc,0
; In: HL = frames, DE = the subroutine, BC = the frames between its calls
rt_timer_set:
        push ix
        push bc
        push hl
        ld ix,RT_TIMERS
        ld hl,0                 ; no free timer seen yet
        ld b,TIMERS
rt_timer_look:
        ld a,(ix+T_SUB)
        cp e
        jr nz,rt_timer_other
        ld a,(ix+T_SUB+1)
        cp d
        jr z,rt_timer_have      ; this subroutine has a timer: it is set again
rt_timer_other:
        ld a,(ix+T_SUB)
        or (ix+T_SUB+1)
        jr nz,rt_timer_next
        ld a,h
        or l
        jr nz,rt_timer_next
        push ix
        pop hl                  ; the first free one
rt_timer_next:
        push de
        ld de,TIMER_SIZE
        add ix,de
        pop de
        djnz rt_timer_look
        ld a,h
        or l
        jr z,rt_timer_none      ; all are taken: this one is not started
        push hl
        pop ix
rt_timer_have:
        pop hl                  ; the frames
        pop bc
        ld a,h
        or l
        jr nz,rt_timer_start
        ld (ix+T_SUB),a         ; none: the timer is free again
        ld (ix+T_SUB+1),a
        pop ix
        ret
rt_timer_start:
        ld (ix+T_SUB),e
        ld (ix+T_SUB+1),d
        ld (ix+T_PERIOD),c
        ld (ix+T_PERIOD+1),b
        ex de,hl
        call rt_time
        add hl,de
        ld (ix+T_DUE),l
        ld (ix+T_DUE+1),h
        ld a,1
        ld (RT_TIMER_USED),a
        pop ix
        ret
rt_timer_none:
        pop hl
        pop bc
        pop ix
        ret

; rt_timers_run: a frame has passed: call the subroutines that are due.
; One of them that itself waits for a frame does not start them again.
; Destroys: AF, BC, DE, HL
rt_timers_run:
        ld a,(RT_TIMER_USED)
        or a
        ret z
        ld hl,RT_TIMER_BUSY
        ld a,(hl)
        or a
        ret nz
        inc (hl)
        push ix
        ld ix,RT_TIMERS
        ld b,TIMERS
rt_timers_slot:
        push bc
        ld e,(ix+T_SUB)
        ld d,(ix+T_SUB+1)
        ld a,d
        or e
        jr z,rt_timers_next
        call rt_time
        ld c,(ix+T_DUE)
        ld b,(ix+T_DUE+1)
        or a
        sbc hl,bc
        jp m,rt_timers_next     ; not yet
        ld l,(ix+T_PERIOD)
        ld h,(ix+T_PERIOD+1)
        ld a,h
        or l
        jr nz,rt_timers_again
        ld (ix+T_SUB),a         ; once: the timer is free again
        ld (ix+T_SUB+1),a
        jr rt_timers_call
rt_timers_again:
        ; Due again a period after it was due; but if that is past too,
        ; a period from now: what was missed is not made up in a burst.
        push de
        add hl,bc
        ex de,hl
        call rt_time
        push hl
        or a
        sbc hl,de
        pop hl
        jp m,rt_timers_keep
        ld e,(ix+T_PERIOD)
        ld d,(ix+T_PERIOD+1)
        add hl,de
        ex de,hl
rt_timers_keep:
        ld (ix+T_DUE),e
        ld (ix+T_DUE+1),d
        pop de
rt_timers_call:
        push ix
        ex de,hl
        call rt_jphl
        pop ix
rt_timers_next:
        ld de,TIMER_SIZE
        add ix,de
        pop bc
        djnz rt_timers_slot
        pop ix
        xor a
        ld (RT_TIMER_BUSY),a
        ret
