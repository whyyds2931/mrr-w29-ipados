# r22：USB 日志和双向查询实机通过

2026-12-03 23:24，仅刷设备UDT6R21714000933的preload，发送/写入/reboot均OKAY。
镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-cdc-r22.img`，208MiB，
SHA256 `8e86902d0ad67530968de26c403e301aac8f0683920d79881bde51bdd680e78f`。

r21照片1796310718634.jpg证明本机USB初始化init12/error0、afterOff0、核心无错误，
但两次串口采集仍0字节。r22依据上一级Linux源码的dwc3_ep0_set_config及
dwc3_gadget_start_config，修正SET_CONFIGURATION时的端点资源生命周期：
停旧非控制DMA、禁用端点、DEPSTARTCFG(index2)、按协商速度配置和分配、最后启用。
不是沿用MatePad 11板级USB配置。本机r21时钟/UTMI/PHY和已验收背光保持不变。

新增CDC/QBUF状态行显示DTR、端点active、IN长度、实际完成字节、队列和丢失计数；
FIFO寄存器仅只读。启用控制查询，PSCI资格仍为0、没有安装复位hook或自动重启探针。

## 验证与证据

- 39项模块测试（含ASan/UBSan）、独立模块编译与导入审计、完整XNU构建/预链接通过。
- 20项XNU集成检查通过：fixture显式应用真实boot-progress的pe_kprintf前置部分，
  记录前置SHA与范围，保留版本锁定、开关编译、回滚和冲突拒绝测试；没有伪造通过旧检查。
- `.scratch/verify-r22.py`回读最终FAT镜像：EFI/Data seed/trustcache与r21相同，
  ADT仅random-seed变化，参数仅r22标签与ctl=1变化，617字节，强符号及新文本存在。
- COM31（VID1209/PID316D、MRRXNUUSBDEBUG）状态OK；捕获7944原始字节，
  HELLO/PING/STATUS全部CRC有效且返回OK，session一致，seq0/1/2。
- STATUS：usb3/er0/rxo0/tx0/bp0/bo0/rej0，poll12210；日志worker active、control hook0。
- 证据 `.scratch/r22-usb-20261203-232434/`，原始raw.bin SHA256
  `ee7e8a078fa37111709acf9949ebc2349f7ef9588a0f1458471abb1d2c2ddb51`。
  刷写日志 `.scratch/r22-fastboot-flash.log` 与 `.scratch/r22-fastboot-reboot.log`。

USB枚举、内核日志发送、双向查询已验收。尚未取得r22屏幕反馈，不将r21的COPY6状态当作
r22结果，不宣称锁屏/持续显示已解决。采集包含早期内核输出但不是完整启动日志；
corecrypto全部自检通过，`vm_swap_create_file failed @ 28 secs`无具体errno，
不能仅此就归因停帧或推定Data卷满。下一步需要r22可见状态及具体用户空间错误文本。
