#!/usr/bin/env python3
"""Make a tool, drawer or project icon from two PNGs.

    mkicon.py NORMAL.png SELECTED.png DEST.info [--stack BYTES] [--tooltype TEXT]...
    mkicon.py NORMAL.png SELECTED.png DEST.info --drawer X,Y,WIDTH,HEIGHT
    mkicon.py NORMAL.png SELECTED.png DEST.info --project DEFAULT_TOOL

An AROS PNG icon is a PNG with an icOn chunk (tag and value pairs, big-endian)
after IHDR, followed by a second PNG for the selected state. No position is
stored, so Workbench places the icon.
"""
import argparse
import struct
import sys
import zlib

TYPE, STACK, FRAMELESS, TOOL, TOOLTYPE = 0x8000100F, 0x80001009, 0x80001010, 0x8000100A, 0x8000100B
DRAWER = (0x80001003, 0x80001004, 0x80001005, 0x80001006)  # x, y, width, height
WBDRAWER, WBTOOL, WBPROJECT = 2, 3, 4


def load(path):
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        sys.exit(f"{path}: not a PNG")
    if data[-8:-4] != b"IEND":
        sys.exit(f"{path}: data after the end of the picture")
    return data


p = argparse.ArgumentParser()
p.add_argument("normal")
p.add_argument("selected")
p.add_argument("dest")
p.add_argument("--stack", type=int, default=65536)
p.add_argument("--drawer", type=lambda s: [int(n) for n in s.split(",")])
p.add_argument("--project")
p.add_argument("--tooltype", action="append", default=[])
a = p.parse_args()
normal, selected = load(a.normal), load(a.selected)
if normal[16:24] != selected[16:24]:
    sys.exit("the two pictures differ in size")
if a.drawer:
    if len(a.drawer) != 4:
        sys.exit("--drawer needs X,Y,WIDTH,HEIGHT")
    tags = ((TYPE, WBDRAWER), (FRAMELESS, 1), *zip(DRAWER, a.drawer))
elif a.project:
    tags = ((TYPE, WBPROJECT), (FRAMELESS, 1), (TOOL, a.project))
else:
    tags = ((TYPE, WBTOOL), (STACK, a.stack), (FRAMELESS, 1))
tags += tuple((TOOLTYPE, t) for t in a.tooltype)
body = b"".join(struct.pack(">I", t) + (v.encode("latin-1") + b"\0" if isinstance(v, str) else struct.pack(">I", v))
                for t, v in tags)
chunk = struct.pack(">I", len(body)) + b"icOn" + body + struct.pack(">I", zlib.crc32(b"icOn" + body))
with open(a.dest, "wb") as f:
    for png in (normal, selected):
        f.write(png[:33] + chunk + png[33:])
