; SuperBasic CPC - the run-time library
;
; Lives at #0100 in every program, whether run from the editor or alone.
; Compiled code reaches it only through the jump table below, whose order
; is fixed: docs/CODEGEN.md lists it and tests/test_abi.py compares the two.
; New entries go at the end.

        include 'firmware.inc'
        include 'runtime/sysvars.inc'

        org RUNTIME_START

SB_START:       jp rt_start
SB_RUN:         jp rt_run
SB_END:         jp rt_end
SB_CLEAR:       jp rt_clear
SB_MUL16:       jp rt_mul16
SB_DIV16:       jp rt_div16
SB_MOD16:       jp rt_mod16
SB_CMP16:       jp rt_cmp16
SB_NEG:         jp rt_neg
SB_ABS:         jp rt_abs
SB_SGN:         jp rt_sgn
SB_MIN:         jp rt_min
SB_MAX:         jp rt_max
SB_FIXMUL:      jp rt_fix_mul
SB_FIXINT:      jp rt_fix_int
SB_RND:         jp rt_rnd
SB_RANDOMIZE:   jp rt_randomize
SB_PRINT_CHR:   jp rt_print_chr
SB_PRINT_INT:   jp rt_print_int
SB_PRINT_STR:   jp rt_print_str
SB_PRINT_LIT:   jp rt_print_lit
SB_NEWLINE:     jp rt_newline
SB_MODE:        jp rt_mode
SB_CLS:         jp rt_cls
SB_LOCATE:      jp rt_locate
SB_PEN:         jp rt_pen
SB_PAPER:       jp rt_paper
SB_INK:         jp rt_ink
SB_BORDER:      jp rt_border
SB_FRAME:       jp rt_frame
SB_PAUSE:       jp rt_pause
SB_TIME:        jp rt_time
SB_SHL:         jp rt_shl
SB_SHR:         jp rt_shr
SB_ON_GOTO:     jp rt_on_goto
SB_ON_GOSUB:    jp rt_on_gosub
SB_JPHL:        jp rt_jphl
SB_READ_INT:    jp rt_read_int
SB_READ_STR:    jp rt_read_str
SB_STR_COPY:    jp rt_str_copy
SB_STR_START:   jp rt_str_start
SB_STR_ADD:     jp rt_str_add
SB_STR_CMP:     jp rt_str_cmp
SB_STR_CHR:     jp rt_str_chr
SB_STR_INT:     jp rt_str_int
SB_STR_HEX:     jp rt_str_hex
SB_ASC:         jp rt_asc
SB_PLOT:        jp rt_plot
SB_LINE:        jp rt_line
SB_FILL:        jp rt_fill
SB_BLIT:        jp rt_blit
SB_BLITM:       jp rt_blitm
SB_BLITX:       jp rt_blitx
SB_SPRITE:      jp rt_sprite
SB_SPRITEOFF:   jp rt_spriteoff
SB_SPRITES:     jp rt_sprites
SB_COLLIDE:     jp rt_collide
SB_TILESET:     jp rt_tileset
SB_TILE:        jp rt_tile
SB_DRAWMAP:     jp rt_drawmap
SB_MAPGET:      jp rt_mapget
SB_KEY:         jp rt_key
SB_JOY:         jp rt_joy
SB_INKEY:       jp rt_inkey
SB_SOUND:       jp rt_sound
SB_FIXDIV:      jp rt_fix_div
SB_STR_FIX:     jp rt_str_fix
SB_PRINT_FIX:   jp rt_print_fix
SB_SIN:         jp rt_sin
SB_COS:         jp rt_cos
SB_SCALE:       jp rt_scale
SB_DEBUG:       jp rt_debug
SB_BOUND:       jp rt_bound
SB_STR_LEFT:    jp rt_str_left
SB_STR_RIGHT:   jp rt_str_right
SB_STR_MID:     jp rt_str_mid
SB_VAL:         jp rt_val
SB_EVERY:       jp rt_every
SB_AFTER:       jp rt_after
SB_ENV:         jp rt_env
SB_SFX:         jp rt_sfx
SB_MUSIC:       jp rt_music
SB_LOAD:        jp rt_load
SB_SAVE:        jp rt_save
SB_SCROLL:      jp rt_scroll
SB_PRESHIFT:    jp rt_preshift
SB_FLIP:        jp rt_flip
SB_BANK:        jp rt_bank

        include 'runtime/start.asm'
        include 'runtime/math.asm'
        include 'runtime/random.asm'
        include 'runtime/screen.asm'
        include 'runtime/strings.asm'
        include 'runtime/flow.asm'
        include 'runtime/fixed.asm'
        include 'runtime/gfx.asm'
        include 'runtime/print.asm'
        include 'runtime/blit.asm'
        include 'runtime/sprites.asm'
        include 'runtime/tiles.asm'
        include 'runtime/input.asm'
        include 'runtime/sound.asm'
        include 'runtime/timers.asm'
        include 'runtime/files.asm'
        include 'runtime/bank.asm'

RUNTIME_END:
        assert RUNTIME_END<=RUNTIME_LIMIT
