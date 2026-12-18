#!/usr/bin/env python3
"""native - run the devsys tools on an emulated F256 and compare the results.

Phase 7: the cross-built tools (native/bin, from native/GNUmakefile) go onto
a copy of a NitrOS9 Level 2 disk image, together with test inputs and a
`startup` file that runs the tests. The Wildbits MAME boots the image, the
shell runs `startup`, and the outputs are copied back off the image and
compared with what the host tools produce from the same inputs.

Suites (default: all):
  was   native was assembles every .a file of the cross-build (the DCC
        output for was, wlink and DCC's own C sources); each ROF must equal
        the host was's, apart from the assembly date
  link  native wlink links each tool from the host's .r files; each module
        must equal the host wlink's (native/bin)
  cc    native wcc compiles and links a small C program (native/hello.c)
        with the whole native chain (wcpp, wcc68, wco68, was, wlink); the
        module must equal the one the host passes build from the same
        source, and it must run. wcc's wlink puts it in the current
        directory (D123), so it runs by its path

  self  step 17: every tool built on the F256 by make (wcc, native
        wlink); each object must equal the host passes', each module the
        cross-built one (native/bin). --only TOOL for some. Not in the
        default set
  lw    native was assembles NitrOS9 module sources from the Level 2
        build (lwdiff's jobs.json; run harness/lwdiff.py first). Each
        module must equal the host was's (with ,pcr sizing, D38)
        on the same files. Slow: about 40 s of wall time per file
        (--shard to split it over several MAMEs). Not in
        the default set; --only TEXT picks files whose id contains TEXT
  obj   phase 10: native was assembles the 90 object-format sources (the
        libraries' and the .as programs'), merge builds libwildbitsl2,
        libnet and libalib, and native wlink --lwlink links the build's 13
        programs. Objects must equal the host was's, programs the host
        wlink's from those objects. Not in the default set
  img   phase 9: the 57 commands of level1/cmds (one directory, one
        configuration, as the real build has them) assembled twice by
        native was: without a defs image, then with --defsimg (the first
        records it, the others load it). Every module both times must
        equal the host was's; the emulated clock (date -t) is read
        before and after each round. Not in the default set

  python3 harness/native.py                  # was, link, cc
  python3 harness/native.py lw --only scfg   # one NitrOS9 file
  python3 harness/native.py was --keep       # keep the image for inspection
  python3 harness/native.py --image FILE     # another Jr2 image to start from

MAME (DESIGN.md "Phase 7 test plan"): ~/projects/wild/mame/mame, machine
wbjr2, -bios turbo, headless, never modified. The image is always a copy,
padded upward to 128 MB. A Lua script polls the image (with ToolShed's os9)
for the marker file the last startup line writes, then ends the run.
Work files go to harness/out/native/ (--work DIR for another place).
--shard K/N runs every Nth lw job starting at K, so N runs with their own
--work directories can share the hour-long lw suite:
  python3 harness/native.py lw --shard 0/6 --work harness/out/native0
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEVSYS = os.path.dirname(HERE)
CINCLUDE = os.path.join(DEVSYS, "harness", "mwinclude")   # CoCoC's C headers, for Microware-convention inputs (step 33; clib/include until D116)
HOME = os.path.expanduser("~")
sys.path.insert(0, HERE)
import lwdiff  # noqa: E402

MAME = os.path.join(HOME, "projects/wild/mame/mame")
OS9 = os.path.join(HOME, "projects/coco-shelf/bin/os9")
COCOC = os.path.join(HOME, "projects/dcc/CoCoC")
# The C libraries devsys builds (step 18) and its os9defs.a (CoCoC's without
# the unfinished CMOC blocks no RMA-syntax assembler takes)
CLIBDEFS = os.path.join(DEVSYS, "wcc", "rt", "defs")     # D115
# wcc's runtime for CMOC's convention (D115, was clib/cmoc): wcstart.r, wcrt.l
RTLIB = os.path.join(DEVSYS, "wcc", "rt", "lib")
# the header wcc supplies itself, stdarg.h: /dd/DEFS/wcc (D116)
RTINCLUDE = os.path.join(DEVSYS, "wcc", "rt", "include")


def put_rt_include(dsk):
    """wcc's own headers (D116) in /dd/DEFS/wcc, searched after /dd/DEFS/n9c."""
    os9("makdir", f"{dsk},DEFS", check=False)
    os9("makdir", f"{dsk},DEFS/wcc", check=False)
    for f in os.listdir(RTINCLUDE):
        put(os.path.join(RTINCLUDE, f), f"{dsk},DEFS/wcc/{f}", text=True)
NATIVE = os.path.join(DEVSYS, "native")
# The devsys boot disk (boot/wildbits/l2: NitrOS9 main plus pipes and /nil,
# D44); build it with "make" there
IMAGE = os.path.join(DEVSYS, "boot/wildbits/l2/l2_wildbits_devsysjr2.dsk")
WORK = os.path.join(HERE, "out", "native")
PAD = 128 * 1024 * 1024         # 2^27 bytes: a block count MAME accepts
TOOLS = ["was", "wlink", "wcc", "wcpp", "wcc68p1", "wcc68p2", "wco68", "make", "modjoin"]
LINKABLE = TOOLS
MARKER = "MARKER"


def os9(*args, check=True):
    p = subprocess.run([OS9] + list(args), env=lwdiff.clean_env(), capture_output=True)
    if check and p.returncode:
        sys.exit(f"os9 {' '.join(args)}: {p.stderr.decode(errors='replace')}")
    return p.stdout.decode("latin-1")


def put(src, dst, text=False):
    """Copy a host file onto the image. Text files get CR line ends (-l)."""
    os9("copy", "-r", *(["-l"] if text else []), src, dst)


def get(src, dst):
    if os.path.exists(dst):
        os.remove(dst)
    p = subprocess.run([OS9, "copy", src, dst], env=lwdiff.clean_env(), capture_output=True)
    return p.returncode == 0 and os.path.exists(dst)


def os9_text(path):
    """A text file from the image, with LF line ends."""
    tmp = os.path.join(WORK, "text.tmp")
    if not get(path, tmp):
        return None
    with open(tmp, "rb") as f:
        return f.read().replace(b"\r", b"\n").decode("latin-1")


def make_image(src, dsk, dirs=("LIB", "TMP", "T")):
    shutil.copyfile(src, dsk)
    if os.path.getsize(dsk) > PAD:
        sys.exit(f"{src} is larger than {PAD} bytes")
    with open(dsk, "r+b") as f:     # pad upward only (never truncate)
        f.truncate(PAD)
    for t in TOOLS:
        os9("del", f"{dsk},CMDS/{t}", check=False)
        put(os.path.join(NATIVE, "bin", t), f"{dsk},CMDS/{t}")
        os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", f"{dsk},CMDS/{t}")
    for d in dirs:
        os9("makdir", f"{dsk},{d}", check=False)
    # make's default rules (D45): /dd/sys/make.default
    os9("makdir", f"{dsk},SYS", check=False)
    os9("del", f"{dsk},SYS/make.default", check=False)
    put(os.path.join(DEVSYS, "make", "make.default"), f"{dsk},SYS/make.default", text=True)
    # wcc68's messages (step 17): /dd/sys/wcc68.msg
    os9("del", f"{dsk},SYS/wcc68.msg", check=False)
    put(os.path.join(DEVSYS, "wcc", "CC09", "wcc68.msg"), f"{dsk},SYS/wcc68.msg", text=True)
    for f in ("level1.patterns", "level2.patterns"):
        put(os.path.join(DEVSYS, "wcc/COpt", f), f"{dsk},LIB/{f}", text=True)
    # What plain wcc builds with, CMOC's convention since D116: n9c.l,
    # wcstart.r, wcrt.l, /dd/DEFS/n9c and /dd/DEFS/wcc; FPO9 for doubles;
    # our os9defs.a for assembly (the wcc library and CoCoC's headers no
    # longer go on the disk: phase D)
    os9("makdir", f"{dsk},DEFS", check=False)
    put_tool_libs(dsk)
    import ncl
    os9("del", f"{dsk},CMDS/FPO9", check=False)
    put(ncl.build_fpo9(), f"{dsk},CMDS/FPO9")
    os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", f"{dsk},CMDS/FPO9")
    put(os.path.join(CLIBDEFS, "os9defs.a"), f"{dsk},DEFS/os9defs.a", text=True)


# ------------------------------------------------------------------ suites
# Each suite stages its inputs on the image and returns (startup lines,
# check function). Paths on the image stay short: OS-9 names are at most
# 29 characters and the shell's line is limited.

def rof_equal(a, b):
    """Equal ROFs, ignoring the 5-byte assembly date (header offset 7)."""
    return len(a) == len(b) and a[:7] == b[:7] and a[12:] == b[12:]


def only_dtb(a, b, crc=0):
    """a and b differ only in one run of at most 6 bytes: what dtb (the
    assembly date and time, wbinfo) puts in the code. crc: also ignore
    that many bytes at the end (a module's CRC, which the date changes)."""
    if len(a) != len(b):
        return False
    diff = [i for i in range(len(a) - crc) if a[i] != b[i]]
    return bool(diff) and diff[-1] - diff[0] < 6


def suite_las(dsk):
    lines, files = [], []
    for t in TOOLS:
        objs = sorted(a for a in glob.glob(os.path.join(NATIVE, "obj", t, "*.a"))
                      if not a.endswith(".raw.a"))
        if not objs:
            continue
        os9("makdir", f"{dsk},T/A{t}", check=False)
        lines.append(f"chd /dd/T/A{t}")
        for a in objs:
            b = os.path.splitext(os.path.basename(a))[0]
            put(a, f"{dsk},T/A{t}/{b}.a", text=True)
            lines.append(f"was -o={b}.r {b}.a >{b}.lst >>{b}.err")
            files.append((t, b))

    # lwasm-mode features the corpus lacks (D46): settling, the zero register
    os9("makdir", f"{dsk},T/AS", check=False)
    put(SETTLE, f"{dsk},T/AS/settle.asm", text=True)
    # options in a file: the OS-9 shell splits arguments at commas
    argf = os.path.join(WORK, "settle.args")
    with open(argf, "w") as f:
        f.write(f"--pragma={SETTLE_PRAGMAS}\n-o=settle\n")
    put(argf, f"{dsk},T/AS/args", text=True)
    lines += ["chd /dd/T/AS", "was settle.asm --args=args >lst >>err"]
    # lwasm's export and extern (D76), in an object file
    put(EXPORT, f"{dsk},T/AS/export.asm", text=True)
    lines.append("was export.asm -o=export.r >elst >>eerr")

    def check():
        bad = 0
        out = os.path.join(WORK, "was", "settle")
        ref = out + ".ref"
        os.makedirs(os.path.dirname(out), exist_ok=True)
        subprocess.run([REF, SETTLE, "--pragma=" + SETTLE_PRAGMAS, "-o=" + ref],
                       env=lwdiff.clean_env(), capture_output=True)
        if not (get(f"{dsk},T/AS/settle", out) and os.path.exists(ref)
                and open(out, "rb").read() == open(ref, "rb").read()):
            bad += 1
            print(f"  was settle.asm: differs or missing {(os9_text(f'{dsk},T/AS/err') or '').strip()[:200]}")
        out = os.path.join(WORK, "was", "export.r")
        subprocess.run([REF, EXPORT, "-o=" + out + ".ref"], env=lwdiff.clean_env(),
                       capture_output=True)
        if not (get(f"{dsk},T/AS/export.r", out) and os.path.exists(out + ".ref")
                and rof_equal(open(out, "rb").read(), open(out + ".ref", "rb").read())):
            bad += 1
            print(f"  was export.asm: differs or missing {(os9_text(f'{dsk},T/AS/eerr') or '').strip()[:200]}")
        for t, b in files:
            out = os.path.join(WORK, "was", t, b + ".r")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/A{t}/{b}.r", out)
            ref = open(os.path.join(NATIVE, "obj", t, b + ".r"), "rb").read()
            if ok and rof_equal(open(out, "rb").read(), ref):
                continue
            bad += 1
            err = os9_text(f"{dsk},T/A{t}/{b}.err") or ""
            print(f"  was {t}/{b}: {'differs' if ok else 'no output'} {err.strip()[:200]}")
        print(f"was: {len(files) + 2 - bad} of {len(files) + 2} ROF files, settle.asm and "
              f"export.asm identical to host was")
        return bad == 0
    return lines, check


def suite_link(dsk):
    lines, tools = [], []
    put_tool_libs(dsk, headers=False)   # every tool is CMOC's convention (D107-D112)
    for t in LINKABLE:
        rs = sorted(glob.glob(os.path.join(NATIVE, "obj", t, "*.r")))
        ref = os.path.join(NATIVE, "bin", t)
        if not rs or not os.path.exists(ref):
            continue
        # link in the makefile's order, which decides the module layout
        order = lwdiff_order(t)
        os9("makdir", f"{dsk},T/L{t}", check=False)
        names = os.path.join(WORK, f"{t}.names")
        with open(names, "w") as f:
            f.write("/dd/lib/wcstart.r\n" + "".join(f"{o}.r\n" for o in order)
                    + "".join(os.path.basename(p) + "\n" for p in tool_pre(t)))
        for p in tool_pre(t):               # pfldummy.r (D128)
            put(p, f"{dsk},T/L{t}/{os.path.basename(p)}")
        put(names, f"{dsk},T/L{t}/names", text=True)
        for o in order:
            put(os.path.join(NATIVE, "obj", t, o + ".r"), f"{dsk},T/L{t}/{o}.r")
        # A full -o path (a bare one goes to the current directory, D123)
        mem = subprocess.run(["make", "-s", "-f", "GNUmakefile", f"printmem-{t}"],
                             cwd=NATIVE, capture_output=True, text=True).stdout.strip()
        lines += [f"chd /dd/T/L{t}",
                  f"wlink -o=/dd/T/L{t}/{t} -n={t} {'-M=' + mem + ' ' if mem else ''}"
                  f"-m -z=names "
                  + "-l=/dd/lib/n9c.l -l=/dd/lib/n9c.l -l=/dd/lib/wcrt.l -l=/dd/lib/n9c.l"
                  + " >map >>err"]
        tools.append(t)

    def check():
        bad = 0
        for t in tools:
            out = os.path.join(WORK, "link", t)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/L{t}/{t}", out)
            ref = open(os.path.join(NATIVE, "bin", t), "rb").read()
            if ok and open(out, "rb").read() == ref:
                continue
            bad += 1
            err = os9_text(f"{dsk},T/L{t}/err") or ""
            print(f"  link {t}: {'differs' if ok else 'no output'} {err.strip()[:200]}")
        print(f"link: {len(tools) - bad} of {len(tools)} modules identical to host wlink")
        return bad == 0
    return lines, check


def lwdiff_order(tool):
    """The tool's objects in native/GNUmakefile order."""
    out = subprocess.run(["make", "-s", "-f", "GNUmakefile", f"print-{tool}"],
                         cwd=NATIVE, capture_output=True, text=True).stdout.split()
    return out


HELLO = os.path.join(HERE, "native", "hello.c")
SETTLE = os.path.join(HERE, "native", "settle.asm")
EXPORT = os.path.join(HERE, "native", "export.asm")
SETTLE_PRAGMAS = "pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax"
# The cc suite's programs: source, and the line each must print. longret
# checks long and double results returned in X (step 14, D43; since D116
# wcc's default is CMOC's convention, where a long comes back through a
# hidden pointer: built so, the programs test that convention, Microware's
# is checked by symcheck, dccdiff and fltcheck); regwidth that wcc68's register tracking keeps char and int apart (D53);
# unsgn that an unsigned comparison with 0 tests no stale carry (D59);
# proto C89 prototypes (D77); c89 C89's other features (D78); dollar '$' in
# names (D85); stdarg <stdarg.h> (D88); cmocasm CMOC's asm (D89); c99init
# C99's automatic aggregates with run-time values (D93); ucinc ++uc == 0 (D94); regcmp (D97);
# opoff operands at an offset and X after leax (D133)
CC_PROGS = [("hello", HELLO, "hello from wcc on the F256: 45"),
            ("longret", os.path.join(HERE, "native", "longret.c"), "longret: all right"),
            ("regwidth", os.path.join(HERE, "native", "regwidth.c"), "regwidth: all right"),
            ("unsgn", os.path.join(HERE, "native", "unsgn.c"), "unsgn: all right"),
            ("proto", os.path.join(HERE, "native", "proto.c"), "proto: all right"),
            ("c89", os.path.join(HERE, "native", "c89.c"), "c89: all right"),
            ("datetime", os.path.join(HERE, "native", "datetime.c"), "datetime: all right"),
            ("structs", os.path.join(HERE, "native", "structs.c"), "structs: all right"),
            ("dollar", os.path.join(HERE, "native", "dollar.c"), "dollar: all right"),
            ("stdarg", os.path.join(HERE, "native", "stdarg.c"), "stdarg: all right"),
            ("cmocasm", os.path.join(HERE, "native", "cmocasm.c"), "cmocasm: all right"),
            ("c99init", os.path.join(HERE, "native", "c99init.c"), "c99init: all right"),
            ("ucinc", os.path.join(HERE, "native", "ucinc.c"), "ucinc: all right"),
            ("regcmp", os.path.join(HERE, "native", "regcmp.c"), "regcmp: all right"),
            ("opoff", os.path.join(HERE, "native", "opoff.c"), "opoff: all right")]
# programs whose bytes depend on when they are compiled (__DATE__): only
# what they print is checked
CC_DATED = ("datetime",)


def suite_cc(dsk):
    """wcc on the F256 builds each CC_PROGS program and runs it; the host
    passes build the reference. CMOC's convention, wcc's default (D116)."""
    os9("makdir", f"{dsk},T/C", check=False)
    # every redirection needs a new file: the shell's > and >> create,
    # and creating an existing file fails (E$CEF, 218)
    lines = ["chd /dd/T/C"]
    for name, src, _ in CC_PROGS:
        put(src, f"{dsk},T/C/{name}.c", text=True)
        lines += [f"wcc {name}.c -f={name} >{name}.out >>{name}.err",
                  f"/dd/T/C/{name} >{name}.run >>{name}.rerr"]
    # The devsys disk's pipes and /nil (D44): wcc -w sends wcc68's output
    # to /nil; a shell pipeline needs PipeMan, Piper and Pipe
    lines += ["wcc hello.c -w >w.out >>w.err", "echo w done >w.ok",
              "echo through a pipe ! tee pipe.tee >pipe.out"]

    def check():
        good = 0
        for name, src, want in CC_PROGS:
            ref = host_cc(name, src)
            out = os.path.join(WORK, "cc", name)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/C/{name}", out)
            same = ok and (name in CC_DATED
                           or open(out, "rb").read() == open(ref, "rb").read())
            printed = (os9_text(f"{dsk},T/C/{name}.run") or "").strip()
            print(f"  {name} printed: " + (printed or "(nothing)"))
            same = same and printed == want
            if not same:
                print(f"  cc {name}: {'differs' if ok else 'no output'}")
                print("  " + (os9_text(f"{dsk},T/C/{name}.err") or "").strip().replace("\n", "\n  "))
            good += same
        print(f"cc: {good} of {len(CC_PROGS)} programs built by native wcc identical to "
              f"the host passes, and printed what they should")
        werr = (os9_text(f"{dsk},T/C/w.err") or "").strip()
        # success: wcc68's line is the last thing wcc -w printed (on a disk
        # without /nil, "can't open /nil" follows it)
        wlast = werr.splitlines()[-1] if werr else ""
        wok = wlast.strip().startswith("wcc68p2:") and "-o=/nil" in wlast
        piped = (os9_text(f"{dsk},T/C/pipe.tee") or "").strip()
        pok = piped == "through a pipe"
        print(f"cc: wcc -w through /nil {'works' if wok else 'FAILS'}; "
              f"a pipe {'works' if pok else 'FAILS'}" + ("" if wok else f" ({werr[:120]!r})"))
        return good == len(CC_PROGS) and wok and pok
    return lines, check


# nitros9-c-libs tests built by wcc -C on the F256 (D91): self-contained
# ones (no cgfx headers, no other test forked)
NCL_PROGS = ["hello", "ctypetest", "printtest", "stringtest", "lmultest",
             "intmathtest", "utimetest", "floattest", "floatfmttest", "longtest",
             "readwritetest"]


def put_ncl(dsk, cgfx=True):
    """wcc -C's files (D91): nitros9-c-libs' headers in /dd/DEFS/n9c, its
    library as /dd/LIB/n9c.l (D113) (built on Linux by harness/ncl.py), our
    wcstart.r and wcrt.l (D115). CGFX: their cgfx too, a CoCo 3 windowing
    library (headers and n9cgfx.l): the test images have it as a compiler
    test, the WDK doesn't (D130: Wildbits has no CoCo 3 windows). Returns
    the ncl module."""
    import ncl
    ncl.setup()
    os.makedirs(os.path.join(ncl.WORK, "CMDS"), exist_ok=True)
    for lib in ncl.LIBS:                        # n9c.l, and n9cf.l for -F (D94)
        ncl.build_lib(lib)
        put(os.path.join(ncl.WORK, lib + ".l"), f"{dsk},LIB/{NCLLIBS[lib][2]}")
    for f in ("wcstart.r", "wcrt.l"):
        put(os.path.join(RTLIB, f), f"{dsk},LIB/{f}")
    # FPO9, the MC6839 floating point -F's programs call (D94)
    os9("del", f"{dsk},CMDS/FPO9", check=False)
    put(ncl.build_fpo9(), f"{dsk},CMDS/FPO9")
    os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", f"{dsk},CMDS/FPO9")
    # their headers, and cgfx's beside them (wcc has no -I); their cgfx
    # as n9cgfx.l, which wcc -C -lg links (D99, D113)
    for inc in (os.path.join(ncl.SRC, "include"),) + \
            ((os.path.join(ncl.SRC, "cgfx", "include"),) if cgfx else ()):
        for root, dirs, files in os.walk(inc):
            rel = os.path.relpath(root, inc)
            target = "DEFS/n9c" if rel == "." else "DEFS/n9c/" + rel
            os9("makdir", f"{dsk},{target}", check=False)
            for f in files:
                put(os.path.join(root, f), f"{dsk},{target}/{f}", text=True)
    put_rt_include(dsk)
    if cgfx:
        ncl.build_cgfx()
        put(os.path.join(ncl.WORK, "cgfx.l"), f"{dsk},LIB/n9cgfx.l")
    return ncl


def suite_ncl(dsk):
    """wcc -C on the F256 (D91): some of nitros9-c-libs' tests compiled
    there against its library and headers, each module the same as the
    host passes make (harness/ncl.py, the same flags: -s, wco68 -2), and
    each run as their CI runs it and judged as it judges."""
    ncl = put_ncl(dsk)
    os9("makdir", f"{dsk},T/M", check=False)
    lines = ["chd /dd/T/M"]
    for n in NCL_PROGS:
        put(os.path.join(ncl.SRC, "unittest", n + ".c"), f"{dsk},T/M/{n}.c", text=True)
        # in the current directory (D123), run by its path; the module's
        # name as the host build's
        flt = " -F" if n in ncl.FLOAT_TESTS else ""      # floats (D94)
        lines += [f"wcc -C{flt} -s -2 {n}.c -f=nc_{n} -n={n} >{n}.cout >>{n}.cerr",
                  f"/dd/T/M/nc_{n} >>>-{n}.out"]

    def check():
        good = 0
        for n in NCL_PROGS:
            err = ncl.build_test(n)
            ref = os.path.join(ncl.WORK, "CMDS", n)
            out = os.path.join(WORK, "ncl", n)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            got = get(f"{dsk},T/M/nc_{n}", out)
            same = not err and got and open(out, "rb").read() == open(ref, "rb").read()
            text = (os9_text(f"{dsk},T/M/{n}.out") or "").strip()
            ok, fails = ncl.verdict(n, text)
            if not same:
                print(f"  ncl {n}: {'differs from the host build' if got else 'not built'}")
                print("  " + (os9_text(f"{dsk},T/M/{n}.cerr") or "").strip().replace("\n", "\n  ")[:600])
            elif not ok:
                print(f"  ncl {n}: identical, but {fails} [FAIL] lines")
            good += same and ok
        print(f"ncl: {good} of {len(NCL_PROGS)} nitros9-c-libs tests built by wcc -C on "
              f"the F256 identical to the host passes, and passing")
        return good == len(NCL_PROGS)
    return lines, check


# the libraries mklib and the ncllib suite build on the F256 (D92, D101):
# name -> (object directory under ROOT, ncl.WORK's members, the file)
NCLLIBS = {"ncl": ("obj", "lib", "n9c.l"),            # F256 names (D113)
           "nclf": ("objf", "lib_nclf", "n9cf.l"),       # -F's (D94)
           "cgfx": ("objg", "cgfx", "n9cgfx.l")}          # -lg's (D99)


def stage_ncllib(dsk, root, libs=("ncl",)):
    """nitros9-c-libs' lib/ and include/ on the image under ROOT (as in
    their tree: "use ../include/os9.d" from lib/), cgfx/ beside them, and
    the commands that build each library of LIBS there (D92): n9c.l
    (their libc.a: each .as by was run from lib/, each .c by wcc -C -s
    -2 -r), n9cf.l (libcf.a: their FLOAT_MODS, the C with -F) and
    n9cgfx.l (cgfx/: was --lwasm, as D99), each in its own object
    directory, the members merged in the order ncl.py works out on Linux
    (wlink reads a library once) into ROOT/OBJ/FILE. Every redirection
    overwrites (">-"): the shell won't redirect into a file that exists,
    and the procedure may run again. Returns (ncl module, {lib: member
    order}, command lines). cgfx/ and its headers only if LIBS has it."""
    ncl = put_ncl(dsk, cgfx="cgfx" in libs)
    for d in (root, f"{root}/lib", f"{root}/include") + \
            ((f"{root}/cgfx",) if "cgfx" in libs else ()) + \
            tuple(f"{root}/{NCLLIBS[l][0]}" for l in libs):
        os9("makdir", f"{dsk},{d}", check=False)
    inc = os.path.join(ncl.SRC, "include")
    for top, dirs, files in os.walk(inc):
        rel = os.path.relpath(top, inc)
        target = f"{root}/include" if rel == "." else f"{root}/include/{rel}"
        os9("makdir", f"{dsk},{target}", check=False)
        for f in files:
            put(os.path.join(top, f), f"{dsk},{target}/{f}", text=True)
    dd = "/dd/" + root
    lines, orders, staged = [], {}, set()
    for lib in libs:
        objdir, work, fname = NCLLIBS[lib]
        if lib != "ncl" and not os.path.exists(os.path.join(ncl.WORK, work)):
            ncl.build_lib(lib) if lib == "nclf" else ncl.build_cgfx()
        obj = os.path.join(ncl.WORK, work)
        # the members in their makefile's order, as ncl.build_lib gives
        # link_order: members that don't call each other can go either
        # way, and a library in another order links other modules (D100:
        # sorted here, the F256's ncl.l linked every program differently)
        mods = ncl.base_mods(ncl.LIBS[lib]) if lib in ncl.LIBS else \
            [x[:-2] for x in ncl.make_var(os.path.join(ncl.SRC, "cgfx"), "MODS")]
        built = [m for m in mods if os.path.exists(os.path.join(obj, m + ".r"))]
        order, _ = ncl.link_order(obj, built)
        orders[lib] = order
        sdir = "cgfx" if lib == "cgfx" else "lib"
        src = os.path.join(ncl.SRC, sdir)
        lines.append(f"chd {dd}/{sdir}")
        for m in order:
            for ext in (".c", ".as", ".asm"):
                if os.path.exists(os.path.join(src, m + ext)):
                    break
            if (sdir, m) not in staged:
                put(os.path.join(src, m + ext), f"{dsk},{root}/{sdir}/{m}{ext}", text=True)
                staged.add((sdir, m))
            if ext == ".c":
                flt = " -F" if lib == "nclf" else ""
                lines.append(f"wcc -C{flt} -s -2 -r={dd}/{objdir} {m}.c >-{m}.out >>-{m}.err")
            else:
                lw = " --lwasm" if lib == "cgfx" else ""
                lines.append(f"was{lw} {m}{ext} -o={dd}/{objdir}/{m}.r >-{m}.out >>-{m}.err")
        # merge in pieces: the shell's line is short
        lines.append(f"chd {dd}/{objdir}")
        parts = []
        for i in range(0, len(order), 12):
            parts.append(f"p{len(parts):02d}")
            lines.append("merge " + " ".join(m + ".r" for m in order[i:i + 12]) + f" >-{parts[-1]}")
        lines.append("merge " + " ".join(parts) + f" >-{fname}")
    return ncl, orders, lines


def members(lib):
    """A library's members: each ROF without its assembly date (header
    bytes 7-11), in order."""
    import ncl
    out, b = [], open(lib, "rb").read()
    for m in ncl.split_rofs(b):
        out.append(m[:7] + m[12:])
    return out


def suite_ncllib(dsk):
    """nitros9-c-libs' libraries built on the F256 (D92; D101: n9cf.l and
    n9cgfx.l too) by stage_ncllib's commands, as the card's mklib: each
    member compared with the host's (the assembly date aside), each
    library as a whole (its members in order); then the F256's n9c.l
    used: hello built with it and run."""
    libs = tuple(NCLLIBS)
    ncl, orders, lines = stage_ncllib(dsk, "T/L", libs)
    put(os.path.join(ncl.SRC, "unittest", "hello.c"), f"{dsk},T/L/hello.c", text=True)
    lines += ["chd /dd/T/L/obj", "del /dd/LIB/n9c.l", "copy n9c.l /dd/LIB/n9c.l", "chd /dd/T/L",
              "wcc -C -s -2 hello.c -f=nl_hello -n=hello >hello.cout >>hello.cerr",
              "/dd/T/L/nl_hello >>>-hello.out"]

    def check():
        ok = True
        tmp = os.path.join(WORK, "ncllib")
        os.makedirs(tmp, exist_ok=True)
        for lib in libs:
            objdir, work, fname = NCLLIBS[lib]
            obj = os.path.join(ncl.WORK, work)
            sdir = "cgfx" if lib == "cgfx" else "lib"
            good, bad = 0, []
            for m in orders[lib]:
                out = os.path.join(tmp, f"{lib}_{m}.r")
                if get(f"{dsk},T/L/{objdir}/{m}.r", out) and \
                        rof_equal(open(out, "rb").read(), open(os.path.join(obj, m + ".r"), "rb").read()):
                    good += 1
                else:
                    bad.append(m)
            host = os.path.join(ncl.WORK, "ncl.l" if lib == "ncl" else
                                "nclf.l" if lib == "nclf" else "cgfx.l")
            out = os.path.join(tmp, fname)
            size = os.path.getsize(out) if get(f"{dsk},T/L/{objdir}/{fname}", out) else 0
            same = bool(size) and members(out) == members(host)
            print(f"ncllib: {fname} {good} of {len(orders[lib])} members built on the F256 identical "
                  f"to the host's; {size:,} bytes (host {os.path.getsize(host):,}), "
                  + ("the same members in the same order" if same else "DIFFERENT members or order"))
            for m in bad[:10]:
                err = (os9_text(f"{dsk},T/L/{sdir}/{m}.err") or "").strip()
                print(f"  {m}: " + (err.replace("\n", " | ")[-300:] or "differs"))
            ok = ok and not bad and same
        hello = (os9_text(f"{dsk},T/L/hello.out") or "").strip()
        hok = hello == "Hello world!"
        print("ncllib: hello built with the F256's n9c.l "
              + ("printed Hello world!" if hok else f"FAILED ({hello[:80]!r})"))
        return ok and hok
    return lines, check


def suite_nclutils(dsk):
    """nitros9-c-libs' cgfx/ and utils/ built on the F256 (D99): cgfx's
    members (was --lwasm, wcc -C -s -2 -r) merged in ncl.py's order into
    n9cgfx.l, each compared with the host's; each one-file utility built
    by wcc -C, compared with the host build and run on a line of
    ncl.py's script; ed's and uemacs's files compiled (-r) and compared
    (their links name more files than the shell's line holds)."""
    ncl = put_ncl(dsk)
    ncl.build_lib("ncl")
    order, _ = ncl.build_cgfx()
    single = [n for n in ncl.utils() if n not in ncl.UTIL_DIRS]
    for n in ncl.utils():
        ncl.build_util(n)
    cg = os.path.join(ncl.SRC, "cgfx")
    u = os.path.join(ncl.SRC, "utils")
    for d in ("T/G", "T/G/cgfx", "T/G/obj", "T/G/u") + tuple(f"T/G/{d}" for d in ncl.UTIL_DIRS) \
            + tuple(f"T/G/{d}/obj" for d in ncl.UTIL_DIRS):
        os9("makdir", f"{dsk},{d}", check=False)
    lines = ["chd /dd/T/G/cgfx"]
    for m in order:
        if os.path.exists(os.path.join(cg, m + ".c")):
            put(os.path.join(cg, m + ".c"), f"{dsk},T/G/cgfx/{m}.c", text=True)
            lines.append(f"wcc -C -s -2 -r=/dd/T/G/obj {m}.c >-{m}.out >>-{m}.err")
        else:
            put(os.path.join(cg, m + ".as"), f"{dsk},T/G/cgfx/{m}.as", text=True)
            lines.append(f"was --lwasm {m}.as -o=/dd/T/G/obj/{m}.r >-{m}.out >>-{m}.err")
    lines.append("chd /dd/T/G/obj")
    parts = []
    for i in range(0, len(order), 12):
        parts.append(f"p{len(parts):02d}")
        lines.append("merge " + " ".join(m + ".r" for m in order[i:i + 12]) + f" >-{parts[-1]}")
    lines.append("merge " + " ".join(parts) + " >-n9cgfx.l")
    lines.append("chd /dd/T/G/u")
    for f, t in ncl.UTIL_FILES.items():
        path = os.path.join(WORK, "u_" + f)
        open(path, "w", newline="").write(t)
        put(path, f"{dsk},T/G/u/{f}")
    runs = dict(ncl.util_runs())
    tried = {}
    for n in single:
        put(os.path.join(u, n + ".c"), f"{dsk},T/G/u/{n}.c", text=True)
        lines.append(f"wcc -C -s -2 {n}.c -f=nu_{n} -n={n} >-{n}.cout >>-{n}.cerr")
        cmd = next((c for c in runs if c.split()[0] == n and "edout" not in c), None)
        if cmd:
            tried[n] = cmd
            lines.append(f"/dd/T/G/u/nu_{cmd} >-{n}.run >>-{n}.rerr")
    for d in ncl.UTIL_DIRS:
        lines.append(f"chd /dd/T/G/{d}")
        for f in sorted(os.listdir(os.path.join(u, d))):
            if f.endswith((".c", ".h")):
                put(os.path.join(u, d, f), f"{dsk},T/G/{d}/{f}", text=True)
            if f.endswith(".c"):
                lines.append(f"wcc -C -s -2 -r=obj {f} >-{f[:-2]}.out >>-{f[:-2]}.err")
        # the link: more files than the shell's line holds, so through
        # wcc --args=FILE (D100), in the host's order
        srcs = sorted(f[:-2] for f in os.listdir(os.path.join(u, d)) if f.endswith(".c"))
        path = os.path.join(WORK, f"{d}.args")
        with open(path, "w") as f:
            f.write("\n".join(f"obj/{m}.r" for m in srcs) + "\n")
        put(path, f"{dsk},T/G/{d}/link.args", text=True)
        lines.append(f"wcc -C -s -2 --args=link.args -f=nu_{d} -n={d} >-link.out >>-link.err")
    lines += ["chd /dd/T/G/u", "/dd/T/G/ed/nu_ed <edcmds >-ed.run >>-ed.rerr",
              "/dd/T/G/u/nu_cat edout >-edcat.run"]

    def check():
        tmp = os.path.join(WORK, "nclutils")
        os.makedirs(tmp, exist_ok=True)
        ok = True
        good, bad = 0, []
        for m in order:
            out = os.path.join(tmp, m + ".r")
            if get(f"{dsk},T/G/obj/{m}.r", out) and rof_equal(
                    open(out, "rb").read(), open(os.path.join(ncl.WORK, "cgfx", m + ".r"), "rb").read()):
                good += 1
            else:
                bad.append(m)
        lib = os.path.join(tmp, "n9cgfx.l")
        size = os.path.getsize(lib) if get(f"{dsk},T/G/obj/n9cgfx.l", lib) else 0
        ref = os.path.getsize(os.path.join(ncl.WORK, "cgfx.l"))
        print(f"nclutils: cgfx {good} of {len(order)} members built on the F256 identical "
              f"to the host's; n9cgfx.l {size:,} bytes (host {ref:,})")
        for m in bad[:8]:
            print(f"  {m}: " + ((os9_text(f"{dsk},T/G/cgfx/{m}.err") or "").strip()
                                .replace("\n", " | ")[-300:] or "differs"))
        ok = ok and not bad and size == ref
        good, ran, bad = 0, 0, []
        for n in single:
            out = os.path.join(tmp, n)
            same = get(f"{dsk},T/G/u/nu_{n}", out) and \
                open(out, "rb").read() == open(os.path.join(ncl.WORK, "UCMDS", n), "rb").read()
            right = True
            if n in tried:
                right = ncl.util_judge(os9_text(f"{dsk},T/G/u/{n}.run") or "", runs[tried[n]])
                ran += right
            good += bool(same)
            if not same or not right:
                bad.append(n)
                print(f"  {n}: " + ("identical" if same else "differs from the host build")
                      + ("" if right else ", ran wrong: "
                         + repr((os9_text(f"{dsk},T/G/u/{n}.run") or "")[:120]))
                      + " " + (os9_text(f"{dsk},T/G/u/{n}.cerr") or "").strip()[:300])
        for n, f in (("ed", "ed.run"), ("cat edout", "edcat.run")):
            cmd = next(c for c in runs if c.startswith(n))
            right = ncl.util_judge(os9_text(f"{dsk},T/G/u/{f}") or "", runs[cmd])
            ran += right
            tried[cmd] = cmd
            if not right:
                bad.append(n)
                print(f"  {cmd}: ran wrong: " + repr((os9_text(f"{dsk},T/G/u/{f}") or "")[:120]))
        print(f"nclutils: {good} of {len(single)} utilities built on the F256 identical to "
              f"the host's; {ran} of {len(tried)} run right")
        ok = ok and not bad
        for d in ncl.UTIL_DIRS:
            srcs = sorted(f[:-2] for f in os.listdir(os.path.join(u, d)) if f.endswith(".c"))
            good, bad = 0, []
            for m in srcs:
                out = os.path.join(tmp, f"{d}_{m}.r")
                if get(f"{dsk},T/G/{d}/obj/{m}.r", out) and rof_equal(
                        open(out, "rb").read(),
                        open(os.path.join(ncl.WORK, "u", d, m + ".r"), "rb").read()):
                    good += 1
                else:
                    bad.append(m)
            out = os.path.join(tmp, "nu_" + d)
            linked = get(f"{dsk},T/G/{d}/nu_{d}", out) and \
                open(out, "rb").read() == open(os.path.join(ncl.WORK, "UCMDS", d), "rb").read()
            print(f"nclutils: {d} {good} of {len(srcs)} files compiled on the F256 identical "
                  f"to the host's; linked through wcc --args "
                  + ("identical" if linked else "FAILED or differs: " + (
                      os9_text(f"{dsk},T/G/{d}/link.err") or "").strip()[-300:]))
            ok = ok and linked
            for m in bad[:5]:
                print(f"  {m}.c: " + ((os9_text(f"{dsk},T/G/{d}/{m}.err") or "").strip()
                                      .replace("\n", " | ")[-300:] or "differs"))
            ok = ok and not bad
        return ok
    return lines, check


MAKEDIR = os.path.join(HERE, "native", "make")


def suite_make(dsk):
    """Step 15 (D45): make builds a small C and assembly project with its
    default rules, rebuilds only what changed, and stops at a failing
    step. OS-9 dates are to the minute, so the steps are a minute apart
    (sleep counts ticks, 60 a second)."""
    os9("makdir", f"{dsk},T/M", check=False)
    for f in ("main.c", "util.c", "utilbad.c", "dbl.a", "makefile"):
        put(os.path.join(MAKEDIR, f), f"{dsk},T/M/{f}", text=True)
    # D123: prog is built in /dd/T/M and run by its path; before step 2 a
    # newer prog in /dd/CMDS must not hide it (make looked there first)
    lines = ["chd /dd/T/M",
             "make >m1.out >>m1.err", "/dd/T/M/prog >r1 >>r1.err",
             "sleep 3700", "touch util.c",
             "copy prog /dd/CMDS/prog", "touch /dd/CMDS/prog",
             "make >m2.out >>m2.err", "/dd/T/M/prog >r2 >>r2.err", "del /dd/CMDS/prog",
             # copy keeps the source's date, older than util.r: touch it
             "sleep 3700", "del util.c", "copy utilbad.c util.c", "touch util.c",
             "make >m3.out >>m3.err", "echo after >m3.ok"]

    def check():
        def text(f):
            return (os9_text(f"{dsk},T/M/{f}") or "").strip()
        m1, m2, m3 = text("m1.out"), text("m2.out"), text("m3.out")
        steps = [
            ("first make builds everything",
             all(w in m1 for w in ("main.c", "util.c", "dbl.a", "-f=prog")) and
             text("r1") == "prog: 5 42"),
            ("after touching util.c, make compiles only util.c and relinks"
             " (a newer prog in /dd/CMDS doesn't count)",
             "util.c" in m2 and "main.c" not in m2 and "dbl.a" not in m2 and
             "-f=prog" in m2 and text("r2") == "prog: 5 42"),
            ("a failing compile stops make before the link",
             "util.c" in m3 and "-f=prog" not in m3 and
             "***" in text("m3.err") and text("m3.ok") == "after"),
        ]
        for what, ok in steps:
            print(f"  make: {'ok' if ok else 'FAILED'}: {what}")
        if not all(ok for _, ok in steps):
            for f in ("m1.out", "m1.err", "m2.out", "m2.err", "m3.out", "m3.err", "r1", "r2"):
                print(f"  --- {f}\n  " + text(f).replace("\n", "\n  "))
        good = sum(ok for _, ok in steps)
        print(f"make: {good} of {len(steps)} steps right")
        return good == len(steps)
    return lines, check


def host_cc(name, src):
    """One C program through the host passes, the way wcc runs them natively
    (CMOC's convention, its default since D116: their headers then wcc's,
    wcc68 -m, linked as wcc links)."""
    d = os.path.join(WORK, "cc-host")
    os.makedirs(d, exist_ok=True)
    env = lwdiff.clean_env()
    wcc = os.path.join(DEVSYS, "wcc")

    def run(argv, **kw):
        p = subprocess.run(argv, cwd=d, env=env, capture_output=True, **kw)
        if p.returncode:
            sys.exit(f"host {argv[0]}: {p.stderr.decode(errors='replace')}")
        return p
    pre = run([os.path.join(wcc, "CPP/wcpp"), "-I=" + NCLINCLUDE, "-I=" + RTINCLUDE, src])
    open(os.path.join(d, name + ".i"), "wb").write(pre.stdout)
    run([os.path.join(wcc, "CC09/wcc68"), "-m", name + ".i", f"-o={name}.raw.a"])
    with open(os.path.join(d, name + ".raw.a"), "rb") as fin:
        opt = run([os.path.join(wcc, "COpt/wco68")], stdin=fin)
    open(os.path.join(d, name + ".a"), "wb").write(opt.stdout)
    run([os.path.join(DEVSYS, "was/build/unix/was"), f"-o={name}.r", name + ".a"])
    run([os.path.join(DEVSYS, "wlink/wlink"), f"-o={name}", f"-n={name}",
         os.path.join(RTLIB, "wcstart.r"), name + ".r", f"-l={NCLLIB}", f"-l={NCLLIB}",
         "-l=" + os.path.join(RTLIB, "wcrt.l"), f"-l={NCLLIB}"])
    return os.path.join(d, name)


JOBS = os.path.join(HERE, "out", "l2-jr2", "jobs.json")
GEN = os.path.join(HERE, "out", "l2-jr2", "generated")
# The reference for native lwasm-mode output: the host was, ",pcr" sizing
# included (step 13; until then was/build/nosz, DESIGN.md D21)
REF = os.path.join(DEVSYS, "was/build/unix/was")
ONLY = []
SHARD = [0, 1]                  # this run's index, number of runs


def is_text(path):
    data = open(path, "rb").read()
    return b"\0" not in data


def stage_lw(fmt="os9"):
    """lwdiff's jobs of one format (os9: modules, obj: ROF objects) and, for each, the files it reads, placed as
    (source, [(file, place)]) where place is "S/name" (shared: the name
    is unique), "J/src/name" (the job's own) or "J/name" (reached as
    ../name from the source's directory)."""
    import json
    import collections
    jobs = [j for j in json.load(open(JOBS)) if j["format"] == fmt]
    if ONLY:
        jobs = [j for j in jobs if any(o in j["id"] for o in ONLY)]
    jobs = jobs[SHARD[0]::SHARD[1]]

    def find(name, here, incs):
        for d in [here] + incs + [GEN]:
            q = os.path.normpath(os.path.join(d, name))
            if os.path.isfile(q):
                return q
        return None
    uses = {}
    owners = collections.defaultdict(set)
    for j in jobs:
        seen, stack = {}, [(j["source"], None)]
        while stack:
            path, how = stack.pop()
            if path in seen:
                continue
            seen[path] = how
            for line in open(path, encoding="latin-1"):
                t = line.split()
                if line[:1].isspace() and len(t) >= 2 and \
                        t[0].lower() in ("use", "include", "includebin"):
                    q = find(t[1], os.path.dirname(path), j["includes"])
                    if q:
                        stack.append((q, t[1]))
        uses[j["id"]] = seen
        for path in seen:
            owners[os.path.basename(path)].add(path)
    out = []
    for j in jobs:
        files = []
        for path, how in uses[j["id"]].items():
            name = os.path.basename(path)
            if path == j["source"]:
                place = "J/src/" + name
            elif how and "/" in how:
                # use ../defs/x.d: the same layout around the source
                rel = os.path.normpath(os.path.join("src", how))
                if rel.startswith(".."):
                    sys.exit(f"{j['id']}: can't stage {how}")
                place = "J/" + rel
            elif len(owners[name]) == 1:
                place = "S/" + name
            elif how and how.startswith("../"):
                place = "J/" + name
            else:
                place = "J/src/" + name
            files.append((path, place))
        out.append((j, files))
    return out


def lw_args(j, flag=True):
    """The job's was options. Natively they go in a file read with
    --args= (was file_io.c): the shell takes 200 characters a line, and
    cstart would split a --pragma= list at its commas. flag=False leaves
    out --lwasm, so was decides the mode from the source (D40)."""
    a = (["--lwasm"] if flag else []) + [f"-D{d}" for d in j["defines"]]
    if j["pragmas"]:
        a.append("--pragma=" + ",".join(j["pragmas"]))
    return a


def suite_lw(dsk):
    staged = stage_lw()
    os9("makdir", f"{dsk},T/S", check=False)
    done, lines, work = set(), [], []
    for n, (j, files) in enumerate(staged):
        jd = f"T/J{n}"
        os9("makdir", f"{dsk},{jd}", check=False)
        os9("makdir", f"{dsk},{jd}/src", check=False)
        for path, place in files:
            target = place.replace("J/", jd + "/") if place.startswith("J/") else "T/" + place
            if target in done:
                continue
            done.add(target)
            sub = os.path.dirname(target)
            if sub not in (jd, jd + "/src", "T/S"):
                os9("makdir", f"{dsk},{sub}", check=False)
            put(path, f"{dsk},{target}", text=is_text(path))
        src = os.path.basename(j["source"])
        argfile = os.path.join(WORK, "args.tmp")
        with open(argfile, "w") as f:
            # no --lwasm: native was detects the mode (D40); the host
            # reference below keeps the flag, so both must agree
            f.write("\n".join(lw_args(j, flag=False) + ["-i=/dd/T/S", "-o=M"]) + "\n")
        put(argfile, f"{dsk},{jd}/src/A", text=True)
        lines += [f"chd /dd/{jd}/src", f"was {src} --args=A >L >>E"]
        work.append((n, j, files))
    # the shell reads at most 200 characters of a line; the rest becomes
    # another (broken) command
    longest = max((len(l) for l in lines), default=0)
    if longest > 199:
        sys.exit(f"a startup line is {longest} characters (the shell takes 200)")

    def check():
        bad = 0
        hostroot = os.path.join(WORK, "lwhost")
        for n, j, files in work:
            # the same layout on Linux, assembled by the host was
            jd = os.path.join(hostroot, f"J{n}")
            os.makedirs(os.path.join(jd, "src"), exist_ok=True)
            os.makedirs(os.path.join(hostroot, "S"), exist_ok=True)
            for path, place in files:
                t = os.path.join(jd, place[2:]) if place.startswith("J/") \
                    else os.path.join(hostroot, place)
                os.makedirs(os.path.dirname(t), exist_ok=True)
                shutil.copyfile(path, t)
            ref = os.path.join(jd, "ref")
            argv = [REF, os.path.basename(j["source"])] + lw_args(j) + \
                ["-i=" + os.path.join(hostroot, "S"), "-o=" + ref]
            subprocess.run(argv, cwd=os.path.join(jd, "src"), env=lwdiff.clean_env(),
                           capture_output=True)
            out = os.path.join(WORK, "lw", j["id"])
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/J{n}/src/M", out)
            if ok and os.path.exists(ref) and open(out, "rb").read() == open(ref, "rb").read():
                continue
            bad += 1
            err = (os9_text(f"{dsk},T/J{n}/src/E") or "").strip()
            print(f"  lw {j['id']}: {'differs' if ok else 'no output'} {err[:150]}")
        print(f"lw: {len(work) - bad} of {len(work)} NitrOS9 modules identical to the host was")
        return bad == 0
    return lines, check


IMGDIR = "level1/cmds"


def suite_img(dsk):
    """Phase 9: one directory's commands, without and with a defs image."""
    import json
    staged = [(j, f) for j, f in stage_lw()
              if os.path.dirname(j["source"]).endswith("/" + IMGDIR)]
    # its commonest configuration: one image serves them all
    import collections

    def key(j):
        return json.dumps([j["defines"], j["pragmas"], j["includes"]])
    common = collections.Counter(key(j) for j, _ in staged).most_common(1)[0][0]
    staged = [(j, f) for j, f in staged if key(j) == common]
    placed = {}
    for j, files in staged:
        for path, place in files:
            if placed.setdefault(place, path) != path:
                sys.exit(f"img: {place} would be two files")
    os9("makdir", f"{dsk},T", check=False)
    for d in ("T/S", "T/G", "T/G/src", "T/G/P", "T/G/I"):
        os9("makdir", f"{dsk},{d}", check=False)
    for place, path in placed.items():
        target = "T/G/" + place[2:] if place.startswith("J/") else "T/" + place
        if os.path.dirname(target) not in ("T/S", "T/G", "T/G/src"):
            os9("makdir", f"{dsk},{os.path.dirname(target)}", check=False)
        put(path, f"{dsk},{target}", text=is_text(path))
    argfile = os.path.join(WORK, "args.tmp")
    rounds = ([], [])
    for n, (j, _) in enumerate(staged):
        src = os.path.basename(j["source"])
        for r, (sub, extra) in enumerate((("P", []), ("I", ["--defsimg=/dd/T/G/IMG"]))):
            with open(argfile, "w") as f:
                f.write("\n".join(lw_args(j) + ["-i=/dd/T/S", f"-o=/dd/T/G/{sub}/M{n}"]
                                  + extra) + "\n")
            put(argfile, f"{dsk},T/G/src/{'AB'[r]}{n}", text=True)
            # the shell won't redirect into an existing file (#218)
            rounds[r].append(f"was {src} --args={'AB'[r]}{n} >/dd/T/G/L{sub}{n} >>/dd/T/G/E{sub}{n}")
    lines = ["chd /dd/T/G/src", "date -t >/dd/T/T0"] + rounds[0] + \
            ["date -t >/dd/T/T1"] + rounds[1] + ["date -t >/dd/T/T2"]

    def check():
        import datetime
        hostroot = os.path.join(WORK, "imghost")
        for place, path in placed.items():
            t = os.path.join(hostroot, "G", place[2:]) if place.startswith("J/") \
                else os.path.join(hostroot, place)
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copyfile(path, t)
        bad = skipped = 0
        for n, (j, _) in enumerate(staged):
            ref = os.path.join(hostroot, f"ref{n}")
            subprocess.run([REF, os.path.basename(j["source"])] + lw_args(j) +
                           ["-i=" + os.path.join(hostroot, "S"), "-o=" + ref],
                           cwd=os.path.join(hostroot, "G", "src"), env=lwdiff.clean_env(),
                           capture_output=True)
            want = open(ref, "rb").read() if os.path.exists(ref) else None
            if want is None:
                skipped += 1        # fails on Linux too (minted: struct)
                continue
            for sub in "PI":
                out = os.path.join(WORK, "img", sub, j["id"])
                os.makedirs(os.path.dirname(out), exist_ok=True)
                ok = get(f"{dsk},T/G/{sub}/M{n}", out)
                if not (ok and want is not None and open(out, "rb").read() == want):
                    bad += 1
                    err = (os9_text(f"{dsk},T/G/E{sub}{n}") or "").strip()
                    print(f"  img {j['id']} ({'with' if sub == 'I' else 'without'} image): "
                          f"{'differs' if ok else 'no output'} {err[:150]}")
        if get(f"{dsk},T/G/IMG", os.path.join(WORK, "img", "IMG")):
            print(f"  image: {os.path.getsize(os.path.join(WORK, 'img', 'IMG'))} bytes")
        times = [(os9_text(f"{dsk},T/T{k}") or "").strip() for k in range(3)]
        print(f"  clock: {times}")
        try:
            ts = [datetime.datetime.strptime(t, "%B %d, %Y  %H:%M:%S") for t in times]
            a, b = (ts[1] - ts[0]).total_seconds(), (ts[2] - ts[1]).total_seconds()
            print(f"  emulated time: {a:.0f} s without the image, {b:.0f} s with it "
                  f"({len(staged)} files)")
        except (ValueError, IndexError):
            pass
        total = 2 * (len(staged) - skipped)
        print(f"img: {total - bad} of {total} modules identical to the host was"
              + (f" ({skipped} sources that fail on Linux too left out)" if skipped else ""))
        return bad == 0
    return lines, check


def link_cmds():
    """The build's lwar and lwlink commands (lwdiff re-reads the recipe's
    dry run), with each object named by its job id."""
    import json
    jobs = json.load(open(JOBS))
    byobj = {os.path.normpath(os.path.join(j["cwd"], j["output"])): j["id"] for j in jobs}
    tmp = os.path.join(WORK, "collect")
    os.makedirs(tmp, exist_ok=True)
    lwdiff.collect(lwdiff.DEFAULT_NITROS9, "l2", "jr2", tmp)
    libs, links = [], []
    for c in lwdiff.LINK_CMDS:
        files = [a for a in c["argv"][1:] if not a.startswith("-")]
        objs = [byobj[os.path.normpath(os.path.join(c["cwd"], f))]
                for f in files if f.endswith(".o")]
        if c["tool"] == "lwar":
            libs.append((os.path.basename(files[0])[3:-2], objs))     # libX.a -> X
        else:
            seq = [("lib", a[2:]) if a.startswith("-l") else ("obj", objs.pop(0))
                   for a in c["argv"][1:]
                   if a.startswith("-l") or (not a.startswith("-") and a.endswith(".o"))]
            name = next(a[2:] for a in c["argv"] if a.startswith("-o"))
            links.append((name, seq))
    return libs, links


def suite_obj(dsk):
    """Phase 10: the object-format sources (lib/, the .as programs)
    assembled natively, the three libraries built from them with merge,
    and the build's 13 programs linked natively with wlink --lwlink. The
    reference is the same chain on Linux with the host was and wlink."""
    staged = stage_lw("obj")
    libs, links = link_cmds()
    consts = [j["id"] for j, _ in staged if lwdiff.is_constants_object(j)]
    staged.sort(key=lambda jf: jf[0]["id"] not in consts)   # constants first
    for d in ("T/S", "T/O", "T/K"):
        os9("makdir", f"{dsk},{d}", check=False)
    done, lines, work = set(), [], []
    for n, (j, files) in enumerate(staged):
        jd = f"T/J{n}"
        os9("makdir", f"{dsk},{jd}", check=False)
        os9("makdir", f"{dsk},{jd}/src", check=False)
        for path, place in files:
            target = place.replace("J/", jd + "/") if place.startswith("J/") else "T/" + place
            if target in done:
                continue
            done.add(target)
            sub = os.path.dirname(target)
            if sub not in (jd, jd + "/src", "T/S"):
                os9("makdir", f"{dsk},{sub}", check=False)
            put(path, f"{dsk},{target}", text=is_text(path))
        defs = [] if j["id"] in consts else [f"--defs=/dd/T/O/{c}" for c in consts]
        argfile = os.path.join(WORK, "args.tmp")
        with open(argfile, "w") as f:
            f.write("\n".join(lw_args(j) + defs + ["-i=/dd/T/S", f"-o=/dd/T/O/{j['id']}"]) + "\n")
        put(argfile, f"{dsk},{jd}/src/A", text=True)
        lines += [f"chd /dd/{jd}/src", f"was {os.path.basename(j['source'])} --args=A >L >>E"]
        work.append((n, j, files))
    # a library is its members one after another: merge them in groups
    # that fit the shell's line, then merge the groups
    lines.append("chd /dd/T/O")
    for lib, members in libs:
        parts = []
        for i in range(0, len(members), 12):
            parts.append(f"{lib}.{len(parts)}")
            lines.append(f"merge {' '.join(members[i:i + 12])} >{parts[-1]}")
        lines.append(f"merge {' '.join(parts)} >{lib}.l")
    lines.append("chd /dd/T/K")
    for name, seq in links:
        args = " ".join(f"-l=/dd/T/O/{v}.l" if k == "lib" else f"/dd/T/O/{v}" for k, v in seq)
        lines.append(f"wlink --lwlink {args} -o=/dd/T/K/{name} -n={name} >>{name}.e")
    longest = max(len(l) for l in lines)
    if longest > 199:
        sys.exit(f"a startup line is {longest} characters (the shell takes 200)")

    def check():
        host = os.path.join(WORK, "objhost")
        hostobj = os.path.join(host, "O")
        os.makedirs(hostobj, exist_ok=True)
        os.makedirs(os.path.join(host, "S"), exist_ok=True)
        bad = 0
        nat = os.path.join(WORK, "obj")
        os.makedirs(nat, exist_ok=True)
        for n, j, files in work:
            jd = os.path.join(host, f"J{n}")
            os.makedirs(os.path.join(jd, "src"), exist_ok=True)
            for path, place in files:
                t = os.path.join(jd, place[2:]) if place.startswith("J/") \
                    else os.path.join(host, place)
                os.makedirs(os.path.dirname(t), exist_ok=True)
                shutil.copyfile(path, t)
            ref = os.path.join(hostobj, j["id"])
            defs = [] if j["id"] in consts else \
                ["--defs=" + os.path.join(hostobj, c) for c in consts]
            subprocess.run([REF, os.path.basename(j["source"])] + lw_args(j) + defs +
                           ["-i=" + os.path.join(host, "S"), "-o=" + ref],
                           cwd=os.path.join(jd, "src"), env=lwdiff.clean_env(),
                           capture_output=True)
            out = os.path.join(nat, j["id"])
            ok = get(f"{dsk},T/O/{j['id']}", out)
            if ok and os.path.exists(ref):
                a, b = open(out, "rb").read(), open(ref, "rb").read()
                if rof_equal(a, b):
                    continue
                if only_dtb(a[12:], b[12:]):
                    print(f"  obj {j['id']}: identical except the assembly date (dtb)")
                    continue
            bad += 1
            err = (os9_text(f"{dsk},T/J{n}/src/E") or "").strip()
            print(f"  obj {j['id']}: {'differs' if ok else 'no output'} {err[:150]}")
        print(f"obj: {len(work) - bad} of {len(work)} objects identical to the host was")
        # libraries: the native merge must equal the native members joined
        badlib = 0
        for lib, members in libs:
            out = os.path.join(nat, lib + ".l")
            ok = get(f"{dsk},T/O/{lib}.l", out)
            want = b"".join(open(os.path.join(nat, m), "rb").read()
                            for m in members if os.path.exists(os.path.join(nat, m)))
            with open(os.path.join(hostobj, lib + ".l"), "wb") as f:
                for m in members:
                    if os.path.exists(os.path.join(hostobj, m)):
                        f.write(open(os.path.join(hostobj, m), "rb").read())
            if not (ok and open(out, "rb").read() == want):
                badlib += 1
                print(f"  lib {lib}: {'differs from its members' if ok else 'no output'}")
        print(f"lib: {len(libs) - badlib} of {len(libs)} libraries built")
        badlink = 0
        hostk = os.path.join(host, "K")
        os.makedirs(hostk, exist_ok=True)
        for name, seq in links:
            ref = os.path.join(hostk, name)
            if os.path.exists(ref):
                os.remove(ref)
            subprocess.run([lwdiff.DEFAULT_LLINK, "--lwlink"] +
                           [("-l=" + os.path.join(hostobj, v + ".l")) if k == "lib"
                            else os.path.join(hostobj, v) for k, v in seq] +
                           ["-o=" + name, "-n=" + name],
                           cwd=hostk, env=lwdiff.clean_env(), capture_output=True)
            out = os.path.join(nat, "K." + name)
            ok = get(f"{dsk},T/K/{name}", out)
            if ok and os.path.exists(ref):
                a, b = open(out, "rb").read(), open(ref, "rb").read()
                if a == b:
                    continue
                if only_dtb(a, b, crc=3):
                    print(f"  link {name}: identical except the assembly date (dtb) and CRC")
                    continue
            badlink += 1
            err = (os9_text(f"{dsk},T/K/{name}.e") or "").strip()
            print(f"  link {name}: {'differs' if ok else 'no output'} {err[:150]}")
        print(f"link: {len(links) - badlink} of {len(links)} programs identical to host wlink")
        return bad == 0 and badlib == 0 and badlink == 0
    return lines, check


def native_var(name):
    """A variable of native/GNUmakefile, as a list of words."""
    p = subprocess.run(["make", "-s", "-f", "GNUmakefile", "--eval",
                        f"pv:\n\t@echo $({name})", "pv"], cwd=NATIVE,
                       capture_output=True, text=True)
    return p.stdout.split()


NCLINCLUDE = os.path.join(DEVSYS, "corpus", "nitros9-c-libs", "include")
NCLLIB = os.path.join(DEVSYS, "ncl", "lib", "n9c.l")     # make's (D106)


def put_tool_libs(dsk, headers=True):
    """What a CMOC-convention tool (D107) is built with on the F256: make's
    ncl/lib/n9c.l (D106) as /dd/LIB/n9c.l (D113), our wcstart.r and wcrt.l,
    and (headers) the pinned nitros9-c-libs headers in /dd/DEFS/n9c for
    wcc -C. Unlike put_ncl, no ncl.py build: nothing in its work directory,
    which another suite may be using at the same time."""
    put(NCLLIB, f"{dsk},LIB/n9c.l")
    for f in ("wcstart.r", "wcrt.l"):
        put(os.path.join(RTLIB, f), f"{dsk},LIB/{f}")
    if headers:
        for root, dirs, files in os.walk(NCLINCLUDE):
            rel = os.path.relpath(root, NCLINCLUDE)
            target = "DEFS/n9c" if rel == "." else "DEFS/n9c/" + rel
            os9("makdir", f"{dsk},{target}", check=False)
            for f in files:
                put(os.path.join(root, f), f"{dsk},{target}/{f}", text=True)
        put_rt_include(dsk)


def host_ref(tool, o, defs, cc, srcdir=None):
    """One C file of a devsys tool through the host passes as native wcc -k
    runs them (our tools are K&R C, built with wcpp -U__STDC__ and wcc68
    -k, D82): the .r, in WORK/ref/TOOL. srcdir: the sources (default
    DEVSYS/TOOL). CMOC's convention, as every tool since D112: their
    headers and wcc68 -m (D107).
    (Until D51 the F256's wco68 held 300 instructions and
    the host's the whole file, so this ran wco68 -i300.)"""
    d = os.path.join(WORK, "ref", tool)
    os.makedirs(d, exist_ok=True)
    src = os.path.join(srcdir or os.path.join(DEVSYS, tool), o + ".c")
    env = lwdiff.clean_env()
    wcc = os.path.join(DEVSYS, "wcc")
    pre = subprocess.run([os.path.join(wcc, "CPP/wcpp"), "-U__STDC__"] + defs +
                         ["-I=" + os.path.dirname(src), "-I=" + NCLINCLUDE,
                          src],
                         cwd=d, env=env, capture_output=True).stdout
    open(os.path.join(d, o + ".i"), "wb").write(pre)
    subprocess.run([os.path.join(wcc, "CC09/wcc68"), "-k"] + cc + ["-m"]
                   + [o + ".i", f"-o={o}.raw.a"],
                   cwd=d, env=env, capture_output=True)
    with open(os.path.join(d, o + ".raw.a"), "rb") as fin, \
            open(os.path.join(d, o + ".a"), "wb") as fout:
        subprocess.run([os.path.join(wcc, "COpt/wco68"), "-2"], stdin=fin,
                       stdout=fout, env=env)
    subprocess.run([os.path.join(DEVSYS, "was/build/unix/was"), f"-o={o}.r", o + ".a"],
                   cwd=d, env=env, capture_output=True)
    return os.path.join(d, o + ".r")


def self_flags(tool, o):
    """A source's defines and wcc68 flags, as native/GNUmakefile has them."""
    defs = native_var(f"{tool}_DEFS")
    cc = native_var(f"{tool}_CC")
    if o in native_var(f"{tool}_NOCHECK") and "-s" not in cc:
        cc = cc + ["-s"]
    return defs, cc


def tool_pre(tool):
    """Objects native/GNUmakefile links before the libraries (TOOL_PRE,
    D128: was's pfldummy.r)."""
    return [p.replace("$(DEVSYS)", DEVSYS) for p in native_var(f"{tool}_PRE")]


def host_link(tool, rels, out):
    """The host wlink's module from the given objects, linked as
    native/GNUmakefile links TOOL."""
    mem = native_var(f"{tool}_MEM")
    start = os.path.join(RTLIB, "wcstart.r")      # as wcc links (D107)
    libs = [f"-l={NCLLIB}", f"-l={NCLLIB}", f"-l={RTLIB}/wcrt.l", f"-l={NCLLIB}"]
    p = subprocess.run([os.path.join(DEVSYS, "wlink/wlink"), f"-o={out}", f"-n={tool}"]
                       + ([f"-M={mem[0]}"] if mem else [])
                       + [start] + rels + tool_pre(tool) + libs,
                       env=lwdiff.clean_env(), capture_output=True)
    return p.returncode == 0 and os.path.exists(out)


def suite_self(dsk):
    """Step 17, self-hosting: every devsys tool (--only TOOL for some) built
    on the F256 by make with the native tools: wcc compiles each source,
    the native wlink links the module. (Until step 20 was, wlink and wcc
    needed header images, D50: wcc68's symbols are banked now.) Each object must equal the host passes'
    (host_ref), each module the host wlink's link of those objects, and
    the cross-built one (native/bin): the F256 builds its own tools
    byte for byte (step 17's goal; D51 made wco68 hold the whole file
    natively, as on Linux)."""
    tools = [t for t in TOOLS if not ONLY or t in ONLY]
    os9("makdir", f"{dsk},T/S", check=False)
    put_tool_libs(dsk)                  # wcc's headers and libraries
    lines = []
    for tool in tools:
        src = native_var(f"{tool}_DIR")[0]
        objs = native_var(f"{tool}_OBJS")
        mem = native_var(f"{tool}_MEM")
        d = f"T/S/{tool}"
        os9("makdir", f"{dsk},{d}", check=False)
        for f in os.listdir(src):
            if f.endswith((".c", ".h")):
                put(os.path.join(src, f), f"{dsk},{d}/{f}", text=True)
        pre = []
        for p in tool_pre(tool):            # pfldummy.r (D128), after the objects
            put(p, f"{dsk},{d}/{os.path.basename(p)}")
            pre.append(os.path.basename(p))
        mk = [f"* native.py's self suite: {tool} built on the F256", ""]
        mk += [f"{tool}.mod: {' '.join(o + '.r' for o in objs)}",
               "    wlink /dd/LIB/wcstart.r -z=objs -l=/dd/LIB/n9c.l -l=/dd/LIB/n9c.l "
               "-l=/dd/LIB/wcrt.l -l=/dd/LIB/n9c.l "
               + f"-o=/dd/{d}/{tool}.mod -n={tool}" + (f" -M={mem[0]}" if mem else "")
               + f" -m >{tool}.map", ""]
        for o in objs:
            defs, cc = self_flags(tool, o)
            mk += [f"{o}.r: {o}.c",
                   f"    wcc -2 -k {' '.join('-d' + x[2:] for x in defs)} {' '.join(cc)} "
                   f"-r {o}.c", ""]
        mkf = os.path.join(WORK, "self.makefile")
        open(mkf, "w").write("\n".join(mk))
        put(mkf, f"{dsk},{d}/makefile", text=True)
        lst = os.path.join(WORK, "self.objs")
        open(lst, "w").write("".join(o + ".r\n" for o in objs) + "".join(p + "\n" for p in pre))
        put(lst, f"{dsk},{d}/objs", text=True)
        lines += [f"chd /dd/{d}", "date -t >t0", "make >make.out >>make.err", "date -t >t1"]

    def check():
        import datetime
        ok_all = True
        for tool in tools:
            d = f"T/S/{tool}"
            src = native_var(f"{tool}_DIR")[0]
            objs = native_var(f"{tool}_OBJS")
            err = (os9_text(f"{dsk},{d}/make.err") or "").strip()
            good, refs = 0, []
            for o in objs:
                out = os.path.join(WORK, "self", tool, o + ".r")
                os.makedirs(os.path.dirname(out), exist_ok=True)
                ok = get(f"{dsk},{d}/{o}.r", out)
                defs, cc = self_flags(tool, o)
                ref = host_ref("self/" + tool, o, defs, cc, src)
                refs.append(ref)
                same = ok and rof_equal(open(out, "rb").read(), open(ref, "rb").read())
                if not same:
                    print(f"  {tool} {o}: {'DIFFERS' if ok else 'NO OUTPUT'}")
                good += same
            mod = os.path.join(WORK, "self", tool, tool + ".mod")
            got = get(f"{dsk},{d}/{tool}.mod", mod)
            ref = os.path.join(WORK, "ref", "self", tool, tool + ".mod")
            linked = host_link(tool, refs, ref)
            same = got and linked and open(mod, "rb").read() == open(ref, "rb").read()
            cross = got and open(mod, "rb").read() == open(os.path.join(NATIVE, "bin", tool), "rb").read()
            t = None
            try:
                ts = [datetime.datetime.strptime((os9_text(f"{dsk},{d}/t{i}") or "").strip(),
                                                 "%B %d, %Y  %H:%M:%S") for i in (0, 1)]
                t = (ts[1] - ts[0]).total_seconds()
            except ValueError:
                pass
            print(f"self {tool}: {good} of {len(objs)} objects identical; module "
                  + (f"{os.path.getsize(mod)} bytes, " if got else "")
                  + ("identical to the host link" if same else "DIFFERS from the host link"
                     if got else "NOT BUILT")
                  + (f"; {'equal to' if cross else 'not equal to'} native/bin" if got else "")
                  + (f"; {t:.0f} s emulated" if t is not None else ""))
            if good != len(objs) or not same or not cross:
                print("  --- make.err\n  " + err[-2500:].replace("\n", "\n  "))
                ok_all = False
        return ok_all
    return lines, check


# Step 23: jfed's own F256 programs (~/projects/f256/jfed, outside devsys;
# a program whose source is missing is skipped). C: name, source, wcc
# options; built by native wcc, compared with the host passes.
JFED = os.path.expanduser("~/projects/f256/jfed")
PROG_C = [("te", "te/te/te.c", "-m=2k"),
          ("dev", "dev-cc/dev.c", "-m=2k"),
          ("tepipes", "te-pipes/te.c", "-m=2k"),
          ("forktest", "te-pipes/forktest.c", ""),
          ("as09", "as09/as09_main.c", ""),
          ("optkeyc", "OptKeyTest/optkeytest.c", ""),
          ("keytest", "textedit/keytest.c", ""),
          ("tedm", "textedit/texteditMv2046.c", "-m=2k")]
# Assembly: name, source, defs (a NitrOS9 tree, or None: the source's own
# directory has them); built by native was, compared with the host was
# (and lwasm, by lwdiff's rules, on the host)
N9MAIN = os.path.expanduser("~/projects/wild/main/nitros9")
N9TEXT = os.path.expanduser("~/projects/wild/newtextclutaddr/nitros9")   # SS.MTXTBLK
PROG_ASM = [("testp1", "PipeExample/testp1.asm", N9MAIN),
            ("testp2", "PipeExample/testp2.asm", N9MAIN),
            ("memtext", "memtext/memtexttest.asm", N9TEXT),
            ("optkeya", "OptKeyTest/optkeytest.asm", None)]
PROG_PRAGMAS = "pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax"


def host_prog_c(name, src, opts):
    """A C program through the host passes as wcc runs them (CMOC's
    convention, wcc's default since D116), from a copy named NAME.c
    (wcc68 names the psect after the file)."""
    d = os.path.join(WORK, "progs-host")
    os.makedirs(d, exist_ok=True)
    shutil.copy(src, os.path.join(d, name + ".c"))
    env = lwdiff.clean_env()
    wcc = os.path.join(DEVSYS, "wcc")

    def run(argv, **kw):
        p = subprocess.run(argv, cwd=d, env=env, capture_output=True, **kw)
        if p.returncode:
            sys.exit(f"host {argv[0]} ({name}): {p.stderr.decode(errors='replace')[-500:]}")
        return p
    pre = run([os.path.join(wcc, "CPP/wcpp"), "-I=" + os.path.dirname(src),
               "-I=" + NCLINCLUDE, "-I=" + RTINCLUDE, name + ".c"])
    open(os.path.join(d, name + ".i"), "wb").write(pre.stdout)
    run([os.path.join(wcc, "CC09/wcc68"), "-m", name + ".i", f"-o={name}.raw.a"])
    with open(os.path.join(d, name + ".raw.a"), "rb") as fin:
        opt = run([os.path.join(wcc, "COpt/wco68")], stdin=fin)
    open(os.path.join(d, name + ".a"), "wb").write(opt.stdout)
    run([REF, f"-o={name}.r", name + ".a"])
    mem = [o.replace("-m=", "-M=") for o in opts.split() if o.startswith("-m=")]
    run([os.path.join(DEVSYS, "wlink/wlink"), f"-o={name}"] + mem +
        [os.path.join(RTLIB, "wcstart.r"), name + ".r", f"-l={NCLLIB}", f"-l={NCLLIB}",
         "-l=" + os.path.join(RTLIB, "wcrt.l"), f"-l={NCLLIB}"])
    return os.path.join(d, name)


def prog_asm_args(defs, srcdir, root):
    """was options for one assembly program: the include path is the
    source's directory, then the tree's defs and level2/wildbits (where
    defsfile is), each under root (a host or an OS-9 path)."""
    inc = ["-I=" + root("src", srcdir)]
    if defs:
        inc += ["-I=" + root("defs", os.path.join(defs, "defs")),
                "-I=" + root("wb", os.path.join(defs, "level2/wildbits"))]
    return ["--lwasm", "--pragma=" + PROG_PRAGMAS] + inc + ["-Dwildbits=1"]


def suite_progs(dsk):
    """Step 23: jfed's programs built on the F256 (wcc for C, was for
    assembly), each compared with the same build by the host tools.
    Times come from date -t around each build."""
    os9("makdir", f"{dsk},T/P", check=False)
    lines, cprogs, aprogs = ["chd /dd/T/P"], [], []

    def stamp(name, i):
        return f"date -t >{name}.t{i}"
    for name, rel, opts in PROG_C:
        src = os.path.join(JFED, rel)
        if not os.path.exists(src) or (ONLY and not any(o in name for o in ONLY)):
            continue
        put(src, f"{dsk},T/P/{name}.c", text=True)
        lines += [stamp(name, 0), f"wcc {name}.c {opts} -f=/dd/T/P/{name} >{name}.out >>{name}.err",
                  stamp(name, 1)]
        cprogs.append((name, src, opts))
    staged, dirmap = set(), {}     # each directory once, as T/P/D/<n>
    for name, rel, defs in PROG_ASM:
        src = os.path.join(JFED, rel)
        if not os.path.exists(src) or (ONLY and not any(o in name for o in ONLY)):
            continue
        srcdir = os.path.dirname(src)

        def native_root(kind, path):
            return dirmap.setdefault(path, f"/dd/T/P/D/{len(dirmap)}")
        args = prog_asm_args(defs, srcdir, native_root)
        for path, where in dirmap.items():
            if path in staged:
                continue
            os9("makdir", f"{dsk},T/P/D", check=False)
            os9("makdir", f"{dsk},{where[4:]}", check=False)
            names = [f for f in os.listdir(path) if f.endswith(".d") or f == "defsfile"]
            for f in names:
                put(os.path.join(path, f), f"{dsk},{where[4:]}/{f}", text=True)
            staged.add(path)
        put(src, f"{dsk},T/P/{name}.asm", text=True)
        opt = os.path.join(WORK, name + ".opt")
        open(opt, "w").write("\n".join(args + [f"-o=/dd/T/P/{name}"]) + "\n")
        put(opt, f"{dsk},T/P/{name}.opt", text=True)
        lines += [stamp(name, 0), f"was {name}.asm --args={name}.opt >{name}.out >>{name}.err",
                  stamp(name, 1)]
        aprogs.append((name, src, defs))

    def elapsed(name):
        import datetime
        try:
            ts = [datetime.datetime.strptime((os9_text(f"{dsk},T/P/{name}.t{i}") or "").strip(),
                                             "%B %d, %Y  %H:%M:%S") for i in (0, 1)]
            return f"{(ts[1] - ts[0]).total_seconds():.0f} s"
        except ValueError:
            return "? s"

    def check():
        good = 0
        for name, src, opts in cprogs:
            ref = host_prog_c(name, src, opts)
            out = os.path.join(WORK, "progs", name)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/P/{name}", out)
            same = ok and open(out, "rb").read() == open(ref, "rb").read()
            print(f"  {name}: {os.path.getsize(out) if ok else 0} bytes, "
                  f"{'identical to the host passes' if same else 'DIFFERS' if ok else 'NOT BUILT'}, "
                  f"{elapsed(name)}")
            if not same:
                print("    " + (os9_text(f"{dsk},T/P/{name}.err") or "").strip()[-600:]
                      .replace("\n", "\n    "))
            good += same
        for name, src, defs in aprogs:
            d = os.path.join(WORK, "progs-host")
            os.makedirs(d, exist_ok=True)
            args = prog_asm_args(defs, os.path.dirname(src), lambda kind, path: path)
            ref = os.path.join(d, name)
            p = subprocess.run([REF] + args + [f"-o={ref}", src], cwd=d, env=lwdiff.clean_env(),
                               capture_output=True)
            out = os.path.join(WORK, "progs", name)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ok = get(f"{dsk},T/P/{name}", out)
            same = ok and p.returncode == 0 and open(out, "rb").read() == open(ref, "rb").read()
            print(f"  {name}: {os.path.getsize(out) if ok else 0} bytes, "
                  f"{'identical to the host was' if same else 'DIFFERS' if ok else 'NOT BUILT'}, "
                  f"{elapsed(name)}")
            if not same:
                print("    " + (os9_text(f"{dsk},T/P/{name}.out") or "").strip()[-600:]
                      .replace("\n", "\n    "))
            good += same
        n = len(cprogs) + len(aprogs)
        print(f"progs: {good} of {n} programs built on the F256 identical to the host tools")
        return good == n
    return lines, check


# D69: tools padded (harness/padmod.py) so their module ends below $E000
# and leaves slot 7 free, so the first F$MapBlk window is at $E000, where
# a block is RAM only to $FCFF. wco68 and wlink must give the same output;
# was is padded past 48,385 bytes to get there, wcc68's passes (step 34)
# to their next such size, and
# then their module and data may fill all 8 slots, so F$Fork may refuse them
# (D25): the suite reports what the kernel does.
TOPWIN = [("wco68", 24200), ("wlink", 24200)]
# wcc68p2 (27K) gets the next size that frees slot 7, not 48,600: padded
# that far, pass 2's one data block ran out of memory. wcc68p1 (41,464
# bytes since D90) has outgrown 40,193-40,960, so it goes to 48,600 as was
TOPBIG = [("was", 48600), ("wcc68p1", 48600), ("wcc68p2", 32700)]


def suite_topwin(dsk):
    """D69: te built with wco68 and wlink padded into CMDS (every window
    starts at $E000), and was and wcc68p1/p2 padded, run from /dd/T/W/X beside
    the usual ones. Run it on its own: the padded tools replace CMDS's."""
    import padmod
    pads = os.path.join(WORK, "topwin")
    os.makedirs(pads, exist_ok=True)
    for d in ("T/W", "T/W/X"):
        os9("makdir", f"{dsk},{d}", check=False)

    def padded(tool, size, dst):
        out = os.path.join(pads, tool)
        with open(os.path.join(NATIVE, "bin", tool), "rb") as f:
            data = padmod.pad(f.read(), size)
        open(out, "wb").write(data)
        os9("del", dst, check=False)
        put(out, dst)
        os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", dst)
    for tool, size in TOPWIN:
        padded(tool, size, f"{dsk},CMDS/{tool}")
    for tool, size in TOPBIG:
        padded(tool, size, f"{dsk},T/W/X/{tool}")
    src = os.path.join(JFED, "te/te/te.c")
    put(src, f"{dsk},T/W/te.c", text=True)
    # te preprocessed and compiled on the host, for was and wcc68p1/p2 alone
    host = os.path.join(pads, "host")
    os.makedirs(host, exist_ok=True)
    env = lwdiff.clean_env()
    pre = subprocess.run([os.path.join(DEVSYS, "wcc/CPP/wcpp"), "-I=" + os.path.dirname(src),
                          "-I=" + NCLINCLUDE, "-I=" + RTINCLUDE, src],
                         env=env, capture_output=True, check=True).stdout
    open(os.path.join(host, "te.i"), "wb").write(pre)
    subprocess.run([os.path.join(DEVSYS, "wcc/CC09/wcc68"), "-m", "te.i", "-o=te.raw.a"],
                   cwd=host, env=env, capture_output=True, check=True)
    with open(os.path.join(host, "te.raw.a"), "rb") as fin:
        opt = subprocess.run([os.path.join(DEVSYS, "wcc/COpt/wco68")], stdin=fin,
                             env=env, capture_output=True, check=True).stdout
    open(os.path.join(host, "te.a"), "wb").write(opt)
    put(os.path.join(host, "te.i"), f"{dsk},T/W/te.i", text=True)
    put(os.path.join(host, "te.a"), f"{dsk},T/W/te.a", text=True)
    lines = ["chd /dd/T/W",
             "was -o=ref.r te.a >lr.out >>lr.err",
             "/dd/T/W/X/was -o=big.r te.a >lb.out >>lb.err",
             "wcc68p1 -m te.i -o=ref.w >dr.out >>dr.err",
             "wcc68p2 ref.w -o=ref.a >dr2.out >>dr2.err",
             "/dd/T/W/X/wcc68p1 -m te.i -o=big.w >db.out >>db.err",
             "/dd/T/W/X/wcc68p2 big.w -o=big.a >db2.out >>db2.err",
             "wcc te.c -m=2k -f=/dd/T/W/te >te.out >>te.err",
             "echo topwin done >w.ok"]

    def padsize(tool):
        names = ["wcc68p1", "wcc68p2"] if tool == "wcc68p1/p2" else [tool]
        return " and ".join(f"{dict(TOPBIG)[t]:,}" for t in names)

    def check():
        r = os.path.join(pads, "res")
        os.makedirs(r, exist_ok=True)

        def fetch(name):
            p = os.path.join(r, name)
            return open(p, "rb").read() if get(f"{dsk},T/W/{name}", p) else None

        def err(name):
            return (os9_text(f"{dsk},T/W/{name}") or "").strip().replace("\n", " ")[:200]
        good = True
        ref = host_prog_c("te", src, "-m=2k")
        te = fetch("te")
        ok = te is not None and te == open(ref, "rb").read()
        good &= ok
        print(f"  te with wco68 and wlink padded ({TOPWIN[0][1]:,} bytes, windows from $E000): "
              + ("identical to the host build" if ok else "DIFFERS or missing: " + err("te.err")))
        for tool, ext, rname in (("was", "r", "lb.err"), ("wcc68p1/p2", "a", "db.err db2.err")):
            a, b = fetch("big." + ext), fetch("ref." + ext)
            if a is None:
                print(f"  {tool} padded to {padsize(tool)} bytes: didn't run ({' '.join(err(x) for x in rname.split()).strip() or 'no output'})")
            else:
                same = b is not None and (rof_equal(a, b) if ext == "r" else a == b)
                good &= same
                print(f"  {tool} padded to {padsize(tool)} bytes: ran, output "
                      + ("identical to the usual one" if same else "DIFFERS"))
        good &= fetch("w.ok") is not None
        print(f"topwin: {'all good' if good else 'FAILED'}")
        return good
    return lines, check


SUITES = {"was": suite_las, "las": suite_las, "link": suite_link, "cc": suite_cc, "make": suite_make,
          "progs": suite_progs, "ncl": suite_ncl, "ncllib": suite_ncllib,
          "nclutils": suite_nclutils,
          "self": suite_self, "lw": suite_lw,
          "obj": suite_obj, "img": suite_img, "topwin": suite_topwin}
DEFAULT = ["was", "link", "cc", "make"]


# ------------------------------------------------------------------ MAME

LUA = """
frames = 0
done = false
sub = emu.add_machine_frame_notifier(function()
  frames = frames + 1
  if frames %% 600 == 0 and not done then
    local p = io.popen('%(os9)s dir "%(dsk)s,T" 2>/dev/null')
    local s = p:read("*a")
    p:close()
    if s:find("%(marker)s") then
      done = true
      manager.machine.video:snapshot()
      print("native.py: marker found at frame " .. frames)
      manager.machine:exit()
    end
  end
end)
"""


def run_mame(dsk, seconds):
    lua = os.path.join(WORK, "drive.lua")
    with open(lua, "w") as f:
        f.write(LUA % {"os9": OS9, "dsk": dsk, "marker": MARKER})
    snap = os.path.join(WORK, "snap")
    shutil.rmtree(snap, ignore_errors=True)
    argv = [MAME, "wbjr2", "-bios", "turbo", "-hard", dsk, "-skip_gameinfo",
            "-video", "none", "-sound", "none", "-nothrottle",
            # headless: -video none alone still opens an SDL window that
            # takes the keyboard and mouse, and keys typed on the host would
            # reach the machine; the Lua script drives its ports directly
            "-keyboardprovider", "none", "-mouseprovider", "none",
            "-joystickprovider", "none", "-lightgunprovider", "none",
            "-autoboot_script", lua, "-snapshot_directory", snap,
            "-seconds_to_run", str(seconds)]
    env = lwdiff.clean_env()
    env.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    t0 = time.time()
    p = subprocess.run(argv, cwd=WORK, env=env, capture_output=True)
    log = p.stdout.decode("latin-1") + p.stderr.decode("latin-1")
    open(os.path.join(WORK, "mame.log"), "w").write(log)
    found = "marker found" in log
    print(f"MAME: {time.time() - t0:.0f} s wall, "
          f"{'finished' if found else 'NO MARKER (timed out or crashed)'}")
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("suites", nargs="*", help="was, link, cc (default: all)")
    ap.add_argument("--image", default=IMAGE, help="Jr2 disk image to copy")
    ap.add_argument("--seconds", type=int, default=7200,
                    help="emulated seconds before giving up")
    ap.add_argument("--keep", action="store_true", help="keep the test image")
    ap.add_argument("--only", action="append", default=[],
                    help="lw suite: only jobs whose id contains this (repeatable)")
    ap.add_argument("--shard", default="0/1", help="lw suite: K/N, every Nth job from K")
    ap.add_argument("--work", help="work directory (default harness/out/native)")
    ap.add_argument("--no-build", action="store_true",
                    help="don't run make in native/ (parallel shards)")
    args = ap.parse_args()
    ONLY[:] = args.only
    k, n = (int(x) for x in args.shard.split("/"))
    if not 0 <= k < n:
        sys.exit("--shard K/N needs 0 <= K < N")
    SHARD[:] = [k, n]
    if args.work:
        global WORK
        WORK = os.path.abspath(args.work)
    suites = args.suites or DEFAULT
    for s in suites:
        if s not in SUITES:
            sys.exit(f"unknown suite {s}: choose from {', '.join(SUITES)}")

    if not args.no_build and \
            subprocess.run(["make", "-s", "-f", "GNUmakefile"], cwd=NATIVE).returncode:
        sys.exit("native build failed")
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    dsk = os.path.join(WORK, "test.dsk")
    make_image(args.image, dsk)

    lines, checks = ["-x"], []        # -x: keep going after an error
    for s in suites:
        l, c = SUITES[s](dsk)
        lines += l
        checks.append(c)
    lines.append(f"echo done >/dd/T/{MARKER}")
    startup = os.path.join(WORK, "startup")
    with open(startup, "w") as f:
        f.write("\n".join(lines) + "\n")
    put(startup, f"{dsk},startup", text=True)

    finished = run_mame(dsk, args.seconds)
    results = [c() for c in checks]
    if not args.keep:
        os.remove(dsk)
    sys.exit(0 if finished and all(results) else 1)


if __name__ == "__main__":
    main()
