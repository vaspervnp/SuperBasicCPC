10 REM SuperBasic CPC - what RUN"DISC starts: the three programs of the disc
20 MODE 1:BORDER 1:INK 0,1:INK 1,24:INK 2,20:INK 3,26
30 PEN 3:LOCATE 13,3:PRINT "SUPERBASIC CPC"
40 PEN 1:LOCATE 3,8:PRINT "1  SuperBasic      write a program"
50 LOCATE 3,10:PRINT "2  Tracker         make a tune"
60 LOCATE 3,12:PRINT "3  Sprite editor   pictures and maps"
70 PEN 2:LOCATE 3,17:PRINT "Press 1, 2 or 3"
80 a$=INKEY$:IF a$="" THEN 80
90 IF a$="1" THEN CLS:RUN"SB"
100 IF a$="2" THEN CLS:RUN"TRACKER"
110 IF a$="3" THEN CLS:RUN"SPRITES"
120 GOTO 80
