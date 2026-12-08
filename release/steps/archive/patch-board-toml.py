#!/usr/bin/env python3
# 修改 MRR board.toml：archives 段按 dby 搬 + kernel_args 切 root + 填 root_match_volume_uuid。
import sys

path = "/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/board.toml"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

def replace_once(old, new, tag):
    global content
    if old not in content:
        print(f"[FAIL] {tag}: target block not found")
        sys.exit(1)
    n = content.count(old)
    if n != 1:
        print(f"[WARN] {tag}: block appears {n} times")
    content = content.replace(old, new)
    print(f"[OK] {tag}")

# ---------------------------------------------------------------------------
# 1. archives 段：按 dby 逐条搬（去掉 dby 专属 touch/torch/hid 项，保留切 root 必需项）
# ---------------------------------------------------------------------------
old_archives = """archives = [
  # 2026-11-29 构建轮：先只按 defconfig 真正打开的东西排产。
  # corecrypto / pthread 是 SOURCE_* 两步的产物（common.config 打开，dby 同样在首位）。
  "build-corecrypto-14.py",
  "build-corecrypto-14.py --namespace",
  "component:ArmDTPlatform",
  "component:ArmCpu",
  "component:SoftwareAES",
  "build-software-aes-bindings.py",
  # SOURCE_PTHREAD=1 的另一半：libpthread 的 kernel 变体（dby 也在 archives 里）。
  "build-libpthread-kernel.py",
  "component:ShengUfs",
  # 这三个组件有通用配方（build-arm-driver.py），排进来才能满足 archive_plan 的 required 集。
  "component:AppleKeyStoreState",
  "component:VirtioMmioBlock",
  "component:RamBlock",
  # 静态内核链接会拒绝未定义的 weak_import：LinkStubs.c 提供 probe 阶段没有真实现的
  # boot_progress_poll、arm64_platform_sleep_hook 等零值定义。和 dby 一样放在组件归档之后。
  "build-link-stubs.py",
  # 从本次 pe_kprintf.o.json 编译 DWC3 CDC 模块归档。必须在 XNU 已有编译记录之后、
  # 最终链接之前；bootstrap 轮不会进这里。
  "build-qcom-usb-debug.py",
  # 下面四项等它们对应的开关真正打开时再排进来（现在打开只会让构建门在半路报错）：
  #   component:VirtioMmioBlock / component:RamBlock —— 需要 Data seed 与 storage bindings
  #   build-platform-power.py —— AMFI 硬门，切 root 那一轮
  #   build-gop-legacy-display.py —— legacy 显示后端，与 PCD 1600x2560 一起验
]"""

new_archives = """archives = [
  # 顺序 = 内核链接要求的顺序：先产归档，bindings 步骤再把 original 绝对地址对象
  # 加进同一个归档。component:<ID> 展开成目录里该组件的 build 配方。
  # 本轮切 root，逐条对照 dby_w09 board.toml 搬（去掉 dby 专属 touch/torch/hid/audio 项）。
  "build-corecrypto-14.py",
  "build-corecrypto-14.py --namespace",
  "component:ArmDTPlatform",
  "component:ArmCpu",
  "component:SoftwareAES",
  "build-software-aes-bindings.py",
  "build-libpthread-kernel.py",
  "component:ShengUfs",
  # 根设备发布：把 NativeUfs 的 IOBlockStorageDevice/IOMedia 未定义符号绑到 original
  # kernelcache 绝对地址。官方 core 只给 Virtio/RamBlock 的 build-virtio-mmio-bindings.py，
  # NativeUfs 没有，所以由设备仓 scripts/build-storage-bindings.py 承担（已从 dby 拷）。
  # 无活体审计时走 scripts/data/native-storage-original-bindings.S 的录制回退（官方行为）。
  "build-storage-bindings.py --component NativeUfs --archive libShengUfs.a --directory build/sheng-ufs",
  # 策略选择器：导出 native_verified_block_root_authorized()，OWNER_ROOT_AUDIT 调它。
  "component:VirtioMmioBlock",
  # virtio 的 storage bindings（--subset），活体审计缺失时走录制回退。
  "build-storage-bindings.py --component NativeVirtioBlock --archive libVirtioMmioBlock.a --directory build/virtio-mmio-block --subset",
  # defconfig 把块驱动归档指向 verified bundle，官方入口是 build-arm-driver.py 的两个开关。
  "build-arm-driver.py NativeVirtioBlock --verified-root --verified-root-bundle",
  # verified bundle 的 bindings 记录（按归档名 lib 前缀后同名 .o 核对 sha256）。
  "build-storage-bindings.py --component NativeVirtioBlock --archive libVirtioMmioBlock.a --directory build/virtio-mmio-block-verified-bundle --subset",
  # 可写 /private/var 由 RamBlock 发布真 IOMedia。
  "component:RamBlock",
  "build-storage-bindings.py --component NativeRamBlock --archive libRamBlock.a --directory build/ram-block --subset",
  # payload 的 native-ufs-root 硬门要求内核里有 _sheng_pmgr_run。
  "build-platform-power.py",
  # legacy 显示后端：NativeLegacyDisplay + NativeGOPPresenter + 板级 probe。
  "build-gop-legacy-display.py",
  "component:AppleKeyStoreState",
  # 静态内核链接会拒绝未定义的 weak_import：LinkStubs.c 提供零值定义。
  "build-link-stubs.py",
  # 从本次 pe_kprintf.o.json 编译 DWC3 CDC 模块归档。
  "build-qcom-usb-debug.py",
]"""

replace_once(old_archives, new_archives, "archives")

# ---------------------------------------------------------------------------
# 2. kernel_args：native-ufs-probe=10 -> native-ufs-root=1 + sheng-pmgr=2
# ---------------------------------------------------------------------------
replace_once(
"""  # 首次上电只读探针：不发布 IOBlockStorageDevice，先确认 UFS 能拿起来、能读出分区表。
  # 拿到 bring-up 日志之后再换 native-ufs-root=1。
  "native-ufs-probe=10",""",
"""  # 根设备发布门（NativeUfs.cpp start()：`if (rootMode && !probe) return startRoot(provider)`）。
  # probe=10 是只读取证，和 root 互斥，所以必须用 root=1，否则永远不发布 IOMedia。
  "native-ufs-root=1",
  # AMFI 硬门：payload.py 见到 native-ufs-root=1 就要求恰好一个 sheng-pmgr=2，
  # 且内核里链了 _sheng_pmgr_run，否则目标 AMFI panic "No PMGR"。
  "sheng-pmgr=2",""",
"kernel_args-root")

# 移除 TODO 注释里对 sheng-pmgr 的说明（已在上面真加）
replace_once(
"""  # TODO: sheng-pmgr=2 —— 只有 native-ufs-root=1 时才被 AMFI 硬门要求；
  #       现在走 probe=10，先不加，等切 root 那一轮一起加。
""",
"""  # （sheng-pmgr=2 已在上面真加，本轮切 root。）
""",
"kernel_args-todo-pmgr")

# ---------------------------------------------------------------------------
# 3. payload.adt：填 root_match_volume_uuid
# ---------------------------------------------------------------------------
replace_once(
"""# root_match_volume_uuid 留空：probe 阶段不挂根；等 SHNGROOT 种子产出后再填。
unique_chip_id = "required"         # 每次出镜像用 --unique-chip-id HEX 传板级种子""",
"""root_match_volume_uuid = "50f8a67f-afc1-4a1b-bcbb-82162674c67f"   # 本板 APFS 容器 UUID（nx_uuid），
                                                                    # 从 userdata-root.img 的 NXSB offset 0x28 精确提取。
                                                                    # 匹配 IOMedia 的 UUID 属性（IOPropertyMatch.UUID）。
                                                                    # 注意：不是 dby 的 04769D26（那是 dby 的 OS 卷 UUID）。
unique_chip_id = "required"         # 每次出镜像用 --unique-chip-id HEX 传板级种子""",
"payload-adt-uuid")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("\n=== board.toml 全部替换完成 ===")
