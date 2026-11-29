# Phase 4：优先级调度

目标：保留 RR，实现有明确规则的静态 Priority，用相同负载、优先级向量和记录口径进行初步对照。规则见 [design.md](design.md)，实际验收结果见 [report.md](report.md)。

## 任务清单

- [x] 默认值、范围、方向、继承、exec、同级轮转、抢占、生效时机和无 aging 明确写下。
- [x] RR/PRIORITY 构建开关及实际内核切换验证，默认保留 RR。
- [x] 自身 set/getpriority 与策略查询，接口和边界测试。
- [x] trace schema 2 记录实际策略/优先级及变化事件，继续读取旧 schema 1。
- [x] worker 完成配置后再统一启动，校验配置、报告值与内核轨迹一致。
- [x] CPU、休眠、混合、同级轮转、有限压力五场景，两策略各三次。
- [x] 完整轨迹、最高优先级选择、同级轮转、timer 与长等待证据。
- [x] 两策略的完整 usertests，Priority 开启记录的额外功能回归。
- [x] 全部宿主测试、独立审查、结果表、时间线和报告。

## 调度规则

| 规则 | 本版行为 |
| --- | --- |
| 优先级 | 0–31，小值优先，默认16 |
| 设置范围 | 只能修改自己；非法值 -1 且不改变原值 |
| fork / exec | fork 继承父进程当时值；exec 保留；父进程后续修改不追溯到已有子进程 |
| Priority 选择 | 每次选择最小优先级的 RUNNABLE 进程 |
| 同级 | 进程表循环游标轮转 |
| 抢占 | 现有 timer 抢占保留；唤醒/新建/修改优先级在下一次调度点生效，不额外立即 yield |
| RR | 原版扫描分支保留，不按优先级排序 |
| aging | 未实现；持续高优先级就绪可能使低优先级长期等待 |
| 范围 | 正式验收 CPUS=1；不声称 SMP 严格顺序已验证 |

在 C 用户程序中调用 `setpriority(int)`（返回旧值）、`getpriority()` 和 `schedpolicy()`。策略代码为 RR=0、PRIORITY=1，定义在 `kernel/sched.h`。

## 如何运行

仓库根目录：

```sh
# 五场景、各三次、两策略；包含接口/构建切换/规则验证及指标和图
python3 phase/phase4/scripts/run.py

# 再执行 RR/Priority 各完整 usertests，以及 Priority 开启 tracing 的 usertests
python3 phase/phase4/scripts/run.py --upstream-tests

# 全部宿主测试（含真实 QEMU、继承环境变量的策略误标防护）
python3 -m unittest discover -s tests -v
```

每次运行在临时源码副本中构建，两个策略从同一份冻结源码复制，镜像独立；每个负载重启 QEMU。可用 `--config PATH`、`--output-root PATH`。默认配置见 [configs/suite.json](configs/suite.json)。

手工运行：

```sh
make CPUS=1 SCHED_POLICY=RR qemu
make CPUS=1 SCHED_POLICY=PRIORITY qemu
```

在 xv6 shell 中：

```text
schedtest
tracebench 8192 schedbench cpu 3 100 2000000 0 4,16,28
```

`.sched-policy` 记录当前构建选择；改变参数会重编译 proc.o，脚本实际测试 RR→PRIORITY→RR。启动和上游驱动都显式传入策略。Phase 1/2 专用入口现在显式固定 RR，即使外部环境为 PRIORITY 也不会误标。

## 相同负载与配置屏障

`schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS [p0,p1,...]`。省略向量默认全部16；向量必须覆盖所有 worker，取值0–31。新增 ready ACK 保证全部 worker 设置完成才发启动令牌；父进程收集后统一打印 index/priority/校验值。

**首次 RUN 通常在 worker 设置自己优先级之前发生。** 因此出生到首次 RUN 的 response 仍是完整生命周期指标，不能称为“配置优先级后响应”。比较主要结合事件决策、完成时间、就绪等待和最长等待；固定生命周期仍含配置/启动开销。

| 场景 | 配置 |
| --- | --- |
| equal | 3 CPU worker，优先级16/16/16，验证同级轮转 |
| cpu | 3 CPU worker，优先级4/16/28，固定同量计算 |
| sleep | 3 计算/休眠 worker，优先级4/16/28 |
| mixed | CPU/休眠/CPU/休眠，优先级4/4/24/24 |
| pressure | 2 CPU worker，优先级0/31，有限较长计算，展示低优先级推迟 |

RR 也应用同一优先级向量，但其选择不按该字段排序；这使两种策略的设置调用、屏障和事件开销保持相同口径。不是将旧 Phase3 的未配置负载直接拿来和新 Priority 比较。

## 数据与规则证据

每次 `runs/<编号>/`：

- `metadata.json`、`config.json`：源码、工具版本、构建命令、状态与配置。
- `comparison.csv`：每策略/场景/重复的 worker 指标与规则计数。
- `process_metrics.csv`：每个完整目标的指标和实际分配优先级。
- `RR/`、`PRIORITY/`：构建、API、原始输出、CSV、meta、完整性、配置一致性、规则与指标 JSON、首轮 PNG/SVG。
- `*-priorities.json`：独立报告优先级与 trace CREATE→PRIORITY→EXIT 的一致性证明。
- `*-rules.json`：观察范围内每次选择的检查、同级轮转、RR 忽略优先级的证据、timer 和同 PID 重选计数。
- 选择回归时保存对应 usertests 日志；开启 tracing 的海量回归轨迹可能溢出，单独标不可用于指标。

最高优先级检查针对完整被观察集合，不宣称借此观察了整机所有后台进程；本实验使用独立启动的受控 QEMU。轮转检查只用于受控 equal 场景，按 worker 创建 index 对应的进程表顺序核对。所有正常实验必须 dropped=0。

读取结果先检查 metadata.status=passed。失败会保留原始证据，不会生成一份成功的完整比较表。精选结果在 `results/`，新 run 不自动覆盖它。

## 如何解读比较

沿用 Phase3 单位与指标：time 是硬件 CSR 原始计数、ticks 是 uptime，不混用、不自动叫秒；观测运行包含用户态/内核态与记录误差；控制器是截断边界不计算完整指标。worker 份额/Jain 不是整机利用率，也不能证明全程公平。

长等待告警阈值默认2,000,000原始计数。有限压力只能显示低优先级延后和长等待，不证明无限饥饿。平均等待下降，也可能伴随最低优先级最长等待上升；告警人数减少不能替代尾部等待检查。

本阶段每组3次是功能与初步比较，采集期间存在宿主并行验证，不作统计显著性或普遍性能优越性结论；Phase5 再按方法增加重复、控制背景负载并报告变化范围。Phase0 单 CPU crash 限制继续保留。

返回[阶段总览](../README.md)。
