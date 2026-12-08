# MRR-W29 电源、充电与休眠适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\current-latest-otg10-20261125.md`、`docs\power-suspend-serial-fix-20261126.md`、`docs\INDEX.md`；设备树 `sm8250-huawei-mrr-w29-common.dtsi` 第 316、459、961–968 行；gts7xlwifi README。

## 1. 硬件事实

| 项 | 值 |
| --- | --- |
| PMIC | **PM8150 + PM8150B + PM8150L** |
| 充电 | PM8150B charger |
| 电量计 | `pm8150b_fg`（qcom-battery） |
| 电池 | 本机电池，容量/曲线以设备为准 |
| 按键 | 音量键 PM8150 GPIO6；电源键在 PMIC/SoC |
| Linux 休眠 | **只有 s2idle**；deep sleep 未验证；当前镜像还特意 mask 了 suspend |
| Linux 充电 | 可用，但 OTG/充电切换有过问题（`otg10` 文档） |

## 2. 为什么电源是“最不该低估”的子系统

- iPadOS 的锁屏/待机依赖休眠；如果 suspend 不工作，设备会一直耗电/发热。
- XNU 的电源管理不是“注册一个 charger 驱动”就完事：要处理 PMIC 中断、wake source、电源域、CPU idle、GPU/ADSP 电源投票、热节流。
- MRR 在 Linux 上都没有验证 deep sleep，**没有“已知可工作的参考”**；这是与显示/触摸最大的区别。

## 3. gts7xlwifi 能提供什么

gts 用 **MAX77705**（三星 Tab S7+ 的充电/电量计），已经实现 suspend/resume、电池/充电。可参考的是：

- IOKit 电源驱动组织（`IOService` 的 `setPowerState`）；
- 电池/充电状态发布到用户空间；
- 休眠/唤醒的调用顺序；
- 充电器中断处理。

**不能参考的是寄存器/PMIC 型号**：MRR 是 PM8150B，寄存器/电源路径完全不同。

## 4. XNU 侧工作拆解

| 工作 | 难度 | 说明 |
| --- | --- | --- |
| PMIC I2C/SPMI | 高 | PM8150 系列通过 SPMI，不是普通 I2C；XNU 需要 SPMI 控制器驱动 |
| Charger | 高 | PM8150B charger 寄存器、CC/CV、OTG、温控 |
| Fuel gauge | 高 | qcom-battery 算法/曲线；没有厂商文档 |
| 电源键/中断 | 中 | PMIC GPIO/IRQ，唤醒源 |
| Suspend/Resume | **高** | CPU idle、GIC wake、电源域、GPU/ADSP 投票；Linux 都没有 deep sleep |
| 热管理 | 中高 | TSENS 25 个传感器；XNU 热节流策略 |
| 充电安全 | 高 | 过压/过流/温度保护；不能只写“能充” |

## 5. 分阶段验收

| 阶段 | 目标 | 判据 |
| --- | --- | --- |
| P0 | 电源键可用 | 能关机/重启；不会卡死 |
| P1 | 电池信息 | XNU 能读到电压/电流/电量 |
| P2 | 充电 | 插电显示充电，电流/电压合理 |
| P3 | s2idle | 息屏后功耗下降，按键能唤醒 |
| P4 | deep sleep | 真正 suspend，唤醒后 Wi-Fi/触摸/显示恢复 |
| P5 | 热/安全 | 长时间充电/大负载不失控 |

## 6. 主要风险

1. **deep sleep 无先例**：Linux 只到 s2idle；XNU 的 suspend 可能直接挂死，需要串口/电源测量。
2. **SPMI 驱动缺失**：XNU 没有现成 PM8150 SPMI 栈；这是比 charger 更底层的工作。
3. **电池安全**：错误的充电参数可能损坏电池；第一版必须保守限流。
4. **唤醒源**：触摸/电源键/Wi-Fi 都可能唤醒；GIC wake 配置错会“睡了不醒”。
5. **热**：Adreno/ADSP 负载下热节流；没有厂商表只能保守。

## 7. 结论

电源是 MRR 最难、也最容易被低估的子系统。**它不适合放在第一阶段**；但必须在路线图里明确：如果 deep sleep 做不出来，“日常可用”就不成立。建议先做“电源键 + 电池信息 + 保守充电”，suspend 留到 GPU/音频之后。
