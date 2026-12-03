* export.asm - lwasm's export and extern directives (D76): each form, in
* an object file. was's globals must be lwasm's exports (silent.py check
* 9), and native was must write the same ROF as Linux was (native.py was).

_early  export                  label form: the label is the symbol
        export  _late, _both    operand form, a list
        EXTERNAL _ext1          any case
_ext2   import
        extern  _ext3
        .globl  _glob

        section code
_early  lda     #1
        jsr     _ext1
        jsr     _ext2
        jsr     _ext3
_late   rts
_both   rts
_glob   rts
_quiet: rts                     a colon makes no global in lwasm
        export  _after          exported before it is defined
_after  equ     5
        endsect
