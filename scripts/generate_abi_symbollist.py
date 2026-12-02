#!/usr/bin/env python3
"""Generate abi_symbollist.raw from Android GKI aarch64 symbol lists.

Matches Google's official GKI build.sh behavior so CONFIG_TRIM_UNUSED_KSYMS=y
exports the exact frozen KMI symbol set required by Sony/Qualcomm vendor modules.
"""

import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "Usage: generate_abi_symbollist.py <common_dir> <output_abi_symbollist.raw>",
            file=sys.stderr,
        )
        return 2

    common_dir = Path(sys.argv[1])
    out_file = Path(sys.argv[2])
    android_dir = common_dir / "android"

    symbols: set[str] = set()
    used_files: list[str] = []

    for path in sorted(android_dir.glob("abi_gki_aarch64*")):
        if not path.is_file():
            continue
        name = path.name
        if name.endswith(".xml") or "protected_exports" in name or name.endswith(".stg"):
            continue
        used_files.append(name)
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith("["):
                continue
            symbols.add(line)

    if not symbols:
        print(f"ERROR: No ABI symbols parsed from {android_dir}", file=sys.stderr)
        return 1

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(sorted(symbols)) + "\n", encoding="utf-8")
    print(f"Generated {out_file} with {len(symbols)} symbols from {len(used_files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
