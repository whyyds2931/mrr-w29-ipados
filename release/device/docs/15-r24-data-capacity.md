# r24：修复已实测的 Data 空间耗尽

r23 于 2026-12-03 23:57 仅刷 preload 成功。首段 USB 采集 150358 字节，
SHA256 549aa9cfcad81a0a19c6cab6cc755c4eff54ee86486e1c3a038248fb93d884a8，
HELLO 和七次 STATUS 全 OK、错误/溢出零。第二段 `.scratch/mrr-live-20261204-000244/`
在 t=271 之前捕获 cryptexd 的正式 OS_REASON 文本：

`unexpected failure: mkdirat: [28: No space left on device]`

随后每次 cryptexd 重启重复同一错误；显示 copy=retired=6，系统监控继续运行。
这证明实际 ENOSPC，不能再把 32 MiB 当作足够的 Data。lsd 也在数据库重建时
SIGSEGV；暂不能证明该异常全部由 ENOSPC 导致，要在修复容量后复测。

更换为已缓存的 zhyukun/miro-data-seed@b00f76cf 的真实 21H461 Data seed：
文件 `/home/whyyds/ipados-research/seeds/data-seed.dbr`，1073280 字节，
SHA256 16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946。
DBRDISK1 逻辑 8589934592 字节；APSB 三份检查到相同卷 UUID
04E7E14D-FAA4-4C36-95CA-75390B9BC0FE，配置随之更新。

RamBlock 原实现的 >2 GiB 模式在没有持久后端时返回写入 NotReady。
新增通用显式 `ram-data-volatile-mib` 参数：按原流程验证/导入/计算大 seed 身份后，
将已拥有的非零页移入稀疏可写页表；不改变 seed 内 APFS 字节，不打开持久 store。
逻辑容量最多 16 GiB、常驻数据不得超过物理内存四分之一，页表最多 32 MiB。
本机选择 1024 MiB 数据预算，8 GiB 页表 16 MiB；按需分配，达到上限如实报错。
重启丢失本次 Data 写入，仍不是持久化方案。USB、背光与显示硬件参数保持 r23。

ASan/UBSan 通过 8 GiB 末端读写、预算拒绝、部分失败、满预算已有页重写；
原稀疏实现 4000 次差分测试通过，修正其过时的 >2 GiB 非法输入为真正 >1 TiB。
USB 摘要新增 Data 逻辑容量和常驻量。

## 构建与最终校验

2026-12-04 完整内核/预链接通过，组件按 `build-arm-driver.py RamBlock` 实际编译。
打包检查发现构建目录保存的 `.config` 仍是旧 UUID，因此只同步该键并重建；最终
owner-data-volume.h 和内核均包含新 UUID，旧 UUID 不在内核中。
APFS 离线解包读取确认卷名 Data、UUID 与配置相符，31 个初始根目录可读。

最终镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-data-capacity-r24.img`，
218103808 字节；SHA256
`d229e42e63245768f7125eea9116dcc5be4d00b6662d198e833bb28a8718bc7e`。
预链接内核 SHA256 `0da1a5d73df52d5112aba819ae93f19d304cfa98396cc069b86e467afbf0a46d`，
payload 最终内核 SHA256 `2f460d1ae45750f78719e2c002302d98a1410f73b68a8b2f22fec3ecd58f8d44`。
FAT 回读确认 644 字节参数仅改标签并添加内存预算、ADT 仅随机 seed、EFI/信任缓存
与 r23 字节一致、新 Data seed 校验通过、USB/背光/退出日志强符号存在、无旧堆扫描。
Windows 重算镜像 SHA256 一致。记录 checker 15 项通过。

r23 第二段共 188971 字节，原始 SHA256
`9f4550ca1f740b13c25ec2d1ec08b3441f0197120907a61e0484f20a481b91b0`；
到 t=517 秒监控仍运行，随后串口 ClearCommError，原因未确定。当前无 fastboot/串口
枚举，用户随后重新进入 fastboot。

## r24 首次实机

2026-12-04 00:19，核验序列 UDT6R21714000933、product kona、preload 0x57800000 后，
仅刷 preload，Sending 4.587s / Writing 0.872s 均 OKAY，退出 0，reboot OKAY。
USB 采集 `.scratch/mrr-live-20261204-001928/`，HELLO/STATUS OK。
t=71：Data bytes=8589934592，resident=2957312，证明大容量写入已越过原 NotReady 门。
SpringBoard p27、backboardd p57、lsd p98 在运行，尚未重现 r23 早期 SIGABRT。
后续 t=336 开始帧计数越过 6，t=351 到 23；t=366 Data 常驻 155152384 字节。
本段无 ENOSPC、无 lsd/backboardd/SpringBoard/cryptexd 非零退出。用户明确确认已进锁屏。

随后用户报告没有触摸、黑屏、短按电源无反应。USB 于 00:26:03 ClearCommError，
Windows 仅见未知 USB 设备（描述符请求失败），无 fastboot/COM。原始采集 259326 字节，
SHA256 `16134114c01f4d9b5629c2f7ff9ab66b6a2842a879fbb688854776c88f16cac9`。
最后显示 reason=5 是 NativeLegacyDisplay.cpp:971 的正常全图层关闭黑帧，
不是显示错误；但不能据此把后续断连断言为休眠，也没有电池电量证据。
本机 Goodix 触摸和电源键输入/平台休眠唤醒仍未实现验收；短按无反应不能证明没电。
已请用户接可靠充电器约10分钟后长按10～15秒重启并恢复fastboot，下一轮先查设备状态，
不需要重复刷入、不禁服务、不把进入锁屏等同稳定可用。
