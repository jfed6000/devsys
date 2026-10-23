#!/usr/bin/env python3
"""topslot - where a native tool's module sits in its 64K, and its room (D61, D69)

las, llink, dcc68 and dco68 map RAM blocks with F$MapBlk, which gives
the highest free slot of the process's 64K. NitrOS9 maps a module into
the top slots, and the last 768 bytes ($FD00-$FFFF) stay the same
whatever block is in slot 7 (the kernel's constant page, I/O, vectors),
so a module of n blocks starts at $10000 - n * 8K and holds at most
n * 8K - 768 bytes: that is its room.

If the module ends below $E000 (15,617 to 16,384 bytes, 7,425 to 8,192,
and so on), slot 7 is free and the first window lands there; it holds
only $E000-$FCFF, and each tool then fills its blocks only to 7,424
bytes (D69: las/bank.c, dcc/CC09/bank.c, dcc/COpt/bank.c,
llink/bigbuf.c). Until D69 that was a hang (D51, docs/nitros9-fixes.md
#5) and this script failed the build; now it only says so.

    topslot.py MODULE[:MAP] ...     prints each one; exit status 0
"""

import sys

BLK, SYSPAGE = 8192, 768


def check(module):
    data = open(module, "rb").read()
    size = (data[2] << 8) | data[3]
    n = (size + SYSPAGE + BLK - 1) // BLK
    base = 0x10000 - n * BLK
    room = n * BLK - SYSPAGE - size
    note = ""
    if base + size <= 0xE000:
        note = f"; ends at ${base + size:04X}, slot 7 free: windows there hold 7,424 bytes"
    print(f"topslot: {module}: {size:,} bytes in {n} blocks at ${base:04X}, "
          f"{room:,} to spare{note}")


def main():
    for arg in sys.argv[1:]:
        check(arg.partition(":")[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
