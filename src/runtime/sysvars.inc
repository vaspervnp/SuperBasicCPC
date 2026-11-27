; SuperBasic CPC - fixed addresses shared by the runtime and compiled programs

RUNTIME_START   equ #0100
PROGRAM_START   equ #2000       ; first byte of a compiled program

; The system page, #0040-#00FF: not part of any file, set up at start-up.
SYS_PAGE        equ #0040
rt_mem_top      equ SYS_PAGE+0  ; word: last free byte the firmware left us
rt_time_ptr     equ SYS_PAGE+2  ; word: -> the frame counter, in central RAM
rt_seed         equ SYS_PAGE+4  ; word: random number state, never 0
rt_exit         equ SYS_PAGE+6  ; word: where END goes
rt_mode_now     equ SYS_PAGE+8  ; byte: screen mode last set

RT_SEED_DEFAULT equ #2A5F
