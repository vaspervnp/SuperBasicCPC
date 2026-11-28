; SuperBasic CPC - firmware jumpblock entries and hardware ports (CPC 6128)

KM_WAIT_CHAR      equ #BB06
KM_READ_CHAR      equ #BB09
KM_TEST_KEY       equ #BB1E
KEY_ESC           equ 66
KM_GET_JOYSTICK   equ #BB24
TXT_INITIALISE    equ #BB4E
TXT_OUTPUT        equ #BB5A
TXT_CLEAR_WINDOW  equ #BB6C
TXT_SET_CURSOR    equ #BB75
TXT_GET_CURSOR    equ #BB78     ; H = the column, L = the row, both from 1
TXT_SET_PEN       equ #BB90
TXT_SET_PAPER     equ #BB96
TXT_GET_PEN       equ #BB93
TXT_GET_PAPER     equ #BB99
GRA_INITIALISE    equ #BBBA
SCR_INITIALISE    equ #BBFF
SCR_SET_MODE      equ #BC0E
SCR_SET_INK       equ #BC32
SCR_SET_BORDER    equ #BC38
CAS_IN_OPEN       equ #BC77
CAS_IN_CLOSE      equ #BC7A
CAS_IN_ABANDON    equ #BC7D
CAS_IN_CHAR       equ #BC80
CAS_IN_DIRECT     equ #BC83
CAS_OUT_OPEN      equ #BC8C
CAS_OUT_CLOSE     equ #BC8F
CAS_OUT_ABANDON   equ #BC92
CAS_OUT_CHAR      equ #BC95
CAS_OUT_DIRECT    equ #BC98
KL_ROM_WALK       equ #BCCB
KL_INIT_BACK      equ #BCCE
SCR_SET_OFFSET    equ #BC05     ; HL = where the screen starts in its memory
SCR_SET_BASE      equ #BC08     ; A = the high byte of where screen memory is: #C0 or #40
SCR_INK_ENCODE    equ #BC2C
SCR_GET_LOCATION  equ #BC0B     ; HL = where it starts now
KL_NEW_FRAME_FLY  equ #BCD7
KL_L_ROM_ENABLE   equ #B906     ; A = the state of the ROMs before
KL_L_ROM_DISABLE  equ #B909     ; A = the state of the ROMs before
KL_ROM_RESTORE    equ #B90C     ; A = the state to go back to
KL_DEL_FRAME_FLY  equ #BCDD
MC_WAIT_FLYBACK   equ #BD19
MC_SOUND_REGISTER equ #BD34

AMSDOS_ROM        equ 7
AMSDOS_AREA       equ #BE7D     ; -> AMSDOS workspace; its first byte is the drive

FIRMWARE_TOP      equ #B0FF     ; last byte a program may offer to KL ROM WALK

; Gate array / PAL RAM configuration, written to port #7Fxx.
; #C0 is the base 64K; #C4-#C7 map extra pages 0-3 at #4000-#7FFF.
GA_PORT           equ #7F00
RAM_BASE          equ #C0
RAM_BANK4         equ #C4
RAM_BANK5         equ #C5
RAM_BANK6         equ #C6
RAM_BANK7         equ #C7
