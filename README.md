# Sony Xperia 1 V (XQ-DQ72 / pdx234) GKI Kernel Builder

Automated GitHub Actions builder for Sony Xperia 1 V (`67.2.A.3.178`, GKI 2.0 `android13-5.15`) kernels with:

- **Latest Upstream Security Patches**: Tracks Google AOSP [`android13-5.15-lts`](https://android.googlesource.com/kernel/common/+/refs/heads/android13-5.15-lts) (extended ASB maintenance through July 2028)
- **Official KernelSU**: Automatically resolves the exact `tiann/KernelSU` commit synced with `susfs4ksu`
- **SUSFS (`gki-android13-5.15`)**: Full SUSFS patchset including `CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=y`
- **Targeted `TracerPid` Patch**: Hides `TracerPid` in `fs/proc/array.c` strictly when `current->tgid != tracer->tgid && !strncmp(tracer->comm, "zygisk-ptrace", 13)`
- **Mandatory KMI ABI Gate**: Verifies `Module.symvers` against [`kmi/need178.json`](kmi/need178.json) (all 2,268 vmlinux-exported symbols required by Sony Xperia 1 V's 368 vendor modules) — **fails the build on any CRC mismatch**
- **Ready-to-Flash Outputs**:
  - `boot-xperia1v-<release>.img` (Android Boot Header v4, byte-compatible with Xperia 1 V `boot_a`/`boot_b`)
  - `AnyKernel3-xperia1v-<release>.zip`
  - `Image`, `Module.symvers`, `built.config`, `kmi_report.txt`, `SHA256SUMS.txt`

## Automation

- **Scheduled Check**: Runs every Monday at 04:00 UTC (`12:00 CST`). Only triggers a build if `android13-5.15-lts` has a new upstream commit not yet released.
- **Manual Trigger**: Go to **Actions → Build Xperia 1 V GKI Kernel (KSU + SUSFS) → Run workflow** to build on demand or choose a custom branch/ref.
