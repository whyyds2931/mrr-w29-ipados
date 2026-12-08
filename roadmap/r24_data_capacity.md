# r24：Data 空间耗尽修复

r23 USB 实机日志反复捕获正式退出原因：

`MRR REASON ... text=unexpected failure: mkdirat: [28: No space left on device]`

原 Data 只有 32 MiB。r24 换用已缓存并核验的真实 21H461 8 GiB APFS seed，
同步内核 Data UUID，补齐 RamBlock 显式临时可写模式。按需分配，常驻数据预算
1 GiB、页表额外 16 MiB；不打开持久存储，重启丢失 Data 修改。
未禁用服务，保留 r23 USB 与 r20 双背光修复。

8 GiB 高地址 I/O/预算耗尽测试和 4000 次差分测试通过 ASan/UBSan；
完整内核、预链接及最终 FAT 回读通过。检查发现构建缓存仍含旧 UUID，已同步并
重建，最终内核和 seed 的 UUID 均为 `04E7E14D-FAA4-4C36-95CA-75390B9BC0FE`。

镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-data-capacity-r24.img`

- 218103808 字节，208 MiB。
- SHA256：`d229e42e63245768f7125eea9116dcc5be4d00b6662d198e833bb28a8718bc7e`。
- 参数 644 字节；EFI/信任缓存与 r23 一致，ADT 仅随机 seed 变化。
- 只允许刷 preload，EFI 仍位于 `EFI/UniXNU`。

2026-12-04 00:19 已核验身份后**仅刷 preload 成功**（Sending 4.587s / Writing
0.872s，退出 0），USB HELLO/STATUS 正常。t=71 已观测 Data 为 8589934592 字节，
常驻量 2957312 字节，确认大容量写入可用。

**用户已确认进入锁屏。** 至 t=366 秒：SpringBoard p27、backboardd p57、lsd p98
未发生 r23 中的异常退出；无 ENOSPC。Data 常驻达到 155152384 字节，copy/retired
从 6 推进到 23。最后 reason=5 为源码明确接受的全图层关闭黑帧请求，不能当错误码。
之后 USB 在 00:26:03 断开，Windows 提示 Device Descriptor Request Failed。
用户反馈无触摸、随后黑屏、短按电源无反应；当前没有证据区分掉电、休眠或其他故障。

USB 原始证据 `.scratch/mrr-live-20261204-001928/raw.bin`，259326 字节，SHA256
`16134114c01f4d9b5629c2f7ff9ab66b6a2842a879fbb688854776c88f16cac9`。
采集因 ClearCommError 提前结束，未满计划 600 秒，不宣称通过长时间稳定性验证。

下一步：用户接可靠充电器约 10 分钟后尝试长按重启，恢复 fastboot 并接电脑；
此时先确认供电/设备状态，无需再次刷机。之后处理本机 Goodix GT7382 触摸、
电源键输入及息屏/唤醒。保留 r24 已验收的启动修复，不禁服务掩盖故障。
完整代码、来源与校验记录见设备仓 `docs/15-r24-data-capacity.md`。
