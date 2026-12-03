/* regcmp.c - a pointer compared again while it is still in a register
 * (docs/DESIGN.md D97): "if (p) { if (p == &a[2]) ... }" left p in D
 * from the first test, and DCC wrote "cmpx" with no operand for the
 * second and stopped with "dereference" (CoCoC's dcc68 too; found in
 * nitros9-c-libs' uemacs). Now "pshs d / cmpx ,s++". K&R C, as our
 * tools. */

#include <stdio.h>

int kb[5];
int *ki;
short ks[300];
short *kp;
int bad;

hit(p)
int *p;
{
    ki = p;
    if (ki) {
        if (ki == &kb[2])
            return 1;
        return 2;
    }
    return 0;
}

shit(p)
short *p;
{
    kp = p;
    if (kp != 0) {
        if (kp == &ks[250])
            return 1;
        return 2;
    }
    return 0;
}

check(name, got, want)
char *name;
{
    if (got != want) {
        printf("%s: %d, not %d\n", name, got, want);
        ++bad;
    }
}

main()
{
    check("hit(&kb[2])", hit(&kb[2]), 1);
    check("hit(&kb[1])", hit(&kb[1]), 2);
    check("hit(0)", hit((int *) 0), 0);
    check("shit(&ks[250])", shit(&ks[250]), 1);
    check("shit(&ks[249])", shit(&ks[249]), 2);
    check("shit(0)", shit((short *) 0), 0);
    if (bad)
        printf("regcmp: %d wrong\n", bad);
    else
        printf("regcmp: all right\n");
    exit(bad);
}
