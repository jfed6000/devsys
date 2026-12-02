/* dollar.c - '$' inside names (docs/DESIGN.md D85, step 34): OS-9's
 * headers name system calls F$Link, I$ReadLn, E$EOF (nitros9-c-libs'
 * os9abi.h), and CMOC and gcc accept it. wcpp used to end a name at '$',
 * so "#define F$Load 1" defined a macro F and later text such as F$CRC
 * became "1$CRC". A name still starts with a letter or '_': in #asm text
 * $FF is a hex number. */

#include <stdio.h>

#define F$Load   0x01
#define F$CRC    0x17
#define I$ReadLn 0x8B
#define E$EOF    0xD3
#define F        99             /* must not touch F$Load or F$CRC */
#define SYS(x)   (x + 0x100)    /* a $ name as a macro argument */
#define NAME(x)  #x             /* and stringified */

#ifndef F$Load
#error F$Load not defined
#endif

struct reg$s { int r$a; char r$b; };

int my$var = 5;
static int st$at = 7;

int get$it(a$1) int a$1;
{
    struct reg$s r$;

    r$.r$a = a$1;
    r$.r$b = 2;
    return r$.r$a + r$.r$b + my$var;
}

main ()
{
    int bad = 0;
    int loc$al = 3;
    char *n = NAME(I$ReadLn);

    if (F$Load != 1 || F$CRC != 0x17 || I$ReadLn != 0x8B || E$EOF != 0xD3)
        { printf ("macros wrong\n"); ++bad; }
    if (F != 99 || SYS(F$CRC) != 0x117) { printf ("F wrong\n"); ++bad; }
    if (n[0] != 'I' || n[1] != '$' || n[8] != 0) { printf ("# wrong\n"); ++bad; }
    if (get$it(10) != 17 || loc$al + st$at != 10) { printf ("names wrong\n"); ++bad; }
    if (hexff() != 255) { printf ("#asm wrong\n"); ++bad; }
    if (bad)
        printf ("dollar: %d wrong\n", bad);
    else
        printf ("dollar: all right\n");
    exit (bad);
}

hexff ()
{
#asm
 ldd #$FF
#endasm
}
