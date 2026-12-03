/* proto.c - C89 prototypes in wcc68 (docs/DESIGN.md D77, step 34 stage 2).
 * Each call passes values that only arrive right if the prototype
 * converted them: an int to a long or double parameter, a long to a
 * pointer, a char and a float parameter in a new-style definition. Also
 * "...", (void), a call through a pointer without '*', a prototype in a
 * typedef'd function pointer and in an array of them, a prototype kept
 * past a K&R-style definition, and a typedef'd array indexed (D77's fix:
 * "typedef int T[5]; T x[3];" put x[1] 6 bytes on, not 10). */

#include <stdio.h>

long addl(long a, long b);
double half(double d);
int sum(int n, ...);
int three(void);
int cf(char c, float f);
int *same(int *p);
long kr(long a);

typedef long (*LF)(long n);
typedef int T[5];

long twice(long n) { return n + n; }
long neg(long n) { return -n; }

LF tab[2] = { twice, neg };
T x[3];

long addl(long a, long b) { return a + b; }
double half(double d) { return d / 2; }
int three(void) { return 3; }
int cf(char c, float f) { return c + (int) f; }
int *same(int *p) { return p; }

int sum(n, a) int n, a;     /* "...": the arguments follow n on the stack */
{
    int *p = &a, s = 0;

    while (n-- > 0) s += *p++;
    return s;
}

long kr(a) long a;          /* K&R definition after the prototype */
{
    return a * 3;
}

long apply(LF f, int v)     /* a prototype in a parameter's type */
{
    return f(v);            /* v converted to long; no '*' needed */
}

main ()
{
    int bad = 0;
    long l = 70000L;
    int i = 5;

    if (addl(1, 2) != 3L) { printf ("addl wrong\n"); ++bad; }
    if (addl(i, l) != 70005L) { printf ("addl i,l wrong\n"); ++bad; }
    if (half(9) != 4.5) { printf ("half wrong\n"); ++bad; }
    if (sum(3, 1, 2, 3) != 6) { printf ("sum wrong\n"); ++bad; }
    if (three() != 3) { printf ("three wrong\n"); ++bad; }
    if (cf('a', 2) != 'a' + 2) { printf ("cf wrong\n"); ++bad; }
    if (same(&i) != &i || *same(&i) != 5) { printf ("same wrong\n"); ++bad; }
    if (kr(i) != 15L) { printf ("kr wrong\n"); ++bad; }
    if (apply(twice, 21) != 42L) { printf ("apply wrong\n"); ++bad; }
    if (tab[0](100) != 200L || tab[1](7) != -7L) { printf ("tab wrong\n"); ++bad; }
    if ((char *) &x[1][0] - (char *) &x[0][0] != 10) { printf ("x[1] wrong\n"); ++bad; }
    if (sizeof x != 30) { printf ("sizeof x wrong\n"); ++bad; }
    if (bad)
        printf ("proto: %d wrong\n", bad);
    else
        printf ("proto: all right\n");
    exit (bad);
}
