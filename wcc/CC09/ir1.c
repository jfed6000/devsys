/*  ir1.c - pass 1's side of the intermediate file (step 34, D74)

    The IR_ macros (ir.h) call these in pass 1 of the split wcc68: each
    writes a record for pass 2 (ir2.c) to the output, which in pass 1 is
    the intermediate file. Assembly text pass 1 makes itself goes there as
    it is, through the output functions below; a label in it is IR_LREF
    and the label's id, since only pass 2 knows its number.

    Before a request, pass 1 sends what pass 2 needs to report an error
    the way the one-pass wcc68 would: the file name, the current and
    previous lines and the lexer's position (ir_pos). Pass 1's own error
    messages go into the file too (ir_error), so pass 2 prints every
    message in its order and keeps the count.
*/

#include "cj.h"
#include "ir.h"

static direct int nextobj;      /* label object ids, 1..255 */
static direct int lastno = -1, lastsym = -1, lastcol = -1;
static char lastfile[FNAMESIZE];

/* numbers are 2 bytes, high first */
static
put2(n)
{
    putc((n >> 8) & 0xff,code);
    putc(n & 0xff,code);
}

static
putstr(s)
register char *s;
{
    while (*s) putc(*s++,code);
    putc(0,code);
}

/* the lexer's position and lines, when they have changed */
static
ir_pos()
{
    register int col;

    if (strcmp(filename,lastfile)) {
        strcpy(lastfile,filename);
        putc(IR_REQ,code);
        putc(OP_FILE,code);
        putstr(filename);
    }
    if (lineno != lastno) {
        putc(IR_REQ,code);
        putc(OP_LINE,code);
        putstr(line);
        putstr(lastline);
    }
    col = symptr - line;
    if (lineno != lastno || symline != lastsym || col != lastcol) {
        lastno = lineno;
        lastsym = symline;
        lastcol = col;
        putc(IR_REQ,code);
        putc(OP_POS,code);
        put2(lineno);
        put2(symline);
        put2(col);
    }
}

static
req(op)
{
    ir_pos();
    putc(IR_REQ,code);
    putc(op,code);
}

ir_op(op)
{
    req(op);
}

ir_op1(op,a)
{
    req(op);
    put2(a);
}

ir_op2(op,a,b)
{
    req(op);
    put2(a);
    put2(b);
}

ir_newlab()
{
    ir_op(OP_NEWLAB);
    return ++curlabel;
}

/* "_N" for label id n, in the text */
ir_flbl(f,n)
FILE *f;
{
    putc(IR_LREF,f);
    putc((n >> 8) & 0xff,f);
    putc(n & 0xff,f);
}

ir_labnew(o)
register labstruc *o;
{
    if (++nextobj > 255) nextobj = 1;
    o->labid = nextobj;
    o->labnum = 0;
    ir_op1(OP_LABNEW,nextobj);
}

ir_setnum(o,v)
register labstruc *o;
{
    o->labnum = v;
    ir_op2(OP_SETNUM,o->labid,v);
    return v;
}

ir_lab(op,o)
labstruc *o;
{
    ir_op1(op,o->labid);
}

/* an expression tree, depth first: each node's fields, its value as its
 * op needs it, then its left and right subtrees */
static
puttree(p)
register expnode *p;
{
    if (p == NULL) {
        putc(0,code);
        return;
    }
    putc(1,code);
    put2(p->op);
    put2(p->type);
    put2(p->size);
    put2(p->lno);
    put2(p->pnt ? p->pnt - line : -1);
    put2(p->sux);
    put2(p->modifier);
    switch (p->op) {
        case NAME:
            if (p->val.sp) {
                register symrec *r = SYMP(p->val.sp);

                put2(p->val.sp);
                put2(r->type);
                put2(r->storage);
                put2(r->offset);
                putstr(r->name);
            } else put2(0);
            break;
        case LCONST:
            put2((int) (*p->val.lp >> 16));
            put2((int) *p->val.lp);
            break;
#ifdef DOFLOATS
        case FCONST:
            {
                register unsigned char *b = (unsigned char *) p->val.dp;
                register int n;

                n = p->type == FLOAT ? sizeof(FLOATYPE) : sizeof(DBLETYPE);
                putc(n,code);
                while (n--) putc(*b++,code);
            }
            break;
#endif
        default:
            put2(p->val.num);
    }
    puttree(p->left);
    puttree(p->right);
}

expnode *
ir_tree(op,t)
expnode *t;
{
    req(op);
    puttree(t);
    return t;
}

ir_test(t,tl,fl,nj)
expnode *t;
labstruc *tl, *fl;
{
    if (t) {
        req(OP_TEST);
        put2(tl->labid);
        put2(fl->labid);
        put2(nj);
        puttree(t);
        reltree(t);
    }
}

ir_dataref(t,off)
expnode *t;
{
    req(OP_DATAREF);
    put2(off);
    puttree(t);
}

#ifdef PROF
ir_startfunc(name,flag,lab)
#else
ir_startfunc(name,flag)
#endif
char *name;
{
#ifdef FUNCNAME
    extern direct int fnline;
#endif

    req(OP_STARTFUNC);
    put2(flag);
#ifdef PROF
    put2(lab);
#else
    put2(0);
#endif
#ifdef FUNCNAME
    put2(fnline);
#else
    put2(0);
#endif
    put2(ftype);
    putstr(name);
}

ir_endfunc()
{
    req(OP_ENDFUNC);
}

ir_profname(name,lab)
char *name;
{
    req(OP_PROFNAME);
    put2(lab);
    putstr(name);
}

ir_header()
{
    putc(IR_REQ,code);
    putc(OP_HEADER,code);
    put2(sflag);
#ifdef PROF
    put2(pflag);
#else
    put2(0);
#endif
}

/* the end: the strings, with their label ids, then the request */
ir_epilogue()
{
    register int c;

    if (strfile) {
        fclose(strfile);
        if ((strfile = fopen(strname,"r")) == NULL)
            fatal(M_CANT_READ_STRINGS_FILE);
        while ((c = getc(strfile)) != EOF) putc(c,code);
        if (ferror(strfile)) fatal(M_DUMPSTRINGS);
        rmstrings();
    }
    req(OP_EPILOGUE);
}

/* doerr()'s message, for pass 2 to print (misc.c) */
ir_error(n,errstr,lno)
char *errstr;
{
    ir_pos();
    putc(IR_REQ,code);
    putc(OP_ERROR,code);
    put2(lno);
    put2(n);
    if (lno == lineno) {
        putc(1,code);
        putstr(line);
    } else if (lno == lineno - 1) {
        putc(1,code);
        putstr(lastline);
    } else putc(0,code);
    putstr(msg(errstr));
    fflush(code);       /* kept if pass 1 then crashes */
    if (++errcount > 30) {
        fflush(code);
        tidy();
    }
}

/* wcpp's message from the .i file (get.c), for pass 2 to print */
ir_ppmsg(n,temp,lno,x,text)
char *temp, *text;
{
    ir_pos();
    putc(IR_REQ,code);
    putc(OP_PPMSG,code);
    put2(n);
    put2(lno);
    put2(x);
    putstr(temp);
    putstr(text);
    fflush(code);
    if (n != PP_WARNLEV) ++errcount;
}

/* pass 1 stops: pass 2 stops there too, with the same status */
ir_fatal(status)
{
    putc(IR_REQ,code);
    putc(OP_FATAL,code);
    put2(status);
    fflush(code);
}


/* Pass 1's assembly text (codgen.c has pass 2's): no olbl() or label()
 * here, since a label number is pass 2's (IR_DOLBL, IR_DLABEL) */

ot(s)
char *s;
{
    putc(' ',code);
    os(s);
}

ol(s)
char *s;
{
    ot(s);
    nl();
}

nl()
{
    putc('\n',code);
}

ob(b)
{
    putc(b,code);
}

os(s)
char *s;
{
    fputs(s,code);
}

od(n)
{
#ifdef _OS9
    fprintf(code,"%d",n & 0xFFFF);
#else
    fprintf(code,"%hd",n & 0xFFFF);
#endif
}

on(s)
char *s;
{
    fprintf(code,"%s",s);
}

nlabel(ptr,scope)
char *ptr;
{
    on(ptr);
    if (scope) ob(':');
    nl();
}

/* a constant's words (inits.c's datdef), as codgen.c's defcon */
defcon(p,n,f)
register int16_t *p;
int n, f;
{
    register int i;

    defword();
    if (n == 1) od((int) (INTP) p);
    else if (p == NULL) {
        for (i = 1; i++ < n; ) os("0,");
        ob('0');
#ifdef FP6809
    } else if (f == 1) {
        register unsigned char *b = (unsigned char *) p;

        for (i = 0; i < n; ++i, b += 2) {
            od((int16_t) ((b[0] << 8) | b[1]));
            if (i != n - 1) ob(',');
        }
#endif
    } else {
# ifdef _LIL_END
        p += (n - 1);
        for (i = n; i > 0; --i){
            od(*p--);
            if (i > 1) ob(',');
        }
#else
        for (i = 0; i < n; ++i){
            od(*p++);
            if (i != n - 1) ob(',');
        }
#endif
    }
    nl();
}
