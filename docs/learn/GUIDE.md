# Maintaining the toolchain primer

`toolchain.html` teaches the reader (the project owner) how the toolchain
works: compilers, assemblers, linkers, object formats, memory, symbol tables.
The reader knows the F256 and NitrOS9 well but is new to toolchain internals.
The page should grow with the project, so the reader always understands the
work being done.

## When to update it

Update the page in the same session as any of these:

- A new concept comes up while working (a new directive, a file format detail,
  an algorithm, an OS call). If you had to explain it to the reader in chat,
  it belongs in the page.
- A decision in `../DESIGN.md` changes something the page explains.
- A new measurement replaces one quoted in the page (symbol counts, sizes,
  lookup costs).
- A roadmap phase finishes. Each phase usually teaches something; see the
  backlog below.

Then add a line to the changelog at the bottom of this file.

## Content rules

1. **Real examples only.** Every listing, hex dump and measurement must come
   from an actual run of the tools. Never type bytes by hand or invent output.
   Put example sources in `examples/`, add the commands to
   `tools/build_examples.sh`, and run it.
2. **Verify hex dumps.** After editing any dump, run
   `tools/build_examples.sh` then `python3 tools/check_hex.py`. Both must
   pass. A new dump needs an entry in `HEX_DUMPS` (and `IGNORE` for any
   timestamp bytes).
   Chapter 9's hashing figures (bucket sizes, comparison counts, the bucket
   25 tree) come from `tools/hash_data.py`; rerun it if the defs or
   `was/symtab.c` change, and update the page to match.
3. **Concept first, then the example.** Say what the thing is and why it
   exists in plain words, then show it in the reader's own files.
4. **Cite real paths** (`level2/wildbits/cmds/gfxstatus.as`,
   `rma/labels.c:621`) so the reader can go and look.
5. **Every new term goes in the glossary** (chapter 14), alphabetically.
6. **Keep "Where this leads" (chapter 13) in step with `DESIGN.md`.** It is a
   one-paragraph summary, not a second roadmap.
7. **Update the footer** with the date and tool versions of the latest runs.

## Writing style

- Short, direct sentences. Active voice. One idea per paragraph.
- Explain why, not just what. The reader asked to understand the reasons.
- Define a term the first time it appears, or link to the glossary.
- No filler: no "it's worth noting", no em-dash asides, no "not X but Y".
- Use "you" for the reader and "we" for the project.

## Page mechanics

- **Chapters** are `<section class="ch" id="...">` with an
  `<h2><span class="num">CHAPTER NN</span>Title</h2>`, plus a matching
  `<li><a href="#id">` in `nav.rail`. Chapters are a learning sequence: put a
  new chapter where it fits in that sequence and renumber the ones after it,
  in both the heading and the rail.
- **Colour meanings are fixed** across the page. Format colours: module =
  amber (`--mod`), lwasm object = teal (`--lwo`), RMA object = violet
  (`--rma`). Hex dump classes: `c-hdr` header, `c-name` names, `c-sym`
  symbols/data, `c-code` code, `c-ref` references/fixups, `c-crc` checksum.
  Reuse these; add a new token only for a genuinely new kind of thing, and
  define it in all three theme blocks.
- **Hex dumps**: add a `var xxxSegs = [["HEX", "class", "label", "meaning"], ...]`
  array in the page script, a `<div class="hex" id="hex-xxx">` and
  `<ul class="legend" id="legend-xxx">` in the chapter, and a
  `render(xxxSegs, "hex-xxx", "legend-xxx")` call.
- **Tables** go inside `<div class="scroll">` so they scroll on phones.
- Every colour comes from a token in the `:root` block; light and dark
  themes must both work. Check the page at phone width (about 400px).
- The page is standalone (opens from disk). Only external resource: Google
  Fonts, with fallback stacks.

## Backlog: topics to add as the work reaches them

| Roadmap phase | Topic for the page |
|---|---|
| 0. Harness | ✅ Chapter 10: differential testing, dry runs, first vs knock-on errors |
| 1. Symbol interface | ✅ Ch 9 "Hiding the table behind an interface"; ch 10 "Testing a change that shouldn't change anything" |
| 2. Compact entries | ✅ Ch 9 "Making the record fit the name", "Checking for memory mistakes" |
| 3. Module mode | ✅ Ch 2 "Two location counters", "The header check byte", "The CRC"; ch 4 "Choosing instruction sizes" |
| 3b. Operand sizing | ✅ "Choosing instruction sizes" (lwasm's settle / worst case / force rule, gfxstatus example, the trial run, fork's shared file offset); ch 6 section-name layout order |
| 4. lwasm syntax | ✅ Ch 4 "Local labels", "Conditions across two passes", "Same symbols, different meaning", "Two dialects in one assembler" |
| 5. Object mode | ✅ Ch 6 "Two linkers, two module layouts", "Choosing library members", "Values only the linker knows"; ch 9 uninitialised memory |
| 6. Long names | ✅ Ch 7 "Long names, end to end" (each tool's limit, the collision example, ROF version and aliases for old libraries, testing for one kind of difference) |
| 7. Native build | ✅ Ch 11 "Running on the F256": cross vs native, bootstrapping, the measured 64K map and the F256's two module limits, K&R traps (member namespace, arguments without prototypes), the host model, testing in MAME |
| 8. Banked blocks | ✅ Ch 9 "Moving the table into banked blocks": handles instead of pointers, the 16-bit handle, the window and its memory map, the two-entries trap, the window-emulation test and its negative control, F$DelRAM at exit, results, "measure before you build" (rlink). Ch 11: the shell's 200-character line, cstart's comma splitting, --args |
| 9. Precompiled defs | ✅ Ch 9 "Saving the defs: precompiled images": what reading the defs changes besides symbols, replaying creations to keep tree shape, cache invalidation (the blunt exact rule, H6309 as the stale-image danger, pass 2's check via the setters), imgcheck and its variants, the 5-slot size limit and stack checks, the peephole optimizer bug (`puls x,u,pc` and a `long` in X) |
| 10. Libraries | ✅ Ch 11 "Building NitrOS9's programs on the F256" (the obj suite's four steps, `merge` as a librarian, `dtb` masking) and the bugs only the F256 showed: a `char` result in half a register (calling convention, `std -2,s` vs `tstb`), two files sharing one stdio buffer, the stack meeting the heap, a shortcut that outlived its pointer, measuring where memory goes (`sbrk` vs `malloc`). Ch 11 "A small model": when the model is wrong. Still open: how rlink searches `.l` files in detail |
| 11. Real hardware | ✅ Ch 11 "Taking it to the real machine" (the card loop, MAME rehearsal, procedure files, #218) and "One program, several processes" (overlays vs processes, reentrancy, F$Fork vs Unix fork, shared blocks through F$MapBlk, the two plans) and the K2's results: identical output, about 17% faster than MAME |
| 12. Room in `was` | ✅ Ch 11 "Measure first: where a C program's data goes" (static data, ibrk heap, stack, sbrk heap; CoCoC's guards; the os9run measurement and its surprises) and "One block of data, six of code" (D37: CondBits, SecNames, getmem on ibrk, las_MEM; three graceful limits). Glossary: ibrk / sbrk, stack, static data |
| any | Macros and `rept`; the 6809 calling conventions used by DCC; how `cstart` sets up a C program |

## Changelog

- 2026-10-02 — Created: chapters 1–11, module and ROF hex dumps, build and
  check tools.
- 2026-10-02 — Added chapter 10, Testing against lwasm (phase 0). Renumbered
  Where this leads → 11, Glossary → 12. Glossary: CRLF, differential testing,
  dry run, knock-on error, reference.
- 2026-10-02 — Chapter 10: added "Holding the test still" (pinned corpus).
- 2026-10-02 — Phase 1: ch 9 interface section; ch 10 regression testing and
  negative controls. Glossary: interface, negative control, refactor,
  regression test.
- 2026-10-02 — Ch 4: "Files bigger than memory" (what streams, what stays in memory).
- 2026-10-02 — Ch 9: replaced "Finding a name quickly" with a full hashing
  section: hash calculator, bucket-size chart, real bucket 25 tree with a
  search path, the algorithm and `symtab.c` code, threaded trees. Data from
  `tools/hash_data.py`. Glossary: binary search tree, collision, hash
  function, threaded tree (and sorted the glossary).
- 2026-10-02 — Ch 9: "What one symbol looks like": struct symblstr, decoded
  smbltyp/locmsk/s_ofst/reftbl from `examples/kinds.a` (built by
  build_examples.sh). Corrected entry size 73 → 76 bytes (179K for fm.asm).
- 2026-10-02 — Phase 2: ch 9 sections on variable-length records (measured
  results from harness/symstats.py) and AddressSanitizer/padding. Glossary:
  AddressSanitizer, padding.
- 2026-10-02 — Phase 3: ch 2 sections on location counters, the header check
  byte (worked XOR table for hello) and the CRC (incl. the 80 0F E3 residue);
  ch 4 "Choosing instruction sizes". Glossary: check byte, location counter,
  XOR; CRC entry expanded.
- 2026-10-02 — Phase 4: four ch 4 sections (local label scopes, the include
  guard and condition replay, precedence differences, the two dialects).
  Glossary: dialect, include guard, local label, operator precedence.
- 2026-10-02 — Phase 5: three ch 6 sections (rlink vs lwlink layouts, library
  member choice, link-time expressions and --defs) and a ch 9 paragraph on
  rlink's uninitialised-memory bug. Glossary: mainline, uninitialised memory.
- 2026-10-02 — Ch 6 "Values only the linker knows": worked examples (F$Exit,
  '0*256+C$SPAC, (Prgrm+Objct)*256 in lwobjdump vs rofdump form), the __os9
  header case (inetd), and play's 8-bit truncation.
- 2026-10-02 — Phase 3b: "Choosing instruction sizes" rewritten with lwasm's
  actual rule and a real example; how las's trial run works; fork() shares file
  offsets. Ch 6: lwlink orders by section name before command line. Glossary:
  trial run, unsettled.
- 2026-10-02 — Phase 6: ch 7 "Long names, end to end". Glossary: alias,
  ROF version.
- 2026-10-02 — Ch 7 "How long can a name be, and why": every name limit in
  the chain and its reason, C89's 31/6 rule (and C99's 63/31), measurements
  from CoCoC and the defs, what a limit costs.
- 2026-10-02 — Phase 7: new chapter 11 "Running on the F256" (cross and
  native, bootstrapping, size table, measured las memory map, the $FD00 and
  F$Fork limits, K&R member namespace and prototype-less arguments, the
  os9run model, MAME results). Renumbered Where this leads → 12, Glossary →
  13; ch 12 mentions phase 8's scope. Glossary: bootstrapping, cross
  compiler, native, prototype.
- 2026-10-02 — Phase 8: ch 9 "Moving the table into banked blocks"; the
  three-part fix table no longer promises one block per bucket; ch 11 notes
  the shell's line limit, cstart's commas and --args; ch 12 updated.
  Glossary: handle, window.
- 2026-10-02 — Phase 10 and the end of phase 8: ch 11 sharding paragraph,
  "Building NitrOS9's programs on the F256" with five bug stories (char
  result in B, shared stdio buffer, stack meets heap, fwrite of a handle,
  measuring memory), "A small model" gains the model-was-wrong case, size
  note under the table; ch 12 updated. New example `examples/charcond.c`
  (built with CoCoC's and devsys's dcc68). Glossary: buffer, calling
  convention, heap, sharding, sign extension.
- 2026-10-02 — Phase 9: ch 9 "Saving the defs: precompiled images"; updated the three-part-fix table and ch 12. Glossary: cache invalidation, defs image, peephole optimizer.
- 2026-10-02 — Ch 11: "Taking it to the real machine" and "One program, several processes"; ch 12 next steps. Glossary: overlay, procedure file, reentrant.
- 2026-10-05 — Step 12: ch 11 "Measure first: where a C program's data goes" and "One block of data, six of code" (two memory maps from the llwbsd measurement); ch 12 next steps. Glossary: ibrk / sbrk, stack, static data.
- 2026-10-05 — Step 11: ch 11 "Taking it to the real machine" gets the K2's results and timings; ch 12 updated.
- 2026-10-05 — Ch 11: the second K2 card (one-block las, `mfree`/`mmap`): 1,656K free, all blocks given back.
- 2026-10-05 — Step 13: ch 11 "Sizing on the F256: a child that starts from the top" (F$Fork vs fork(), the shared block, the model bug, timings); ch 12 updated. Glossary: pipe, shared memory.
- 2026-10-05 — Ch 11: why the sizing answers use a shared block even where pipes exist (PipeMan's end-of-file and blocking edges; las and rlink can't read from a pipe).
- 2026-10-05 — Ch 11: the third K2 card (native sizing on the hardware: `copy` 1,469 bytes; 255 s / 120 s).
- 2026-10-07 — Ch 7: "How the driver knows a pass failed" (Linux `dcc` lost every pass's exit status through `exit(system())`; `-w`'s `-n` from `cc`'s one-pass `c.comp`; /nil on the devsys disks). Glossary: driver, exit status.
- 2026-10-07 — Appendix A "What we changed in DCC": every source change since the fork (pass, file, what, why, D number), the build-only options, and how dccdiff proves nothing else changed.
- 2026-10-07 — Ch 3: "How `las` tells them apart" (mode from the first `psect`/`section`/`mod`, D40; why a prescan, why lwasm when none); ch 4 and glossary "dialect" updated.
- 2026-10-07 — Ch 4: "Structures: names for offsets" (minted's `undo_item`, why fields get a prefix, nesting and instances, D41); ch 11 and 12: all 200 module sources. Glossary: struct.
- 2026-10-08 — Ch 6: "One linker, two layouts, and a new name" (rlink fork renamed `llink`; layout from the mainline's `__lwsec`, D42); ch 1 note on the devsys names; ch 3 table, ch 12, Appendix A row, glossary (llink; alias, mainline, ROF updated).
- 2026-10-09 — Step 14: ch 9 "Fixed in step 14, at no cost" (dco68's `puls x,u,pc`: wider than thought, `puls d` + a merge rule, same size; why string literals cost bytes in DCC); ch 7 the errexit/dcpp follow-up to "How the driver knows a pass failed".
- 2026-10-11 — Ch 11: "Where the disk comes from" (devsys builds its boot disks from NitrOS9 `main`, D44; make includes are relative to the running directory, hence the stand-in files); ch 7 note updated.
- 2026-10-11 — Step 15: ch 11 "A make for the F256" (what make does, default rules in a text file and why CoCoC's over Microware's, dates to the minute, copy keeps dates). Glossary: make.
- 2026-10-12 — Ch 4: "When a size comes later: settling" (main's `rmb G.TermMax*8` before `G.TermMax equ 9`; the settling pass, D46; the zero register in `tfr 0,dp`; the sizing trial that ran out of blocks silently); the stale "except struct" in "Choosing instruction sizes" removed; ch 12 updated. Glossary: settling pass, zero register.
- 2026-10-12 — Step 16: ch 11 "The install disk: everything a build needs, in one place" (the /dd layout, why NitrOS9's defs get a subdirectory, options files over a --nitros9 flag, helpmsg, data vs execution directory, the selftest, grep's BCD line numbers in MAME); ch 12 and footer updated. Glossary: execution directory, options file.
- 2026-10-12 — Step 16 on the K2: ch 11 the fourth card's results; the K2 agrees with MAME on grep's numbering; ERROR #115 traced to alib's FGETS_NOCR restoring B over the error code (pshs/puls as a courtesy that breaks the error contract); ch 12 and footer.
- 2026-10-12 — ch 11: the FGETS_NOCR fix (stb 1,s into the saved B), tried and kept out of the pristine main clone (docs/nitros9-fixes.md); NitrOS9's `lwar -c $@ $?` library rule (make's `$?`) re-creating a library from only the changed member.
- 2026-10-12 — ch 11: make's dependency rule and why NitrOS9's makefiles miss a changed defs file (fixes list #4); clean rebuilds after a pull.
- 2026-10-12 — ch 10: "A new source in main: one directive, three names" (zmb/bsz/rzb, D48; zero bytes in a module vs reserved space in bss).
- 2026-10-13 — ch 07: "Inside dcc68: one pass, one statement at a time" (its four stages with 6809 code sizes from the map, what grab() keeps and for how long, why header names fill its 16K). Glossary: expression tree, free list, one-pass compiler.
- 2026-10-13 — ch 07: "Pointers or a database" (handles instead of raw pointers; the 205 field accesses found by renaming fields and compiling; the pointer shortcuts; symnode as a property list, elem/dimnode as cons cells). Glossary: cons cell, property list.
- 2026-10-13 — ch 07: "The prototype: right answers, too big" (symdb branch: identical output on 313 inputs, single-window emulation, switch counts, 3,297 bytes over the module limit and why: a 12-byte call per field access).
- 2026-10-13 — ch 07: "What big compilers do about headers" (precompiled headers, Clang's lazy loading on lookup, the link to las's defs image and dprune; macros vs declarations). Glossary: precompiled header.
- 2026-10-13 — ch 07: "Measured: an image loader in dcc68" (pch branch: filter + on-disk hash chains, struct lists loaded once, 55/55 identical, +1,230 bytes vs banking's 3,314, file_io 14,080 of 16,384 on the model).
- 2026-10-13 — ch 07: "Messages in a file" (dcc68's 92 messages as 2-byte codes read from /dd/SYS/dcc68.msg, as OS-9's errmsg; open/read so "out of memory" still prints; dcc68 48,341 bytes with the image loader).
- 2026-10-13 — ch 07: "When is an image the right one?" (dcpp -h checks each header's checksum, exit 2 and dcc falls back; why the check must be exact: guards move size_t, an #ifdef in a struct; the precompiled-header prefix model; dcc68w, a 4-block parser-only writer with 32K of data). Glossary: checksum.
- 2026-10-13 — ch 07: "Fitting las to its image" (rma.h redefines void/const for later headers, so the project header comes first; the MAIN file and the rmabase.h split; headers not in an image pass as text; las built natively in MAME with images, 18/18); ch 12: self-hosting and header images.
- 2026-10-13 — ch 11: "The F256 builds its own tools" (the self suite, 80 objects and 8 modules identical; llink's prefix header and globals.c; dco68's window and tail merging with the dcc.c example; the whole file in banked blocks, the switch-count table, list heads in ordinary memory, four LRU windows, bank_ptr in assembly after cclsr took 37%; the $E000 top-slot hang and F$FreeHB); glossary: least recently used, prefix header, tail merging, window extended; ch 12 summary; Appendix A: D50's dcc68/dcpp/dcc changes and D51's dco68 changes
- 2026-10-13 — ch 07: "Building the C library ourselves" (clib/ from KLibc and SysLib, library order, libdiff --names8: 126 of 134 identical and why the rest differ; _ludiv didn't link, devtyp/sleep exported os9defs' labels, sintersect, Kreider's cstart fixes with Microware's 896 stack) and "Floating-point constants: the same bytes on both machines" (the 6809 double format with consts.c, IEEE vs the 6809's arithmetic, HUGE_VAL = 0, fp6809.c, fltcheck.py, native 0.0 / 4294967295.0 / 65535 bugs, REGCONTS ignores size); "Old libraries, new names" updated; ch 12 summary; Appendix A: D52's dcc68 changes; glossary: BSS, exponent bias, hidden bit, mantissa, register tracking, start-up code. Example consts.c added to build_examples.sh.
- 2026-10-13 — ch 07: "Remembering what a register holds" (REGCONTS notes, the union example regreuse.c from CoCoC's and devsys's dcc68, why only the top of the tree is compared and subtree stays blind, the 346-file scan, regwidth.c, room from lexinit's table); Appendix A two rows; glossary: big-endian, register tracking updated.
- 2026-10-13 — Step 19, first half: ch 11 "Where the time goes: measure, then read the defs once" (os9run --mark/--profile on attr.asm; three equal passes because lwasm mode reads the defs in every pass; the in-memory record, DIRLOC and os9.d's guard; 1,647 → 1,352 s, D54). Glossary: profile.
- 2026-10-13 — Step 19, second half: ch 11 "The trial without a child" (why the child existed; pass 1 as the trial and settling instead; DIRLOC across passes and the latent settling fault; the listing title; what was deleted; 914 s / 610 s, D55); ch 12 summary.
- 2026-10-14 — Step 19: ch 11 "A shift by twelve" (cclsr, DCC's one-bit-a-time shift loop, 18% of each pass from bank_ptr's h >> 12; the high byte and four lsra; model 27.1M → 20.9M, MAME 914 → 791 s / 610 → 535 s, and why MAME gains less than the model, D56); ch 12 summary; footer.
- 2026-10-15 — ch 11 "A shift by twelve": the fifth K2 card (8 commands 95 s / 63 s, from 220 / 102; ERROR #115 is main's grep); footer.
- 2026-10-15 — Step 20: ch 07 "Step 20: te, and the database after all" (te's 325 symbols at line 555, why long names weren't the cause, the symdb design back on handles, per-field entry points and the direct-page handle with the fcb $8C skip chain, SYMP's pointer rule, header images dropped and why, dco68's handles in 8-byte units, symcheck, te built in MAME in 81 s identical, disk backing kept open); ch 12 summary; footer.
- 2026-10-15 — ch 07 "Step 20: te, and the database after all": te built on the K2 in 83 s, identical; why Linux is about 2,000 times faster (0.04 s).
- 2026-10-15 — Step 21: ch 07 "Step 21: dev-cc, and a bug that hid in a pattern file" (dco68's records sized to their contents: mnemonics interned, operand and label texts at their length, the operand overwrite; llink's psect in blocks; the ldd / bhi stale-carry bug in CoCoC's cmp #0 rule, why bhi tests C, what else it hit, unsgn.c); ch 12 summary.
- 2026-10-15 — Step 21 on the K2: ch 07 dev-cc section ends with card 7 (dev identical, about 2 minutes).
- 2026-10-15 — Step 22: ch 07 "Step 22: room to change" (dco68 padded into three blocks and why the top slot sets the limit; llink drops an object nothing references; the 64K as eight slots, three windows; a library module linked for one call: rewind/fseek; the cstr leak and the model's missing I$DeletX; las's data as one budget); ch 12 summary.
- 2026-10-15 — Step 23: ch 07 "Step 23: your other programs, and an error las never gave" (native.py progs, 12 of jfed's programs identical; why an undefined name is an external reference in RMA's object files and why module output lost it; why lwdiff never caught it; silent check 8); ch 12 summary.
- 2026-10-15 — Step 24: ch 07 "Step 24: a faster dco68, and searches that grew with the square" (quadratic walks: returns, reference cells, long-branch walk; repeated pattern reads, first-character rejection, mnemonics by address; the label hash; why the output can't change; fnmatch's `[`); ch 12 summary.
- 2026-10-15 — Step 25: ch 07 "Step 25: a faster las, and a table read from the top" (linear search; prefix matching makes order part of the meaning, `ldd` before `ld` or it becomes `ldw`; stable sort by first letter; reading from stdio's buffer with one test; mapping a block once; why the buckets stay); ch 12 summary.
- 2026-10-15 — Step 26: ch 07 "Step 26: dco68 again, and the cost of a walk" (counting window changes by caller; a bucket walk maps a block per label; a hash that ignores digits' high bits; a block address as handle × 8 + a bias computed at mapping, worked example; necessary conditions and runs in the pattern loop; reading and writing stdio's buffer directly; dco68 -2 rewriting `,y` in our own assembly; the hang on LF input); ch 12 summary.
- 2026-10-15 — Step 27: ch 07 "Step 27: las again, and a tree that became a list" (sorted insertion turns a binary tree into a chain; why the shape can't change; comparing two characters as one number; long arithmetic as library calls and a constant that made it worse; per-character loops in assembly; why the window changes stay; llink out of slots: K&R malloc's headers and its 1K steps, records cut from chunks); ch 12 summary.
- 2026-10-15 — Step 28: ch 07 "Step 28: dcc68, and a faster putc for everyone" (putc's eight tests and one combined test; fixing it in the library for every program; multiplying a multi-byte number by 10 with mul, byte by byte with a carry; the reading and copying loops; why the window changes stay); ch 12 summary.
- 2026-10-16 — ch 07 "One C library, not two: why a disassembly isn't a source" (NitrOS9's lib/kreiderclib is Os9disasm output: sleep as `equ *-2`, lost strings, cldiv's sign bug run on os9run; D68); glossary: disassembler.
- 2026-10-21 — ch 07 step 28 results: card 8 on the K2 (te 49 s, dev 71 s, identical to Linux; MAME agrees within a second).
- 2026-10-21 — ch 11 "The top slot, corrected": slot 7 is RAM only to $FCFF (the F256 holds $FD00–$FFFF constant); the MAME test; why F$FreeHB was the wrong fix; ch 07 dco68 line corrected.
- 2026-10-21 — ch 11 "Fix 1: a short window (step 31)": BlkLim/BbLim at 7,424 bytes once the first window is at $E000, why the first window, llink's division, padmod.py and the topwin suite, os9run's model.
- 2026-10-23 — ch 11 step 31 on the K2: card 9 (te 49 s, dev 71 s, identical to Linux; same as card 8, since the cap isn't in force).
- 2026-10-23 — New ch 12 "Packaging: building devsys inside NitrOS9" (D70): host and target, what NitrOS9's recipes build with (python3 already, for basic09), why not binaries, lwlink (no C start-up tables, initialised data), flat sources or cmoc; the two-stage recipe plan; the c3 discovery (ToolShed's unfinished Microware C, DCC's likely ancestor: the shared `#endif` repair); data models and dcpp's `grab` as the 64-bit bug. Where this leads and Glossary renumbered 13 and 14; glossary: c3, data model, flat source, host / target, initialised data.
- 2026-10-23 — Step 32 rename (D71): ch 01 says the tools are now wcpp, wcc68, wco68, was, wlink and wcc (history chapters keep the old names); ch 12 "New names" (the table, why, Microware's C compiler leaving the mega disks, the 7-byte module difference); glossary: llink entry notes wlink, new "wcc, was, wlink" and "wcc library".
- 2026-10-23 — Source directories renamed (las/ → was/, llink/ → wlink/, dcc/ → wcc/): every path in the page updated; ch 12 says so, and how `git log --follow` keeps a file's history.
- 2026-10-24 — ch 12 "What step 33 found" (undeclared pointer-returning functions and decls.h from gcc -aux-info, K&R calls never checked and the --protos check build, INTP, the LONGSIZE overflow found with a watchpoint, the 6809 tools byte-identical throughout) and "A reproducible build, and make check" (SOURCE_DATE_EPOCH, check/sums, clib/include); glossary: reproducible build, watchpoint.
- 2026-11-02 — ch 3 "Telling them apart by name" (`.asm`/`.as`/`.a` counted in the corpus: every `psect` file is `.a`; `.r`, `.l`; lwar's `.a` libraries; extensions are convention only) and "NitrOS9 never assembles RMA source" (lwasm rejects `psect`; how the recipes get the C compiler, its library and sources onto the disk; why `was` is built first).
- 2026-11-30 — ch 12 "What the Mac found" (no endian.h; clang vs gcc on K&R declarations; library functions as macros; GNU vs BSD sed on a `1,/re/` range): the Intel Mac passes `make check`.
- 2026-11-30 — ch 12 section renamed "What the Mac and Windows found": cygwin's was.exe and make's pattern-rule prerequisites; sha256sum's `*` (Windows passes `make check`).
- 2026-12-01 — ch 12: the Pi passes on 32-bit ARM (armv7l) and 64-bit ARM (aarch64); step 33's five hosts.
- 2026-12-01 — ch 12 "The plan": the release is wdev, in nitros9-languages/wildbits/wdev (D73), Wdev.dsk, /dd/WDEV.
- 2026-12-01 — The new names throughout (616 places): las → was, llink → wlink, dcc → wcc, dcpp → wcpp, dcc68 → wcc68, dco68 → wco68, including history chapters and diagram labels; `was` in prose set as code (it is also an English word). Kept: the step 32 "New names" table, CoCoC's own dcc68/dco68, `~/.dcc`, llink's history (ch 6, Appendix A, the glossary entry, now `wlink`). Ch 1 notes the old names.
- 2026-12-01 — ch 7 "Two passes again (step 34)": c.pass1/c.pass2 and c.comp's seams, why split (room for C89), what crosses (label numbers in order, label objects, errors), the macros then the records, the byte-identical proof and the pointer-difference bug it found; glossary: intermediate file, one-pass compiler updated.
- 2026-12-01 — ch 7 "Two passes again": on the F256 (sizes, the one-window and 16-bit bugs Linux could not show), the pipe and the cost (58 s vs 48 s, decoding not disk).
- 2026-12-01 — "Same idea, two vocabularies": the `extern` row, and how `was` reads lwasm's `export` (both forms) and `extern`, with the colon trap (`loop:` private in lwasm, exported in RMA; c3's `putstr.s`, D76).
- 2026-12-01 — ch 11 "The kernel that slid off its page": code that switches the MMU map must run from the $FD00 constant page; how fill pins code at an offset; main's f31579fc shrinking the kernel by 29 bytes and the return path sliding below $FD00 (swaps, Krn spliced per commit, the MAME debugger trace); the fix and an assembly-time check (nitros9-fixes #7); glossary: bisect, constant page.
- 2026-12-01 — ch 7 "Prototypes: where a function's parameter types live (step 34)": the type word and the dimension list, a cell per function level, K&R's calling convention kept (the lf(1, 2) code), arguments converted as by =, the typedef order bug (STR list[10], T x[3]) and the *& dims loss found by proto.c; glossary: dimension list, prototype updated.
- 2026-12-01 — ch 7 "Small C89 pieces": suffixes (m < 10U unsigned, 40000U 2 bytes, the cast), '\a', const/volatile and why volatile isn't safe yet (register tracking); glossary: qualifier.
- 2026-12-01 — ch 7 "Small C89 pieces": enum (an int; names become constants the type checker replaces; block scope).
- 2026-12-01 — ch 7 "Following the standard: void, constraints and -k": constraints vs undefined behaviour, the five void constraints, COpt/inst.c's fix() trap, void as type 13 and where a void value may stand, voiderr.c, wcc -k; glossary: constraint, diagnostic.
- 2026-12-01 — ch 7 "Following the standard": __STDC__ (ansi.h's prototypes, the two unistd.h bugs, our guards renamed to #ifndef _OS9, our tools built with -U__STDC__ and wcc68 -k).
- 2026-12-01 — ch 7 "Structs as values (step 34, stage 3)": member lists in the dimension list, _strass for assignment and initialised locals, a struct argument on the stack (the f(q, 7) code), struct returns through a static buffer (PCC's way).
- 2026-12-01 — ch 7 "Following the standard": promotion (K&R unsigned-preserving vs C89 value-preserving, (c - 201) < 0, the asrb/lsrb trap).
- 2026-12-01 — ch 7 "Where a name ends: $": tokens, wcpp cutting F$Load into F, the pwcryp.c text it changed, $ continuing but not starting a name (#$FF in #asm), dollar.c.
- 2026-12-01 — ch 7 "Incomplete types": struct tag; and typedefs of incomplete types, the tag held in the size field, typedefs need no size, the shared first-dimension cell bug (typedef int A[]).
- 2026-12-01 — ch 7 "What type is 0xFFFF?": a constant's type, K&R's 0xFFFF as -1, C89's lists for decimal and hex, -2147483648L > 0, LONG_MIN, the & 0xffffL rule under -k.
- 2026-12-01 — ch 7 "stdarg.h: walking up the stack": argument layout, the promotions, &last + sizeof last, the char low byte, 40000 as a long.
- 2026-12-02 — ch 7 "Inline assembly, CMOC's way": stage 5 as an MVP, printf.c's asm functions and __norts__, blocks preprocessed first (indented #ifndef), why wco68 must leave hand-written asm alone (printf 8 bytes shorter), the *asm { markers, EXTERNAL and 'A' in RMA mode.
- 2026-12-02 — ch 7 "Two calling conventions": what an ABI is, CMOC's _ names and hidden-pointer long returns vs wcc's _flacc, CMOC's own output, C3/LLVM rewriting scripts, the CMOC mode plan (_flacc as the hidden pointer, return as *hidden = e).
- 2026-12-02 — ch 7 "What their tests taught": const objects in the code (,pcr) and why pointers can't be, rwdata as initialised data, one-pass library order, judging tests as their CI does, their _ldiv inc/com bug and osiotest's disk damage found by checking the disk.
- 2026-12-02 — ch 7 "What their tests taught": wcc -C on the F256, and 0x1234 * 16 folded with 32 bits on Linux (one load more than the 6809).
- 2026-12-02 — ch 7 "What their tests taught": the library built on the F256 itself, 151 members identical to Linux, ~3.5 minutes.
- 2026-12-02 — ch 7: the same library from CMOC and from us: 109 of 120 assembly members identical, lwasm's long forward ,pcr, the C members 10% smaller from wcc (7,110 vs 7,858 bytes).
- 2026-12-02 — ch 7: mklib on the card rebuilds /dd/LIB/ncl.l on the machine.
- 2026-12-02 — ch 7 "The library matters as much as the compiler": te 1,222 bytes larger with their library (fseek in fflush, %ld always), getstat's 4-argument prototype, no fputc.
- 2026-12-02 — ch 7 "Three pieces of C99": __func__, declarations after statements, run-time values in an automatic { } list on top of the static copy.
- 2026-12-02 — ch 7 "Floats in CMOC mode": float formats, IEEE single for both types, helpers on Motorola's MC6839 (FPO9), ftoa's CMOC form; "When the compiler compiles itself wrong": the ++uc == 0 bug found by comparing the F256's and Linux's builds.
- 2026-12-03 — ch 7 "Building their utilities": three kinds of failure (wco68's 100-byte lines in asm text, DCC's register compare bug, an implicit int defined void), the model's memory versus NitrOS9's, CR line ends.
- 2026-12-03 — ch 7 "Building their utilities": the permanent checks (ncl.py --utils, native.py nclutils) and wcc -C -lg.
- 2026-12-03 — ch 7 "Building their utilities": --args=FILE in wlink and wcc; the shell's line and cstart's 30 arguments, two limits.
- 2026-12-03 — ch 7 "Building their utilities": mklib builds ncl.l, nclf.l and ncgfx.l; why a library's member order matters.
- 2026-12-07 — ch 7 "Fixing their library, upstream": the read-ahead and the position, why ftell brought fseek (a member links whole), lseek relative instead, readwritetest; PRs #55/#56 merged.
- 2026-12-07 — ch 6 "When two members define the same name": Microware's first-definition-wins vs lwlink's own-library-first, dummy members (pfldummy, ftelldummy), why %ld can't be dropped under CMOC.
- 2026-12-07 — ch 7 "Remembering what a register holds": volatile (phase A): hardware registers, the reads wcc68 skipped (before/after), the refusal in cmptrees, a table of marks instead of a type bit, qvol, pushdown/pullup, OP_SYMDEF to pass 2, silent check 22.
- 2026-12-07 — ch 7 "Who changes: the library or the program?": fputc/fgetc added as labels (PR #57); getstat's fixed 4-argument prototype kept (their API, LLVM's fixed C function, type checks) and te passes a 4th 0 instead; C3 sees `int getstat();` so 3-argument calls pass there.
- 2026-12-07 — ch 7 "Our own tools on their library (phase C)": the survey (71 of 75 files compile), the four fixes, #asm names and was's size as the work left.
- 2026-12-07 — ch 7 "Their library, built by our make (D106)": the pinned clone, why the member order is a file (wlink's one pass, no Python in make), make check covering it.
- 2026-12-07 — ch 7 "The first tool switches: wcpp (D107)": one line per tool, the hidden pointer's 8 bytes a call, localtime through Unix seconds, the heap-stack race and check 3.
- 2026-12-07 — ch 7 "make and wcc (D108)": C3-only calls replaced by the _os_ API (error codes, not errno), _os_modlink's type in the upper nibble, fcntl.h vs direct.h, the convention stamp.
- 2026-12-07 — ch 7 "wlink and a bug in their buffers (D109)": setbase testing a stale register (path number, not flags), why paths 4-7 and 12-15, why a data round-trip test passed anyway; PR #58.
- 2026-12-08 — ch 7 D109 paragraph extended: the test's "\n" (LF under CMOC) vs fgets stopping at CR; PR #58 merged, wlink switched (+890 bytes).
- 2026-12-08 — ch 7 "What exit owes your files (D110)": exit vs _exit, Microware's _tidyup in the stdio member, their swapped names and empty tidyup, unbuffered stdout as the workaround (wcpp's lost speed), CMOC's destructors section, why unused streams are skipped; the hook through setbase that keeps the cost to 33/3 bytes.
- 2026-12-09 — ch 7 "What exit owes your files (D110)" extended: PR #59 merged, te 62 s again, fflush(stdout) before direct writes, make's stack running into its new stdout buffer (no stack checks, -M=4).
- 2026-12-09 — ch 7 "When the compiler's own double changed (D111)": wcc68 in CMOC's convention has 4-byte doubles, so the F256 uses fp6809.c too, its mantissa as 8 bytes.
- 2026-12-09 — ch 7 "Two float formats side by side" (0.1 and 1.5 in Microware's 8-byte double and IEEE single, decoded), "A 56-bit number in 8 bytes", and the format a compiler uses vs the one it writes.
- 2026-12-09 — ch 7 "The last tool: was (D112)": F$Time vs time()/localtime() (room from the clock), was's own character table renamed rmactype; phase C done.
- 2026-12-09 — ch 7 "What to call the libraries (D113)": no -l naming rule on OS-9, C3's clib.l/cgfx.l in Microware's convention vs ours, n9c.l/n9cf.l/n9cgfx.l and /dd/DEFS/n9c; older ncl.l/ncgfx.l mentions updated.
- 2026-12-09 — D114: the driver's source is wcc/driver/wcc.c (was DCC/dcc.c); file references in ch 7, ch 11 and Appendix A updated, Appendix A explains how to diff it against CoCoC's dcc.c.
- 2026-12-09 — ch 7 "The compiler's own two files (D115)": startup and helper library as every compiler's pair (crt0/libgcc, crt.asm/libcmoc), why they follow the code generator, cmoc_cstart.r/cmoc.l → wcstart.r/wcrt.l in wcc/rt.
- 2026-12-09 — ch 7 "One library, one default (D116)": wcc defaults to CMOC's convention, -W for Microware's (links whatever clib.l is installed, e.g. the mega disk's CoCoC), clib/ removed; _strass and stdarg.h as what a compiler must supply itself.
- 2026-12-10 — ch 7 "Your programs on the new library (D116)": extra getstat/setstat arguments harmless because the caller pops; struct assignment copies the struct, not a pointer (keytest's newstat = oldstat)
- 2026-12-10 — ch 7 "Returning a struct, and arithmetic the compiler does itself (D117)": static buffer vs hidden pointer, why initialisers need folding, 32-bit truncation on Linux, the cost of long operations on the 6809, the !5L bug.
- 2026-12-10 — ch 7 "A name and a place on the disk: /dd/DEV/WDK (D118)": WDK as the package name, /dd/DEV for development kits, what stays in CMDS/LIB/DEFS and why.
- 2026-12-10 — ch 7 "Memory that's never given back, and who owns a cell (D120)": long constants' cells, sbrk without free, a free list, ownership and shared pointers, the C99 run-time copy bug.
- 2026-12-10 — ch 7 "Four small gaps (D121)": an 8-bit exponent wrapping, register tracking and operands, a test with a list of explained differences, masking an assembly date.
- 2026-12-10 — "Where output goes" rewritten, new "Why it used to be different (D123)": fopen's "x" mode, build vs install, make's execution-directory lookup; glossary "execution directory" updated.
- 2026-12-10 — "Building NitrOS9 on the F256: a generated recipe (D124)": GNU make features our make lacks, generating from a dry run, make's 1,024-character buffer vs the shell's line, MAXARGS 30 and options files.
- 2026-12-10 — "The last difference between Linux and the F256 (D125)": a long constant made an int, 32-bit vs 16-bit int in the compiler, clra/clrb vs ldd #0, wco68 sharing function endings.
- 2026-12-11 — "Where use looks for a file (D126)": lwasm's search order (the including file's directory first), the room it took (stack checks, one 8K data block), image format 4; "Why was's short ,pcr is left alone".
- 2026-12-11 — "Three layers between printf and the screen": stdio buffering, SCF's line editing (I$WritLn vs I$Write, LF to CR LF), the driver's control codes ($09 cursor up on VTIO, a tab on a serial terminal); CMOC's LF, wcc's CR, tabs.
- 2026-12-11 — "The generator, and how much a make can hold (D127)": rules from the dry run, dependencies found as lwasm finds them, options files, the relative disk layout, stage makefiles because make holds ~40K, make -n in the model as the proof, PAD and the basic09 header, the two files was can't assemble yet.
- 2026-12-11 — "Branches that choose their own size, and the order lwasm decides in (D128)": autobranchlength as sizing sites, cycles and lwasm's resolve2 order, undefined symbols in a module vs a linker external, room from pfldummy, assembly and shared message strings.
- 2026-12-11 — "NitrOS9, built on the F256": f256recipe --mame, 351 of 351 outputs right in 62 min emulated, what was compared how (dates in ROF headers and dtb), what is left.
- 2026-12-11 — "NitrOS9, built on the F256": the real K2 run (card 16, 59 min), and wbinfo's dtb bytes from an unset clock (year 2120, month 95).
- 2026-12-11 — "NitrOS9, built on the F256": the F256-built bootfile boots the K2 (bootos9 opens it by path, no os9gen), and why the banner showed an older commit (buildinfo and make -n).
- 2026-12-12 — "Basic09: six modules made into one (D129)": build-modular-basic09.py's header rewrite (size, offset table at $0F, parity, CRC) and modjoin; * in fcb lists; noforwardrefmax and settling passes; the room; continued lines in make -n.
- 2026-12-13 — "Basic09: six modules made into one": card 17 on the K2 (66 min, 384/384, wbinfo with a set clock), and why go's echo uses a comma.
- 2026-12-14 — "Shipping the WDK: follow main, or pin a commit?" (D130): mega.mak's pinned clones, why NitrOS9's own files need no pin, l2_next following devsys main.
- 2026-12-14 — "Shipping the WDK" rewritten (D130: full source in nitros9-languages, self-contained, unpinned beside NitrOS9); new "FPO9 from source: expanding Motorola's macros" (D131: structured macros patching branches with ORG, expand.py, forward ,PCR sizing).
- 2026-12-14 — new "make install: check first, then write" (D130): inputs checked before any write, committed member orders for wlink's one pass, os9 copy -l, the helpmsg merge, installcheck.py; why cgfx is left off (CoCo 3 window codes VTIO lacks).
- 2026-12-14 — new "A selftest that checks itself": expected results made by the Linux tools at install, chk comparing bytes, the checker as first test; the shell's -x and grep's quoted pattern.
- 2026-12-14 — "One form for every error message (D132)": file:line: message on stderr from was as from wcc68 and make, a per-file line count and the use stack's names, the unchecked use depth, room from part3's stack checks (ibrk and __stbot).
- 2026-12-14 — "The WDK in nitros9-languages: one copy, two homes (step 29 d)": one import commit, the same files working in both places (the lock, nitros9-c-libs beside, no Python), git archive, a relative path after cd, the proofs.
- 2026-12-14 — "The l2_next recipe: one hook, no shared changes (step 29 e)": wildbits.mak's recipe.mak and RECIPE_INSTALL hook, a three-file recipe, the builder's layout test, NITROS9DIR for basic09.
- 2026-12-15 — "The l2_next recipe" extended: why the WDK PR went first, the rebase onto newer `main`, the retest from merged trees, MAME's disk-size padding
- 2026-12-18 — "Three wrong-code bugs older than devsys (D133)": register tracking (what X holds), the forgotten `leax` and helper-call updates, `trouble()`'s lost offset, and how a code-generator fix is proved (a test, symcheck, make check, old vs new on nitros9-c-libs: cgfx and uemacs were miscompiled)
- 2026-12-18 — "const: accepted, used for placement, never checked": the lexer drops the keyword, D90's qconst placement in the code, why a write into the code succeeds on the F256 (no memory protection), DCC's type word, the small and full fixes, pass 1's room
- 2026-12-18 — the const section retitled "…now checked for objects (D134)" and extended: the small fix (the qualifier table, conmark, noconst's walk to the written object, the initialiser trap), its proof, pass 1's 15 bytes
