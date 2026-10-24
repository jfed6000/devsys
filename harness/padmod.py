#!/usr/bin/env python3
"""padmod - an OS-9 module made bigger with zeros, for testing (D69)

Puts zeros before the module's CRC, then fixes its size, header parity
and CRC. A program module made by DCC and wlink reaches its data and
its initialised-data table relative to the PC, so the zeros change only
where NitrOS9 maps it: a tool padded to 15,617-16,384 bytes (or
23,809-24,576, ..., 48,385-49,152) ends below $E000 and leaves slot 7
free, so its first F$MapBlk window lands at $E000. native.py's suite
`topwin` runs the native tools that way.

    padmod.py IN OUT SIZE
"""
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from os9run import crc_byte  # noqa: E402


def crc(data):
    acc = [0xFF, 0xFF, 0xFF]
    for b in data:
        acc = crc_byte(acc, b)
    return bytes(x ^ 0xFF for x in acc)


def pad(module, size):
    old = module[2] << 8 | module[3]
    if module[:2] != b"\x87\xcd" or len(module) != old or crc(module[:-3]) != module[-3:]:
        sys.exit("padmod: not a whole OS-9 module with a good CRC")
    if not old <= size < 0x10000:
        sys.exit(f"padmod: {size} is not between {old} and 65,535")
    m = bytearray(module[:-3] + bytes(size - old))
    m[2:4] = size.to_bytes(2, "big")
    par = 0
    for b in m[:8]:
        par ^= b
    m[8] = par ^ 0xFF
    return bytes(m) + crc(m)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    src, out, size = sys.argv[1], sys.argv[2], int(sys.argv[3].replace(",", ""), 0)
    open(out, "wb").write(pad(open(src, "rb").read(), size))
    return 0


if __name__ == "__main__":
    sys.exit(main())
