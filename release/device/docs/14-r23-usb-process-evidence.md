# r23：通过现有 USB 直接排查界面停帧

## r22 实机输入

用户照片1796311880977.jpg约380秒：COPY仍6、retired6；SpringBoard/backboardd在，
lsd曾sig11，cryptexd sig6/ns18/code2，adid退出255。USB init12/err0，CDC sent8021，
QBUF accepted/replay7799、pending0、lost0，ctl1。照片说明USB已可用而显示问题仍在。
当前USB日志主要为早期内核输出；进程退出和显示状态原先只存屏幕记录，不能当作已有完整崩溃日志。

## 改动与依据

- BootDiagUsb/BootDiagQueue：128条512字节固定CPU记录队列；生产者不等待、不访问USB。
  唯一消费者为正常boot monitor，每次最多32条；部分写/回压保留剩余字节，丢记录计数可见。
- BootFaultProbe：从真实EL0异常寄存器记录PC/LR/SP/FP/ESR/FAR/x0..x7与shared-cache slide。
  异常可能被处理，因此必须与EXIT对应，不把任意FAULT等同崩溃。
- BootProgress退出事件与有限寄存器/回溯记录送USB，原有copyin不再持exit_lock。
  删除原先SIGABRT退出时最多扫描160MiB malloc区的代码，避免探针对进程退出和I/O造成额外影响。
- 新patch在proc_prepareexit读取内核已拥有的OS_REASON kcdata，使用此XNU现有
  exit_reason_get_string_desc相同schema，额外限制容器大小和条目payload长度；最多输出一条有界文本。
  依据xnu-10063.141.1 bsd/kern/kern_exit.c:1303及osfmk/kern/kcdata.h迭代接口。
- BootProcessProbe在已有try-lock采样中保存关键进程最多16线程的tid/state/block_hint/
  wait/continuation/saved PC/LR；解锁后入队，每5次capture（通常10秒）输出。
  不暂停线程或遍历远端用户栈；这些是近似保存状态，不是完整稳定backtrace。
- 每5秒输出10个进程摘要、USB/队列、显示提交/retirement与背光。
  原PreBoard槽改为cryptexd，其余目标保留。当前固件没有注册屏幕捕获provider，不靠截图定位。

本轮不改变USB板级初始化、DMA域、端点算法、显示驱动或背光；没有新增硬件常量。
启动参数仅标签r22→r23，其余相同。没有自动整机复位、禁用服务或绕过错误。

## 校验

tests/test_boot_diag.c 使用生产队列和BootDiagUsb实现，通过ASan/UBSan：
队列顺序/满载/争用/截断、部分USB写入/零空间、无NUL的有界退出说明和无说明记录。
完整XNU编译预链接通过；kern_exit.o实际导入boot_progress_exit_description。
最终FAT镜像回读验证新日志文本、强符号及删除旧heap scanner；EFI/seed/trustcache不变，
ADT仅随机seed变化，617字节启动参数仅版本标签不同。

镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-usb-evidence-r23.img`，218103808字节，
SHA256 `0d6f6d13ace6f805507d5531857753c65c43529f2ace12f5d3c5c0173f12354d`。
完整内核（payload打补丁前）SHA256 `f32a7570b6bd2812927a6fc5432f2f2af5b093d6136b74f88c21fdb75d59319d`。
实机结果待采集，不宣称显示问题已解决。
