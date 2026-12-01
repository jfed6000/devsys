/* c89.c - C89 features in wcc68 other than prototypes (docs/DESIGN.md
 * D78, step 34 stage 2): constant suffixes (u, l in either order, f),
 * '\a', const and volatile. Each test fails if wcc68 reads the source
 * the K&R way: -1 < 10U is false in C89 (an unsigned compare), 40000U
 * is an unsigned int, not a long. */

#include <stdio.h>

const int ci = 5;
volatile int vi = 6;
char *const cp = "c89";
const char *pc;

main ()
{
    int bad = 0;
    int m = -1;
    unsigned u = 40000U;
    long l;

    if (m < 10U) { printf ("m < 10U wrong\n"); ++bad; }
    if (sizeof(40000U) != 2 || sizeof(40000) != 4) { printf ("sizeof wrong\n"); ++bad; }
    if (u != 40000U || u <= 39999U) { printf ("u wrong\n"); ++bad; }
    l = 0xFFFFu;
    if (l != 65535L) { printf ("0xFFFFu wrong\n"); ++bad; }
    l = 70000UL + 5Lu;
    if (l != 70005L) { printf ("UL wrong\n"); ++bad; }
    if ('\a' != 7) { printf ("bel wrong\n"); ++bad; }
    if (1.5f != 1.5) { printf ("1.5f wrong\n"); ++bad; }
    pc = cp;
    if (ci + vi != 11 || pc[2] != '9') { printf ("const wrong\n"); ++bad; }
    if (bad)
        printf ("c89: %d wrong\n", bad);
    else
        printf ("c89: all right\n");
    exit (bad);
}
