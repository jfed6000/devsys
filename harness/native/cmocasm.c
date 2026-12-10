/* cmocasm.c - CMOC's inline assembly, as nitros9-c-libs' printf.c uses it
 * (docs/DESIGN.md D89, step 34): "asm { }" inside a function; an asm
 * function (no prologue, an rts after it) and a __norts__ one (its own
 * rts); a macro expanded in the text; braces in it; lwasm's 'A' with its
 * closing quote and an EXTERNAL line, which was takes in RMA mode too; a
 * directive indented by blanks; a line over 100 characters. The text reaches the assembler as written:
 * wco68 leaves it alone (silent.py also checks that a bsr in it is still
 * a bsr, which wco68 makes an lbsr in wcc's own code). The asm text
 * names C objects as CMOC's convention does, with a '_' (D116). */

#include <stdio.h>

#define FOUR 4
	#define INDENTED 1

	#ifdef FOUR
int four = FOUR;
	#else
int four = 0;
	#endif

int gval;

/* no prologue: the return address at 0,s, n at 2,s; wcc adds the rts */
asm int twice(int n)
{
    asm
    {
* a comment line longer than wco68's 100-byte lines (D96: it came out as two, the second 'its tail', a bad mnemonic)
        ldd   2,s       the argument
        lslb
        rola
    }
}

__norts__ asm int alen(char *s)
{
    asm {
_strlen EXTERNAL
        ldd   2,s
        pshs  d
        lbsr  _strlen
        leas  2,s
        rts
    }
}

int addfour(int a)
{
    gval = a;
    asm {
*       { a comment with braces }
        ldd   _gval,y
        bsr   cmasm1    wco68 would make this an lbsr
        bra   cmasm2
cmasm1  addd  #FOUR
        rts
cmasm2  std   _gval,y
    }
    return gval;
}

int letter()
{
    asm {
        ldd   #'A'
        std   _gval,y
    }
    asm{ inc _gval+1,y }
    return gval;
}

main()
{
    int bad = 0;

    if (twice(21) != 42) { printf("twice wrong\n"); ++bad; }
    if (alen("hello") != 5) { printf("alen wrong\n"); ++bad; }
    if (addfour(38) != 42) { printf("addfour wrong\n"); ++bad; }
    if (letter() != 'B') { printf("letter wrong\n"); ++bad; }
    if (four != 4 || INDENTED != 1) { printf("indented wrong\n"); ++bad; }
    if (bad)
        printf("cmocasm: %d wrong\n", bad);
    else
        printf("cmocasm: all right\n");
    exit(bad);
}
