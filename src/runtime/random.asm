; SuperBasic CPC runtime - random numbers
;
; A 16-bit xorshift (shifts 7, 9, 8): every state but 0 comes round once
; in 65535 steps.

; rt_rnd16: HL = the next 16 random bits, never 0
; Destroys: AF
rt_rnd16:
        ld hl,(rt_seed)
        ld a,h
        rra
        ld a,l
        rra
        xor h
        ld h,a
        ld a,l
        rra
        ld a,h
        rra
        xor l
        ld l,a
        xor h
        ld h,a
        ld (rt_seed),hl
        ret

; rt_rnd: HL = a random integer from 0 to HL-1, for HL from 1 to 32767.
; It is the high word of random * HL: no division, and every result
; about as likely as any other.
; Destroys: AF, BC, DE
rt_rnd:
        ex de,hl                ; DE = the range
        call rt_rnd16
        ld b,h
        ld c,l
        call rt_umul32
        ex de,hl
        ret

; rt_randomize: start the sequence from HL (0 counts as 1).
; Destroys: AF
rt_randomize:
        ld a,h
        or l
        jr nz,rt_randomize_set
        inc hl
rt_randomize_set:
        ld (rt_seed),hl
        ret
