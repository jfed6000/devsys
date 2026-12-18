/* opoff.c - two wrong-code bugs wcc68 inherited from DCC (CoCoC's
 * dcc68 writes the same code), found by the Octivium course
 * (docs/DESIGN.md D133):
 *
 * 1. "&", "|" and "^" with an operand at an offset from a name (an
 *    array element, a struct member) used the name's own address:
 *    "(p[1] << 8) | p[2]" read p[0] ("ora 0,s"). trouble() in codgen.c
 *    dropped the node's modifier, which deref() adds everywhere else.
 * 2. "p[2] += p[3] >> 8": stackx() stepped X to &p[2] with "leax 4,x"
 *    but register tracking still took X for p, so p[3] was read as
 *    "6,x", p[5].
 *
 * K&R C, as our tools. */

#include <stdio.h>

int bad;

check(what, got, want)
char *what;
unsigned got, want;
{
    if (got != want) {
        printf("opoff: %s: got %x, want %x\n", what, got, want);
        bad++;
    }
}

unsigned sa[4] = { 0x12, 0x34, 0x56, 0x78 };
struct two { unsigned a, b; } st = { 0xF0F0, 0x0FF0 };
char ca[4] = { 1, 2, 4, 8 };

unsigned
local()
{
    unsigned p[4];
    struct two t;
    char c[4];

    p[0] = 0x12; p[1] = 0x34; p[2] = 0x56; p[3] = 0x78;
    t.a = 0xF0F0; t.b = 0x0FF0;
    c[0] = 1; c[1] = 2; c[2] = 4; c[3] = 8;
    check("local (p[1] << 8) | p[2]", (p[1] << 8) | p[2], 0x3456);
    check("local (p[1] << 8) | p[3]", (p[1] << 8) | p[3], 0x3478);
    check("local (p[1] * 3) ^ p[2]", (p[1] * 3) ^ p[2], 0x9C ^ 0x56);
    check("local (p[3] / 2) & p[2]", (p[3] / 2) & p[2], 0x3C & 0x56);
    check("local p[0] | p[2]", p[0] | p[2], 0x56);
    check("local (t.a >> 4) & t.b", (t.a >> 4) & t.b, 0x0F0F & 0x0FF0);
    check("local t.a | t.b", t.a | t.b, 0xFFF0);
    check("local (c[1] << 1) | c[3]", (c[1] << 1) | c[3], 12);
    check("local c[0] ^ c[2]", c[0] ^ c[2], 5);
    return 0;
}

unsigned
statics()
{
    check("static (sa[1] << 8) | sa[2]", (sa[1] << 8) | sa[2], 0x3456);
    check("static sa[0] ^ sa[3]", sa[0] ^ sa[3], 0x6A);
    check("static (st.a >> 4) & st.b", (st.a >> 4) & st.b, 0x0F0F & 0x0FF0);
    check("static (ca[1] << 1) | ca[3]", (ca[1] << 1) | ca[3], 12);
    return 0;
}

unsigned
cas(p)
unsigned *p;
{
    p[2] += p[3] >> 8;
    return p[2];
}

unsigned
casmore(p)
unsigned *p;
{
    p[1] -= p[3] >> 4;
    p[2] |= p[0] << 4;
    p[3] *= p[1];
    return p[3];
}

main()
{
    unsigned q[4];

    local();
    statics();
    q[0] = 0; q[1] = 0; q[2] = 0xFF; q[3] = 0x100;
    check("p[2] += p[3] >> 8", cas(q), 0x100);
    check("p[2] += p[3] >> 8, p[3]", q[3], 0x100);
    q[0] = 3; q[1] = 0x40; q[2] = 0x100; q[3] = 0x20;
    check("casmore", casmore(q), 0x20 * 0x3E);
    check("casmore p[1]", q[1], 0x3E);
    check("casmore p[2]", q[2], 0x130);
    if (bad == 0)
        printf("opoff: all right\n");
    return bad;
}
