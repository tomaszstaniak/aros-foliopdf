#!/usr/bin/env python3
"""Put a small mark on the drawer of Gorilla, the default icon set of AROS.

usage: make-drawer-icon.py DRAWER.png MARK.png OUTPUT_PREFIX

Writes PREFIX.png and PREFIX-selected.png (the same picture at 70 %).
Needs Pillow. The drawer is GPL, so the results are GPL as well.
"""
import sys
from PIL import Image

RIGHT = 70  # right edge of the mark: the drawer's handle stays visible

drawer, mark = (Image.open(p).convert("RGBA") for p in sys.argv[1:3])
mark = mark.crop(mark.getbbox())
icon = Image.new("RGBA", (drawer.width, max(drawer.height, 64)))
icon.alpha_composite(drawer, (0, (icon.height - drawer.height) // 2))
icon.alpha_composite(mark, (RIGHT - mark.width, icon.height - mark.height - 1))
icon.save(sys.argv[3] + ".png")
*rgb, alpha = icon.split()
dark = [c.point(lambda v: int(v * .7 + .5)) for c in rgb]
Image.merge("RGBA", dark + [alpha]).save(sys.argv[3] + "-selected.png")
