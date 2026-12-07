#!/usr/bin/env python3
"""irdump - print wcc68's intermediate file (step 34, D74), or count its bytes

Pass 1 (wcc68p1) writes it, pass 2 (wcc68p2) reads it: assembly text,
IR_LREF (1) and a label id where a label's number goes, and requests
(IR_REQ 2, an operation code, its operands, perhaps an expression tree).
The record layout is wcc/CC09/ir.h's; trees are ir1.c's puttree.

    irdump.py FILE.w            every record, one per line
    irdump.py --stats FILE.w    bytes by kind of record
"""
import argparse
import collections
import re
import sys

HERE = __import__("os").path.dirname(__file__)
IRH = __import__("os").path.join(HERE, "..", "wcc", "CC09", "ir.h")
CJH = __import__("os").path.join(HERE, "..", "wcc", "CC09", "cj.h")

OPS = {int(v): k for k, v in re.findall(r"#define (OP_\w+)\s+(\d+)", open(IRH).read())}
NAME, LCONST, FCONST, STRING = 74, 91, 92, 76

# what follows each request's code: w = 2-byte number, v = 1-3 byte
# number, s = string,
# t = tree, b = byte, L = OP_LINE's line and maybe lastline, E = OP_ERROR
LAYOUT = {
    "OP_LABEL": "w", "OP_JMP": "w", "OP_JMPEQ": "ww", "OP_GOTO": "w", "OP_GLABEL": "w",
    "OP_NEWLAB": "", "OP_LABNEW": "w", "OP_SETNUM": "ww", "OP_LABSP": "w",
    "OP_USELABEL": "w", "OP_JMPLAB": "w", "OP_JMPLABIF0": "w", "OP_MODNJMP": "w",
    "OP_CLRCONTS": "", "OP_LABNOREGS": "w", "OP_REGSTOLAB": "w", "OP_REGSFROMLAB": "w",
    "OP_REGSNONE": "", "OP_TEST": "wwwt", "OP_EXPR": "t", "OP_SWITCHVAL": "t",
    "OP_LASTST": "w", "OP_MODSTK": "w", "OP_RETVAL": "t", "OP_RETEND": "w",
    "OP_FUNCINIT": "", "OP_STLEVSP": "w", "OP_REGPARM": "ww", "OP_STARTFUNC": "wwwws",
    "OP_ENDFUNC": "", "OP_PROFNAME": "ws", "OP_FUNCRET": "", "OP_BLOCKSTART": "w",
    "OP_BLOCKEND": "w", "OP_DLABEL": "w", "OP_DATAREF": "wt", "OP_EPILOGUE": "",
    "OP_ERROR": "E", "OP_POS": "www", "OP_LINE": "L", "OP_FILE": "s", "OP_HEADER": "ww",
    "OP_FATAL": "w", "OP_PPMSG": "wwwss", "OP_SYMDEF": "wvvvvs",
}
TF_SIZE, TF_LNO, TF_COL, TF_SUX, TF_MOD, TF_VAL = 2, 4, 8, 16, 32, 64


class Reader:
    def __init__(self, data):
        self.d, self.i = data, 0
        self.count = collections.Counter()
        self.kind = "text"

    def take(self, n, kind=None):
        b = self.d[self.i:self.i + n]
        self.i += n
        self.count[kind or self.kind] += n
        return b

    def w(self, kind=None):
        b = self.take(2, kind)
        v = b[0] << 8 | b[1]
        return v - 0x10000 if v & 0x8000 else v

    def v(self, kind=None):
        c = self.take(1, kind)[0]
        if c < 0x80:
            return c
        if c != 0xFF:
            return (c - 0x80) << 8 | self.take(1, kind)[0]
        return self.w(kind)

    def s(self, kind=None):
        j = self.d.index(0, self.i)
        t = self.take(j - self.i + 1, kind)[:-1]
        return t.decode("latin-1")

    def tree(self):
        flags = self.take(1, "tree: flags")[0]
        if flags == 0:
            return None
        f = {"op": self.take(1, "tree: op")[0], "type": self.v("tree: type")}
        for bit, k in ((TF_SIZE, "size"), (TF_LNO, "lno"), (TF_COL, "col"),
                       (TF_SUX, "sux"), (TF_MOD, "modifier")):
            if flags & bit:
                f[k] = self.v("tree: " + k)
        op = f["op"]
        if op == NAME:
            f["sym"] = self.w("tree: symbol") & 0xffff
        elif op == LCONST:
            f["long"] = (self.w("tree: value") << 16) | (self.w("tree: value") & 0xffff)
        elif op == FCONST:
            n = self.take(1, "tree: value")[0]
            f["bytes"] = self.take(n, "tree: value").hex()
        elif flags & TF_VAL:
            f["val"] = self.v("tree: value")
        f["left"], f["right"] = self.tree(), self.tree()
        return f


def show(t):
    if t is None:
        return "-"
    v = t.get("sym") or t.get("long") or t.get("bytes") or t.get("val")
    return f"({t['op']} t{t['type']} {v} {show(t['left'])} {show(t['right'])})"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--stats", action="store_true", help="bytes by kind of record")
    args = ap.parse_args()
    r = Reader(open(args.file, "rb").read())
    text = []
    out = (lambda x: None) if args.stats else print
    while r.i < len(r.d):
        c = r.d[r.i]
        if c == 1:
            r.take(1, "label refs")
            out("".join(text) + f"<label {r.w('label refs')}>") if text else \
                out(f"<label {r.w('label refs')}>")
            text = []
        elif c == 2:
            if text:
                out("".join(text).rstrip("\n\r"))
                text = []
            r.take(1, "request codes")
            name = OPS.get(r.take(1, "request codes")[0], "?")
            r.kind = name
            parts = []
            for k in LAYOUT.get(name, ""):
                if k == "w":
                    parts.append(str(r.w()))
                elif k == "v":
                    parts.append(str(r.v()))
                elif k == "s":
                    parts.append(repr(r.s()))
                elif k == "t":
                    parts.append(show(r.tree()))
                elif k == "L":
                    parts.append(repr(r.s()))
                    if r.take(1)[0]:
                        parts.append(repr(r.s()))
                elif k == "E":
                    parts += [str(r.w()), str(r.w())]
                    if r.take(1)[0]:
                        parts.append(repr(r.s()))
                    parts.append(repr(r.s()))
            out(f"{name} " + " ".join(parts))
            r.kind = "text"
        else:
            text.append(chr(r.take(1, "text")[0]))
    if args.stats:
        total = sum(r.count.values())
        groups = collections.Counter()
        for k, v in r.count.items():
            groups[k] += v
        for k, v in groups.most_common():
            print(f"{v:9,} {100 * v / total:5.1f}%  {k}")
        print(f"{total:9,}        total")


if __name__ == "__main__":
    main()
