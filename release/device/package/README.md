# package/

板级 C/C++ 的落点（构建树里表现为 `kits/<board.kit>`）。本板首批 bring-up 需要的东西多数来自共享组件
（ArmDTPlatform / ArmCpu / ShengUfs / GopFramebuffer），这里只放板级独有的一层。

## 已放入：RT8555 双引擎背光（2026-11-30 真机复核）

- `MrrRt8555Backlight.cpp`：两颗 RT8555，`i2c-11`/0x31/GPIO10 + `i2c-2`/0x31/GPIO154，10 位亮度 0..910；
  从 dby `AppleARMBacklight.cpp`（LP8556）改写，保留 GENI I2C 状态机、淡入、`AppleARMBacklight` impersonation，
  新增 11 写初始化（`0x08=0x70`）、`0x04/0x05` 10 位；两个 GENI 引擎各自 init/读/写，目标亮度同时下发两路；
  去掉单引擎共享中断，改为 1 ms 轮询两路。
- `BacklightProbe.cpp`：入口 `sheng_backlight_probe`（`LegacyDisplayProbe.cpp` 调用）；boot arg `mrr-bl=1`。
  静态初始化符号是 `__GLOBAL__sub_I_MrrRt8555Backlight.cpp`。
- `GeniI2c.c` / `GeniI2c.h`：GENI I2C 引擎。**必须和上面两个文件一起编进 board kit**，否则链接会缺 `geni_i2c_*`。

构建时注意：

1. `MrrRt8555Backlight.cpp`、`BacklightProbe.cpp`、`GeniI2c.c` 三个一起进 board kit；`GeniI2c.h` 加进 include 路径。
2. `BacklightProbe.cpp` 里的 `__GLOBAL__sub_I_...` 是按文件名推的；若链接报未定义，按实际编译产物的符号名改 asm 标签。
3. 不加 `mrr-bl=1` 不会启动服务，屏幕保持 ABL 交棒时的亮度；`mrr-bl-control=0` 用于只发布、不冒充 `AppleARMBacklight` 的排查。
4. GPIO10/GPIO154 现在由 XNU 自己映射 TLMM 并驱动为高：GPIO10=NORTH `0x0F910000`，GPIO154=WEST `0x0F19A000`；先写 IO bit1，再写 CFG（mux=GPIO、OE=1），读回校验。`mrr-bl-pads=0` 可关闭这段、回到 ABL 状态，用于排查。
5. 真机已确认：两路都只有 0x31，`0x04/0x05` 均为 `0xd2/0x00`（210），sysfs `max_brightness=910`。XNU 侧尚未编译、未刷机。

详细纠错记录见 `docs/11-背光-RT8555-纠错.md`。

## 后续顺序

1. `ButtonProbe.cpp`（按键）
2. `MrrGt7382Touch.cpp`（新写，Goodix；不要直接拷 `NvtTouchCore.c`，协议不同）
3. `BatteryProbe.cpp`（只读电量/充电）
4. `MrrSmartPA.cpp`（先确认真机 BOM 是 AW88261 还是 AW88262/其它）
5. `BootProgress*.c` / `LegacyDisplayProbe.cpp`（legacy 显示后端，从 dby 原样拷）
