/* c99init.c - C99's automatic aggregates initialised with values known only
 * at run time (docs/DESIGN.md D93, step 34; nitros9-c-libs' getopttest):
 * arrays of pointers to other locals, ints from parameters, a struct from
 * expressions, longs, an array whose size the list gives, elements left
 * out (zero), a constant-only list (the old static copy, unchanged), and
 * the object re-initialised on each call. D120: run-time elements whose
 * constants fold (-5L, 2L * 3L) kept the folded value in a cell shared
 * with the run-time copy, which then computed with it. */

#include <stdio.h>

struct pt { int x; char c; long l; int y; };

int bad;

check(name, got, want)
char *name;
long got, want;
{
    if (got != want) {
        printf("%s: %ld, not %ld\n", name, got, want);
        ++bad;
    }
}

int f(int a, long b)
{
    char s1[] = "one", s2[] = "two";
    char *v[] = { s1, "lit", s2 };
    int n[5] = { 1, a, 3 };
    struct pt p = { a + 1, 'z', b, a * 2 };
    long ls[] = { 5L, b, b + 1 };
    long fl[] = { 2L * 3L + b, -5L * b };
    int k[] = { 7, 8, 9 };

    check("v[0]", (long) v[0][0], (long) 'o');
    check("v[1]", (long) v[1][1], (long) 'i');
    check("v[2]", (long) v[2][2], (long) 'o');
    check("sizeof v", (long) sizeof v, 6L);
    check("n[1]", (long) n[1], (long) a);
    check("n[2]", (long) n[2], 3L);
    check("n[4]", (long) n[4], 0L);
    check("p.x", (long) p.x, (long) (a + 1));
    check("p.c", (long) p.c, (long) 'z');
    check("p.l", p.l, b);
    check("p.y", (long) p.y, (long) (a * 2));
    check("ls[1]", ls[1], b);
    check("ls[2]", ls[2], b + 1);
    check("sizeof ls", (long) sizeof ls, 12L);
    check("fl[0]", fl[0], 6L + b);
    check("fl[1]", fl[1], -5L * b);
    check("k[2]", (long) k[2], 9L);
    n[1] = -1;                  /* the next call starts afresh */
    return n[0] + n[1];
}

main()
{
    f(10, 100000L);
    f(20, -7L);
    if (bad)
        printf("c99init: %d wrong\n", bad);
    else
        printf("c99init: all right\n");
    exit(bad);
}
