; SuperBasic CPC runtime - integer arithmetic

; rt_mul16: HL = HL * DE, low 16 bits.
; The low word of a product is the same for signed and unsigned operands,
; so this one routine serves both.
; In:  HL, DE
; Out: HL
; Destroys: AF, BC
rt_mul16:
        ld a,h
        ld c,l                  ; multiplier in A:C, shifted out from the top
        ld hl,0
        ld b,16
rt_mul16_loop:
        add hl,hl
        sla c
        rla
        jr nc,rt_mul16_next
        add hl,de
rt_mul16_next:
        djnz rt_mul16_loop
        ret
