/* datetime.c - C89's __DATE__ and __TIME__ in wcpp (docs/DESIGN.md D81,
 * step 34): "Mmm dd yyyy" and "hh:mm:ss". Each compile gives other
 * strings, so native.py's cc suite checks only what this prints, not
 * that its bytes match the host build. */

#include <stdio.h>

main ()
{
    static char months[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
    char *d = __DATE__, *t = __TIME__;
    int bad = 0, m;

    for (m = 0; m < 12 && strncmp(months + 3 * m, d, 3); ++m) ;
    if (strlen(d) != 11 || m == 12 || d[3] != ' ' || d[6] != ' '
            || (d[4] != ' ' && (d[4] < '0' || d[4] > '3')))
        { printf ("__DATE__ wrong: %s\n", d); ++bad; }
    if (strlen(t) != 8 || t[2] != ':' || t[5] != ':')
        { printf ("__TIME__ wrong: %s\n", t); ++bad; }
    if (bad)
        printf ("datetime: %d wrong\n", bad);
    else
        printf ("datetime: all right\n");
    exit (bad);
}
