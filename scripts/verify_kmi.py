#!/usr/bin/env python3
"""Verify built kernel Module.symvers against Xperia 1 V stock vendor module CRCs."""

import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 3:
        print(
            "Usage: verify_kmi.py <need178.json> <Module.symvers> [report_out.txt] [min_expected_vmlinux]",
            file=sys.stderr,
        )
        return 2

    need_path = Path(sys.argv[1])
    symvers_path = Path(sys.argv[2])
    report_path = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    min_expected = int(sys.argv[4]) if len(sys.argv) > 4 else 2268

    need: dict[str, int] = json.loads(need_path.read_text(encoding="utf-8"))
    built: dict[str, int] = {}

    for line in symvers_path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split("\t")
        if len(parts) >= 2:
            built[parts[1]] = int(parts[0], 16)

    present = {k: v for k, v in need.items() if k in built}
    mismatches = [
        (k, f"0x{v:08x}", f"0x{built[k]:08x}")
        for k, v in sorted(present.items())
        if built[k] != v
    ]

    lines = [
        f"Stock vendor symbols (need178.json): {len(need)}",
        f"Built vmlinux/GKI symbols total:     {len(built)}",
        f"Matched in built kernel:             {len(present)} (minimum required: {min_expected})",
        f"CRC mismatches:                      {len(mismatches)}",
    ]

    if mismatches:
        lines.append("\nMismatched symbols:")
        for name, exp, got in mismatches[:100]:
            lines.append(f"  {name}: expected={exp} built={got}")
        if len(mismatches) > 100:
            lines.append(f"  ... and {len(mismatches) - 100} more")

    report = "\n".join(lines) + "\n"
    print(report)
    if report_path:
        report_path.write_text(report, encoding="utf-8")

    if len(present) < min_expected:
        print(
            f"FAIL: Only {len(present)} vendor symbols exported by kernel (< {min_expected})",
            file=sys.stderr,
        )
        return 1

    if mismatches:
        print(f"FAIL: {len(mismatches)} KMI CRC mismatches detected!", file=sys.stderr)
        return 1

    print(f"PASS: {len(present)}/{len(present)} KMI CRCs match Sony Xperia 1 V 67.2.A.3.178!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
