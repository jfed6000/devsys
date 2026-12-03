/* ucinc.c - an unsigned char incremented or decremented and compared with
 * 0 (docs/DESIGN.md D94): wcc68 tested the flags of the widening's clra,
 * always "equal", so "if (++m2 == 0 && ++m1 == 0 ...)" took every branch
 * (found as the F256's wcc68 making wrong IEEE constants: ieee32 in
 * misc.c, compiled by wcc, has that line). K&R C, as our tools. */

#include <stdio.h>
unsigned char g;
int bad;
chk(name, got, want) char *name; { if (got != want) { printf("%s: %d not %d\n", name, got, want); ++bad; } }
t(v)
int v;
{
    unsigned char c, d;
    c = v;
    chk("if (c)", c ? 1 : 0, v != 0);
    chk("c == 0", c == 0, v == 0);
    d = c; chk("++d == 0", ++d == 0, (v & 255) == 255);
    d = c; chk("d++ == 0", d++ == 0, v == 0);
    d = c; chk("--d == 0", --d == 0, v == 1);
    d = c; chk("(d += 2) == 0", (d += 2) == 0, (v & 255) == 254);
    g = v; chk("++g == 0", ++g == 0, (v & 255) == 255);
    d = c; chk("++d != 0", ++d != 0, (v & 255) != 255);
    d = c; chk("if (++d)", (++d) ? 1 : 0, (v & 255) != 255);
}
main()
{
    t(0); t(1); t(30); t(254); t(255);
    if (bad) printf("ucinc: %d wrong\n", bad); else printf("ucinc: all right\n");
    exit(bad);
}
