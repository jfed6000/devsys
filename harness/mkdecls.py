#!/usr/bin/env python3
"""mkdecls - declare every function a tool defines (step 33, D72).

K&R C lets a program call a function it never declared: the compiler then
assumes it returns int. On the 6809 and in a 32-bit Linux build an int
holds a pointer, so a function that returns one (wcpp's grab, most of
wcc68's tree builders) still works. In a 64-bit build the pointer loses
its top half and the program crashes. This writes a header with a plain
K&R declaration (`extern char *grab();`) of every non-static function
the given sources define, so every call knows its return type. The 6809
build (wcc) reads K&R declarations too, and they change nothing there.

  python3 harness/mkdecls.py OUT.h TITLE -- CFLAGS... -- FILE.c[:MACRO]...
  python3 harness/mkdecls.py --protos [--promote T,...] OUT.h TITLE -- CFLAGS... -- FILE.c...

--protos writes full prototypes instead (char and short parameters
promoted to int, as a K&R definition receives them), for a check build
only (gcc -include OUT.h): K&R calls are never checked against the
definition, so a pointer passed to a parameter left as int (wcc68's
ot(s)) goes unnoticed until a 64-bit build cuts it in half. With the
prototypes gcc reports each such call. --promote names typedefs that are
char or short (wco68's handle H), promoted to int like them.

FILE.c:MACRO puts that file's declarations inside #ifdef MACRO, for a file
only one build compiles (wcc68's fp6809.c is Linux's: #ifdef FP6809).

The return types come from gcc's -aux-info, which lists each function a
file defines, K&R definitions included. Rerun it after adding a function
or changing a return type; the strict build (-Werror=implicit-function-
declaration) stops on a call to a function the header doesn't declare.
"""
import os
import re
import subprocess
import sys
import tempfile

LINE = re.compile(r"^/\* (?P<file>[^:]+):(?P<line>\d+):(?P<flags>[A-Z]+) \*/ "
                  r"(?P<cls>extern|static) (?P<decl>.*?)\s*\((?P<args>.*)\); /\*")
NAME = re.compile(r"^(?P<type>.*?)(?P<name>[A-Za-z_]\w*)$")
SHORTER = [("long unsigned int", "unsigned long"), ("long int", "long"),
           ("short unsigned int", "unsigned short"), ("short int", "short"),
           ("unsigned int", "unsigned"), ("register ", "")]


PROMOTE = re.compile(r"\b(?:unsigned |signed )?(?:char|short(?: int)?|short unsigned int)\b(?!\s*\*)")


SMALL = []      # --promote: typedefs of char or short


def params(args):
    """aux-info's parameter list with K&R's promotions applied."""
    if args.strip() in ("void", ""):
        return "void"
    out = []
    for a in args.split(","):
        a = a.replace("register ", "").strip()
        if "*" not in a and "[" not in a:
            a = PROMOTE.sub("int", a)
            for t in SMALL:
                a = re.sub(rf"^{t}\b", "int", a)
        out.append(re.sub(r"\bfloat\b(?!\s*\*)", "double", a))
    return ", ".join(out)


def defined(cflags, src, tmp):
    """(name, return type, parameters) of the non-static functions src defines."""
    aux = os.path.join(tmp, os.path.basename(src) + ".aux")
    p = subprocess.run(["gcc", "-std=gnu89", "-w", "-fsyntax-only", "-aux-info", aux]
                       + cflags + [src], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"mkdecls: gcc failed on {src}:\n{p.stderr}")
    out = []
    for line in open(aux):
        m = LINE.match(line)
        if not m or "F" not in m["flags"] or m["cls"] != "extern":
            continue
        if os.path.basename(m["file"]) != os.path.basename(src):
            continue
        n = NAME.match(m["decl"].strip())
        if n["name"] == "main" or "..." in m["args"]:
            continue    # a variadic definition needs a prototype, not ()
        t = n["type"].strip()
        for a, b in SHORTER:
            t = t.replace(a, b)
        out.append((n["name"], t, params(m["args"])))
    return out


def main():
    a = sys.argv[1:]
    protos = a[:1] == ["--protos"]
    if protos:
        a = a[1:]
        if a[:1] == ["--promote"]:
            SMALL.extend(a[1].split(","))
            a = a[2:]
    try:
        out, title = a[0], a[1]
        i = a.index("--", 2)
        j = a.index("--", i + 1)
    except (IndexError, ValueError):
        sys.exit(__doc__)
    cflags, srcs = a[i + 1:j], a[j + 1:]
    funcs, cond, plist = {}, {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for arg in srcs:
            s, _, macro = arg.partition(":")
            for name, t, ps in defined(cflags, s, tmp):
                if name in funcs and funcs[name] != t:
                    sys.exit(f"mkdecls: {name} defined twice, as {funcs[name]} and {t}")
                funcs[name] = t
                plist[name] = ps
                if macro:
                    cond[name] = macro
    guard = re.sub(r"\W", "_", os.path.basename(out)).upper()
    lines = [f"/* {os.path.basename(out)} - {title}: every function it defines, declared",
             " * (step 33, D72). Made by harness/mkdecls.py, which says why; plain",
             " * K&R declarations, so the 6809 build reads them too. */",
             f"#ifndef {guard}", f"#define {guard}", ""]
    def decl(name):
        t = funcs[name]
        args = plist[name] if protos else ""
        return f"extern {t}{'' if t.endswith('*') else ' '}{name}({args});"
    # void ones are Linux's only (the tools build K&R-style on the 6809):
    # under "#ifndef _OS9", which wcpp always defines and Linux never does
    for n in funcs:
        if funcs[n] == "void" and n not in cond:
            cond[n] = "!_OS9"
    lines += [decl(n) for n in sorted(funcs, key=str.lower) if n not in cond]
    for macro in sorted(set(cond.values())):
        lines += ["", f"#ifndef {macro[1:]}" if macro[0] == "!" else f"#ifdef {macro}"]
        lines += [decl(n) for n in sorted(funcs, key=str.lower) if cond.get(n) == macro]
        lines.append(f"#endif /* {macro} */")
    lines += ["", f"#endif /* {guard} */", ""]
    open(out, "w").write("\n".join(lines))
    print(f"mkdecls: {out}: {len(funcs)} functions, "
          f"{sum(1 for t in funcs.values() if t != 'int')} not returning int")


if __name__ == "__main__":
    main()
