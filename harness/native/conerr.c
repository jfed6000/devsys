/* conerr.c - writes to const objects that wcc68 must refuse (docs/
 * DESIGN.md D134, step 37): each line marked "error" must get an error,
 * no other line. Not a program: silent.py check 29 compiles it. */

struct pt { int x, y; };

const int k = 3;
const int tab[4] = { 1, 2, 3, 4 };
const struct pt origin = { 0, 0 };
const char *msg = "hi";                 /* a pointer: msg may change */
char *const fixed = 0;                  /* const after '*': not checked */
int plain;
extern const int ek;

int g1() { k = 4; return 0; }                       /* error: k = */
int g2() { k += 1; return 0; }                      /* error: k += */
int g3() { k++; return 0; }                         /* error: k++ */
int g4() { --k; return 0; }                         /* error: --k */
int g5() { tab[2] = 0; return 0; }                  /* error: element */
int g6(int i) { tab[i] = 0; return 0; }             /* error: element */
int g7() { origin.y = 1; return 0; }                /* error: member */
int g8() { struct pt p; p.x = 1; p.y = 2; origin = p; return 0; } /* error: struct */
int g9() { *&k = 5; return 0; }                     /* error: through & */
int g10() { ek = 1; return 0; }                     /* error: extern const */

int l1()
{
    const int n = 10;                   /* its own initialiser: fine */
    const int a[3] = { 1, 2, 3 };
    const struct pt q = { 1, 2 };
    int i;

    n = 11;                                         /* error: local */
    a[1] = 0;                                       /* error: local array */
    q.x = 3;                                        /* error: local struct */
    i = n + a[1] + q.x + k + tab[1];    /* reading is fine */
    return i;
}

int l2(n)
const int n;
{
    n = 2;                                          /* error: K&R parameter */
    return n;
}

int ok1()
{
    int k;                              /* hides the const k: fine */
    k = 1;
    {
        const int plain = 2;            /* hides plain inside this block */
        plain = 3;                                  /* error: inner const */
    }
    plain = 4;                          /* the outer plain again: fine */
    msg = "there";                      /* a pointer to const: fine */
    msg++;
    plain = tab[0] + origin.x + *msg;
    return k;
}

int ok2(p)
int *p;
{
    int v[4];

    v[k] = 1;                           /* k as an index: fine */
    p[k] = 2;
    *(p + k) = 3;
    *(k + p) = 4;
    return v[0];
}
