#!/usr/bin/env python3
"""Apply targeted TracerPid hiding for zygisk-ptrace in fs/proc/array.c.

Hides TracerPid ONLY when:
  1. A different process group is inspecting the target (current->tgid != tracer->tgid), AND
  2. The tracer task's comm starts with "zygisk-ptrace".
Self-debugging and normal debuggers (gdb/lldb/strace) remain completely unaffected.
"""

import sys
from pathlib import Path

OLD_SNIPPET = """\ttracer = ptrace_parent(p);
\tif (tracer)
\t\ttpid = task_pid_nr_ns(tracer, ns);"""

NEW_SNIPPET = """\ttracer = ptrace_parent(p);
\tif (tracer) {
\t\tif (current->tgid != tracer->tgid &&
\t\t    !strncmp(tracer->comm, "zygisk-ptrace", 13))
\t\t\ttpid = 0;
\t\telse
\t\t\ttpid = task_pid_nr_ns(tracer, ns);
\t}"""


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: patch_tracerpid.py <path/to/fs/proc/array.c>", file=sys.stderr)
        return 2

    target = Path(sys.argv[1])
    src = target.read_text(encoding="utf-8")

    if 'strncmp(tracer->comm, "zygisk-ptrace", 13)' in src:
        print(f"TracerPid patch already applied in {target}")
        return 0

    count = src.count(OLD_SNIPPET)
    if count != 1:
        print(
            f"ERROR: Expected 1 match for ptrace_parent snippet in {target}, found {count}",
            file=sys.stderr,
        )
        return 1

    patched = src.replace(OLD_SNIPPET, NEW_SNIPPET, 1)
    target.write_text(patched, encoding="utf-8")
    print(f"Successfully applied TracerPid patch to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
