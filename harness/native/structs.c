/* structs.c - C89's structs in wcc68 (docs/DESIGN.md D83, step 34
 * stage 3): each struct or union has its own member names (in K&R one
 * table held them all: the same name at another offset or type was an
 * error), also through incomplete types and typedefs; struct assignment
 * (the library's _strass); initialised automatic arrays and structs;
 * structs as arguments and return values. Incomplete declarations
 * (D86): "struct tag;", a typedef of a struct not yet defined (as
 * nitros9-c-libs' os.h has: "typedef struct os_time _os_time;"), used
 * after the definition, and typedefs that need no size: void, an array
 * of unknown size, each object of it getting its own size. */

#include <stdio.h>

struct a { int x; int y; };
struct b { char c; int x; struct b *next; };
struct node { int v; struct node *next; long len; };
typedef struct node *NP;
union w { long len; char c; };
struct s3 { char tag; struct a in; char *len; };
struct big { int v[20]; char odd; };
struct big gb1, gb2, *gbp = &gb2;

struct ot;                          /* incomplete */
typedef struct ot OT;               /* a typedef of it */
typedef struct ot *OTP;
OT *otp;                            /* a pointer to it, before the definition */
struct ot { char yr, mo; int day; };
OT ot1 = { 26, 12, 1 };             /* complete now */
union uu;
typedef union uu UU;
union uu { long l; char c[4]; };
typedef void V;
typedef int IA[];
IA ia1 = { 1, 2 };                  /* each its own size */
IA ia2 = { 3, 4, 5 };

int otday(p) OTP p; { return p->day + p->mo; }

int bad = 0;

int sum(struct a p, int k) { return p.x + p.y + k; }
int sumkr(p, k) struct a p; int k; { p.x = 100; return p.y + k; }
struct a mk(int x, int y) { struct a r; r.x = x; r.y = y; return r; }
struct big twice(struct big b)
{
    int i;
    for (i = 0; i < 20; ++i) b.v[i] *= 2;
    return b;
}
struct a fib(struct a p, int n)     /* recursive, by value */
{
    struct a q;
    if (n == 0) return p;
    q.x = p.y; q.y = p.x + p.y;
    return fib(q, n - 1);
}

check(ok, what) int ok; char *what;
{
    if (!ok) { printf ("%s wrong\n", what); ++bad; }
}

main ()
{
    struct a pa;
    struct b pb, pb2;
    struct node n1, n2;
    NP np;
    union w uw;
    struct s3 s;

    pa.x = 1; pa.y = 2;
    pb.c = 'c'; pb.x = 3; pb.next = &pb2; pb2.x = 4;
    check (pa.x + pb.x + pb.next->x == 8, "member x");
    n1.v = 5; n1.next = &n2; n2.len = 70000L; n2.next = 0;
    np = &n1;
    check (np->next->len == 70000L && n1.next->v == n2.v, "node");
    uw.len = 0; uw.c = 1;
    check (uw.len != 0, "union");
    s.tag = 't'; s.in.x = 9; s.in.y = 10; s.len = "abc";
    check (s.in.y == 10 && s.len[2] == 'c' && s.tag == 't', "nested");
    check (sizeof(struct b) == 5 && sizeof(struct s3) == 7, "sizes");
    {
        struct big lb;
        int i;
        struct a copy;

        for (i = 0; i < 20; ++i) gb1.v[i] = i * 3;
        gb1.odd = 'z';
        lb = gb1;               /* 41 bytes: odd length */
        *gbp = lb;
        copy = s.in;            /* a member that is a struct */
        check (gb2.v[19] == 57 && gb2.odd == 'z' && lb.v[7] == 21
               && copy.x == 9 && copy.y == 10, "assignment");
    }
    {
        int ia[3] = { 1, 2, 3 };
        struct a ap = { 4, 5 };
        char cs[] = "hi";
        char cu[4] = { 'a' };
        int ib[] = { 7, 8 };
        struct s3 sn = { 'q', { 11, 12 }, "nest" };
        struct a cp = ap;       /* any struct expression (C89) */
        int k;

        check (ia[2] == 3 && ap.y == 5 && cs[1] == 'i' && cs[2] == 0
               && cu[0] == 'a' && cu[3] == 0 && sizeof cs == 3
               && sizeof ib == 4 && ib[1] == 8, "local init");
        check (sn.in.y == 12 && sn.len[3] == 't' && cp.x == 4, "nested init");
        for (k = 0; k < 2; ++k) {
            int again[2] = { 20, 21 };  /* each time the block starts */
            check (again[k] == 20 + k, "block init");
            again[k] = 0;
        }
    }
    {
        struct a v, w;
        struct big b2;

        v.x = 1; v.y = 2;
        check (sum(v, 3) == 6 && sumkr(v, 4) == 6 && v.x == 1, "struct arg");
        w = mk(7, 8);
        check (w.x == 7 && mk(9, 10).y == 10 && sum(mk(1, 1), 1) == 3,
               "struct return");
        b2 = twice(gb1);
        check (b2.v[19] == 114 && b2.odd == 'z' && gb1.v[19] == 57, "big");
        w = fib(mk(0, 1), 10);
        check (w.x == 55 && w.y == 89, "recursion");
    }
    {
        OT lo;
        UU u;
        typedef char LC[];
        LC c1 = "ab", c2 = "wxyz";
        struct lk;
        typedef struct lk LK;
        struct lk { int a; LK *next; } l1, l2;

        otp = &ot1;
        lo = ot1;
        lo.day = 30;
        u.l = 0; u.c[3] = 1;
        l1.next = &l2; l2.a = 6;
        check (otday(otp) == 13 && lo.day + lo.yr == 56 && sizeof(OT) == 4
               && sizeof lo == 4, "incomplete struct");
        check (u.l == 1 && sizeof(UU) == 4, "incomplete union");
        check (sizeof ia1 == 4 && sizeof ia2 == 6 && ia2[2] == 5
               && sizeof c1 == 3 && sizeof c2 == 5 && c2[3] == 'z',
               "typedef array");
        check (l1.next->a == 6, "local incomplete");
    }
    if (bad)
        printf ("structs: %d wrong\n", bad);
    else
        printf ("structs: all right\n");
    exit (bad);
}
