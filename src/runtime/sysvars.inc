; SuperBasic CPC - fixed addresses shared by the runtime and compiled programs

RUNTIME_START   equ #0100
PROGRAM_START   equ #2400       ; first byte of a compiled program

; The system page, #0040-#00FF: not part of any file, set up at start-up.
SYS_PAGE        equ #0040
rt_mem_top      equ SYS_PAGE+0  ; word: last free byte the firmware left us
rt_time_ptr     equ SYS_PAGE+2  ; word: -> the frame counter, in central RAM
rt_seed         equ SYS_PAGE+4  ; word: random number state, never 0
rt_exit         equ SYS_PAGE+6  ; word: where END goes
rt_mode_now     equ SYS_PAGE+8  ; byte: screen mode last set
rt_data_ptr     equ SYS_PAGE+9  ; word: the next DATA item (compiled code sets it)
rt_chr_buf      equ SYS_PAGE+11 ; 2 bytes: the string CHR$ gives
rt_err          equ SYS_PAGE+13 ; byte: 0, or the error that ended the program
rt_at_line      equ SYS_PAGE+14 ; word: the line a program compiled for the editor is at (it says)
rt_data_end     equ SYS_PAGE+16 ; word: where the DATA items end (such a program sets it)
rt_seen         equ SYS_PAGE+18 ; byte: the frame ESC was last looked at in
rt_sound_due    equ SYS_PAGE+19 ; byte: not 0 if the sound of this frame is still to be played (by SPRITES)
rt_num_buf      equ SYS_PAGE+48 ; 12 bytes: the string STR$ and HEX$ give

rt_arg0         equ SYS_PAGE+21 ; word: the first argument of a command with five
rt_arg1         equ SYS_PAGE+23 ; word: the second; the first of one with four
rt_xshift       equ SYS_PAGE+25 ; byte: pixels in a byte, as a shift: 1, 2 or 3
rt_idxmask      equ SYS_PAGE+26 ; byte: pixels in a byte, less one: 1, 3 or 7
rt_pixmask      equ SYS_PAGE+27 ; byte: the bits of the leftmost pixel of a byte
rt_penmask      equ SYS_PAGE+28 ; byte: the highest pen: 15, 3 or 1
rt_width        equ SYS_PAGE+29 ; word: pixels across: 160, 320 or 640
rt_heap         equ SYS_PAGE+31 ; word: free memory above the variables
rt_tiles        equ SYS_PAGE+33 ; word: the tile pictures
rt_tile_w       equ SYS_PAGE+35 ; byte: bytes across a tile
rt_tile_h       equ SYS_PAGE+36 ; byte: lines down a tile
rt_tile_size    equ SYS_PAGE+37 ; word: bytes in a tile
rt_map          equ SYS_PAGE+39 ; word: the map, 0 if none
rt_map_cols     equ SYS_PAGE+41 ; byte
rt_map_rows     equ SYS_PAGE+42 ; byte
rt_scr_offset   equ SYS_PAGE+43 ; word: how far SCROLL has moved the screen, in bytes: 0 to #7FE
rt_scrolled     equ SYS_PAGE+45 ; byte: not 0 once SCROLL has moved it (until MODE)
rt_scr_due      equ SYS_PAGE+46 ; byte: not 0 if the display chip is still to be told of a SCROLL
rt_break        equ SYS_PAGE+47 ; byte: not 0 if the editor runs the program: it is checked
rt_page         equ SYS_PAGE+60 ; byte: 0 if what is drawn goes to the screen at #C000, #80 for the one at #4000 (FLIP)

; Below the program, from the top down.
RT_STR_ACC      equ PROGRAM_START-256   ; 256 bytes: joined strings are put together here
RT_SPRITE_TABLE      equ RT_STR_ACC-256      ; 16 sprites of 16 bytes
RT_GFX          equ RT_SPRITE_TABLE-112      ; work area of the graphics routines
RT_LINES        equ RT_GFX-400          ; the address of each of the 200 screen lines
RT_STR_TMP      equ RT_LINES-256        ; 256 bytes: the string LEFT$, RIGHT$ and MID$ give
RT_TIMERS       equ RT_STR_TMP-64       ; the timers of EVERY and AFTER (timers.asm)
RT_SND_SIZE   equ 196
RT_SND_AREA        equ RT_TIMERS-RT_SND_SIZE     ; voices, envelopes, the chip's registers (sound.asm)
RUNTIME_LIMIT   equ RT_SND_AREA            ; the code of the runtime ends below this

RT_SEED_DEFAULT equ #2A5F
