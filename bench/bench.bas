10 DEFINT A-Z:MODE 1:DIM r!(9),arr(999),f(8190)
20 PRINT "Locomotive BASIC 1.1 - running..."
100 t!=TIME:FOR i=1 TO 30000:NEXT:r!(1)=TIME-t!
110 t!=TIME:FOR i=1 TO 10000:a=i*3-i\4+(i AND 15):NEXT:r!(2)=TIME-t!
120 b=37:t!=TIME:FOR i=1 TO 5000:c=(i AND 255)*b:NEXT:r!(3)=TIME-t!
130 d=7:t!=TIME:FOR i=1 TO 5000:c=i\d+i MOD d:NEXT:r!(4)=TIME-t!
140 n=0:t!=TIME:FOR i=1 TO 10000:GOSUB 800:NEXT:r!(5)=TIME-t!
150 t!=TIME:FOR k=1 TO 5:FOR i=0 TO 999:arr(i)=i:NEXT:s=0:FOR i=0 TO 999:s=(s+arr(i)) AND 1023:NEXT:NEXT:r!(6)=TIME-t!
160 t!=TIME:c=0:FOR i=0 TO 8190:f(i)=1:NEXT
170 FOR i=0 TO 8190:IF f(i)=0 THEN 210
180 p=i+i+3:k=i+p
190 WHILE k<=8190:f(k)=0:k=k+p:WEND
200 c=c+1
210 NEXT:r!(7)=TIME-t!:pr=c
220 t!=TIME:FOR q=&C000 TO &FFFF:POKE q,&F0:NEXT:r!(8)=TIME-t!
230 x=10:y=10:dx=1:dy=1:t!=TIME:FOR i=1 TO 5000:x=x+dx:y=y+dy:IF x<1 OR x>158 THEN dx=-dx
240 IF y<1 OR y>198 THEN dy=-dy
250 NEXT:r!(9)=TIME-t!
300 MODE 1:PRINT "Locomotive BASIC 1.1, frames":PRINT
310 FOR i=1 TO 9:READ n$:PRINT n$;INT(r!(i)/6+0.5):NEXT
320 PRINT "primes";pr;" x";x;" y";y;" s";s;" n";n
330 GOTO 330
800 n=n+1:RETURN
900 DATA "LOOP  ","ARITH ","MULVAR","DIVVAR","GOSUB ","ARRAY ","SIEVE ","POKE  ","BOUNCE"
