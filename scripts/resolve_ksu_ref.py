#!/usr/bin/env python3
"""Resolve the exact tiann/KernelSU commit referenced by susfs4ksu's git history."""

import re
import subprocess
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: resolve_ksu_ref.py <susfs4ksu_dir> [override_ref]", file=sys.stderr)
        return 2

    susfs_dir = Path(sys.argv[1])
    override = sys.argv[2].strip() if len(sys.argv) > 2 else "auto"

    if override and override.lower() != "auto":
        print(override)
        return 0

    log_out = subprocess.check_output(
        ["git", "-C", str(susfs_dir), "log", "-n", "30", "--format=%B"],
        text=True,
    )
    match = re.search(r"github\.com/tiann/KernelSU/commit/([0-9a-f]{7,40})", log_out)
    if match:
        print(match.group(1))
        return 0

    # Fallback: latest KernelSU tag/main if commit URL isn't in recent susfs4ksu messages
    print("main")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
