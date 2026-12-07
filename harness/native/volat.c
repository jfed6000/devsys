/* volat.c - wcc68 reads a volatile object each time (phase A).
 * silent.py check 22 compiles this and counts, in each function, the
 * instructions that read the names after "reads": a volatile one every
 * time the source reads it, an ordinary one may be reused from D. */

volatile int flag;
volatile int c1, c2;
int * volatile vp;
int plain;
int a, b;

f1() { a = flag; b = flag; }                    /* reads flag 2 */
f2() { a = (flag == flag); }                    /* reads flag 2 */
f3() { if (flag) a = flag; }                    /* reads flag 2 */
f4() { a = flag ? flag : 0; }                   /* reads flag 2 */
f5() { a = c2; b = c2; }                        /* reads c2 2 */
f6() { a = (int) vp; b = (int) vp; }            /* reads vp 2 */
f7() { a = plain; b = plain; }                  /* reads plain 1 */
f8() { static volatile int s; a = s; b = s; }   /* reads static 2 */
