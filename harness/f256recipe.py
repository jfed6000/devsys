#!/usr/bin/env python3
"""f256recipe - step 30 (D124): NitrOS9's wildbits Level 2 build as a
makefile for our make, to build NitrOS9 on the F256 with was and wlink.

The recipe is generated, never written by hand, from a dry run of the
real GNU make recipe (lwdiff's collect: every lwasm, lwar and lwlink
command with its flags after every ifeq and +=, in build order), so it
can't drift from it. It writes, under the output directory:

  files.txt       host file -> disk path, for each file the build reads
  f256/makefile   one rule per assembly, library, link and merge
  f256/O1 ...     was options, one file per distinct set of flags
  f256/buildinfo, builddate, buildsuffix, OBJ/diag*.inc
                  the files the GNU recipe makes with shell commands
  f256/PAD        $FF bytes put before the bootfile's modules, as
                  smartpad256 (os9 padrom -b) does (size from the host build)
  README          how the build runs and what it leaves out
  host/           the same layout on Linux, built with host was and wlink

On the disk the trees keep their real relative layout under one
directory (default /dd/N9B): nitros9/ and nitros9-languages/. make runs
in nitros9/ ("make -f f256/makefile"), so every path in the makefile and
the options files is relative to the NitrOS9 root, and a use file is
found as lwasm finds it: the including file's directory first (D126).
The recipe directory (lwasm's -I.) is f256/, its .mods/.obj/.lib are
f256/MODS, OBJ, LIB.

Usage:
    python3 harness/f256recipe.py                  # main, k2; build and check on Linux
    python3 harness/f256recipe.py --platform jr2
    python3 harness/f256recipe.py --nitros9 DIR --out DIR

The check compares every output of the host run with lwasm and lwlink's
(lwdiff's ref/ in the same work directory: run lwdiff with --work first).
"""
import argparse
import collections
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEVSYS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import lwdiff                                           # noqa: E402

MAIN = os.path.expanduser("~/projects/wild/main/nitros9")
WAS = os.path.join(DEVSYS, "was/build/unix/was")
WLINK = os.path.join(DEVSYS, "wlink/wlink")
MODJOIN = os.path.join(DEVSYS, "modjoin/modjoin")
LWASM = os.path.expanduser("~/projects/coco-shelf/bin/lwasm.orig")

# build-modular-basic09.py's parts, in order, and its lwasm pragmas
B09PARTS = ["comand", "compil", "binder", "stmts", "exprsn", "cnvio"]
B09PRAGMAS = "pcaspcr,nosymbolcase,condundefzero,undefextern,dollarnotlocal,noforwardrefmax".split(",")

BUILD = "f256"          # the recipe directory on the disk (lwasm's ".")
CMDMAX = 199            # a command line make hands the shell (the stock shell's 200)
DEPMAX = 200            # a dependency line in the makefile (make's LZ is 1,024)
MAXPAGES = 158          # smartpad256's ceiling (40,448 bytes)
NAMECH = re.compile(r"^[A-Za-z0-9_$][A-Za-z0-9_$.\-]{0,28}$")   # F$PrsNam, RBF's 29


class Recipe:
    def __init__(self, nitros9, platform, work):
        self.nitros9 = os.path.abspath(nitros9)
        self.languages = os.path.join(os.path.dirname(self.nitros9), "nitros9-languages")
        self.recipe = os.path.join(self.nitros9, "recipes/wildbits/l2")
        self.platform = platform
        self.work = work
        self.files = {}                 # disk path -> host path
        self.rules = []                 # (target, deps, kind, data)
        self.opts = {}                  # options text -> name
        self.skipped = []               # what the native build leaves out, and why
        self.hostobj = {}               # an assembly's host output -> its disk path

    # ------------------------------------------------------------ paths

    def disk(self, host, cwd=None):
        """A host path as a path relative to the NitrOS9 root on the disk."""
        p = os.path.normpath(os.path.join(cwd or self.recipe, host))
        sysdir = os.path.join(self.work, "sysdir")
        for root, to in ((os.path.join(self.recipe, ".mods"), BUILD + "/MODS"),
                         (os.path.join(self.recipe, ".obj"), BUILD + "/OBJ"),
                         (os.path.join(self.recipe, ".lib"), BUILD + "/LIB"),
                         (self.recipe, BUILD),
                         (sysdir, BUILD + "/SYS"),
                         (self.nitros9, ""),
                         (self.languages, "../nitros9-languages")):
            if p == root or p.startswith(root + "/"):
                rest = p[len(root) + 1:]
                return "/".join(x for x in (to, rest) if x)
        sys.exit(f"f256recipe: {p} is outside the trees")

    def put(self, host, cwd=None):
        d = self.disk(host, cwd)
        if self.files.setdefault(d, host) != host:
            sys.exit(f"f256recipe: {d} would be two files: {self.files[d]} and {host}")
        return d

    # ------------------------------------------------------------ jobs

    def uses(self, job):
        """Every file an assembly reads: its source and what it uses, found
        as lwasm (and was since D126) finds them: the including file's
        directory, then the -I directories in order."""
        def find(name, here):
            for d in [here] + job["includes"]:
                q = os.path.normpath(os.path.join(d, name))
                if os.path.isfile(q) or q in self.genfiles:
                    return q
            return None
        seen, stack = [], [job["source"]]
        while stack:
            path = stack.pop()
            if path in seen:
                continue
            seen.append(path)
            if path in self.genfiles:       # made by the build: no use lines
                continue
            for line in open(path, encoding="latin-1"):
                t = line.split()
                if line[:1].isspace() and len(t) >= 2 and \
                        t[0].lower() in ("use", "include", "includebin"):
                    q = find(t[1], os.path.dirname(path))
                    if q:
                        stack.append(q)
        return seen

    def optfile(self, lines):
        text = "\n".join(lines) + "\n"
        if text not in self.opts:
            self.opts[text] = f"{BUILD}/O{len(self.opts) + 1}"
        return self.opts[text]

    def output(self, job):
        """Where an assembly's output goes on the disk."""
        cwd, out = job["cwd"], job["output"]
        if "diskout" in job:                # a Basic09 part (basic09())
            return job["diskout"]
        if cwd == self.recipe or cwd == os.path.join(self.work, "sysdir"):
            return self.disk(out, cwd)
        sub = {"fonts": "FONTS", "backgrounds": "BACK"}.get(os.path.basename(cwd), "B09")
        return f"{BUILD}/{sub}/{os.path.basename(out)}"

    # ------------------------------------------------------------ build

    def collect(self):
        jobs = lwdiff.collect(self.nitros9, "l2", self.platform, self.work)
        self.jobs = jobs
        self.dryrun = lwdiff.dry_lines(open(os.path.join(self.work, "dryrun.txt")).read())
        self.generated()
        consts = [j for j in jobs if lwdiff.is_constants_object(j)]
        objs = [j for j in jobs if j["format"] == "obj" and j not in consts]
        mods = [j for j in jobs if j["format"] != "obj"]
        self.byobj = {}
        for j in consts + objs + mods:
            self.assembly(j, consts if j in objs else [])
        self.links()
        self.merges()
        self.basic09()

    def generated(self):
        """The files the GNU recipe makes with shell commands: buildinfo,
        builddate, buildsuffix as its phony buildinfo target writes them
        (the tree's commit date, short hash and branch), exactly what
        lwdiff's reference run read (lwdiff.build_texts); never a copy an
        earlier real build left in the recipe directory (D127)."""
        gen = os.path.join(self.work, "f256gen")
        os.makedirs(os.path.join(gen, "OBJ"), exist_ok=True)
        texts = lwdiff.build_texts(self.nitros9)
        for name, text in texts.items():
            with open(os.path.join(gen, name), "w") as f:
                f.write(text)
            self.files[f"{BUILD}/{name}"] = os.path.join(gen, name)
        for g in lwdiff.GEN_CMDS:
            path = os.path.join(gen, "OBJ", g["name"])
            with open(path, "w") as f:
                subprocess.run(g["cmd"], shell=True, cwd=g["cwd"], stdout=f, env=lwdiff.clean_env())
            self.files[f"{BUILD}/OBJ/{g['name']}"] = path
        self.genfiles = {os.path.join(self.recipe, n) for n in texts} | \
            {os.path.join(self.recipe, ".obj", g["name"]) for g in lwdiff.GEN_CMDS}

    def assembly(self, job, consts):
        deps = [self.disk(p) if p in self.genfiles else self.put(p) for p in self.uses(job)]
        incs = [self.disk(d) or "." for d in job["includes"]]
        defs = [self.byobj[c["id"]] for c in consts]
        lines = ["--lwasm"] + [f"-D{d}" for d in job["defines"]]
        if job["pragmas"]:
            lines.append("--pragma=" + ",".join(job["pragmas"]))
        lines += [f"--defs={d}" for d in defs] + [f"-i={d}" for d in incs]
        opt = self.optfile(lines)
        out = self.output(job)
        self.byobj[job["id"]] = out
        self.hostobj[os.path.normpath(os.path.join(job["cwd"], job["output"]))] = out
        src = deps[0]
        self.rules.append((out, list(dict.fromkeys(deps + [opt] + defs)), "was",
                           {"src": src, "opt": opt, "id": job["id"]}))

    def links(self):
        """lwar becomes merge (a ROF library is its members one after
        another); lwlink becomes wlink with the libraries and objects in
        the same order, its output straight into MODS (the GNU recipe
        links into . and moves it)."""
        for c in lwdiff.LINK_CMDS:
            files = [a for a in c["argv"][1:] if not a.startswith("-")]
            if c["tool"] == "lwar":
                lib = os.path.basename(files[0])[3:-2]           # libX.a -> X
                members = [self.hostobj[os.path.normpath(os.path.join(c["cwd"], f))]
                           for f in files[1:]]
                self.merge(f"{BUILD}/LIB/{lib}.l", members, "lib")
                continue
            seq, name = [], None
            for a in c["argv"][1:]:
                if a.startswith("-l"):
                    seq.append(f"-l={BUILD}/LIB/{a[2:]}.l")
                elif a.startswith("-o"):
                    name = a[2:]
                elif not a.startswith("-") and a.endswith(".o"):
                    seq.append(self.hostobj[os.path.normpath(os.path.join(c["cwd"], a))])
            out = f"{BUILD}/MODS/{name}"
            deps = [s[3:] if s.startswith("-l=") else s for s in seq]
            self.rules.append((out, deps, "wlink", {"args": seq, "name": name}))

    def merge(self, out, inputs, kind, pad=None):
        """merge INPUTS >OUT, in groups that keep each command under
        CMDMAX (merge is assembly: no argument limit but the line's)."""
        head = "merge "
        groups, cur = [], []
        for i in inputs:
            if cur and len(head + " ".join(cur + [i]) + " >" + out + ".9") > CMDMAX:
                groups.append(cur)
                cur = []
            cur.append(i)
        groups.append(cur)
        if len(groups) == 1:
            self.rules.append((out, list(inputs), "merge", {"inputs": inputs, "kind": kind}))
            return
        parts = []
        for n, g in enumerate(groups):
            parts.append(f"{out}.{n}")
            self.rules.append((parts[-1], g, "merge",
                               {"inputs": g, "kind": "lib" if kind == "lib" else "part"}))
        self.rules.append((out, parts, "merge", {"inputs": parts, "kind": kind}))

    def merges(self):
        """The recipe's cat commands: the bootfile, shell, utilpak1."""
        for line in self.dryrun:
            m = re.match(r"cat (\.mods/\S+(?: \.mods/\S+)*)\s*>\s*(\S+)$", line)
            if not m:
                continue
            ins = [self.disk(p) for p in m.group(1).split()]
            out = m.group(2)
            if out.endswith(".tmp"):              # utilpak1.tmp: checked, then moved
                out = out[:-4]
            if out == "bootfile":
                self.bootmods = ins
                self.merge(f"{BUILD}/MODS/bootmods", ins, "boot")
                self.rules.append((f"{BUILD}/bootfile", [f"{BUILD}/PAD", f"{BUILD}/MODS/bootmods"],
                                   "merge", {"inputs": [f"{BUILD}/PAD", f"{BUILD}/MODS/bootmods"],
                                             "kind": "pad"}))
                continue
            self.merge(self.disk(out), ins, "cat")

    def basic09(self):
        """The Basic09 family (D129). NitrOS9's recipe runs Python
        (build-modular-basic09.py): six parts assembled apart, joined,
        the first part's header rewritten (size, a table of where the
        others start at $0F, parity, CRC). Here: six was rules and one
        modjoin rule each, outputs in f256/B09/Vn. The recipe's cp of a
        module into .mods becomes a merge of one file into f256/MODS."""
        dirs, steps, cps, alias = [self.recipe], [], [], {}
        for line in self.dryrun:
            m = re.match(r"make\[\d+\]: (Entering|Leaving) directory '(.*)'", line)
            if m:
                if m.group(1) == "Entering":
                    dirs.append(m.group(2))
                elif len(dirs) > 1:
                    dirs.pop()
                continue
            m = re.match(r"python3 (\S*build-modular-basic09\.py) (basic09|runb) (\S+)((?: -D\S+)*)\s*$", line)
            if m:
                steps.append((dirs[-1], m.group(1), m.group(2), m.group(3), m.group(4).split()))
                continue
            m = re.match(r"cp (\S+) \.mods/(\S+)$", line)
            if m:
                cps.append((os.path.normpath(os.path.join(dirs[-1], m.group(1))), m.group(2)))
                continue
            m = re.match(r"cp (\S+) (\S+)$", line)      # basic09: microware/ to basic09/
            if m:
                alias[os.path.normpath(os.path.join(dirs[-1], m.group(2)))] = \
                    os.path.normpath(os.path.join(dirs[-1], m.group(1)))
            elif re.match(r"python3 \S*build-modular", line):
                self.skipped.append(line.strip())
        joined = {}
        for n, (cwd, script, mode, outname, extra) in enumerate(steps, 1):
            src = os.path.dirname(os.path.normpath(os.path.join(cwd, script)))
            defs = ["NOS9VER=", "NOS9MAJ=", "NOS9MIN="] + (["INCLUDED=6"] if mode == "runb" else []) + \
                [d[2:] for d in extra]
            ref = os.path.join(self.work, "b09ref", f"V{n}")
            parts = []
            for m in B09PARTS:
                md = list(defs)             # the script's per-part defines
                if "L2B09RT=1" in defs and m in ("compil", "binder"):
                    md.append("INCLUDED=6")
                if "L2B09CC=1" in defs and m == "exprsn":
                    md.append("INCLUDED=3")
                job = {"cwd": src, "source": os.path.join(src, m + ".asm"), "argv": [],
                       "includes": [src, os.path.join(self.nitros9, "defs")], "defines": md,
                       "pragmas": B09PRAGMAS, "format": "os9", "output": f"V{n}/{m}",
                       "id": f"b09.V{n}.{m}", "diskout": f"{BUILD}/B09/V{n}/{m}",
                       "ref": os.path.join(ref, ".modular-build", mode, m)}
                self.jobs.append(job)
                self.assembly(job, [])
                parts.append(job["diskout"])
            joined[os.path.normpath(os.path.join(cwd, outname))] = (parts, {
                "script": os.path.normpath(os.path.join(cwd, script)), "mode": mode,
                "outname": outname, "extra": extra, "refdir": ref,
                "ref": os.path.join(ref, outname)})
        for srcfile, name in cps:
            out = f"{BUILD}/MODS/{name}"
            while srcfile in alias and srcfile not in joined and srcfile not in self.hostobj:
                srcfile = alias[srcfile]
            if srcfile in joined:
                parts, data = joined.pop(srcfile)
                self.rules.append((out, parts, "modjoin", dict(data, inputs=parts, table=15)))
            elif srcfile in self.hostobj:
                self.merge(out, [self.hostobj[srcfile]], "cat")
            else:
                self.skipped.append(f"cp {srcfile} .mods/{name}")
        for srcfile, (parts, data) in joined.items():     # joined but never copied
            self.rules.append((f"{BUILD}/B09/{os.path.basename(srcfile)}", parts, "modjoin",
                               dict(data, inputs=parts, table=15)))

    def b09dirs(self):
        return sorted({os.path.dirname(o) for o, _, k, d in self.rules
                       if k == "was" and o.startswith(f"{BUILD}/B09/")})

    def b09_reference(self):
        """Run NitrOS9's own script for each Basic09 variant, with lwasm
        (not the PATH wrapper that adds listings): its parts and its
        joined module are the reference."""
        bindir = os.path.join(self.work, "b09bin")
        os.makedirs(bindir, exist_ok=True)
        lw = os.path.join(bindir, "lwasm")
        if not os.path.islink(lw):
            os.symlink(LWASM, lw)
        env = lwdiff.clean_env()
        env["NITROS9DIR"] = self.nitros9
        env["PATH"] = bindir + os.pathsep + env["PATH"]
        fails = []
        for out, deps, kind, data in self.rules:
            if kind != "modjoin":
                continue
            shutil.rmtree(data["refdir"], ignore_errors=True)
            os.makedirs(data["refdir"])
            p = subprocess.run([sys.executable, data["script"], data["mode"], data["ref"]] + data["extra"],
                               cwd=data["refdir"], env=env, capture_output=True, text=True)
            if p.returncode or not os.path.exists(data["ref"]):
                fails.append((out, (p.stdout + p.stderr)[-300:]))
        return fails

    # ------------------------------------------------------------ write

    def names_ok(self):
        bad, lower = [], {}
        paths = set(self.files) | {r[0] for r in self.rules} | set(self.opts.values()) | \
            set(getattr(self, "makenames", ()))
        for p in paths:
            for part in p.split("/"):
                if part not in ("..",) and not NAMECH.match(part):
                    bad.append(f"{p}: '{part}' isn't an OS-9 name")
            k = p.lower()
            if lower.setdefault(k, p) != p:
                bad.append(f"{p} and {lower[k]} are one name on OS-9")
        return sorted(set(bad))

    HEAD = ["* NitrOS9 wildbits Level 2, {platform}, for devsys's make (step 30, D124).",
            "* Generated by devsys harness/f256recipe.py from the GNU recipe's dry run:",
            "* don't edit. Run from the NitrOS9 root: make -f f256/makefile"]

    def makefiles(self, budget):
        """The top makefile and the stage makefiles M1, M2 ... Our make
        has no banking: its names, dependencies and commands live in its
        data area (about 40K), so the rules are cut, in build order, into
        stages each run by a make of its own; a stage's inputs from
        earlier stages are plain files to it."""
        stages, cur, used = [], [], 0
        for rule in self.rules:
            cost = self.cost(rule, cur)
            if cur and used + cost > budget:
                stages.append(cur)
                cur, used = [], 0
                cost = self.cost(rule, cur)
            cur.append(rule)
            used += cost
        stages.append(cur)
        head = [h.format(platform=self.platform) for h in self.HEAD]
        out = {}
        names = [f"S{n + 1}" for n in range(len(stages))]
        top = head + ["* Each stage is a make of its own (memory); S1 ... are never files.", ""]
        top += self.deplines("all", names) + [""]
        for n, st in enumerate(stages):
            top += [f"{names[n]}:", f"\tmake -f {BUILD}/M{n + 1}"]
            L = head + [f"* Stage {n + 1} of {len(stages)}.", ""]
            L += self.deplines("all", [r[0] for r in st]) + [""]
            for o, deps, kind, data in st:
                L += self.deplines(o, deps)
                L[-1] += "\n\t" + self.command(o, kind, data)
            out[f"{BUILD}/M{n + 1}"] = "\n".join(L) + "\n"
        out[f"{BUILD}/makefile"] = "\n".join(top) + "\n"
        return out, stages

    @staticmethod
    def cost(rule, cur):
        """Roughly what make allocates for a rule (names it hasn't seen in
        this stage, a dependency record each, the command); only for
        cutting stages: the model's make -n is the proof."""
        seen = {x for r in cur for x in [r[0]] + r[1]}
        o, deps, _, _ = rule
        c = 30 + 12 * len(deps) + 90
        for x in [o] + deps:
            if x not in seen:
                c += 24 + len(x)
                seen.add(x)
        return c

    def deplines(self, target, deps):
        lines, cur = [], f"{target}:"
        for d in deps:
            if len(cur) + 1 + len(d) > DEPMAX:
                lines.append(cur)
                cur = f"{target}:"
            cur += " " + d
        lines.append(cur)
        return lines

    def command(self, out, kind, data):
        """The command, the output as $@ (set by make for each target)."""
        if kind == "was":
            c = f"was {data['src']} --args={data['opt']} -o=$@"
        elif kind == "wlink":
            c = "wlink " + " ".join(data["args"]) + f" -o=$@ -n={data['name']}"
        elif kind == "modjoin":
            c = f"modjoin -t={data['table']} $@ " + " ".join(data["inputs"])
        else:
            c = "merge " + " ".join(data["inputs"]) + " >$@"
        if len(c.replace("$@", out)) > CMDMAX:
            sys.exit(f"f256recipe: a command is {len(c)} characters: {c}")
        return c

    def model_make(self, top, files):
        """Each makefile read by the 6809 make, in the model, with -n:
        proves it fits make's memory and parses. Returns problems."""
        bad = []
        os.makedirs(os.path.join(os.path.dirname(top), "SYS"), exist_ok=True)
        with open(os.path.join(os.path.dirname(top), "SYS", "make.default"), "wb") as f:
            f.write(open(os.path.join(DEVSYS, "make", "make.default"), "rb").read().replace(b"\n", b"\r"))
        for name, text in files.items():
            with open(os.path.join(top, name), "wb") as f:
                f.write(text.encode().replace(b"\n", b"\r"))
        for name in files:
            if name.endswith("/makefile"):
                continue
            p = subprocess.run([sys.executable, os.path.join(HERE, "os9run.py"),
                                "--root", os.path.dirname(top), "--cwd", os.path.basename(top),
                                "--stats", os.path.join(DEVSYS, "native/bin/make"), "-n", "-f", name],
                               env=lwdiff.clean_env(), capture_output=True, text=True, errors="replace")
            if p.returncode or "No memory" in p.stdout + p.stderr:
                tail = (p.stdout + p.stderr).strip().splitlines()
                bad.append((name, tail[-3] if len(tail) >= 3 else " ".join(tail)))
        return bad

    # ------------------------------------------------------------ host run

    def host(self, root):
        """The same build on Linux in the disk's layout, with host was and
        wlink: proves the recipe and is the reference for the F256."""
        if os.path.exists(root):
            shutil.rmtree(root)
        top = os.path.join(root, "nitros9")
        for d, h in self.files.items():
            t = os.path.normpath(os.path.join(top, d))
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copyfile(h, t)
        for text, name in self.opts.items():
            with open(os.path.join(top, name), "w") as f:
                f.write(text)
        for sub in ("MODS", "OBJ", "LIB", "SYS", "FONTS", "BACK", "B09"):
            os.makedirs(os.path.join(top, BUILD, sub), exist_ok=True)
        for d in self.b09dirs():
            os.makedirs(os.path.join(top, d), exist_ok=True)
        fails = []
        for out, deps, kind, data in self.rules:
            t = os.path.join(top, out)
            if kind == "was":
                argv = [WAS, data["src"], f"--args={data['opt']}", f"-o={out}"]
            elif kind == "wlink":
                argv = [WLINK] + data["args"] + [f"-o={out}", f"-n={data['name']}"]
            elif kind == "modjoin":
                argv = [MODJOIN, f"-t={data['table']}", out] + data["inputs"]
            else:
                if data["kind"] == "pad":
                    self.pad(top)
                with open(t, "wb") as f:
                    for i in data["inputs"]:
                        p = os.path.join(top, i)
                        if os.path.exists(p):
                            f.write(open(p, "rb").read())
                continue
            p = subprocess.run(argv, cwd=top, env=lwdiff.clean_env(), capture_output=True)
            if p.returncode or not os.path.exists(t):
                fails.append((out, (p.stdout + p.stderr).decode("latin-1")))
        return top, fails

    def pad(self, top):
        """smartpad256: whole pages, past the counts the kernel can't
        reserve (N mod 32 = 31 or 0), $FF bytes at the front."""
        size = os.path.getsize(os.path.join(top, BUILD, "MODS", "bootmods"))
        pages = safe = (size + 255) // 256
        while safe % 32 in (31, 0):
            safe += 1
        if safe > MAXPAGES:
            sys.exit(f"f256recipe: the bootfile needs {safe} pages, over {MAXPAGES}")
        n = safe * 256 - size
        with open(os.path.join(top, BUILD, "PAD"), "wb") as f:
            f.write(b"\xff" * n)
        self.files[f"{BUILD}/PAD"] = os.path.join(top, BUILD, "PAD")
        self.padinfo = (size, pages, safe, n)

    # ------------------------------------------------------------ check

    def check(self, top):
        """Each host output against lwasm's and lwlink's (lwdiff's ref/)."""
        ref = os.path.join(self.work, "ref")
        res = collections.Counter()
        bad = []

        def same(a, b, rof=False, crc=0):
            if a == b:
                return True
            if rof:
                return a[:7] + a[12:] == b[:7] + b[12:]
            return lwdiff.dtb_only(a, b, crc)
        refof = {}
        for out, deps, kind, data in self.rules:
            mine = os.path.join(top, out)
            if kind == "was":
                job = next(j for j in self.jobs if j["id"] == data["id"])
                r = job.get("ref") or os.path.join(ref, data["id"])
                rof = job["format"] == "obj"
                if rof:                 # lwasm's objects are LWOBJ: compared after linking
                    res["object (linked below)"] += 1
                    continue
                refof[out] = r
            elif kind == "wlink":
                r = os.path.join(ref, "_link", data["name"])
                refof[out] = r
            elif kind == "modjoin":
                r = data["ref"]             # build-modular-basic09.py's own
                refof[out] = r
            else:
                if data["kind"] == "lib":
                    res["library"] += 1
                    continue
                # a merge of modules: the reference is lwasm's modules joined
                parts = []
                for i in data["inputs"]:
                    if i == f"{BUILD}/PAD":
                        parts.append(open(os.path.join(top, i), "rb").read())
                    elif i in refof and os.path.exists(refof[i]):
                        parts.append(open(refof[i], "rb").read())
                    else:
                        parts = None
                        break
                if parts is None:
                    bad.append((out, "no reference for an input"))
                    continue
                r = os.path.join(self.work, "f256ref", out.replace("/", "_"))
                os.makedirs(os.path.dirname(r), exist_ok=True)
                with open(r, "wb") as f:
                    f.write(b"".join(parts))
                refof[out] = r
            if not os.path.exists(mine):
                bad.append((out, "not built"))
                continue
            if not os.path.exists(r):
                bad.append((out, "no lwasm/lwlink reference"))
                continue
            a, b = open(mine, "rb").read(), open(r, "rb").read()
            if a == b:
                res[kind + " identical"] += 1
            elif kind != "was" and self.dtb_masked(a, b):
                res[kind + " identical but for the link date and CRC"] += 1
            else:
                bad.append((out, f"differs ({len(a)} bytes, reference {len(b)})"))
        return res, bad

    @staticmethod
    def dtb_masked(a, b):
        """Equal but for wlink's dtb (linked programs carry the link date)
        and each module's CRC: compare module by module."""
        if len(a) != len(b):
            return False
        i = 0
        while i < len(a):
            if a[i:i + 2] != b"\x87\xcd":
                return a[i:] == b[i:]
            size = (a[i + 2] << 8) | a[i + 3]
            if size < 3 or a[i:i + 4] != b[i:i + 4]:
                return False
            if not lwdiff.dtb_only(a[i:i + size], b[i:i + size], 3):
                return False
            i += size
        return True


# ---------------------------------------------------------------- the F256

DISKROOT = "N9B"                # /dd/N9B/nitros9, /dd/N9B/nitros9-languages


def disk_name(d):
    """A path relative to the NitrOS9 root as a path on the image."""
    return os.path.normpath(os.path.join(DISKROOT, "nitros9", d))


GO = """-x
* Step 30: build NitrOS9 here with was, wlink, merge and make (D127)
chd /dd/N9B/nitros9
date -t >/dd/N9B/T0
make -f f256/makefile
date -t >/dd/N9B/T1
echo NitrOS9 build finished, start and end times:
list /dd/N9B/T0 /dd/N9B/T1
"""


def stage(r, rec, files, dsk):
    """The trees, the recipe and /dd/N9B/go on an image (os9 tools)."""
    import time
    import native
    t0 = time.time()
    puts = {}                                       # image path -> host file
    for d, h in r.files.items():
        puts[disk_name(d)] = h
    for name in list(files) + list(r.opts.values()):    # makefiles, options files
        puts[disk_name(name)] = os.path.join(rec, name)
    puts[disk_name(BUILD + "/README")] = os.path.join(rec, BUILD, "README")
    go = os.path.join(rec, "go")
    open(go, "w").write(GO)
    puts[DISKROOT + "/go"] = go
    dirs = {os.path.dirname(x) for x in puts} | \
        {disk_name(BUILD + "/" + s) for s in ("MODS", "OBJ", "LIB", "SYS", "FONTS", "BACK", "B09")} | \
        {disk_name(d) for d in r.b09dirs()}
    alld = set()
    for d in dirs:
        while d and d not in alld:
            alld.add(d)
            d = os.path.dirname(d)
    for d in sorted(alld, key=lambda x: x.count("/")):
        native.os9("makdir", f"{dsk},{d}", check=False)
    for t, h in sorted(puts.items()):
        native.os9("del", f"{dsk},{t}", check=False)
        native.put(h, f"{dsk},{t}", text=native.is_text(h))
    print(f"  staged {len(puts)} files in {len(alld)} directories ({time.time() - t0:.0f} s)")


def compare(r, top, dsk, where):
    """Every output on the image against the host build: modules and
    merges byte for byte, objects but for their assembly date (and
    wbinfo's dtb), links but for wbinfo's date and CRC, a library equal
    to its members from the image joined. Returns True if all are right."""
    import native
    got = os.path.join(r.work, "f256got")
    shutil.rmtree(got, ignore_errors=True)
    nat = {}
    for out, deps, kind, data in r.rules:
        f = os.path.join(got, out)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        nat[out] = open(f, "rb").read() if native.get(f"{dsk},{disk_name(out)}", f) else None
    res, bad = collections.Counter(), []
    fmt = {r.byobj[j["id"]]: j["format"] for j in r.jobs}
    for out, deps, kind, data in r.rules:
        a = nat[out]
        hp = os.path.join(top, out)
        h = open(hp, "rb").read() if os.path.exists(hp) else None
        if a is None:
            bad.append((out, "not built"))
            continue
        if kind == "was" and fmt.get(out) == "obj":
            ok = bool(h) and (native.rof_equal(a, h) or native.only_dtb(a[12:], h[12:]))
            res["object identical but for its assembly date" if ok and a != h else "object identical"] += ok
        elif kind == "was":
            ok = a == h
            res["module identical"] += ok
        elif kind == "wlink":
            ok = a == h or (h is not None and r.dtb_masked(a, h))
            res["link identical" if a == h else "link identical but for its date and CRC"] += ok
        elif kind == "modjoin":
            ok = a == h
            res["modjoin identical"] += ok
        else:
            ins = [nat.get(i) if i in nat else
                   (open(os.path.join(top, i), "rb").read() if os.path.exists(os.path.join(top, i)) else None)
                   for i in data["inputs"]]
            ok = None not in ins and a == b"".join(ins)
            if data["kind"] not in ("lib",):
                ok = ok and a == h
            res["library merge right" if data["kind"] == "lib" else "merge identical"] += ok
        if not ok:
            bad.append((out, f"differs ({len(a)} bytes, host {len(h) if h else 'none'})"))
    times = [(native.os9_text(f"{dsk},{DISKROOT}/T{k}") or "").strip() for k in range(2)]
    for o, why in bad[:20]:
        print(f"  {where}: {o}: {why}")
    try:
        import datetime
        ts = [datetime.datetime.strptime(t, "%B %d, %Y  %H:%M:%S") for t in times]
        print(f"  build time: {(ts[1] - ts[0]).total_seconds() / 60:.1f} min ({times[0]} to {times[1]})")
    except (ValueError, IndexError):
        print(f"  clock: {times}")
    print(f"  {where}: {', '.join(f'{v} {k}' for k, v in sorted(res.items()))}")
    print(f"f256recipe {where}: {'all good' if not bad else 'PROBLEMS'} "
          f"({len(r.rules) - len(bad)} of {len(r.rules)} outputs right)")
    return not bad


def mame(r, rec, top, files, seconds, keep):
    """Step 30 on the F256 (Jr2 in MAME): the trees and the recipe on a
    copy of the test disk, /dd/N9B/go run by its startup (as on the card),
    then every output compared with the host build's."""
    import native
    native.WORK = os.path.join(r.work, "f256mame")
    shutil.rmtree(native.WORK, ignore_errors=True)
    os.makedirs(native.WORK)
    if subprocess.run(["make", "-s", "-f", "GNUmakefile"], cwd=native.NATIVE).returncode:
        sys.exit("native build failed")
    dsk = os.path.join(native.WORK, "test.dsk")
    native.make_image(native.IMAGE, dsk)
    stage(r, rec, files, dsk)
    lines = ["-x", f"chd /dd/{DISKROOT}", "shell <go >/dd/T/MOUT >>/dd/T/MERR",
             f"echo done >/dd/T/{native.MARKER}"]
    st = os.path.join(native.WORK, "startup")
    open(st, "w").write("\n".join(lines) + "\n")
    native.put(st, f"{dsk},startup", text=True)
    finished = native.run_mame(dsk, seconds)
    err = (native.os9_text(f"{dsk},T/MERR") or "").strip()
    if err:
        print("  make's errors: " + err[-400:].replace("\n", " | "))
    ok = compare(r, top, dsk, "mame") and finished
    if not keep:
        os.remove(dsk)
    return ok


def card(r, rec, files, out):
    """The K2 card (card.py build) with the step 30 tree added: the owner
    types "chd /dd/N9B" and "shell <go", then reads the card back."""
    p = subprocess.run([sys.executable, os.path.join(HERE, "card.py"), "build", "--out", out])
    if p.returncode or not os.path.exists(out):
        sys.exit("card.py build failed")
    stage(r, rec, files, out)
    print(f"f256recipe card: {out}")

README = """NitrOS9 wildbits Level 2 ({platform}) built on the F256 with devsys's
was, wlink, merge and make (step 30, D124).

Generated by devsys harness/f256recipe.py from a dry run of the GNU recipe
in {nitros9}; regenerate it there, don't edit it.

Layout: the NitrOS9 tree and nitros9-languages side by side, only the
files the build reads, in their own relative places. Run from the NitrOS9
root:  make -f f256/makefile

  f256/makefile   runs the stages M1 ... M{stages} in order, each a make of its
                  own (make keeps its rules in its 40K data area)
  f256/O1 ...     was options ({opts} sets of flags), read with --args=
  f256/MODS, OBJ, LIB, SYS, FONTS, BACK, B09
                  the outputs ({rules} rules); f256/bootfile is OS9Boot
  f256/PAD        the $FF bytes smartpad256 puts before the bootfile's
                  modules (its size worked out on Linux)

  f256/B09/V1 ...  the Basic09 family's parts (basic09, runb, l2b09run,
                  l2b09cc): six assemblies each, joined by modjoin into
                  f256/MODS, as NitrOS9's build-modular-basic09.py does

Not built here: the disk itself (format, copy, attr): the outputs are
compared with Linux's.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nitros9", default=MAIN)
    ap.add_argument("--platform", default="k2")
    ap.add_argument("--work", help="lwdiff's work directory (default harness/out/main-PLATFORM)")
    ap.add_argument("--out", help="output (default WORK/f256recipe)")
    ap.add_argument("--budget", type=int, default=20000,
                    help="make's memory a stage may use, by f256recipe's estimate (bytes)")
    ap.add_argument("--no-model", action="store_true", help="don't run make -n in the model")
    ap.add_argument("--mame", action="store_true",
                    help="then build it on the F256 (Jr2 in MAME) and compare with the host build")
    ap.add_argument("--seconds", type=int, default=14400, help="--mame: emulated seconds allowed")
    ap.add_argument("--keep", action="store_true", help="--mame: keep the test image")
    ap.add_argument("--card", metavar="OUT", help="build the K2 card (card.py build) with the tree in /dd/N9B")
    ap.add_argument("--check", metavar="IMAGE", help="compare the outputs on IMAGE (a card read back) with the host build")
    args = ap.parse_args()
    work = os.path.abspath(args.work or os.path.join(HERE, "out", f"main-{args.platform}"))
    os.makedirs(work, exist_ok=True)
    out = os.path.abspath(args.out or os.path.join(work, "f256recipe"))

    r = Recipe(args.nitros9, args.platform, work)
    r.collect()
    reffails = r.b09_reference()
    top, fails = r.host(os.path.join(out, "host"))
    files, stages = r.makefiles(args.budget)
    r.makenames = list(files)
    bad = r.names_ok()
    for b in bad:
        print("  name:", b)

    # the recipe itself
    rec = os.path.join(out, "recipe")
    if os.path.exists(rec):
        shutil.rmtree(rec)
    os.makedirs(os.path.join(rec, BUILD))
    for name, t in files.items():
        with open(os.path.join(rec, name), "w") as f:
            f.write(t)
    text = "".join(files.values())
    for t, name in r.opts.items():
        with open(os.path.join(rec, name), "w") as f:
            f.write(t)
    with open(os.path.join(out, "files.txt"), "w") as f:
        for d in sorted(r.files):
            f.write(f"{r.files[d]}\t{d}\n")
    with open(os.path.join(out, "rules.json"), "w") as f:
        json.dump(r.rules, f, indent=0)
    with open(os.path.join(out, "skipped.txt"), "w") as f:
        f.write("\n".join(r.skipped) + "\n")
    with open(os.path.join(rec, BUILD, "README"), "w") as f:
        f.write(README.format(platform=args.platform, nitros9=r.nitros9, stages=len(stages),
                              opts=len(r.opts), rules=len(r.rules)))

    res, wrong = r.check(top)
    nomem = [] if args.no_model else r.model_make(top, files)
    for o, why in nomem:
        print(f"  make -n in the model: {o}: {why}")
    wrong += nomem
    fails += reffails
    for o, why in fails:
        print(f"  host build: {o}: {why.strip().splitlines()[-1] if why.strip() else 'failed'}")
    for o, why in wrong:
        print(f"  check: {o}: {why}")
    kinds = collections.Counter(k for _, _, k, _ in r.rules)
    longest = max(len(l) for l in text.splitlines())
    edges = sum(len(d) for _, d, _, _ in r.rules)
    print(f"f256recipe: {len(r.rules)} rules ({dict(kinds)}), {len(r.opts)} options files, "
          f"{len(r.files)} files on the disk, {edges} dependencies, "
          f"{len(set(x for _, d, _, _ in r.rules for x in d) | {t for t, _, _, _ in r.rules})} names; "
          f"{len(stages)} stages, makefiles {len(text):,} bytes, longest line {longest}")
    if hasattr(r, "padinfo"):
        s, p, safe, n = r.padinfo
        print(f"  bootfile: {s} bytes of modules, {p} pages, padded to {safe} ({n} bytes of $FF)")
    print(f"  host: {', '.join(f'{v} {k}' for k, v in sorted(res.items()))}")
    if r.skipped:
        print(f"  not built natively: {len(r.skipped)} steps (skipped.txt)")
    ok = not (bad or fails or wrong)
    print(f"f256recipe: {'all good' if ok else 'PROBLEMS'}; output in {out}")
    if args.mame:
        ok = mame(r, rec, top, files, args.seconds, args.keep) and ok
    if args.card:
        card(r, rec, files, os.path.abspath(args.card))
    if args.check:
        ok = compare(r, top, os.path.abspath(args.check), "card") and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
