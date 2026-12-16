
import io
import os
import struct

from PIL import Image

SRC = r"assets\sword_preview.png"
OUT = r"assets\sword.ico"
SIZES = [16, 32, 48, 64, 128, 256]


def build():
    master = Image.open(SRC).convert("RGBA")

    small = master.resize((16, 16), Image.NEAREST)
    frames = []
    for s in SIZES:
        img = small.resize((s, s), Image.NEAREST)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        frames.append((s, buf.getvalue()))

    out = bytearray()
    out += struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    for s, data in frames:
        out += struct.pack("<BBBBHHII",
                           s if s < 256 else 0, s if s < 256 else 0,
                           0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for _s, data in frames:
        out += data

    with open(OUT, "wb") as f:
        f.write(bytes(out))
    print("wrote %s  %d bytes  frames=%s" % (OUT, len(out),
                                             ",".join(str(s) for s in SIZES)))


if __name__ == "__main__":
    build()
