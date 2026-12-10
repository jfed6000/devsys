#!/usr/bin/env python3
"""dccdiff - compare two DCC builds on every C source in CoCoC.

Runs each ~/projects/dcc/CoCoC/Source/**/*.c through wcpp, wcc68 and wco68
of a reference build (default: CoCoC's own binaries) and of a new build
(default: devsys/wcc), and compares the assembly each produces.

  python3 harness/dccdiff.py                 # summary
  python3 harness/dccdiff.py --show N        # also print N differing files
  python3 harness/dccdiff.py --ref DIR --new DIR
  python3 harness/dccdiff.py --names8        # long-name check (phase 6)

Each DIR holds CPP/wcpp, CC09/wcc68 and COpt/wco68 (or CoCoC's dcpp, dcc68, dco68). The new build
compiles in K&R mode, as CoCoC's compiler and our own tools (--c89 for its
default). Exit status is 0 when every file that compiles with the reference
gives the same output apart from long names, except the files in EXPECTED,
each different because of one of our fixes (D121: since D71 the status was
always 1).

--names8 counts a file as identical if, token by token, the only
differences are names longer than 8 characters in the new output where the
reference has their first 8: with a DCC that keeps long names, anything
still listed differs in some other way.
"""
import argparse
import concurrent.futures
import difflib
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lwdiff  # noqa: E402

HOME = os.path.expanduser("~")
COCOC = os.path.join(HOME, "projects/dcc/CoCoC")
CINCLUDE = os.path.join(os.path.dirname(HERE), "harness", "mwinclude")   # CoCoC's C headers, for Microware-convention inputs (step 33; clib/include until D116)
TIMEOUT = 30


def tool(d, new, old):
    """A pass in build directory d: devsys's names since step 32 (wcpp,
    wcc68, wco68), CoCoC's (and older devsys builds') before."""
    p = os.path.join(d, new)
    return p if os.path.exists(p) else os.path.join(d, old)


def compile_c(wcc, src, work, kr=False):
    """wcpp | wcc68 | wco68 for one file; the assembly as bytes, or None.
    kr: K&R, as CoCoC's compiler and our own tools' build (wcpp
    -U__STDC__, wcc68 -k): devsys's wcc68 is C89 by default since step 34,
    and CoCoC's sources are K&R."""
    os.makedirs(work, exist_ok=True)
    d = os.path.dirname(src)
    env = lwdiff.clean_env()
    try:
        pre = subprocess.run([tool(wcc, "CPP/wcpp", "CPP/dcpp")] + (["-U__STDC__"] if kr else [])
                             + [f"-I={d}", "-I=" + CINCLUDE, src],
                             cwd=work, env=env, capture_output=True, timeout=TIMEOUT)
        if pre.returncode or not pre.stdout:
            return None
        ipath, raw = os.path.join(work, "x.i"), os.path.join(work, "x.raw.a")
        with open(ipath, "wb") as f:
            f.write(pre.stdout)
        if os.path.exists(raw):
            os.remove(raw)
        c = subprocess.run([tool(wcc, "CC09/wcc68", "CC09/dcc68")] + (["-k"] if kr else [])
                           + [ipath, f"-o={raw}"],
                           cwd=work, env=env, capture_output=True, timeout=TIMEOUT)
        if c.returncode or not os.path.exists(raw):
            return None
        with open(raw, "rb") as fin:
            o = subprocess.run([tool(wcc, "COpt/wco68", "COpt/dco68")], stdin=fin, env=env,
                               capture_output=True, timeout=TIMEOUT)
        return None if o.returncode else o.stdout
    except subprocess.TimeoutExpired:
        return None


def names_only(a, b):
    """Do a and b differ only where b has a name longer than 8 characters
    and a has its first 8? Compared token by token."""
    ta = re.split(rb"([A-Za-z_][A-Za-z0-9_]*)", a)
    tb = re.split(rb"([A-Za-z_][A-Za-z0-9_]*)", b)
    return len(ta) == len(tb) and all(
        x == y or (len(y) > 8 and y[:8] == x) for x, y in zip(ta, tb))


# CoCoC sources that compile differently on purpose, each because of a fix
# of ours (checked file by file, D121). A file that differs and isn't here,
# or is here and differs for another reason, is for a person to look at.
D43 = "D43: after a call to a function returning a long/double (result in X) the leftover word is popped into D, not 'leas 2,s'"
EXPECTED = {
    "Source/Archiver/CUTS/cuts_encode.c": D43,
    "Source/Compiler/CC09/lex.c": D43,
    "Source/Compiler/CC09/scale.c": D43,
    "Source/Libs/CGfx/fname.c": D43,
    "Source/Libs/CGfx/mvfname.c": D43,
    "Source/Libs/KLibc/lib.a/scale.c": D43,
    "Source/Libs/KLibc/lib.c/time.c": D43,
    "Source/Libs/KLibcExtras/NewC/ndate.c": D43,
    "Source/Libs/KLibcExtras/NewC/rt.c": D43,
    "Source/Libs/KLibcExtras/OldC/atof.c": D43,
    "Source/Libs/KLibcExtras/OldC/fseek.c": D43,
    "Source/Libs/KLibcExtras/OldC/putc.c": D43,
    "Source/Libs/KLibc/lib.a/ldexp.c": "D52: exact float constants (CoCoC wrote HUGE_VAL as 0)",
    "Source/Libs/KLibcExtras/OldC/scale.c": "D52: exact float constants (one mantissa byte)",
    "Source/Compiler/COpt/inst-orig.c": "D75: a pointer difference halved with asra/rorb, not asrb",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ref", default=os.path.join(COCOC, "Source/Compiler"))
    ap.add_argument("--new", default=os.path.join(os.path.dirname(HERE), "wcc"))
    ap.add_argument("--c89", action="store_true",
                    help="compile with the new build in its default C89 mode, not K&R")
    ap.add_argument("--show", type=int, default=0, help="print diffs of N files")
    ap.add_argument("--names8", action="store_true",
                    help="ignore differences that are only longer names")
    args = ap.parse_args()

    sources = sorted(glob.glob(os.path.join(COCOC, "Source", "**", "*.c"), recursive=True))
    base = os.path.join(HERE, "out", "dccdiff")

    def one(i_src):
        i, src = i_src
        w = os.path.join(base, str(i))
        a = compile_c(args.ref, src, w + "r")
        b = compile_c(args.new, src, w + "n", kr=not args.c89)
        n8 = a is not None and b is not None and a != b and names_only(a, b)
        if n8 and args.names8:
            b = a           # differs only by names the reference cut short
        return src, a, b, n8

    same, diff, refonly, newonly, neither, names = [], [], [], [], 0, set()
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 4) as ex:
        for src, a, b, n8 in ex.map(one, enumerate(sources)):
            rel = os.path.relpath(src, COCOC)
            if a is None and b is None:
                neither += 1
            elif b is None:
                refonly.append(rel)
            elif a is None:
                newonly.append(rel)
            elif a == b:
                same.append(rel)
            else:
                diff.append((rel, a, b))
                if n8:
                    names.add(rel)

    print(f"{len(sources)} C sources: identical {len(same)}  different {len(diff)}  "
          f"only reference compiles {len(refonly)}  only new compiles {len(newonly)}  "
          f"neither {neither}")
    for rel in refonly:
        print("  new build fails:", rel)
    for rel in newonly:
        print("  reference fails:", rel)
    for rel, a, b in diff[:args.show]:
        print(f"--- {rel}")
        sys.stdout.writelines(list(difflib.unified_diff(
            a.decode("latin-1").splitlines(True), b.decode("latin-1").splitlines(True),
            "reference", "new", n=1))[:40])
    # the verdict: long names don't count, EXPECTED's files may differ
    other = [rel for rel, a, b in diff if rel not in names]
    unexpected = [rel for rel in other if rel not in EXPECTED]
    gone = [rel for rel in EXPECTED if rel not in other]
    print(f"beyond long names: {len(other)} differ, {len(other) - len(unexpected)} of them "
          f"expected (our fixes), {len(unexpected)} unexpected")
    for rel in unexpected:
        print("  UNEXPECTED difference:", rel)
    for rel in gone:
        print("  expected to differ but doesn't (update EXPECTED):", rel)
    sys.exit(0 if not unexpected and not refonly else 1)


if __name__ == "__main__":
    main()
