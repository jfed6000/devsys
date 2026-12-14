#!/usr/bin/env python3
"""ncl - nitros9-c-libs as it is, with devsys's tools (step 34 stage 5, D90).

Stage 5's proof: wcc programs built against nitros9-c-libs, unmodified.
The library is written for CMOC's calling convention, so its C and the
programs are compiled in wcc's CMOC mode (wcc68 -m: C names with a '_',
a long result through a hidden pointer, const objects in the code); our
startup and the helpers it lacks are wcc's runtime, wcstart.r and wcrt.l
(wcc/rt, D115).

  python3 harness/ncl.py                # build lib/ and every unittest/,
                                        # run each in the 6809 model
  python3 harness/ncl.py --only longtest [--show]
  python3 harness/ncl.py --build-only   # what native.py's ncl suite uses
  python3 harness/ncl.py --utils [--mame]   # their utils/ and cgfx/ (D96-D98)
  python3 harness/ncl.py --src DIR ...      # another tree (NCL_SRC=DIR for
                                            # native.py's suites too)

The source is a clone at the commit ncl/ncl.lock names, in
corpus/nitros9-c-libs (made on first use, never edited). Its lib/ is
built as its makefile builds libc.a (BASE_MODS), each member as:
  .c   wcpp -I=include | wcc68 -m -s | wco68 -2 | was
  .as  was, run from lib/: its "use ../include/os9.d" is relative to
       the source file, which lwasm finds there and was in the current
       directory (D89, DESIGN.md section 10)
and the members are put in the order a one-pass link needs: each one
before the members it calls (wlink takes a library member only for a name
still unresolved). One pair calls each other (printf/pflinit), so a
program names the library twice. A test links as
  wcstart.r TEST.r -l=ncl.l -l=ncl.l -l=wcrt.l -l=ncl.l  (n9c.l on the F256, D113)
"""

import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lwdiff  # noqa: E402  (clean_env)

LOCK = os.path.join(HERE, "..", "ncl", "ncl.lock")
PINNED = os.path.join(ROOT, "corpus", "nitros9-c-libs")
# NCL_SRC (or --src): another tree of theirs, e.g. a working branch of
# the jfed6000 fork for a PR, used as it is (no lock), with its own
# work directory; native.py's ncl, ncllib and nclutils suites follow it
SRC = os.path.abspath(os.environ["NCL_SRC"]) if os.environ.get("NCL_SRC") else PINNED
# FPO9, the MC6839 floating point wcc's doubles call (D94): built from
# its source in fpo9/ with the Linux was (D131; nfp09's ROM image until then)
FPO9 = os.path.join(ROOT, "fpo9", "FPO9")
WORK = os.path.join(HERE, "out", "ncl" if SRC == PINNED else "ncl-src")
WCPP = os.path.join(ROOT, "wcc", "CPP", "wcpp")
WCC68 = os.path.join(ROOT, "wcc", "CC09", "wcc68")
WCO68 = os.path.join(ROOT, "wcc", "COpt", "wco68")
WAS = os.path.join(ROOT, "was", "build", "unix", "was")
WLINK = os.path.join(ROOT, "wlink", "wlink")
RTLIB = os.path.join(ROOT, "wcc", "rt", "lib")      # wcc's runtime (D115)
OS9RUN = os.path.join(HERE, "os9run.py")


def run(argv, cwd, stdin=None, stdout=None):
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    fout = open(stdout, "wb") if stdout else subprocess.PIPE
    try:
        return subprocess.run(argv, cwd=cwd, stdin=fin, stdout=fout,
                              stderr=subprocess.PIPE, env=lwdiff.clean_env())
    finally:
        for f in (fin, fout):
            if hasattr(f, "close"):
                f.close()


def build_fpo9():
    """fpo9/FPO9, assembled from its source if it isn't there or is older."""
    subprocess.run(["make", "-s", "-C", os.path.join(ROOT, "fpo9"), "-f", "GNUmakefile"],
                   check=True, stdout=subprocess.DEVNULL)
    return FPO9


def setup():
    """nitros9-c-libs' clone at the locked commit, and FPO9 (fpo9/)."""
    build_fpo9()
    locks = [l.split() for l in open(LOCK) if l.strip() and not l.startswith("#")]
    for (url, commit), dest in zip(locks[:1], (PINNED,)):
        if dest == PINNED and SRC != PINNED:
            continue                    # a tree of the caller's, as it is
        if not os.path.isdir(os.path.join(dest, ".git")):
            subprocess.run(["git", "clone", "-q", url, dest], check=True)
        have = subprocess.run(["git", "-C", dest, "rev-parse", "HEAD"], capture_output=True,
                              text=True).stdout.strip()
        if have != commit:
            subprocess.run(["git", "-C", dest, "fetch", "-q", "origin"], check=False)
            subprocess.run(["git", "-C", dest, "checkout", "-q", "--detach", commit], check=True)


# their libraries: libc.a (ncl.l) and the floating one, libcf.a (nclf.l:
# %f in printf, atof; D94)
LIBS = {"ncl": "BASE_MODS", "nclf": "FLOAT_MODS"}
FLOAT_TESTS = ("floattest", "floatfmttest")
# what CMOC's --mc6839 defines, which their headers test to declare the
# float functions (atof, frexp ...): for nclf's members and the float tests
FLOATDEF = ("_CMOC_MC6839_",)


def base_mods(var="BASE_MODS"):
    """lib/Makefile's BASE_MODS (libc.a's members), or another list, without the .o."""
    mk = f"include Makefile\nprint:\n\t@echo $({var})\n"
    p = subprocess.run(["make", "-s", "-C", os.path.join(SRC, "lib"), "-f", "-", "print"],
                       input=mk, capture_output=True, text=True)
    return [m[:-2] for m in p.stdout.split()]


def compile_c(src, obj, name, incs, defs=()):
    """wcpp | wcc68 -m -s | wco68 -2 | was: obj/NAME.r, or an error text."""
    i, raw, asm = (os.path.join(obj, name + e) for e in (".i", ".raw.a", ".a"))
    p = run([WCPP] + [f"-D{d}" for d in defs] + [f"-I={d}" for d in incs] + [src], obj, stdout=i)
    if p.returncode:
        return "wcpp: " + p.stderr.decode("latin-1")[:300]
    p = run([WCC68, "-m", "-s", i, f"-o={raw}"], obj)
    if p.returncode:
        return "wcc68: " + (p.stdout + p.stderr).decode("latin-1")[:300]
    p = run([WCO68, "-2"], obj, stdin=raw, stdout=asm)
    if p.returncode:
        return "wco68: " + p.stderr.decode("latin-1")[:300]
    p = run([WAS, f"-o={name}.r", asm], obj)
    if p.returncode:
        return "was: " + p.stdout.decode("latin-1")[-300:]
    return None


def split_rofs(d):
    """A library's members, each a ROF file's bytes (rofdump.py's walk)."""
    def word(i):
        return (d[i] << 8) | d[i + 1], i + 2

    def skipname(i):
        return d.index(0, i) + 1

    out, i = [], 0
    while i < len(d):
        start = i
        ver = d[i + 13]
        idat, _ = word(i + 18)
        idpd, _ = word(i + 20)
        code, _ = word(i + 22)
        i = skipname(i + 28)
        count, i = word(i)
        for _ in range(count):
            i = skipname(i) + 3
        i += code + idpd + idat
        count, i = word(i)
        for _ in range(count):
            nref, i = word(skipname(i))
            i += 3 * nref
        count, i = word(i)
        i += 3 * count
        count, i = word(i) if ver > 0 else (0, i)
        for _ in range(count):
            i = skipname(i) + 2
            nref, i = word(i)
            i += 3 * nref
        out.append(d[start:i])
    return out


def rof_names(path):
    """A ROF file's globals and external references."""
    out = subprocess.run([sys.executable, os.path.join(HERE, "rofdump.py"), path],
                         capture_output=True, text=True).stdout
    defs, refs, mode = set(), set(), None
    for line in out.splitlines():
        if "global(s)" in line:
            mode = defs
        elif "external symbol" in line:
            mode = refs
        elif "fixup" in line:
            mode = None
        else:
            m = re.match(r"\s+(\S+)\s", line)
            if m and mode is not None and m.group(1) != "__lwsec":
                mode.add(m.group(1))
    return defs, refs


def link_order(obj, mods):
    """Each member before the members it calls (callers first); the
    members of a cycle together. Returns (order, cycles)."""
    defs, refs = {}, {}
    for m in mods:
        defs[m], refs[m] = rof_names(os.path.join(obj, m + ".r"))
    who = {}
    for m in mods:
        for s in sorted(defs[m]):
            who.setdefault(s, m)
    calls = {m: sorted({who[r] for r in refs[m] if r in who and who[r] != m}) for m in mods}
    index, low, stack, on, sccs = {}, {}, [], set(), []

    def visit(v):                       # Tarjan's strongly connected components
        index[v] = low[v] = len(index)
        stack.append(v)
        on.add(v)
        for w in calls[v]:
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            c = []
            while True:
                w = stack.pop()
                on.discard(w)
                c.append(w)
                if w == v:
                    break
            sccs.append(c)
    sys.setrecursionlimit(10000)
    for m in mods:
        if m not in index:
            visit(m)
    # Tarjan finds callees first: reversed, callers come first
    return [m for c in reversed(sccs) for m in c], [c for c in sccs if len(c) > 1]


def build_lib(name="ncl"):
    """work/NAME.l from lib/'s list (LIBS); returns the failures."""
    obj = os.path.join(WORK, "lib" if name == "ncl" else "lib_" + name)
    shutil.rmtree(obj, ignore_errors=True)
    os.makedirs(obj)
    lib = os.path.join(SRC, "lib")
    inc = os.path.join(SRC, "include")
    built, failed = [], {}
    for m in base_mods(LIBS[name]):
        if os.path.exists(os.path.join(lib, m + ".c")):
            err = compile_c(os.path.join(lib, m + ".c"), obj, m, [inc],
                            FLOATDEF if name == "nclf" else ())
        else:
            src = m + ".as" if os.path.exists(os.path.join(lib, m + ".as")) else m + ".asm"
            p = run([WAS, f"-o={os.path.join(obj, m + '.r')}", src], lib)
            err = ("was: " + p.stdout.decode("latin-1")[-300:]) if p.returncode else None
        if err:
            failed[m] = err
        else:
            built.append(m)
    order, cycles = link_order(obj, built)
    with open(os.path.join(WORK, name + ".l"), "wb") as f:
        for m in order:
            f.write(open(os.path.join(obj, m + ".r"), "rb").read())
    with open(os.path.join(WORK, name + ".order"), "w") as f:
        f.write("".join(m + "\n" for m in order))
    return built, failed, cycles


# ncl/GNUmakefile builds the three libraries for make and make check
# (D106; n9cf.l and n9cgfx.l for make install, D130) from the pinned
# clone, in the order these files give: make has no Python to work it
# out. --write-order writes them from the order build_lib and build_cgfx
# found
ORDERS = {"ncl": os.path.join(ROOT, "ncl", "order"),
          "nclf": os.path.join(ROOT, "ncl", "order.f"),
          "cgfx": os.path.join(ROOT, "ncl", "order.g")}


def check_order(write):
    """The pinned libraries' orders against ncl/order, order.f, order.g:
    True if the same (or just written)."""
    if not os.path.exists(os.path.join(WORK, "cgfx.order")):
        build_cgfx()
    ok = True
    for lib, path in ORDERS.items():
        found = open(os.path.join(WORK, lib + ".order")).read()
        rel = os.path.relpath(path, ROOT)
        if write:
            with open(path, "w") as f:
                f.write(found)
            print(f"ncl: wrote {rel} ({found.count(chr(10))} members)")
            continue
        have = open(path).read() if os.path.exists(path) else ""
        if have == found:
            print(f"ncl: {rel} is the order found here")
        else:
            print(f"ncl: {rel} DIFFERS from the order found here "
                  "(after moving the pin: ncl.py --write-order)")
            ok = False
    return ok


def tests():
    """The tests their CI runs: recipes/coco3/test's "NAME >>>-NAME.out"
    lines (abortchild, a child of aborttest, isn't one)."""
    names = []
    for line in open(os.path.join(SRC, "recipes", "coco3", "test")):
        if ">>>" in line:
            names.append(line.split()[0])
    return names


def programs():
    """Every unittest/ program: the tests and the children they fork."""
    d = os.path.join(SRC, "unittest")
    return sorted(f[:-2] for f in os.listdir(d) if f.endswith(".c"))


def build_test(name):
    """work/CMDS/NAME; None, or what failed."""
    obj = os.path.join(WORK, "t", name)
    shutil.rmtree(obj, ignore_errors=True)
    os.makedirs(obj)
    err = compile_c(os.path.join(SRC, "unittest", name + ".c"), obj, name,
                    [os.path.join(SRC, "include"), os.path.join(SRC, "cgfx", "include")],
                    FLOATDEF if name in FLOAT_TESTS else ())
    if err:
        return err
    ncl = os.path.join(WORK, ("nclf" if name in FLOAT_TESTS else "ncl") + ".l")
    p = run([WLINK, os.path.join(RTLIB, "wcstart.r"), name + ".r",
             f"-l={ncl}", f"-l={ncl}", f"-l={os.path.join(RTLIB, 'wcrt.l')}", f"-l={ncl}",
             f"-o={os.path.join(WORK, 'CMDS', name)}", f"-n={name}"], obj)
    if p.returncode:
        return "wlink: " + (p.stdout + p.stderr).decode("latin-1")[:400]
    return None


def build_all(names):
    os.makedirs(os.path.join(WORK, "CMDS"), exist_ok=True)
    for lib in LIBS:
        built, failed, cycles = build_lib(lib)
        print(f"ncl: lib/ {len(built)} of {len(built) + len(failed)} members built as {lib}.l"
              + (f"; cycles: {', '.join('/'.join(c) for c in cycles)}" if cycles else ""))
        for m, e in failed.items():
            print(f"  {m}: {e.strip().splitlines()[-1] if e.strip() else e}")
    bad = {}
    for n in names:
        e = build_test(n)
        if e:
            bad[n] = e
    print(f"ncl: unittest/ {len(names) - len(bad)} of {len(names)} built")
    for n, e in bad.items():
        print(f"  {n}: " + " | ".join(e.strip().splitlines()[:3])[:200])
    return [n for n in names if n not in bad]


# their CI's completion lines (recipes/coco3/citest.sh)
MARKERS = {"filetest": r"^filetest \[PASS\] [0-9]+ file contracts complete",
           "forktest": r"forktest \[PASS\] process contracts complete",
           "pipetest": r"pipetest \[PASS\] pipe process contracts complete",
           "oscontracttest": r"^oscontracttest \[PASS\] [0-9]+ direct errno checks complete"}


def verdict(name, text):
    """As their CI (recipes/coco3/citest.sh): no "[FAIL]" line, and the
    contract suites' completion line. Not the exit status."""
    fails = sum(1 for l in text.splitlines() if "[FAIL]" in l)
    ok = fails == 0 and (name not in MARKERS
                         or re.search(MARKERS[name], text, re.M) is not None)
    return ok, fails


def model(names, show):
    good = 0
    for n in names:
        d = os.path.join(WORK, "run", n)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(os.path.join(d, "CMDS"))
        shutil.copy(os.path.join(WORK, "CMDS", n), os.path.join(d, "CMDS", n))
        shutil.copy(FPO9, os.path.join(d, "CMDS", "FPO9"))
        out = os.path.join(d, "out")
        try:
            p = subprocess.run([sys.executable, OS9RUN, "--root", d, "--cwd", ".",
                                "--stdout", out, "--stderr", out + ".err",
                                os.path.join("CMDS", n)], cwd=d, env=lwdiff.clean_env(),
                               capture_output=True, timeout=120)
            status = p.returncode
        except subprocess.TimeoutExpired:
            status = "timeout"
        text = open(out, "rb").read().decode("latin-1").replace("\r", "\n") \
            if os.path.exists(out) else ""
        ok, fails = verdict(n, text)
        good += ok
        if show or not ok:
            print(f"  {n}: {'pass' if ok else 'FAIL'} (status {status}, {fails} FAIL lines)")
            if show:
                print("    " + text.strip().replace("\n", "\n    "))
    print(f"ncl model: {good} of {len(names)} tests pass in the 6809 model "
          "(no fork, pipes, clock setting or attributes there: MAME is the proof)")


def mame(names, seconds):
    """Each test on its own fresh copy of the Jr2 test disk, as their CI
    gives each its own CoCo 3 disk: "NAME >>>-NAME.out" (stdin, stdout,
    stderr) in the disk's root (oscontracttest opens "startup" there),
    every program in CMDS (some fork others). After each, the
    disk's file structure is checked (os9 dcheck): a test that writes
    sectors where it shouldn't shows there."""
    import native as nat
    nat.WORK = os.path.join(WORK, "mame")
    shutil.rmtree(nat.WORK, ignore_errors=True)
    os.makedirs(nat.WORK)
    base = os.path.join(nat.WORK, "base.dsk")
    nat.make_image(nat.IMAGE, base)
    nat.os9("makdir", f"{base},T/N", check=False)
    progs = [(n, os.path.join(WORK, "CMDS", n)) for n in sorted(os.listdir(os.path.join(WORK, "CMDS")))]
    for n, path in progs + [("FPO9", FPO9)]:
        nat.os9("del", f"{base},CMDS/{n}", check=False)
        nat.put(path, f"{base},CMDS/{n}")
        nat.os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", f"{base},CMDS/{n}")
    good, bad = 0, []
    for n in names:
        dsk = os.path.join(nat.WORK, "t.dsk")
        shutil.copyfile(base, dsk)
        startup = os.path.join(nat.WORK, "startup")
        with open(startup, "w") as f:
            # as their disk's startup: utilpak1 resident (forktest links
            # mdir, one of its modules)
            f.write(f"-x\nload utilpak1\nchd /dd\n{n} >>>-{n}.out\n"
                    f"echo done >/dd/T/{nat.MARKER}\n")
        nat.put(startup, f"{dsk},startup", text=True)
        finished = nat.run_mame(dsk, seconds)
        text = (nat.os9_text(f"{dsk},{n}.out") or "").strip()
        res = os.path.join(WORK, "results")
        os.makedirs(res, exist_ok=True)
        open(os.path.join(res, n + ".out"), "w").write(text + "\n")
        dc = subprocess.run([nat.OS9, "dcheck", dsk], capture_output=True,
                            env=lwdiff.clean_env()).stdout.decode("latin-1")
        open(os.path.join(res, n + ".dcheck"), "w").write(dc)
        intact = "is intact" in dc
        ok, fails = verdict(n, text)
        ok = ok and finished
        good += ok
        note = []
        if not finished:
            note.append("no end (hang or crash)")
        if fails:
            note.append(f"{fails} [FAIL] lines")
        elif not ok and finished:
            note.append("no completion line")
        if not intact:
            note.append("DISK DAMAGED")
        print(f"  {n}: {'pass' if ok else 'FAIL'}" + (f" ({', '.join(note)})" if note else ""),
              flush=True)
        if not ok:
            bad.append(n)
    print(f"ncl mame: {good} of {len(names)} tests pass on the F256 (each on a fresh disk, "
          f"as their CI); results in {os.path.join(WORK, 'results')}")
    return good == len(names)


# their utils/ and cgfx/ (D96-D98, 2026-12-03): the rest of their "make all"
def make_var(d, var, mf="Makefile"):
    """A makefile variable's words."""
    mk = f"include {mf}\nprint:\n\t@echo $({var})\n"
    p = subprocess.run(["make", "-s", "-C", d, "-f", "-", "print"],
                       input=mk, capture_output=True, text=True)
    return p.stdout.split()


def incs():
    return [os.path.join(SRC, "include"), os.path.join(SRC, "cgfx", "include")]


def build_cgfx():
    """work/cgfx.l from cgfx/Makefile's MODS, members ordered as lib/'s.
    Its .as files need was --lwasm, as their makefile runs lwasm: 17
    hold C3's RMA copy first, inside a false IFDEF NITROS9_C3, and was
    would take its psect as the mode (D40). Returns (order, failed)."""
    cg = os.path.join(SRC, "cgfx")
    obj = os.path.join(WORK, "cgfx")
    shutil.rmtree(obj, ignore_errors=True)
    os.makedirs(obj)
    built, failed = [], {}
    for m in [x[:-2] for x in make_var(cg, "MODS")]:
        if os.path.exists(os.path.join(cg, m + ".c")):
            err = compile_c(os.path.join(cg, m + ".c"), obj, m, incs())
        else:
            p = run([WAS, "--lwasm", f"-o={os.path.join(obj, m + '.r')}", m + ".as"], cg)
            err = ("was: " + p.stdout.decode("latin-1")[-300:]) if p.returncode else None
        if err:
            failed[m] = err
        else:
            built.append(m)
    order, _ = link_order(obj, built)
    with open(os.path.join(WORK, "cgfx.l"), "wb") as f:
        for m in order:
            f.write(open(os.path.join(obj, m + ".r"), "rb").read())
    with open(os.path.join(WORK, "cgfx.order"), "w") as f:
        f.write("".join(m + "\n" for m in order))
    return order, failed


UTIL_DIRS = ("ed", "uemacs")        # programs of several files


def utils():
    """utils/Makefile's UTILS, then ed and uemacs."""
    return make_var(os.path.join(SRC, "utils"), "UTILS") + list(UTIL_DIRS)


def build_util(name):
    """work/UCMDS/NAME as their makefile, without -lcgfx (no utility
    calls it); None, or what failed."""
    obj = os.path.join(WORK, "u", name)
    shutil.rmtree(obj, ignore_errors=True)
    os.makedirs(obj)
    os.makedirs(os.path.join(WORK, "UCMDS"), exist_ok=True)
    u = os.path.join(SRC, "utils")
    if name in UTIL_DIRS:
        d = os.path.join(u, name)
        srcs = sorted(f[:-2] for f in os.listdir(d) if f.endswith(".c"))
        for m in srcs:
            err = compile_c(os.path.join(d, m + ".c"), obj, m, [d] + incs())
            if err:
                return f"{m}.c: {err}"
    else:
        srcs = [name]
        err = compile_c(os.path.join(u, name + ".c"), obj, name, incs())
        if err:
            return err
    ncl = os.path.join(WORK, "ncl.l")
    p = run([WLINK, os.path.join(RTLIB, "wcstart.r")] + [m + ".r" for m in srcs] +
            [f"-l={ncl}", f"-l={ncl}", f"-l={os.path.join(RTLIB, 'wcrt.l')}", f"-l={ncl}",
             f"-o={os.path.join(WORK, 'UCMDS', name)}", f"-n={name}"], obj)
    if p.returncode:
        return "wlink: " + (p.stdout + p.stderr).decode("latin-1")[:400]
    return None


def build_utils():
    """cgfx.l and every utility; prints what failed; True if none."""
    build_lib("ncl")
    order, failed = build_cgfx()
    print(f"ncl: cgfx/ {len(order)} of {len(order) + len(failed)} members built as cgfx.l")
    for m, e in failed.items():
        print(f"  {m}: " + " | ".join(e.strip().splitlines()[:3])[:200])
    bad = {}
    for n in utils():
        e = build_util(n)
        if e:
            bad[n] = e
    print(f"ncl: utils/ {len(utils()) - len(bad)} of {len(utils())} programs built")
    for n, e in bad.items():
        print(f"  {n}: " + " | ".join(e.strip().splitlines()[:3])[:200])
    return not failed and not bad


# input files (OS-9 lines end in CR) and a script of the utilities with
# what each must print (lines compared without trailing blanks)
UTIL_FILES = {"fruit": "banana\rapple\rcherry\rapple\r",
              "hw": "hello world\rfoo bar baz\r",
              "s1": "apple\rbanana\rkiwi\r",
              "s2": "banana\rcherry\rkiwi\r",
              "colon": "a:b:c\rd:e:f\r",
              "edcmds": "r hw\r1s/world/there/\rw edout\rq\r"}
UTIL_SCRIPT = r"""
echo hello from wcc
hello from wcc
tr a-z A-Z <fruit
BANANA|APPLE|CHERRY|APPLE
sort fruit
apple|apple|banana|cherry
sort -r fruit
cherry|banana|apple|apple
wc fruit hw
4 4 26 fruit|2 5 24 hw|6 9 50 total
head -n 2 fruit
banana|apple
tail -n 1 fruit
apple
uniq -c fruit
      1 banana|      1 apple|      1 cherry|      1 apple
comm s1 s2
apple|\t\tbanana|\tcherry|\t\tkiwi
paste s1 s2
apple\tbanana|banana\tcherry|kiwi\tkiwi
cut -d : -f 2 colon
b|e
nl fruit
     1  banana|     2  apple|     3  cherry|     4  apple
seq 3 7
3|4|5|6|7
cksum hw
2319365421 24 hw
basename /dd/cmds/foo.c .c
foo
dirname /dd/cmds/foo
/dd/cmds
cal 6 2025
      June 2025|Su Mo Tu We Th Fr Sa| 1  2  3  4  5  6  7| 8  9 10 11 12 13 14|15 16 17 18 19 20 21|22 23 24 25 26 27 28|29 30
od -c hw
0000000 h e l l o   w o r l d  \n f o o|0000020 b a r   b a z  \n|0000030
ed <edcmds
"hw" 2 lines 24 bytes|"edout" 2 lines 24 bytes
cat edout
hello there|foo bar baz
"""


def util_runs():
    lines = [l for l in UTIL_SCRIPT.strip("\n").split("\n")]
    return [(lines[i], lines[i + 1].replace("\\t", "\t").split("|"))
            for i in range(0, len(lines), 2)]


def util_judge(text, want):
    got = [l.rstrip() for l in text.replace("\r", "\n").rstrip().split("\n")]
    return got == [w.rstrip() for w in want]


def util_model():
    """The script in the 6809 model; each program given 8K (os9run gives
    exactly what a module asks for, NitrOS9 more: tr's 1.8K stack needs
    it, CMOC's tr too)."""
    root = os.path.join(WORK, "urun")
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    for f, t in UTIL_FILES.items():
        open(os.path.join(root, f), "w", newline="").write(t)
    good = 0
    runs = util_runs()
    for cmd, want in runs:
        words = cmd.split()
        stdin = None
        if "<" in words[-1]:
            stdin = os.path.join(root, words.pop()[1:])
        out = os.path.join(root, "o.txt")
        argv = [sys.executable, os.path.join(HERE, "os9run.py"), "--root", root, "--cwd", root,
                "--cmds", os.path.join(WORK, "UCMDS"), "--mem", "8192", "--stdout", out]
        if stdin:
            argv += ["--stdin", stdin]
        subprocess.run(argv + [os.path.join(WORK, "UCMDS", words[0])] + words[1:],
                       capture_output=True, env=lwdiff.clean_env())
        text = open(out, "rb").read().decode("latin-1") if os.path.exists(out) else ""
        ok = util_judge(text, want)
        good += ok
        if not ok:
            print(f"  {cmd}: printed {text[:160]!r}")
    print(f"ncl utils model: {good} of {len(runs)} utility runs right")
    return good == len(runs)


def util_mame(seconds=600):
    """The script on the F256 in MAME, every utility on one disk."""
    import native as nat
    nat.WORK = os.path.join(WORK, "umame")
    shutil.rmtree(nat.WORK, ignore_errors=True)
    os.makedirs(nat.WORK)
    dsk = os.path.join(nat.WORK, "u.dsk")
    nat.make_image(nat.IMAGE, dsk)
    nat.os9("makdir", f"{dsk},T/N", check=False)
    d = os.path.join(WORK, "UCMDS")
    for n in sorted(os.listdir(d)):
        nat.os9("del", f"{dsk},CMDS/{n}", check=False)
        nat.put(os.path.join(d, n), f"{dsk},CMDS/{n}")
        nat.os9("attr", "-q", "-pe", "-npw", "-pr", "-e", "-w", "-r", f"{dsk},CMDS/{n}")
    for f, t in UTIL_FILES.items():
        path = os.path.join(nat.WORK, f)
        open(path, "w", newline="").write(t)
        nat.put(path, f"{dsk},{f}")
    runs = util_runs()
    st = os.path.join(nat.WORK, "startup")
    with open(st, "w") as f:
        f.write("-x\nchd /dd\n")
        for i, (cmd, want) in enumerate(runs):
            f.write(f"{cmd} >>>-u{i}\n" if "<" not in cmd else f"{cmd} >-u{i} >>-u{i}e\n")
        f.write(f"echo done >/dd/T/{nat.MARKER}\n")
    nat.put(st, f"{dsk},startup", text=True)
    finished = nat.run_mame(dsk, seconds)
    good = 0
    for i, (cmd, want) in enumerate(runs):
        text = nat.os9_text(f"{dsk},u{i}") or ""
        ok = util_judge(text, want)
        good += ok
        if not ok:
            print(f"  {cmd}: printed {text[:160]!r}")
    print(f"ncl utils mame: {good} of {len(runs)} utility runs right on the F256"
          + ("" if finished else " (NO END: hang or crash)"))
    return finished and good == len(runs)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", action="append", help="this test only (repeatable)")
    ap.add_argument("--show", action="store_true", help="print what each test printed")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--mame", action="store_true",
                    help="run the tests in MAME, each on a fresh disk (about 10 s each)")
    ap.add_argument("--seconds", type=int, default=600, help="--mame: emulated seconds per test")
    ap.add_argument("--src", help="their tree to build instead of the pinned clone "
                                  "(as NCL_SRC; a working branch for a PR)")
    ap.add_argument("--write-order", action="store_true",
                    help="write ncl/order, order.f and order.g, the member orders make builds "
                         "n9c.l, n9cf.l and n9cgfx.l in (D106, D130), from the pinned clone")
    ap.add_argument("--utils", action="store_true",
                    help="their utils/ and cgfx/ instead: build, run a script of the "
                         "utilities in the model (--mame: on the F256)")
    args = ap.parse_args()
    if args.src:
        global SRC, WORK
        SRC = os.path.abspath(args.src)
        WORK = os.path.join(HERE, "out", "ncl-src")
    if SRC != PINNED:
        head = subprocess.run(["git", "-C", SRC, "log", "--oneline", "-1"],
                              capture_output=True, text=True).stdout.strip()
        print(f"ncl: their tree {SRC} ({head or 'not a git tree'})")
    setup()
    if args.utils:
        ok = build_utils()
        if not args.build_only:
            ok = (util_mame() if args.mame else util_model()) and ok
        sys.exit(0 if ok else 1)
    built = build_all(programs())
    if SRC == PINNED and not check_order(args.write_order):
        sys.exit(1)
    names = [n for n in (args.only or tests()) if n in built]
    if args.mame:
        sys.exit(0 if mame(names, args.seconds) else 1)
    if not args.build_only:
        model(names, args.show)


if __name__ == "__main__":
    main()
