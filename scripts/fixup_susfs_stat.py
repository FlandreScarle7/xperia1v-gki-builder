#!/usr/bin/env python3
"""Apply SUSFS vfs_statx hunk cleanly to newer 5.15.2xx LTS fs/stat.c.

Upstream Linux 5.15 LTS added `if (error) goto out_path;` right after
`vfs_getattr(&path, stat, request_mask, flags);`, causing hunk 5 of
`50_add_susfs_in_gki-android13-5.15.patch` to reject. This helper applies the
exact SUSFS logic while preserving the upstream `if (error) goto out_path;` fix.
"""

import sys
from pathlib import Path

OLD_BLOCK = """retry:
\terror = user_path_at(dfd, filename, lookup_flags, &path);
\tif (error)
\t\tgoto out;

\terror = vfs_getattr(&path, stat, request_mask, flags);
\tif (error)
\t\tgoto out_path;
\tstat->mnt_id = real_mount(path.mnt)->mnt_id;"""

NEW_BLOCK = """retry:
#ifdef CONFIG_KSU_SUSFS
\tfname = getname_flags(filename, lookup_flags, NULL);

\tif (likely(susfs_is_current_proc_no_su()))
\t\tgoto orig_flow;

\tif (static_branch_likely(&ksu_su_compat_enabled)) {
\t\tif (unlikely(__ksu_is_allow_uid_for_current(current_uid().val)))
\t\t\tksu_handle_stat(&dfd, &fname, &flags);
\t}

orig_flow:
\terror = filename_lookup(dfd, fname, lookup_flags, &path, NULL);
\tputname(fname);
#else
\terror = user_path_at(dfd, filename, lookup_flags, &path);
#endif
\tif (error)
\t\tgoto out;

\terror = vfs_getattr(&path, stat, request_mask, flags);
\tif (error)
\t\tgoto out_path;

#ifdef CONFIG_KSU_SUSFS_SUS_KSTAT
\tif (stat->result_mask & (STATX_SUS_KSTAT_FUSE | STATX_SUS_KSTAT)) {
\t\tstat->result_mask &= ~(STATX_SUS_KSTAT_FUSE | STATX_SUS_KSTAT);
\t\tgoto bypass_orig_flow;
\t}
#endif // #ifdef CONFIG_KSU_SUSFS_SUS_KSTAT
\tstat->mnt_id = real_mount(path.mnt)->mnt_id;
#ifdef CONFIG_KSU_SUSFS_SUS_KSTAT
bypass_orig_flow:
#endif // #ifdef CONFIG_KSU_SUSFS_SUS_KSTAT"""


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: fixup_susfs_stat.py <path/to/fs/stat.c>", file=sys.stderr)
        return 2

    stat_c = Path(sys.argv[1])
    src = stat_c.read_text(encoding="utf-8")

    if "STATX_SUS_KSTAT_FUSE" in src and "ksu_handle_stat(&dfd, &fname, &flags);" in src:
        print(f"SUSFS vfs_statx hunk already present in {stat_c}")
        return 0

    count = src.count(OLD_BLOCK)
    if count != 1:
        print(f"ERROR: Expected 1 match for vfs_statx block in {stat_c}, found {count}", file=sys.stderr)
        return 1

    stat_c.write_text(src.replace(OLD_BLOCK, NEW_BLOCK, 1), encoding="utf-8")
    rej = stat_c.with_suffix(".c.rej")
    if rej.exists():
        rej.unlink()
    print(f"Successfully applied SUSFS vfs_statx fixup to {stat_c}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
