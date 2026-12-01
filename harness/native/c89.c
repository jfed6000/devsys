/* c89.c - C89 features in wcc68 other than prototypes (docs/DESIGN.md
 * D78-D81, D84, step 34 stages 2 and 4): constant suffixes (u, l in
 * either order, f), '\a', const and volatile, enum, void, *"abc",
 * value-preserving promotion. Each test fails if wcc68 reads the source
 * the K&R way: -1 < 10U is false in C89 (an unsigned compare), 40000U is
 * an unsigned int, not a long, an unsigned char is an int in arithmetic. */

#include <stdio.h>

const int ci = 5;
volatile int vi = 6;
char *const cp = "c89";
const char *pc;

enum color { RED, GREEN = 5, BLUE, LAST = BLUE + 10 };
enum color col = BLUE;
enum { ONE = 1, TWO };
int arr[LAST];
int x = 3;

void *vp;
void setx(void) { x = 4; return; }
void *pick(c, a, b) int c; void *a; char *b; { return c ? a : b; }

int shade(c) enum color c;
{
    switch (c) {
        case RED: return 1;
        case GREEN: return 2;
    }
    {
        enum { x = 40 };     /* hides the global x in this block */
        if (c == BLUE) return x;
    }
    return x;
}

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
    if (col != 6 || sizeof arr != 32 || TWO != 2) { printf ("enum wrong\n"); ++bad; }
    if (shade(RED) != 1 || shade(GREEN) != 2 || shade(BLUE) != 40
            || shade(LAST) != 3) { printf ("enum scope wrong\n"); ++bad; }
    vp = cp;
    setx();
    (void) shade(RED);
    if (x != 4 || pick(1, vp, cp) != vp || sizeof(void *) != 2)
        { printf ("void wrong\n"); ++bad; }
    if (*"abc" != 'a' || "abc"[0] != 'a') { printf ("*\"abc\" wrong\n"); ++bad; }
    {
        unsigned char uc = 200;     /* an int in arithmetic (C89) */

        if (!((uc - 201) < 0) || uc / -2 != -100 || !(-uc < 0)
                || (uc >> 1) != 100 || (uc - 300) / 2 != -50
                || uc / 2 != 100 || uc / 4 != 50 || (uc >> 3) != 25)
            { printf ("promotion wrong\n"); ++bad; }
    }
    if (bad)
        printf ("c89: %d wrong\n", bad);
    else
        printf ("c89: all right\n");
    exit (bad);
}
