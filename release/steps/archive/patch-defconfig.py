#!/usr/bin/env python3
# 修改 MRR defconfig：打开切 root 所需全部开关（与 dby_w09_defconfig 对拍）。
# 由 Windows 侧 Write 生成，WSL 内执行（操作 /home/whyyds/... 路径）。
import sys

path = "/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/configs/mrr_w29_defconfig"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

def replace_once(old, new, tag):
    global content
    if old not in content:
        print(f"[FAIL] {tag}: target block not found")
        sys.exit(1)
    if content.count(old) != 1:
        print(f"[WARN] {tag}: block appears {content.count(old)} times")
    content = content.replace(old, new)
    print(f"[OK] {tag}")

# 1. 存储段：打开根设备发布链
replace_once(
"""# 首批只做只读 bring-up：编 NativeUfs 的 probe-only 分支，不发布 IOBlockStorageDevice。
# 读得出来，再切 root（见 payload 的 native-ufs-root=1 + sheng-pmgr=2）。
CONFIG_XNU_NATIVE_UFS=y
# TODO: CONFIG_XNU_VERIFIED_ROOT_PROBE=y —— 需要双卷（OS + SystemOS）policy bundle
#       与 build/storage-abi/interface-audit.json；后者必须在真机上跑过一次
#       audit-storage-interface.py 才有。
# TODO: CONFIG_XNU_NATIVE_VIRTIO_BLOCK=y / CONFIG_XNU_NATIVE_RAM_BLOCK=y —— 有 Data 种子之后。""",
"""# UFS：只读硬件取证阶段已结束（probe=10 拿过 bring-up/capacity/SHNGROOT 证据），
# 现在按下面的 VERIFIED_ROOT_PROBE 走根设备发布。
CONFIG_XNU_NATIVE_UFS=y
CONFIG_XNU_VERIFIED_ROOT_PROBE=y
CONFIG_XNU_NATIVE_VIRTIO_BLOCK=y
CONFIG_XNU_OWNER_ROOT_AUDIT=y
CONFIG_XNU_OWNER_ROOT_TRUST=y
CONFIG_XNU_OWNER_CACHE_MOUNT=y
CONFIG_XNU_OWNER_CACHE_STARTUP=y
CONFIG_XNU_OWNER_BOOT_MANIFEST=y
CONFIG_XNU_OWNER_UNION_SYSTEMOS=y
CONFIG_XNU_SHENG_PMGR=y
CONFIG_XNU_NATIVE_RAM_BLOCK=y
CONFIG_XNU_OWNER_DATA_MOUNT=y""",
"storage/root-publish")

# 2. 显示段：开 legacy 显示后端
replace_once(
"""# TODO: CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y —— 归档由 build-gop-legacy-display.py 产出，
#       必须先有 package/BootProgress*.c 与 LegacyDisplayProbe.cpp 这一套（从 dby 拷）。
CONFIG_XNU_DT_PANIC_REGION=y""",
"""CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y
CONFIG_XNU_DT_PANIC_REGION=y""",
"legacy-display")

# 3. 关断段：移除 SHENG_PMGR 的 is-not-set 行
replace_once(
"""# CONFIG_XNU_SHENG_PMGR is not set          # TODO: 切 root 时必须开（AMFI 硬门），现在不发布根设备
""",
"""# （已移除 SHENG_PMGR 的 is-not-set 行：本轮切 root，已在上方打开。）
""",
"remove-pmgr-off")

# 4. 末尾追加归档路径行
replace_once(
"""CONFIG_XNU_EXTRA_LD_ARCHIVES="{tree}/build/link-stubs/libLinkStubs.a {tree}/build/qcom-usb-debug/libQcomXnuUsbDebug.a"
""",
"""CONFIG_XNU_EXTRA_LD_ARCHIVES="{tree}/build/link-stubs/libLinkStubs.a {tree}/build/qcom-usb-debug/libQcomXnuUsbDebug.a"

# 双卷（OS + SystemOS）verified-root policy bundle 与 virtio 块驱动归档。
CONFIG_XNU_VERIFIED_ROOT_ARCHIVE="{tree}/build/verified-root-os-xnu-bundle/libVerifiedRootProbe.a"
CONFIG_XNU_NATIVE_VIRTIO_BLOCK_ARCHIVE="{tree}/build/virtio-mmio-block-verified-bundle/libVirtioMmioBlock.a"
""",
"archives-path")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("\n=== 全部替换完成 ===")
