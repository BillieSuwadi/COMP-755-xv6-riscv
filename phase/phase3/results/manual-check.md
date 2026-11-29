# 手算与真实小样例核对

合成 fixtures 的 time/ticks 是为手算设计的数值，不是 QEMU 测量。完整字面量期望见 [expected.json](../fixtures/expected.json)，实际逐项核对见 [handchecks.csv](handchecks.csv)。

## 有等待、抢占和睡眠的手算进程

CREATE=2，READY=3；RUNNING 为 [5,8)、[12,15)、[22,26)；RUNNABLE 为 [3,5)、[8,12)、[20,22)；SLEEPING 为 [15,20)。

- setup=3−2=1。
- response=5−2=3；第一次就绪等待是 5−3=2，两者不能混淆。
- waiting=2+4+2=8。
- observed runtime=3+3+4=10。
- sleeping=20−15=5。
- turnaround=26−2=24=1+8+10+5。
- 分派 3 次、切出 3 次、调度器切换边合计 6；timer 抢占仅 1 次。

本样例 ticks 为 floor(time/10)，分别累加后 turnaround_ticks=2、waiting_ticks=1、sleeping_ticks=1、runtime_ticks=0；不能把原始 time 和 ticks 当同一单位。

## 两个重叠进程的人群

两个 worker 的观测运行时间为 6、4；就绪等待为 4、2；首次响应为 0、2。
份额 60%、40%；Jain=100/(2×52)=25/26；窗口 [2,12) 长 10，吞吐为 2/10=0.2 个/原始 time 单位。

如果只把第一个进程作为 worker，第二个作为命令/辅助进程，则 worker 份额变为 100%，但 target 份额仍是 60%。这是不同分母，不能混用。

## 真实 pilot 对照

实际 pilot 子进程 PID=10：setup=13，waiting=1451，runtime=2129，sleeping=1787995。

其分区之和为 1791588，等于 turnaround=1791588；response=409。全部为原始 CSR 计数，不是秒。对应 runtime_ticks=0，说明同 tick 的实际运行不能仅靠 tick 指标观察。

真实输入来自 [pilot.csv](inputs/pilot.csv) 与 [元数据](inputs/pilot-meta.json)。控制器没有 CREATE/EXIT，全程不计算其完整生命周期指标。
