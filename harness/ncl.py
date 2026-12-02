#!/usr/bin/env python3
"""ncl - nitros9-c-libs as it is, with devsys's tools (step 34 stage 5, D90).

Stage 5's proof: wcc programs built against nitros9-c-libs, unmodified.
The library is written for CMOC's calling convention, so its C and the
programs are compiled in wcc's CMOC mode (wcc68 -m: C names with a '_',
a long result through a hidden pointer, const objects in the code); our
startup and the helpers it lacks are clib's cmoc_cstart.r and cmoc.l.

  python3 harness/ncl.py                # build lib/ and every unittest/,
                                        # run each in the 6809 model
  python3 harness/ncl.py --only longtest [--show]
  python3 harness/ncl.py --build-only   # what native.py's ncl suite uses

The source is a clone at the commit harness/ncl.lock names, in
corpus/nitros9-c-libs (made on first use, never edited). Its lib/ is
built as its makefile builds libc.a (BASE_MODS), each member as:
  .c   wcpp -I=include | wcc68 -m -s | wco68 -2 | was
  .as  was, run from lib/: its "use ../include/os9.d" is relative to
       the source file, which lwasm finds there and was in the current
       directory (D89, DESIGN.md section 10)
and the members are put in the order a one-pass link needs: each one
before the members it calls (wlink takes a library member only for a name
still unresolved). Two pairs call each other (fseek/fflush, printf/
pflinit), so a program names the library twice. A test links as
  cmoc_cstart.r TEST.r -l=ncl.l -l=ncl.l -l=cmoc.l -l=ncl.l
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

LOCK = os.path.join(HERE, "ncl.lock")
SRC = os.path.join(ROOT, "corpus", "nitros9-c-libs")
NFP09 = os.path.join(ROOT, "corpus", "nfp09")
FPO9 = os.path.join(NFP09, "ROM", "Float09.bin")    # D94
WORK = os.path.join(HERE, "out", "ncl")
WCPP = os.path.join(ROOT, "wcc", "CPP", "wcpp")
WCC68 = os.path.join(ROOT, "wcc", "CC09", "wcc68")
WCO68 = os.path.join(ROOT, "wcc", "COpt", "wco68")
WAS = os.path.join(ROOT, "was", "build", "unix", "was")
WLINK = os.path.join(ROOT, "wlink", "wlink")
CLIB = os.path.join(ROOT, "clib", "lib")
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


def setup():
    """The clones at the locked commits: nitros9-c-libs, then nfp09."""
    locks = [l.split() for l in open(LOCK) if l.strip() and not l.startswith("#")]
    for (url, commit), dest in zip(locks, (SRC, NFP09)):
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
    return built, failed, cycles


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
    p = run([WLINK, os.path.join(CLIB, "cmoc_cstart.r"), name + ".r",
             f"-l={ncl}", f"-l={ncl}", f"-l={os.path.join(CLIB, 'cmoc.l')}", f"-l={ncl}",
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", action="append", help="this test only (repeatable)")
    ap.add_argument("--show", action="store_true", help="print what each test printed")
    ap.add_argument("--build-only", action="store_true")
    ap.add_argument("--mame", action="store_true",
                    help="run the tests in MAME, each on a fresh disk (about 10 s each)")
    ap.add_argument("--seconds", type=int, default=600, help="--mame: emulated seconds per test")
    args = ap.parse_args()
    setup()
    built = build_all(programs())
    names = [n for n in (args.only or tests()) if n in built]
    if args.mame:
        sys.exit(0 if mame(names, args.seconds) else 1)
    if not args.build_only:
        model(names, args.show)


if __name__ == "__main__":
    main()
