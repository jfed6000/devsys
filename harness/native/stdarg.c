/* stdarg.c - <stdarg.h> with wcc (docs/DESIGN.md D88, step 34): ints,
 * longs, doubles (a float argument arrives as a double), chars (as ints),
 * strings and a struct after "..."; a char and a double as the last named
 * parameter; a va_list handed to another function (as vfprintf takes
 * one); a K&R-style definition reading its arguments the same way. */

#include <stdio.h>
#include <stdarg.h>

struct pt { int x, y; char tag; };

long sumi(int n, ...)
{
    va_list ap;
    long s = 0;

    va_start(ap, n);
    while (n-- > 0)
        s += va_arg(ap, int);
    va_end(ap);
    return s;
}

/* each argument's type from a format: i int, l long, d double, c char
 * (an int), s string, p struct pt */
double mixed(char *fmt, ...)
{
    va_list ap;
    double s = 0;
    struct pt p;
    char *str;

    va_start(ap, fmt);
    for ( ; *fmt; ++fmt)
        switch (*fmt) {
            case 'i': s += va_arg(ap, int); break;
            case 'l': s += va_arg(ap, long); break;
            case 'd': s += va_arg(ap, double); break;
            case 'c': s += va_arg(ap, int); break;
            case 's': str = va_arg(ap, char *); s += str[0]; break;
            case 'p': p = va_arg(ap, struct pt); s += p.x * p.y + p.tag; break;
        }
    va_end(ap);
    return s;
}

int afterc(char c, ...)         /* the last named parameter a char */
{
    va_list ap;
    int a, b;

    va_start(ap, c);
    a = va_arg(ap, int);
    b = va_arg(ap, int);
    va_end(ap);
    return c * 100 + a * 10 + b;
}

long afterd(double d, ...)      /* and a double */
{
    va_list ap;
    long v;

    va_start(ap, d);
    v = va_arg(ap, long);
    va_end(ap);
    return v + (long) d;
}

int vsum(int n, va_list ap)     /* a va_list passed on */
{
    int s = 0;

    while (n-- > 0)
        s += va_arg(ap, int);
    return s;
}

int outer(int n, ...)
{
    va_list ap;
    int s;

    va_start(ap, n);
    s = vsum(n, ap);
    va_end(ap);
    return s;
}

int kr(n) int n;                /* K&R: called with extra arguments */
{
    va_list ap;
    int s = 0;

    va_start(ap, n);
    while (n-- > 0)
        s += va_arg(ap, int);
    va_end(ap);
    return s;
}

int bytes(int n, ...)           /* va_arg(ap, char): undefined in C89, */
{                               /* but its slot is an int's */
    va_list ap;
    char a, b;

    va_start(ap, n);
    a = va_arg(ap, char);
    b = va_arg(ap, char);
    va_end(ap);
    return a * 10 + b;
}

main ()
{
    int bad = 0;
    struct pt q;
    char c = 3;
    float f = 2.5;

    q.x = 3; q.y = 4; q.tag = 'A';
    if (sumi(4, 1, 2, 3, 30000) != 30006L)     /* 40000 would be a long */
        { printf ("sumi wrong\n"); ++bad; }
    if (mixed("ildcsp", 7, 70000L, 0.5, c, "a", q) != 7 + 70000 + 0.5 + 3 + 'a' + 12 + 'A')
        { printf ("mixed wrong\n"); ++bad; }
    if (mixed("dd", f, -1.25) != 1.25) { printf ("float wrong\n"); ++bad; }
    if (afterc('\2', 3, 4) != 234) { printf ("afterc wrong\n"); ++bad; }
    if (afterd(1.5, 100000L) != 100001L) { printf ("afterd wrong\n"); ++bad; }
    if (outer(3, 5, 6, 7) != 18) { printf ("outer wrong\n"); ++bad; }
    if (kr(2, 20, 22) != 42) { printf ("kr wrong\n"); ++bad; }
    if (bytes(2, '\4', c) != 43) { printf ("bytes wrong\n"); ++bad; }
    if (bad)
        printf ("stdarg: %d wrong\n", bad);
    else
        printf ("stdarg: all right\n");
    exit (bad);
}
