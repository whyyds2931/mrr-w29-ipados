# r23：直接通过 USB 排查停帧

2026-12-03 23:57 已仅刷 preload 成功，r23 实机持续 USB 采集通过。
2026-12-04 第二段采集确认 cryptexd 反复因 `mkdirat: [28: No space left on device]`
退出，32 MiB Data 容量成为已证实的问题，正在构建 r24 容量修复。

r22 已确认 USB 日志和 HELLO/PING/STATUS 可用，但早期日志并不包含全部用户进程
退出原因。最新用户照片显示 COPY/retired 停在 6，SpringBoard/backboardd 存在，
lsd sig11、cryptexd sig6/ns18/code2、adid exit255。不能仅凭这些摘要认定根因。

r23 将内核已有 OS_REASON 的有界说明文本、EL0 异常保存状态、关键进程线程等待状态、
显示提交与 USB 状态送入固定 CPU 队列，由正常监控线程排空到 USB。
删除旧的 SIGABRT 160 MiB 堆扫描。线程状态为近似采样，异常需与实际退出事件关联。
不禁用服务、不自动重启，不修改 r22 本机 USB 初始化和 r20 背光路径。

产物：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-usb-evidence-r23.img`

- 大小：218103808 字节。
- SHA256：`0d6f6d13ace6f805507d5531857753c65c43529f2ace12f5d3c5c0173f12354d`。
- 生产队列实现通过 ASan/UBSan 检查；完整 XNU 构建、预链接、FAT 回读通过。
- EFI/seed/trustcache 与 r22 相同；ADT 仅随机 seed；启动参数仅版本标签变化。
- 仅刷 preload，仍使用 `EFI/UniXNU`。

准备的采集工具：`.scratch/collect-mrr-live.py`，只发 HELLO/STATUS，持续写原始字节、
可读日志及元数据；已运行于 r23。固件符号离线解析工具 `.scratch/symbolicate-mrr.py`
按 Apple dyld `a571176e8e00c47e95b95e3156820ebec0cbd5e6` 的结构编译计算偏移，
校验主缓存与符号文件 UUID，再解析共享缓存内地址；可执行文件自身地址需另行解析。
APFS 工具仅以只读方式打开本地 IPSW，LZBITMAP 使用 MIT/Corellium libzbitmap
`2fcb0809f5879697c6f97df8058e9f7b1df96e0d`，输出须完成并有 source.json 才算有效。

设备仓完整实现与依据：`/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/docs/14-r23-usb-process-evidence.md`。
实机证据：`.scratch/mrr-live-20261203-235743/` 共 150358 字节，SHA256
`549aa9cfcad81a0a19c6cab6cc755c4eff54ee86486e1c3a038248fb93d884a8`；
`.scratch/mrr-live-20261204-000244/` 共 188971 字节，SHA256
`9f4550ca1f740b13c25ec2d1ec08b3441f0197120907a61e0484f20a481b91b0`。
第二段在设备约 517 秒后 USB 断开，Windows 返回 ClearCommError；原因未确定。
此前 HELLO/STATUS 持续 OK，队列 lost=0、copy=retired=6，系统监控持续运行。
lsd 的回溯进入 CoreServices 容器与数据库重建，另有 SIGSEGV；尚未证明与 ENOSPC 同因。
符号 UUID 匹配，`nearest_symbol` 仅为最近的本地符号，缺失导出符号时不能直接当函数名。

原版共享缓存符号提取完成（685817856 字节，SHA256
`1126abcd7cbb76957c489ed5a1e2b7bd278b1758bb5b0ff26c32d220480f0b37`），
全部 52 个子缓存也已提取并记录来源。优化 APFS 读取时只读取所需 extent 范围，
与原读取器已提取的 282066944 字节前缀逐字节哈希一致；旧不完整文件未作为证据使用。
