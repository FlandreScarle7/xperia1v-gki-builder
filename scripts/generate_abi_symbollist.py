#!/usr/bin/env python3
"""Generate abi_symbollist.raw from Android GKI aarch64 symbol lists.

Reads the exact KMI_SYMBOL_LIST and ADDITIONAL_KMI_SYMBOL_LISTS declared in
build.config.gki.aarch64 and extracts only valid C symbol identifiers, matching
Google's official GKI build.sh so CONFIG_TRIM_UNUSED_KSYMS=y produces valid
include/generated/autoksyms.h and exports all Sony/Qualcomm vendor KMI symbols.
"""

import re
import sys
from pathlib import Path

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def parse_symbol_list_paths(common_dir: Path) -> list[Path]:
    cfg = common_dir / "build.config.gki.aarch64"
    text = cfg.read_text(encoding="utf-8")

    rel_paths: list[str] = []
    m = re.search(r"^KMI_SYMBOL_LIST=(\S+)", text, re.MULTILINE)
    if m:
        rel_paths.append(m.group(1).strip())

    m2 = re.search(r'ADDITIONAL_KMI_SYMBOL_LISTS="([^"]*)"', text, re.DOTALL)
    if m2:
        for tok in m2.group(1).split():
            tok = tok.strip()
            if tok:
                rel_paths.append(tok)

    paths: list[Path] = []
    for rel in rel_paths:
        p = common_dir / rel
        if p.is_file():
            paths.append(p)
        else:
            print(f"WARN: Declared symbol list not found: {rel}", file=sys.stderr)
    return paths


def main() -> int:
    if len(sys.argv) != 3:
        print(
            "Usage: generate_abi_symbollist.py <common_dir> <output_abi_symbollist.raw>",
            file=sys.stderr,
        )
        return 2

    common_dir = Path(sys.argv[1])
    out_file = Path(sys.argv[2])

    paths = parse_symbol_list_paths(common_dir)
    if not paths:
        print(f"ERROR: No KMI symbol lists found via build.config.gki.aarch64 in {common_dir}", file=sys.stderr)
        return 1

    symbols: set[str] = set()
    skipped_lines = 0

    for path in paths:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith("["):
                continue
            if IDENT_RE.match(line):
                symbols.add(line)
            else:
                skipped_lines += 1

    if not symbols:
        print(f"ERROR: No valid ABI symbols parsed from {len(paths)} files", file=sys.stderr)
        return 1

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(sorted(symbols)) + "\n", encoding="utf-8")
    print(
        f"Generated {out_file} with {len(symbols)} valid C symbols "
        f"from {len(paths)} declared lists (skipped {skipped_lines} non-identifier lines)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
