#!/usr/bin/env python3
"""silent - the failures that reported success (roadmap step 14, D43).

Each check failed before its fix and must pass after. Host tools, plus
harness/os9run.py's model for what only happens on OS-9; MAME is the
proof for the native chain (native.py cc builds and runs longret.c).

  1. longret  a long or double returned in X survives the return: wco68
              turned "leas 2,s / puls u,pc" into "puls x,u,pc" and lost
              it. harness/native/longret.c, built with the devsys passes,
              run in the model: prints "longret: all right", status 0.
  2. errexit  was's fatal errors exit non-zero: errexit() exited with
              errno, 0 for "bad -D value".
  3. wcpp     wcpp out of memory (16 pages, in the model) writes its
              fatal record, and wcc68 then reports it and exits non-zero,
              so wcc stops. No fix was needed; this keeps it so. Natively
              that is wcc68p1, the pass that reads wcpp's output (D74).
  4. macros   two was runs in one directory don't share a macro file
              ("rma.tmp"): four at once, three times, each must equal a
              run on its own.
  5. regwidth wcc68's register tracking doesn't take a char for an int
              at the same place, or an int for a char (D53): it stored D
              after "ldb" where "ldd" was needed. harness/native/
              regwidth.c, built and run like longret: "regwidth: all
              right", status 0.
  6. unsgn    an unsigned comparison with 0 doesn't test a stale carry
              (D59): wco68 dropped "cmpd #0" after "ldd" before bhi/bls.
              harness/native/unsgn.c, built and run like longret.
  7. cstr     wcc68 removes its strings file ("cstr.XXXXXX") when a fatal
              error ends the compile (D61): errexit() left it in the
              current directory. Linux wcc68, and native wcc68 in the
              model, on a string followed by a fatal error record.
  8. undef    was reports a symbol never defined in a module (step 23):
              a module is written raw without its references, and was
              dropped them, leaving 0 and exit status 0, where lwasm says
              "Undefined symbol". In code, fdb/fcb and an indexed operand.
  9. export   lwasm's export and extern directives (D76): was took
              "sym export" for a label at the current address, and made
              "label:" global. harness/native/export.asm: was's globals
              must be lwasm's exports (lwobjdump), and exporting a symbol
              never defined must fail.
 10. proto    C89 prototypes in wcc68 (D77): arguments converted to their
              parameters' types, "...", (void), fp(x), prototypes in
              typedefs and arrays of function pointers, a typedef'd array
              indexed. harness/native/proto.c, built and run like longret.
 11. c89      C89's other features in wcc68 so far (D78): u/l/f suffixes
              (-1 < 10U is false), '\a', const and volatile.
              harness/native/c89.c, built and run like longret.
 12. voiderr  C89's void rules (D80): harness/native/voiderr.c must get
              an error on each line marked "error" and no other, and
              none at all with -k (K&R: void is an int).
 13. datetime wcpp's __DATE__ and __TIME__ (D81): harness/native/
              datetime.c, built and run like longret.
 14. structs  C89's structs (D83): harness/native/structs.c, built and
              run like longret.
 15. dollar   '$' inside names (D85): harness/native/dollar.c, built and
              run like longret.
 16. stdarg   <stdarg.h> (D88): harness/native/stdarg.c, built and run
              like longret.
 17. cmocasm  CMOC's asm { } and asm functions (D89): harness/native/
              cmocasm.c, built and run like longret; its asm text must
              reach the assembler untouched by wco68 (a bsr stays a bsr).
 18. c99init  C99's automatic aggregates with run-time values (D93):
              harness/native/c99init.c, built and run like longret.
 19. ucinc    ++uc == 0 and the like on an unsigned char (D94): harness/
              native/ucinc.c, built and run like longret.
 20. regcmp   a pointer compared while still in a register (D97): harness/
              native/regcmp.c, built and run like longret.
 22. volatile wcc68 reads a volatile object each time (phase A): register
              tracking took the value D already held ("a = flag; b =
              flag;" read once, "flag == flag" compared it with itself).
              harness/native/volat.c's functions say how many reads of a
              name each must have; checked with the one-pass wcc68 and
              the two-pass wcc68s (the mark crosses in OP_SYMDEF).
 21. synerr   wcc68 reports syntax errors and exits 1 (phase A): a long
              or float constant after an operand was taken for an
              operator (isop's token range), and on 64-bit Linux its
              pointer, cut to 32 bits, crashed the code generator. Run
              from a directory with a long path: the message names the
              whole file (it was cut at 30 characters, FNAMESIZE).
 23. rawrmb   was writes a raw file's rmb as zeros, as lwasm's raw format
              (D122; it skipped them, moving later bytes up), and still
              nothing for a module file's top-level rmb: both against
              lwasm's own output.
 28. opoff    two wrong-code bugs from DCC (D133): "&", "|", "^" on an
              array element or struct member used the name's own address,
              and "p[2] += p[3] >> 8" read p[3] through an X already moved
              to &p[2]. harness/native/opoff.c, built and run like longret.
 29. conerr   wcc68 refuses a write to a const object (D134): each line
              of harness/native/conerr.c marked "error" gets one, no
              other line (a local's own initialiser, an inner name hiding
              a const one, pointers to const, reads), with and without
              -m and -k.

  python3 harness/silent.py [--keep]
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lwdiff  # noqa: E402

DEVSYS = os.path.dirname(HERE)
CINCLUDE = os.path.join(DEVSYS, "harness", "mwinclude")   # CoCoC's C headers, for Microware-convention inputs (step 33; clib/include until D116)
COCOC = os.path.expanduser("~/projects/dcc/CoCoC")
LIB = os.path.join(DEVSYS, "clib", "lib")   # step 18
RTLIB = os.path.join(DEVSYS, "wcc", "rt", "lib")   # wcc's runtime (D115)
RTINCLUDE = os.path.join(DEVSYS, "wcc", "rt", "include")   # its stdarg.h (D116)
NCLINCLUDE = os.path.join(DEVSYS, "corpus", "nitros9-c-libs", "include")
NCLLIB = os.path.join(DEVSYS, "ncl", "lib", "n9c.l")      # make's (D106)
# MC6839 floating point, which CMOC-convention doubles call (D94)
FPO9 = os.path.join(DEVSYS, "fpo9", "FPO9")      # D131: built from source
LAS = os.path.join(DEVSYS, "was/build/unix/was")
LLINK = os.path.join(DEVSYS, "wlink/wlink")
DCC = os.path.join(DEVSYS, "wcc")
NATIVE = os.path.join(DEVSYS, "native")
WORK = os.path.join(HERE, "out", "silent")


def run(argv, cwd, **kw):
    return subprocess.run(argv, cwd=cwd, env=lwdiff.clean_env(), capture_output=True, **kw)


def os9run(root, cwd, module, args, out=None):
    argv = [sys.executable, os.path.join(HERE, "os9run.py"), "--root", root, "--cwd", cwd]
    if out:
        argv += ["--stdout", out, "--stderr", out + ".err"]
    return run(argv + [module] + args, root)


def cr_copy(src, dst):
    """A text file as an OS-9 disk holds it: CR line ends."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    data = open(src, "rb").read().replace(b"\r\n", b"\n").replace(b"\n", b"\r")
    open(dst, "wb").write(data)


def build_and_run(name):
    """harness/native/NAME.c built with the devsys passes and run in the
    model: it must print "NAME: all right" and exit 0. CMOC's convention,
    wcc's default since D116: nitros9-c-libs' headers then wcc's, wcc68 -m,
    wcstart.r and n9c.l (Microware's is checked by symcheck and dccdiff)."""
    d = os.path.join(WORK, name)
    os.makedirs(os.path.join(d, "CMDS"))
    src = os.path.join(HERE, "native", name + ".c")
    p = run([os.path.join(DCC, "CPP/wcpp"), "-I=" + NCLINCLUDE, "-I=" + RTINCLUDE, src], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    run([os.path.join(DCC, "CC09/wcc68"), "-m", "x.i", "-o=x.raw.a"], d)
    with open(os.path.join(d, "x.raw.a"), "rb") as fin:
        opt = subprocess.run([os.path.join(DCC, "COpt/wco68")], stdin=fin,
                             capture_output=True, env=lwdiff.clean_env())
    open(os.path.join(d, "x.a"), "wb").write(opt.stdout)
    run([LAS, "x.a", "-o=x.r"], d)
    run([LLINK, os.path.join(RTLIB, "wcstart.r"), "x.r", f"-l={NCLLIB}", f"-l={NCLLIB}",
         "-l=" + os.path.join(RTLIB, "wcrt.l"), f"-l={NCLLIB}", "-o=CMDS/" + name, "-n=" + name], d)
    subprocess.run(["make", "-s", "-C", os.path.dirname(FPO9), "-f", "GNUmakefile"],
                   check=True, stdout=subprocess.DEVNULL)
    shutil.copy(FPO9, os.path.join(d, "CMDS", "FPO9"))
    out = os.path.join(d, "printed")
    r = os9run(d, ".", os.path.join(d, "CMDS", name), [], out)
    printed = open(out, "rb").read().decode("latin-1").replace("\r", "\n").strip() \
        if os.path.exists(out) else ""
    ok = r.returncode == 0 and printed == name + ": all right"
    return ok, f"status {r.returncode}, printed {printed!r}"


def check_longret():
    return build_and_run("longret")


def check_regwidth():
    return build_and_run("regwidth")


def check_unsgn():
    return build_and_run("unsgn")


def check_proto():
    return build_and_run("proto")


def check_c89():
    return build_and_run("c89")


def check_dollar():
    return build_and_run("dollar")


def check_stdarg():
    return build_and_run("stdarg")


def check_c99init():
    return build_and_run("c99init")


def check_ucinc():
    return build_and_run("ucinc")


def check_regcmp():
    return build_and_run("regcmp")


def check_opoff():
    return build_and_run("opoff")


def check_conerr():
    d = os.path.join(WORK, "conerr")
    os.makedirs(d)
    src = os.path.join(HERE, "native", "conerr.c")
    want = [n for n, line in enumerate(open(src), 1) if "/* error" in line]
    p = run([os.path.join(DCC, "CPP/wcpp"), src], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    got = []
    for k in ([], ["-m"], ["-k"]):
        r = run([os.path.join(DCC, "CC09/wcc68")] + k + ["x.i", "-o=x.a"], d)
        got.append(sorted(set(int(m) for m in re.findall(
            rb":(\d+): \*\*\* assignment to a const", r.stdout + r.stderr))))
        if r.returncode != 1:
            return False, f"wcc68 {k}: status {r.returncode}"
    ok = got == [want] * 3
    return ok, f"errors on {len(got[0])} lines (want {len(want)}), the same with -m and -k: {got[1] == got[0] == got[2]}"


def check_cmocasm():
    ok, msg = build_and_run("cmocasm")
    text = open(os.path.join(WORK, "cmocasm", "x.a"), "rb").read().decode("latin-1")
    kept = "bsr   cmasm1" in text
    return ok and kept, msg + ("" if kept else "; wco68 changed the asm text")


def check_voiderr():
    d = os.path.join(WORK, "voiderr")
    os.makedirs(d)
    src = os.path.join(HERE, "native", "voiderr.c")
    want = [n for n, line in enumerate(open(src), 1) if "/* error" in line]
    p = run([os.path.join(DCC, "CPP/wcpp"), src], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    got = []
    for k in ([], ["-k"]):
        r = run([os.path.join(DCC, "CC09/wcc68")] + k + ["x.i", "-o=x.a"], d)
        got.append(sorted(set(int(m) for m in re.findall(
            rb":(\d+): \*\*\*", r.stdout + r.stderr))))
    ok = got[0] == want and got[1] == []
    return ok, f"errors on lines {got[0]} (want {want}); with -k {got[1]}"


def check_synerr():
    d = os.path.join(WORK, "synerr", "a-directory-name-long-enough-to-matter")
    os.makedirs(d)
    open(os.path.join(d, "x.c"), "w").write("f(){ * fdb 1e os9; }\ng(){ int x; x 1L; x 2.5; }\n")
    p = run([os.path.join(DCC, "CPP/wcpp"), os.path.join(d, "x.c")], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    r = run([os.path.join(DCC, "CC09/wcc68"), "x.i", "-o=x.a"], d)
    text = (r.stdout + r.stderr).decode("latin-1")
    named = os.path.join(d, "x.c") + ":1:" in text and os.path.join(d, "x.c") + ":2:" in text
    ok = r.returncode == 1 and named
    return ok, f"status {r.returncode}, whole file name in the messages: {named}"


def check_volatile():
    d = os.path.join(WORK, "volatile")
    os.makedirs(d)
    src = os.path.join(HERE, "native", "volat.c")
    want = {}
    for line in open(src):
        m = re.match(r"(f\d+)\(\).*/\* reads (\S+) (\d+) \*/", line)
        if m:
            want[m.group(1)] = (m.group(2), int(m.group(3)))
    p = run([os.path.join(DCC, "CPP/wcpp"), src], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    bad = []
    for cc in ("CC09/wcc68", "CC09-split/wcc68s"):
        run([os.path.join(DCC, cc), "x.i", "-o=x.raw.a"], d)
        run([os.path.join(DCC, "COpt/wco68"), "x.raw.a", "x.a"], d)
        fn, got = None, {}
        for line in open(os.path.join(d, "x.a"), encoding="latin-1"):
            m = re.match(r"(f\d+):", line)
            if m:
                fn = m.group(1)
                got[fn] = 0
            elif fn in want:
                name = want[fn][0]
                pat = r"_\d+" if name == "static" else re.escape(name)
                if re.match(r"\s+(ld|cmp|add|sub)[abdx]\s+" + pat + r",y\b", line):
                    got[fn] += 1
        bad += [f"{cc.split('/')[0]} {f}: {got.get(f)} reads of {n}, want {k}"
                for f, (n, k) in want.items() if got.get(f) != k]
    return not bad, "; ".join(bad) or f"{len(want)} functions, both builds right"


def check_lconv():
    """D125: Linux wcc68 (one pass and split) writes what native wcc68p1 and
    wcc68p2 write in the model, for long constants in every use, in
    Microware's and CMOC's conventions (titles aside: Linux adds file and
    line)."""
    d = os.path.join(WORK, "lconv")
    os.makedirs(d)
    p = run([os.path.join(DCC, "CPP/wcpp"), os.path.join(HERE, "native", "lconv.c")], d)
    open(os.path.join(d, "x.i"), "wb").write(p.stdout)
    open(os.path.join(d, "n.i"), "wb").write(p.stdout.replace(b"\n", b"\r"))

    def body(f):
        t = open(os.path.join(d, f), "rb").read().replace(b"\r", b"\n")
        return [l for l in t.split(b"\n") if not l.startswith(b" ttl")]
    bad = []
    for mode in ([], ["-m"]):
        for f in ("x.w", "n.a"):
            if os.path.exists(os.path.join(d, f)):
                os.remove(os.path.join(d, f))
        os9run(d, ".", os.path.join(NATIVE, "bin", "wcc68p1"), mode + ["n.i"], os.path.join(d, "x.w"))
        q = run([sys.executable, os.path.join(HERE, "os9run.py"), "--root", d, "--cwd", ".",
                 "--stdin", os.path.join(d, "x.w"), os.path.join(NATIVE, "bin", "wcc68p2"), "-o=n.a"], d)
        if q.returncode or not os.path.exists(os.path.join(d, "n.a")):
            return False, f"native wcc68 {' '.join(mode) or 'plain'}: failed"
        native = body("n.a")
        for cc in ("CC09/wcc68", "CC09-split/wcc68s"):
            run([os.path.join(DCC, cc)] + mode + ["x.i", "-o=h.a"], d)
            if body("h.a") != native:
                bad.append(f"{cc.split('/')[0]} {' '.join(mode) or 'plain'}")
    return not bad, ("differs from native: " + ", ".join(bad)) if bad else \
        "128 functions, Linux (one pass, split) = native, both conventions"


def check_datetime():
    return build_and_run("datetime")


def check_structs():
    return build_and_run("structs")


def check_errexit():
    d = os.path.join(WORK, "errexit")
    os.makedirs(d)
    open(os.path.join(d, "x.a"), "w").write(" psect x,0,0,0,0,0\n rts\n endsect\n")
    good = run([LAS, "x.a", "-o=x.r"], d).returncode
    bad = run([LAS, "x.a", "-Dfoo=zz", "-o=x.r"], d).returncode
    return good == 0 and bad != 0, f"good source {good}, bad -D value {bad}"


def check_cstr():
    d = os.path.join(WORK, "cstr")
    src = 'main() { puts("hello"); }\n#1\nbad line\n2\n0\nfatal\nf() {}\n'
    left = {}
    for where in ("linux", "native"):
        w = os.path.join(d, where)
        os.makedirs(w)
        open(os.path.join(w, "x.i"), "w").write(src if where == "linux" else src.replace("\n", "\r"))
        if where == "linux":
            p = run([os.path.join(DCC, "CC09/wcc68"), "x.i", "-o=x.a"], w)
        else:
            p = os9run(d, where, os.path.join(NATIVE, "bin", "wcc68"), ["x.i", "-o=x.a"],
                       os.path.join(d, "c68"))
        left[where] = (p.returncode, [f for f in os.listdir(w) if f.startswith("cstr.")])
    ok = all(rc != 0 and not files for rc, files in left.values())
    return ok, ", ".join(f"{k}: status {rc}, {len(f)} strings file(s) left"
                         for k, (rc, f) in left.items())


def check_undef():
    """was names every undefined symbol (D62), and says where as every
    devsys tool does: "file:line: *** message ***" on stderr, the file as
    opened, a use file's own line (D132); host and native was alike."""
    d = os.path.join(WORK, "undef")
    os.makedirs(os.path.join(d, "inc"))
    open(os.path.join(d, "u.asm"), "w").write(
        " mod eom,name,$11,$81,start,size\n org 0\nsize equ .\nname fcs /u/\n"
        "start ldb #NOSUCH\n fdb NOB\n use inc/v.d\n rts\n emod\neom equ *\n")
    open(os.path.join(d, "inc", "v.d"), "w").write(" nop\n lda NOC,x\n")
    want = ["u.asm:5: *** undefined symbol NOSUCH ***",
            "u.asm:6: *** undefined symbol NOB ***",
            "inc/v.d:2: *** undefined symbol NOC ***"]
    p = run([LAS, "--lwasm", "-o=u.mod", "u.asm"], d)
    host = p.stderr.decode(errors="replace").splitlines()
    n = os.path.join(d, "n")
    cr_copy(os.path.join(d, "u.asm"), os.path.join(n, "u.asm"))
    cr_copy(os.path.join(d, "inc", "v.d"), os.path.join(n, "inc", "v.d"))
    q = os9run(n, "", os.path.join(NATIVE, "bin", "was"), ["--lwasm", "-o=u.mod", "u.asm"],
               os.path.join(n, "out"))
    native = open(os.path.join(n, "out.err"), "rb").read().decode(errors="replace")
    native = native.replace("\r", "\n").splitlines()
    quiet = b"***" not in p.stdout
    ok = (p.returncode != 0 and q.returncode != 0 and host == want and native == want
          and quiet)
    return ok, (f"status {p.returncode}/{q.returncode}, host {'as wanted' if host == want else host}, "
                f"native {'as wanted' if native == want else native}, "
                f"stdout {'quiet' if quiet else 'has errors'}")


def check_export():
    d = os.path.join(WORK, "export")
    os.makedirs(d)
    src = os.path.join(HERE, "native", "export.asm")
    p = run([LAS, "-o=e.r", src], d)
    dump = run([sys.executable, os.path.join(HERE, "rofdump.py"), "e.r"], d).stdout.decode()
    ours = set(re.findall(r"^    (\w+) +(?:code|const)", dump, re.M)) - {"__lwsec"}
    run([lwdiff.DEFAULT_LWASM, "--format=obj", "--output=e.o", src], d)
    lw = run([os.path.join(os.path.dirname(lwdiff.DEFAULT_LWASM), "lwobjdump"), "e.o"], d)
    text = lw.stdout.decode().split("Exported symbols")[1:]
    theirs = set(re.findall(r"^\s+(\w+)=", text[0].split("Incomplete")[0], re.M)) if text else set()
    open(os.path.join(d, "u.asm"), "w").write(" export nosuch\n section code\n rts\n endsect\n")
    u = run([LAS, "-o=u.r", "u.asm"], d)
    ok = p.returncode == 0 and ours and ours == theirs and u.returncode != 0
    return ok, (f"{len(ours)} globals, lwasm {len(theirs)} exports, "
                f"{'same' if ours == theirs else 'DIFFERENT'}; undefined export status {u.returncode}")


def check_rawrmb():
    """D122: in a raw file (no module, no section) lwasm writes an rmb's
    bytes as zeros; was skipped them, so later bytes moved up. A module
    file's top-level rmb (defs' org 0 blocks) still writes nothing."""
    d = os.path.join(WORK, "rawrmb")
    os.makedirs(d)
    cases = {"raw": " rmb 1\n fcb 1\nbuf rmb 2\nnx fcb 2\n fdb nx\n rmb 3\n",
             "mod": " org 0\nX.A rmb 2\n mod eom,name,$11,$81,start,256\n"
                    "name fcs /t/\nstart rts\n emod\neom equ *\n"}
    same = []
    for name, text in cases.items():
        open(os.path.join(d, name + ".asm"), "w").write(text)
        run([LAS, "--lwasm", f"-o={name}.w", name + ".asm"], d)
        fmt = "raw" if name == "raw" else "os9"
        run([lwdiff.DEFAULT_LWASM, f"--format={fmt}", f"--output={name}.l", name + ".asm"], d)
        a, b = (open(os.path.join(d, name + x), "rb").read() for x in (".w", ".l"))
        same.append(a == b)
    return all(same), f"raw file {'same' if same[0] else 'DIFFERENT'} as lwasm, module file {'same' if same[1] else 'DIFFERENT'}"


def check_dcpp():
    d = os.path.join(WORK, "wcpp")
    os.makedirs(os.path.join(d, "CMDS"))
    objs = run(["make", "-s", "-f", "GNUmakefile", "print-wcpp"], NATIVE).stdout.decode().split()
    have = [os.path.join(NATIVE, "obj", "wcpp", o + ".r") for o in objs]
    if not objs or not all(os.path.exists(f) for f in have) or \
            not os.path.exists(os.path.join(NATIVE, "bin", "wcc68p1")):
        return False, "build native/ first (make -f GNUmakefile there)"
    # linked as native/GNUmakefile does (CMOC's convention, D107)
    ncl = "-l=" + NCLLIB
    start, libs = os.path.join(RTLIB, "wcstart.r"), [ncl, ncl, "-l=" + os.path.join(RTLIB, "wcrt.l"), ncl]
    run([LLINK, "-o=CMDS/dcpp16", "-n=dcpp16", "-M=16", start] + have + libs, d)
    shutil.copy(os.path.join(NATIVE, "bin", "wcc68p1"), os.path.join(d, "CMDS"))
    for f in glob.glob(os.path.join(CINCLUDE, "**", "*"), recursive=True):
        if os.path.isfile(f):
            cr_copy(f, os.path.join(d, "DEFS", os.path.relpath(f, CINCLUDE)))
    cc09 = os.path.join(COCOC, "Source/Compiler/CC09")
    for f in ("lex.c", "cj.h"):
        cr_copy(os.path.join(cc09, f), os.path.join(d, "src", f))
    out = os.path.join(d, "src", "lex.i")
    p1 = os9run(d, "src", os.path.join(d, "CMDS/dcpp16"), ["lex.c"], out)
    record = b"out of memory" in open(out, "rb").read() if os.path.exists(out) else False
    p2 = os9run(d, "src", os.path.join(d, "CMDS/wcc68p1"), ["lex.i", "-o=lex.w"],
                os.path.join(d, "c68"))
    # Either way wcc stops: wcpp's record makes wcc68 fail (exit 0 by
    # design, D43), or wcpp fails itself, which wcc's runit(PREPROC, 1)
    # traps. Which comes first is a race between the heap (ibrk, up to the
    # stack's lowest point so far) and a deeper call's stack check ("STACK
    # OVERFLOW", E$MemFul): the CMOC build loses it at 16 pages (D107).
    # Wrong: status 0 with no record, a cut-off file wcc68 would compile
    if record:
        ok = p2.returncode != 0
    else:
        ok = p1.returncode > 1
    return ok, (f"wcpp status {p1.returncode}, error record "
                f"{'written' if record else 'none'}; wcc68p1 status {p2.returncode}"
                + ("" if record else " (not run by wcc: wcpp failed)"))


def check_macros():
    d = os.path.join(WORK, "macros")
    os.makedirs(os.path.join(d, "solo"))
    for k in range(4):
        lines = [f" psect m{k},0,0,0,0,0"]
        for i in range(60):
            lines += [f"mac{i} macro", f" ldd #{i}+{k}*100+\\1", " std \\2,x", " endm"]
        for r in range(40):
            lines += [f" mac{i} {r},{i}" for i in range(60)]
        lines.append(" endsect")
        open(os.path.join(d, f"m{k}.a"), "w").write("\n".join(lines) + "\n")
        run([LAS, f"../m{k}.a", f"-o=m{k}.r"], os.path.join(d, "solo"))
    bad = 0
    for _ in range(3):
        procs = [subprocess.Popen([LAS, f"m{k}.a", f"-o=m{k}.r"], cwd=d, env=lwdiff.clean_env(),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                 for k in range(4)]
        for p in procs:
            p.wait()
        for k in range(4):
            a = open(os.path.join(d, f"m{k}.r"), "rb").read()
            if a != open(os.path.join(d, "solo", f"m{k}.r"), "rb").read():
                bad += 1
    left = [f for f in os.listdir(d) if f.endswith(".tmp")]
    return bad == 0 and not left, f"{bad} of 12 concurrent runs differ, {len(left)} work files left"


def check_usedir():
    """D126: a use-file is looked for first in the directory of the file
    doing the use, as lwasm does, then the current directory and -i=. A
    source assembled from another directory (lib/obj, as nitros9-c-libs'
    makefile does) uses ../include/a.d, which uses b.d: lwasm takes
    include/b.d, not the b.d in the current directory. Host was and
    native was (in the model) against lwasm's raw output."""
    d = os.path.join(WORK, "usedir")
    files = {"include/a.d": "FROMA equ 1\n use b.d\n",
             "include/b.d": "FROMB equ 7\n",
             "lib/obj/b.d": "FROMB equ 9\n",
             "lib/x.asm": " use ../include/a.d\n fcb FROMA,FROMB\n"}
    for name, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
        open(os.path.join(d, name), "w").write(text)
    obj = os.path.join(d, "lib", "obj")
    run([lwdiff.DEFAULT_LWASM, "--format=raw", "--output=l.raw", "../x.asm"], obj)
    run([LAS, "--lwasm", "-o=w.raw", "../x.asm"], obj)
    n = os.path.join(d, "n")
    for name in files:
        cr_copy(os.path.join(d, name), os.path.join(n, name))
    os9run(n, "lib/obj", os.path.join(NATIVE, "bin", "was"), ["--lwasm", "-o=n.raw", "../x.asm"],
           os.path.join(n, "out"))
    got = [open(f, "rb").read() if os.path.exists(f) else b"" for f in
           (os.path.join(obj, "l.raw"), os.path.join(obj, "w.raw"), os.path.join(n, "lib/obj/n.raw"))]
    ok = got[0] == b"\x01\x07" and got[1] == got[0] and got[2] == got[0]
    return ok, f"lwasm {got[0].hex()}, was {got[1].hex()}, native was {got[2].hex()}"


def check_autobr():
    """D128: lwasm's "pragma autobranchlength" in the source (main's
    xmode.asm for tmode): bra/lbra, bcc/lbcc and bsr/lbsr take the 8-bit
    form when the target is in range, "<" and ">" force one; and under
    condundefzero a value built on a never-defined symbol ("X equ
    (Level-1)*H6309", main's rbf.asm) is 0 in a condition, while code using
    it still reports the symbol undefined. lwasm, host was and native was
    (model) on the same module; then the code use must fail."""
    d = os.path.join(WORK, "autobr")
    os.makedirs(d, exist_ok=True)
    src = "\n".join([
        " mod eom,name,$11,$81,start,size", "Level equ 2", "X equ H6309",
        "Y equ (Level-1)*X", " org 0", "size equ .", " pragma autobranchlength",
        "name fcs /t/", "start bra near", " beq far", " lbra near", " lbsr near",
        " bsr far", " bne <near", " bra >near", " IFNE Y", " lda #1", " ENDC",
        "near nop", " bcc near", " fill $12,200", "far lbeq start", " bra start",
        " beq far", " bsr far", " emod", "eom equ *", ""])
    open(os.path.join(d, "a.asm"), "w").write(src)
    open(os.path.join(d, "u.asm"), "w").write(src.replace(" lda #1\n ENDC", " ENDC\n lda #Y"))
    prag = "--pragma=pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax"
    run([lwdiff.DEFAULT_LWASM, "--format=os9", prag, "--output=l.bin", "a.asm"], d)
    run([LAS, "--lwasm", prag, "-o=w.bin", "a.asm"], d)
    n = os.path.join(d, "n")
    cr_copy(os.path.join(d, "a.asm"), os.path.join(n, "a.asm"))
    with open(os.path.join(n, "A"), "w") as f:     # cstart splits arguments at commas
        f.write("--lwasm\r" + prag + "\r")
    os9run(n, "", os.path.join(NATIVE, "bin", "was"), ["--args=A", "-o=n.bin", "a.asm"],
           os.path.join(n, "out"))
    got = [open(f, "rb").read() if os.path.exists(f) else b"" for f in
           (os.path.join(d, "l.bin"), os.path.join(d, "w.bin"), os.path.join(n, "n.bin"))]
    u = run([LAS, "--lwasm", prag, "-o=u.bin", "u.asm"], d)
    undef = u.returncode != 0 and b"u.asm:18: *** undefined symbol H6309 ***" in u.stderr
    ok = bool(got[0]) and got[1] == got[0] and got[2] == got[0] and undef
    return ok, (f"lwasm {len(got[0])} bytes, was {'same' if got[1] == got[0] else 'DIFFERS'}, "
                f"native was {'same' if got[2] == got[0] else 'DIFFERS'}; code use of Y: "
                f"{'undefined symbol H6309' if undef else 'NOT reported'}")


def check_fwdref():
    """D129: two lwasm rules Basic09's sources (nitros9-languages
    build-modular-basic09.py) showed was missing. In an fcb/fdb list "*"
    is the line's start for every value (fcb T.AREF,SKIP2-*-1). Under
    noforwardrefmax (in every NitrOS9 build's pragmas) an operand naming a
    constant defined further on is sized by its value (leas -L2FKSZ,S),
    in indexed and direct/extended forms, with a ",pcr" and a branch
    after it, and "pragma forwardrefmax" in the source turns the rule off.
    lwasm, host was and native was (model), with and without the pragma."""
    d = os.path.join(WORK, "fwdref")
    os.makedirs(d, exist_ok=True)
    src = "\n".join([
        " mod eom,name,$11,$81,start,size", " org 0", "v rmb 2", "size equ .",
        "name fcs /t/", "tab fcb 1,end-*-1,3,*-tab", " fdb *,*,tab", "start leas -K,s",
        " lda K5,x", " ldd K8,y", " leax KB,u", " lda DP", " ldd EX", " leay tab,pcr",
        " beq start", " pragma forwardrefmax", " leas K,s", " pragma noforwardrefmax",
        " leau K8,s", " lbra start", "end rts", "K equ $41", "K5 equ 3", "K8 equ -$70",
        "KB equ $1234", "DP equ $40", "EX equ $1240", " emod", "eom equ *", ""])
    open(os.path.join(d, "a.asm"), "w").write(src)
    got, what = [], []
    for k, prag in enumerate(("--pragma=pcaspcr,nosymbolcase,condundefzero,undefextern,"
                              "dollarnotlocal,noforwardrefmax",
                              "--pragma=pcaspcr,nosymbolcase,condundefzero")):
        run([lwdiff.DEFAULT_LWASM, "--format=os9", prag, f"--output=l{k}.bin", "a.asm"], d)
        run([LAS, "--lwasm", prag, f"-o=w{k}.bin", "a.asm"], d)
        n = os.path.join(d, f"n{k}")
        cr_copy(os.path.join(d, "a.asm"), os.path.join(n, "a.asm"))
        with open(os.path.join(n, "A"), "w") as f:     # cstart splits arguments at commas
            f.write("--lwasm\r" + prag + "\r")
        os9run(n, "", os.path.join(NATIVE, "bin", "was"), ["--args=A", "-o=n.bin", "a.asm"],
               os.path.join(n, "out"))
        g = [open(f, "rb").read() if os.path.exists(f) else b"" for f in
             (os.path.join(d, f"l{k}.bin"), os.path.join(d, f"w{k}.bin"), os.path.join(n, "n.bin"))]
        got.append(g)
        what.append(f"{'noforwardrefmax' if k == 0 else 'without it'}: lwasm {len(g[0])} bytes, "
                    f"was {'same' if g[1] == g[0] else 'DIFFERS'}, "
                    f"native was {'same' if g[2] == g[0] else 'DIFFERS'}")
    ok = all(g[0] and g[1] == g[0] and g[2] == g[0] for g in got) and got[0][0] != got[1][0]
    return ok, "; ".join(what)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keep", action="store_true", help=f"keep {WORK}")
    args = ap.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    results = []
    for name, check in (("longret", check_longret), ("errexit", check_errexit),
                        ("wcpp", check_dcpp), ("macros", check_macros),
                        ("regwidth", check_regwidth), ("unsgn", check_unsgn),
                        ("cstr", check_cstr), ("undef", check_undef),
                        ("export", check_export), ("rawrmb", check_rawrmb), ("proto", check_proto),
                        ("c89", check_c89), ("voiderr", check_voiderr),
                        ("datetime", check_datetime), ("structs", check_structs),
                        ("dollar", check_dollar), ("stdarg", check_stdarg),
                        ("cmocasm", check_cmocasm), ("c99init", check_c99init),
                        ("ucinc", check_ucinc), ("regcmp", check_regcmp),
                        ("synerr", check_synerr), ("volatile", check_volatile),
                        ("lconv", check_lconv), ("usedir", check_usedir),
                        ("autobr", check_autobr), ("fwdref", check_fwdref),
                        ("opoff", check_opoff), ("conerr", check_conerr)):
        ok, detail = check()
        results.append(ok)
        print(f"{'pass' if ok else 'FAIL'}  {name}: {detail}")
    if not args.keep:
        shutil.rmtree(WORK, ignore_errors=True)
    print(f"silent: {sum(results)} of {len(results)} checks pass")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
