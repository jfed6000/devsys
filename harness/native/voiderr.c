/* voiderr.c - C89's rules for void that wcc68 must report (docs/DESIGN.md
 * D80, step 34): each line marked "error" must get an error, no other
 * line, and with -k (K&R: void is an int) none at all. Not a program:
 * silent.py check 12 compiles it. */

void nothing(void) { return; }
void *vp;
int t1() { return nothing(); }              /* error: value used */
void t2() { return 1; }                     /* error: void returns a value */
int t3() { return sizeof(void); }           /* error: size of void */
int t4() { vp++; return 0; }                /* error: void * arithmetic */
int t5() { return (char *)(vp + 1) != 0; }  /* error: void * arithmetic */
int t6() { return (int) nothing(); }        /* error: cast of a void value */
int t7(int c) { return c ? nothing() : 1; } /* error: one arm void */
int t8() { if (nothing()) return 1; return 0; }     /* error: condition */
int t9() { int x; x = nothing(); return x; }        /* error: assigned */
void x;                                     /* error: a void object */
int t10() { later(); return 0; }
void later() { }                            /* error: was an int function */
int fine(int c) { (void) t1(); c ? nothing() : nothing(); return 0; }
