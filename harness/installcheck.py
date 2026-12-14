#!/usr/bin/env python3
"""installcheck - make install's disk against card.py's card (D130).

  python3 harness/installcheck.py [--platform k2|jr2] [--keep DIR]
  python3 harness/installcheck.py --mame [--keep DIR]

--mame: instead, install onto the Jr2 boot disk (padded as native.py's
disks are), boot it in MAME and run /dd/DEV/WDK/TEST/selftest twice (the
second run must overwrite the first's results), then print what the
machine printed; exit status 0 if both runs said ALL PASSED.

Builds card.py's card and runs the top-level "make install" on a copy of
the same boot disk (NitrOS9 from N9, nitros9-c-libs the pinned clone),
then reads every file off both disks and compares them. Files only the
card has are its test files (selftest, the N9C rebuild, examples the WDK
doesn't ship): listed, not failures. A file on both must be the same, a
ROF's 5-byte assembly date aside (it is the day each was assembled).
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card     # noqa: E402
import ncl      # noqa: E402
from lwdiff import clean_env   # noqa: E402

DEVSYS = os.path.dirname(HERE)
# the card's own: its test files, not part of the WDK
CARD_ONLY = ("DEV/WDK/selftest", "DEV/WDK/N9C/", "DEV/WDK/G/", "DEV/WDK/R/")
# the WDK's own selftest (D130), which the card doesn't carry (yet)
INSTALL_ONLY = ("DEV/WDK/TEST/",)


def os9(*args):
    return subprocess.run(["os9", *args], capture_output=True, env=clean_env())


def walk(dsk, path=""):
    """Every file on the disk under path: {name: bytes}."""
    out = {}
    p = os9("dir", "-a", f"{dsk},{path}" if path else f"{dsk},")
    lines = p.stdout.decode("latin-1").splitlines()
    names = [n for line in lines if line.strip() and not line.lstrip().startswith("Directory of")
             for n in line.split() if n not in (".", "..")]
    for n in names:
        full = f"{path}/{n}" if path else n
        a = os9("attr", f"{dsk},{full}")
        if a.stdout.decode("latin-1").lstrip().startswith("d"):
            out.update(walk(dsk, full))
            continue
        tmp = tempfile.mktemp()
        os9("copy", "-r", f"{dsk},{full}", tmp)
        out[full] = open(tmp, "rb").read() if os.path.exists(tmp) else None
        if os.path.exists(tmp):
            os.remove(tmp)
    return out


def rofs(data):
    """data split into ROFs, or None if it isn't a run of them."""
    try:
        parts = ncl.split_rofs(data)
    except Exception:
        return None
    return parts if parts and b"".join(parts) == data else None


def same(a, b):
    if a == b:
        return True
    ra, rb = rofs(a), rofs(b)
    if ra is None or rb is None or len(ra) != len(rb):
        return False
    mask = lambda r: r[:7] + b"\0" * 5 + r[12:]
    return all(mask(x) == mask(y) for x, y in zip(ra, rb))


# where make install runs: devsys, or (--wdk) the exported copy in
# nitros9-languages/wildbits/wdk, with the nitros9-c-libs beside it
WDK = None


def install(image, dsk, platform, wdk=None):
    wdk = wdk or WDK
    src = wdk or DEVSYS
    ncl_dir = (os.path.abspath(os.path.join(wdk, "../../../nitros9-c-libs")) if wdk
               else os.path.join(DEVSYS, "corpus/nitros9-c-libs"))
    shutil.copyfile(image, dsk)
    subprocess.run(["make", "-s", "install", f"DSK={dsk}", f"NITROS9DIR={card.N9}",
                    f"NITROS9_C_LIBS_DIR={ncl_dir}", f"PLATFORM={platform}"],
                   cwd=src, check=True)


def mame(work):
    import native
    native.WORK = work
    dsk = os.path.join(work, "mame.dsk")
    image = os.path.join(DEVSYS, "boot/wildbits/l2/l2_wildbits_devsysjr2.dsk")
    padded = os.path.join(work, "boot.dsk")
    shutil.copyfile(image, padded)
    with open(padded, "r+b") as f:
        f.truncate(native.PAD)
    install(padded, dsk, "jr2")
    native.os9("makdir", f"{dsk},T", check=False)
    st = os.path.join(work, "startup")
    with open(st, "w") as f:
        f.write("-x\n/dd/DEV/WDK/TEST/selftest >/dd/T/O1 >>/dd/T/E1\n"
                "/dd/DEV/WDK/TEST/selftest >/dd/T/O2 >>/dd/T/E2\n"
                f"echo done >/dd/T/{native.MARKER}\n")
    native.put(st, f"{dsk},startup", text=True)
    if not native.run_mame(dsk, 3600):
        return 1
    ok = True
    for run in "12":
        out = (native.os9_text(f"{dsk},T/O{run}") or "").strip()
        err = (native.os9_text(f"{dsk},T/E{run}") or "").strip()
        print(f"--- selftest, run {run}:\n{out}")
        if err:
            print(f"--- its messages (stderr):\n{err}")
        ok = ok and out.splitlines()[-1:] == ["selftest: ALL PASSED"]
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--platform", choices=("k2", "jr2"), default="k2")
    ap.add_argument("--keep", help="keep the disks in this directory")
    ap.add_argument("--mame", action="store_true",
                    help="run the WDK's selftest in MAME (Jr2) instead")
    ap.add_argument("--wdk", metavar="DIR",
                    help="install from the exported copy in DIR (nitros9-languages/"
                    "wildbits/wdk, harness/wdkexport.sh) and compare its disk with "
                    "devsys's own install, every file")
    args = ap.parse_args()
    work = args.keep or tempfile.mkdtemp(prefix="installcheck")
    os.makedirs(work, exist_ok=True)
    global WDK
    WDK = os.path.abspath(args.wdk) if args.wdk else None
    if WDK and not args.mame:
        sys.exit(compare_copy(work, args))
    if args.mame:
        rc = mame(work)
        if not args.keep:
            shutil.rmtree(work)
        sys.exit(rc)
    cdsk = os.path.join(work, "card.dsk")
    idsk = os.path.join(work, "install.dsk")
    image = os.path.join(DEVSYS, f"boot/wildbits/l2/l2_wildbits_devsys{args.platform}.dsk")
    subprocess.run([sys.executable, os.path.join(HERE, "card.py"), "build", "--platform",
                    args.platform, "--image", image, "--out", cdsk], check=True,
                   stdout=subprocess.DEVNULL)
    install(image, idsk, args.platform)
    base, c, i = walk(image), walk(cdsk), walk(idsk)
    bad = 0
    for name in sorted(set(c) | set(i)):
        if name in c and name in i:
            if not same(c[name], i[name]):
                print(f"DIFFERENT  {name}")
                bad += 1
        elif name in c:
            if name.startswith(CARD_ONLY):
                print(f"card only  {name} (its test files)")
            else:
                print(f"MISSING    {name} (on the card, not installed)")
                bad += 1
        elif name.startswith(INSTALL_ONLY):
            pass
        else:
            print(f"EXTRA      {name} (installed, not on the card)")
            bad += 1
    ours = sum(1 for n in i if n not in base or base[n] != i[n])
    print(f"installcheck: {ours} files written by make install; "
          + ("all as on the card" if not bad else f"{bad} problems"))
    if not args.keep:
        shutil.rmtree(work)
    sys.exit(1 if bad else 0)


def compare_copy(work, args):
    """The exported copy's install against devsys's, file for file."""
    image = os.path.join(DEVSYS, f"boot/wildbits/l2/l2_wildbits_devsys{args.platform}.dsk")
    ddsk, wdsk = os.path.join(work, "devsys.dsk"), os.path.join(work, "wdk.dsk")
    install(image, ddsk, args.platform, wdk=None)
    globals()["WDK"], keep = None, WDK
    install(image, wdsk, args.platform, wdk=keep)
    base, d, w = walk(image), walk(ddsk), walk(wdsk)
    bad = 0
    for name in sorted(set(d) | set(w)):
        if name not in w:
            print(f"MISSING    {name} (devsys installs it, the copy doesn't)")
        elif name not in d:
            print(f"EXTRA      {name} (the copy installs it, devsys doesn't)")
        elif same(d[name], w[name]):
            continue
        else:
            print(f"DIFFERENT  {name}")
        bad += 1
    ours = sum(1 for n in w if n not in base or base[n] != w[n])
    print(f"installcheck --wdk: {ours} files written from the copy; "
          + ("all as devsys installs them" if not bad else f"{bad} problems"))
    if not args.keep:
        shutil.rmtree(work)
    return 1 if bad else 0


if __name__ == "__main__":
    main()
