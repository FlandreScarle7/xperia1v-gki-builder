#!/usr/bin/env bash
set -euo pipefail

# Build Sony Xperia 1 V (XQ-DQ72 / pdx234) GKI android13-5.15 kernel
# with KernelSU + SUSFS + targeted zygisk-ptrace TracerPid patch + strict KMI CRC check.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

WORK_DIR="${WORK_DIR:-$(pwd)/work}"
OUT_DIR="${OUT_DIR:-${WORK_DIR}/out}"
DIST_DIR="${DIST_DIR:-$(pwd)/dist}"
CLANG_DIR="${CLANG_DIR:?CLANG_DIR must point to extracted clang-r450784e}"
KERNEL_DIR="${KERNEL_DIR:-${WORK_DIR}/common}"
KSU_DIR="${KSU_DIR:-${WORK_DIR}/KernelSU}"
SUSFS_DIR="${SUSFS_DIR:-${WORK_DIR}/susfs4ksu}"
ANYKERNEL_DIR="${ANYKERNEL_DIR:-${WORK_DIR}/AnyKernel3}"
ENABLE_TRACERPID_PATCH="${ENABLE_TRACERPID_PATCH:-true}"
LTO_MODE="${LTO_MODE:-thin}"
KERNEL_BUILD_TIMESTAMP="${KERNEL_BUILD_TIMESTAMP:-Fri Dec 5 10:55:34 UTC 2025}"

export PATH="${CLANG_DIR}/bin:${PATH}"

echo "=== Toolchain Check ==="
clang --version | head -n 2
ld.lld --version | head -n 1

KERNEL_SHA="$(git -C "${KERNEL_DIR}" rev-parse HEAD)"
KERNEL_SHORT12="${KERNEL_SHA:0:12}"
KERNEL_COMMIT_ISO="$(git -C "${KERNEL_DIR}" show -s --format=%cI HEAD)"
if [ "${KERNEL_BUILD_TIMESTAMP}" = "commit" ]; then
  EFFECTIVE_BUILD_TIMESTAMP="$(TZ=UTC date -u -d "${KERNEL_COMMIT_ISO}" '+%a %b %e %T UTC %Y')"
else
  EFFECTIVE_BUILD_TIMESTAMP="${KERNEL_BUILD_TIMESTAMP}"
fi
KSU_SHA="$(git -C "${KSU_DIR}" rev-parse HEAD)"
KSU_SHORT="$(git -C "${KSU_DIR}" rev-parse --short HEAD)"
KSU_REV_COUNT="$(git -C "${KSU_DIR}" rev-list --count HEAD)"
SUSFS_SHA="$(git -C "${SUSFS_DIR}" rev-parse HEAD)"
SUSFS_SHORT="$(git -C "${SUSFS_DIR}" rev-parse --short HEAD)"
SUSFS_VER="$(grep -oE 'SUSFS_VERSION[[:space:]]+"[^"]+"' "${SUSFS_DIR}/kernel_patches/include/linux/susfs.h" | head -n 1 | cut -d'"' -f2 || echo 'unknown')"

echo "Kernel SHA:   ${KERNEL_SHA} (commit=${KERNEL_COMMIT_ISO}, build_ts=${EFFECTIVE_BUILD_TIMESTAMP})"
echo "KernelSU SHA: ${KSU_SHA} (rev_count=${KSU_REV_COUNT})"
echo "SUSFS SHA:    ${SUSFS_SHA} (version=${SUSFS_VER})"

echo "=== 1. Integrate KernelSU & apply SUSFS KSU patch ==="
ln -sfn ../../KernelSU/kernel "${KERNEL_DIR}/drivers/kernelsu"
if ! grep -q 'obj-\$(CONFIG_KSU) += kernelsu/' "${KERNEL_DIR}/drivers/Makefile"; then
  printf '\nobj-$(CONFIG_KSU) += kernelsu/\n' >> "${KERNEL_DIR}/drivers/Makefile"
fi
if ! grep -q 'source "drivers/kernelsu/Kconfig"' "${KERNEL_DIR}/drivers/Kconfig"; then
  python3 -c '
from pathlib import Path
p = Path("'"${KERNEL_DIR}/drivers/Kconfig"'")
s = p.read_text()
idx = s.rfind("endmenu")
assert idx != -1, "endmenu not found in drivers/Kconfig"
p.write_text(s[:idx] + "source \"drivers/kernelsu/Kconfig\"\n\n" + s[idx:])
'
fi

pushd "${KSU_DIR}" >/dev/null
if ! patch -p1 --batch --forward < "${SUSFS_DIR}/kernel_patches/KernelSU/10_enable_susfs_for_ksu.patch"; then
  echo "ERROR: Failed applying 10_enable_susfs_for_ksu.patch to KernelSU!"
  find . -name '*.rej' -exec head -n 80 {} +
  exit 1
fi
popd >/dev/null

echo "=== 2. Copy SUSFS files & apply kernel patch ==="
cp -a "${SUSFS_DIR}/kernel_patches/fs/"* "${KERNEL_DIR}/fs/"
cp -a "${SUSFS_DIR}/kernel_patches/include/linux/"* "${KERNEL_DIR}/include/linux/"

SUSFS_PATCH="$(find "${SUSFS_DIR}/kernel_patches" -maxdepth 1 -name '50_add_susfs_in_*.patch' | head -n 1)"
if [ -z "${SUSFS_PATCH}" ]; then
  echo "ERROR: Could not locate 50_add_susfs_in_*.patch in ${SUSFS_DIR}/kernel_patches"
  exit 1
fi
echo "Using SUSFS patch: ${SUSFS_PATCH}"

pushd "${KERNEL_DIR}" >/dev/null
PATCH_RC=0
patch -p1 --fuzz=3 --batch --forward < "${SUSFS_PATCH}" || PATCH_RC=$?
if [ "${PATCH_RC}" -ne 0 ]; then
  if [ -f fs/stat.c.rej ]; then
    echo "Applying 5.15.2xx LTS fixup for fs/stat.c..."
    python3 "${SCRIPT_DIR}/fixup_susfs_stat.py" "${KERNEL_DIR}/fs/stat.c"
  fi
  REMAINING_REJS="$(find . -name '*.rej')"
  if [ -n "${REMAINING_REJS}" ]; then
    echo "ERROR: Unresolved patch rejects after applying $(basename "${SUSFS_PATCH}"):"
    echo "${REMAINING_REJS}"
    find . -name '*.rej' -exec head -n 120 {} +
    exit 1
  fi
fi
popd >/dev/null

if [ "${ENABLE_TRACERPID_PATCH}" = "true" ]; then
  echo "=== 3. Apply targeted TracerPid patch for zygisk-ptrace ==="
  python3 "${SCRIPT_DIR}/patch_tracerpid.py" "${KERNEL_DIR}/fs/proc/array.c"
fi

echo "=== 4. Set clean GKI .scmversion & generate ABI symbol list ==="
printf '%s\n' "-android13-8-g${KERNEL_SHORT12}" > "${KERNEL_DIR}/.scmversion"

mkdir -p "${OUT_DIR}"
ABI_LIST="${OUT_DIR}/abi_symbollist.raw"
python3 "${SCRIPT_DIR}/generate_abi_symbollist.py" "${KERNEL_DIR}" "${ABI_LIST}"

echo "=== 5. Configure gki_defconfig + KSU + SUSFS + LTO (${LTO_MODE}) ==="
MAKE_ARGS=(
  -C "${KERNEL_DIR}"
  O="${OUT_DIR}"
  ARCH=arm64
  LLVM=1
  LLVM_IAS=1
  KCFLAGS=-D__ANDROID_COMMON_KERNEL__
  KBUILD_BUILD_USER=build-user
  KBUILD_BUILD_HOST=build-host
  "KBUILD_BUILD_TIMESTAMP=${EFFECTIVE_BUILD_TIMESTAMP}"
)

make "${MAKE_ARGS[@]}" gki_defconfig

KCFG="${KERNEL_DIR}/scripts/config"
if [ "${LTO_MODE}" = "full" ]; then
  LTO_FLAGS=(--enable CONFIG_LTO_CLANG_FULL --disable CONFIG_LTO_CLANG_THIN --disable CONFIG_LTO_NONE)
else
  LTO_FLAGS=(--enable CONFIG_LTO_CLANG_THIN --disable CONFIG_LTO_CLANG_FULL --disable CONFIG_LTO_NONE)
fi

"${KCFG}" --file "${OUT_DIR}/.config" \
  "${LTO_FLAGS[@]}" \
  --enable CONFIG_TRIM_UNUSED_KSYMS \
  --set-str CONFIG_UNUSED_KSYMS_WHITELIST "${ABI_LIST}" \
  --enable CONFIG_KSU \
  --disable CONFIG_KSU_DEBUG \
  --disable CONFIG_KSU_DISABLE_MANAGER \
  --disable CONFIG_KSU_DISABLE_POLICY \
  --enable CONFIG_KSU_SUSFS \
  --enable CONFIG_KSU_SUSFS_SUS_PATH \
  --enable CONFIG_KSU_SUSFS_SUS_MOUNT \
  --enable CONFIG_KSU_SUSFS_SUS_KSTAT \
  --enable CONFIG_KSU_SUSFS_SPOOF_UNAME \
  --enable CONFIG_KSU_SUSFS_ENABLE_LOG \
  --enable CONFIG_KSU_SUSFS_HIDE_KSU_SUSFS_SYMBOLS \
  --enable CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG \
  --enable CONFIG_KSU_SUSFS_OPEN_REDIRECT \
  --enable CONFIG_KSU_SUSFS_SUS_MAP \
  --enable CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER \
  --disable CONFIG_TMPFS_XATTR \
  --disable CONFIG_TMPFS_POSIX_ACL

make "${MAKE_ARGS[@]}" olddefconfig

echo "=== Effective KSU/SUSFS/LTO Config ==="
grep -E 'CONFIG_(KSU|LTO|TRIM_UNUSED_KSYMS|UNUSED_KSYMS_WHITELIST|MODVERSIONS|CFI_CLANG)' "${OUT_DIR}/.config"

echo "=== 6. Compile Image and modules (-j$(nproc)) ==="
make "${MAKE_ARGS[@]}" -j"$(nproc)" Image modules

KERNEL_RELEASE="$(cat "${OUT_DIR}/include/config/kernel.release")"
echo "Built kernel release: ${KERNEL_RELEASE}"

echo "=== 7. Strict KMI CRC Verification against Sony Xperia 1 V 67.2.A.3.178 ==="
mkdir -p "${DIST_DIR}"
python3 "${SCRIPT_DIR}/verify_kmi.py" \
  "${REPO_ROOT}/kmi/need178.json" \
  "${OUT_DIR}/Module.symvers" \
  "${DIST_DIR}/kmi_report.txt" \
  2268

echo "=== 8. Package boot.img (Header v4), AnyKernel3 zip, and build metadata ==="
cp "${OUT_DIR}/arch/arm64/boot/Image" "${DIST_DIR}/Image"
cp "${OUT_DIR}/Module.symvers" "${DIST_DIR}/Module.symvers"
cp "${OUT_DIR}/.config" "${DIST_DIR}/built.config"

BOOT_IMG="${DIST_DIR}/boot-xperia1v-${KERNEL_RELEASE}.img"
python3 "${SCRIPT_DIR}/mkbootimg_v4.py" "${DIST_DIR}/Image" "${BOOT_IMG}"

# Package AnyKernel3 zip
AK3_STAGE="${WORK_DIR}/ak3_stage"
rm -rf "${AK3_STAGE}"
cp -a "${ANYKERNEL_DIR}" "${AK3_STAGE}"
rm -rf "${AK3_STAGE}/.git" "${AK3_STAGE}/README.md" "${AK3_STAGE}/modules" "${AK3_STAGE}/patch" "${AK3_STAGE}/ramdisk"
cp "${DIST_DIR}/Image" "${AK3_STAGE}/Image"

cat > "${AK3_STAGE}/anykernel.sh" << 'AK3EOF'
### AnyKernel3 Ramdisk Mod Script
properties() { '
kernel.string=Xperia 1 V GKI android13-5.15 (KSU + SUSFS)
do.devicecheck=0
do.modules=0
do.systemless=1
do.cleanup=1
do.cleanuponabort=0
supported.versions=13-17
supported.patchlevels=
'; }

BLOCK=auto;
IS_SLOT_DEVICE=1;
RAMDISK_COMPRESSION=auto;
PATCH_VBMETA_FLAG=auto;

. tools/ak3-core.sh;

split_boot;
flash_boot;
AK3EOF
chmod 755 "${AK3_STAGE}/anykernel.sh"

AK3_ZIP="${DIST_DIR}/AnyKernel3-xperia1v-${KERNEL_RELEASE}.zip"
(cd "${AK3_STAGE}" && zip -r9 "${AK3_ZIP}" . -x '*.DS_Store')

(cd "${DIST_DIR}" && sha256sum \
  "$(basename "${BOOT_IMG}")" \
  "$(basename "${AK3_ZIP}")" \
  Image Module.symvers built.config kmi_report.txt > SHA256SUMS.txt)

cat > "${DIST_DIR}/build_meta.env" << EOF
KERNEL_RELEASE=${KERNEL_RELEASE}
KERNEL_SHA=${KERNEL_SHA}
KERNEL_SHORT12=${KERNEL_SHORT12}
KERNEL_COMMIT_DATE=${KERNEL_COMMIT_ISO}
KERNEL_BUILD_TIMESTAMP=${EFFECTIVE_BUILD_TIMESTAMP}
KSU_SHA=${KSU_SHA}
KSU_SHORT=${KSU_SHORT}
KSU_REV_COUNT=${KSU_REV_COUNT}
SUSFS_SHA=${SUSFS_SHA}
SUSFS_SHORT=${SUSFS_SHORT}
SUSFS_VER=${SUSFS_VER}
BOOT_IMG_NAME=$(basename "${BOOT_IMG}")
AK3_ZIP_NAME=$(basename "${AK3_ZIP}")
EOF

echo "=== Build Complete ==="
ls -lh "${DIST_DIR}"
