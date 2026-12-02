#!/usr/bin/env python3
"""Pack a GKI 2.0 Android Boot Image Header v4 (matches Sony Xperia 1 V boot_a).

Header layout (boot_img_hdr_v4):
  - magic:          b"ANDROID!" (8 bytes)
  - kernel_size:    uint32
  - ramdisk_size:   0 (uint32, generic GKI boot has no ramdisk; vendor_boot holds ramdisk)
  - os_version:     0 (uint32, standard Android 13+ GKI boot.img)
  - header_size:    1584 (uint32)
  - reserved:       4 x uint32 (0)
  - header_version: 4 (uint32)
  - cmdline:        1536 bytes (zeros)
  - signature_size: 0 (uint32)
  Padded to 4096-byte page boundary, followed by kernel Image padded to 4096 bytes.
"""

import struct
import sys
from pathlib import Path

PAGE_SIZE = 4096
HEADER_SIZE = 1584


def align(n: int, p: int = PAGE_SIZE) -> int:
    return (n + p - 1) // p * p


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: mkbootimg_v4.py <Image> <output_boot.img>", file=sys.stderr)
        return 2

    image_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])

    kernel = image_path.read_bytes()
    ksize = len(kernel)

    header = struct.pack(
        "<8s9I1536sI",
        b"ANDROID!",
        ksize,
        0,            # ramdisk_size
        0,            # os_version
        HEADER_SIZE,
        0, 0, 0, 0,   # reserved[4]
        4,            # header_version
        b"\x00" * 1536,
        0,            # signature_size
    )
    assert len(header) == HEADER_SIZE, f"Unexpected header length: {len(header)}"

    header_padded = header + b"\x00" * (PAGE_SIZE - len(header))
    kernel_padded = kernel + b"\x00" * (align(ksize) - ksize)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header_padded + kernel_padded)
    print(f"Packed GKI boot v4: {out_path} ({out_path.stat().st_size} bytes, kernel={ksize} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
