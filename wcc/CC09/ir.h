/*  ir.h - what pass 1 asks of pass 2 (step 34, DESIGN.md D74)

    wcc68 is becoming two passes: pass 1 reads, declares and builds trees,
    pass 2 makes the code. Pass 2 owns every label number, the label
    objects (labstruc), the register contents (REGCONTS) and the stack
    state (sp, stlev, maxpush, lastst), so pass 1 touches them only through
    these macros. In the one-pass wcc68 each expands to exactly the code it
    replaced, so its output and the F256 module stay byte-identical. The
    split build (WPASS1) will turn each into a record for pass 2.

    wcpp doesn't expand a macro inside an argument of the same macro
    (IR_SETNUM(a,IR_SETNUM(b,0)) fails on the 6809), hence the 2 and 3
    forms.

    Label objects are named, not pointed to: IR_USELABEL(brk), not
    uselabel(&brk). A label id is what getlabel() returns; in the one-pass
    build it is the label number itself.
*/

#ifndef WPASS1

/* label numbers */
#define IR_NEWLAB()             getlabel()
#define IR_LABEL(n)             label(n)
#define IR_JMP(n)               gen(JMP,n,0)
#define IR_JMPEQ(n,v)           gen(JMPEQ,n,v)
#define IR_GOTO(n)              gen(GOTO,n,0)
#define IR_GLABEL(n)            gen(LABEL,n,0)

/* label objects */
#define LABREF(o)               (&(o))
#define IR_SETNUM(o,v)          ((o).labnum = (v))
#define IR_SETNUM2(a,b,v)       ((a).labnum = (b).labnum = (v))
#define IR_SETNUM3(a,b,c,v)     ((a).labnum = (b).labnum = (c).labnum = (v))
#define IR_LABSP(o)             ((o).labsp = sp)
#define IR_LABSP2(a,b)          ((a).labsp = (b).labsp = sp)
#define IR_USELABEL(o)          uselabel(&(o))
#define IR_USELABP(p)           uselabel(p)
#define IR_JMPLAB(o)            gen(JMP,setlabel(&(o)),0)
#define IR_JMPLABIF0(o)         if (lastst == 0) gen(JMP,setlabel(&(o)),0)
#define IR_MODNJMP(p)           modnjmp(p)

/* register contents */
#define IR_CLRCONTS()           clrconts()
#define IR_LABNOREGS(o)         ((o).labdreg = (o).labxreg = NULL)
#define IR_LABNOREGS2(a,b)      ((a).labdreg = (a).labxreg = (b).labdreg = \
                                 (b).labxreg = NULL)
#define IR_LABNOREGS3(a,b,c)    ((a).labdreg = (a).labxreg = (b).labdreg = \
                                 (b).labxreg = (c).labdreg = (c).labxreg = NULL)
#define IR_REGSTOLAB(o)         (o).labdreg = dregcont; (o).labxreg = xregcont
#define IR_REGSFROMLAB(o)       dregcont = treecopy((o).labdreg); \
                                xregcont = treecopy((o).labxreg)
#define IR_REGSNONE()           (dregcont = xregcont = NULL)

/* statements */
#define IR_TEST(t,tl,fl,nj)     dotest(t,&(tl),&(fl),nj)
#define IR_TESTP(t,tl,fl,nj)    dotest(t,tl,fl,nj)
#define IR_EXPR(t)              tranexp(t)
#define IR_SWITCHVAL(t)         ldxexp(t)
#define IR_LASTST(v)            (lastst = (v))
#define IR_MODSTK(n)            modstk(n)

/* functions and blocks (declare.c); stlev, the locals' layout, is pass 1's */
#define IR_FUNCINIT(r,l)        (callflag = (r) = (l) = maxpush = sp = 0)
#define IR_STLEVSP(l,v)         ((l) = sp = (v))
#define IR_REGPARM(r,off)       gen(r,(off)-sp)
#define IR_STARTFUNC            startfunc
#define IR_ENDFUNC              endfunc
#define IR_PROFNAME             profname
#define IR_FUNCRET()            if (lastst != RETURN) gen(RETURN,0,0); \
                                lastst = 0
#define IR_BLOCKSTART(l)        if (maxpush > (l)) maxpush = (l); \
                                sp = modstk(l)
#define IR_BLOCKEND(l)          (sp = (lastst != RETURN) ? modstk(l) : (l))

/* data (inits.c, local.c, lex.c): text, except where a label id or code
 * generation is involved. label() also clears lastst, so a data label
 * is a request, not text */
#define IR_DOLBL(n)             olbl(n)
#define IR_DLABEL(n)            label(n)
#define IR_DATAREF(t,off)       datflag = 1; deref(NODE,t,off); datflag = 0

/* the end of the file: strings, the closing endsect */
#define IR_EPILOGUE             epilogue

#endif
