# Phase 1：可重复的原版调度负载

目标：在未改动的 xv6 调度器上建立三类参数明确、可重复运行的负载，为后续调度记录和算法对比提供输入。

本页保留 Phase 1 的配置和验收结果。后续已增加可关闭的记录钩子，RR 选择规则仍保留；最新调度轨迹与验证见 [Phase 2](../phase2/README.md)。

Phase4 又增加了可选优先级向量、worker index/priority 输出和配置完成 ACK 屏障；旧 argc6 用法仍有效。当前本入口显式固定 RR；两策略对照请用 [Phase4](../phase4/README.md)，不把历史结果当作新代码结果。

## 任务与验收

- [x] 持续计算：多个进程执行固定数量的计算，不主动休眠。
- [x] 休眠型：每轮计算后休眠指定 tick；这里模拟等待行为，不代表真实磁盘 I/O。
- [x] 混合型：偶数编号 worker 计算，奇数编号 worker 计算与休眠交替。
- [x] 管道开始屏障：父进程创建全部 worker 后统一发放启动令牌。
- [x] 检查参数、创建/通信/退出错误；子进程失败时拒绝成功结果。
- [x] 各 worker 测量区间中不打印；父进程收齐并等待结束后统一输出。
- [x] 配置化运行与重复实验，保存源码校验和及完整控制台。
- [x] 编写真实 QEMU 集成测试，检查重复次数、角色、计算校验值和最低休眠时间。
- [x] 默认三类负载各运行三次，并完成完整上游 usertests 回归（实际结果见 report）。

验收要求：所有预期 worker 完成，退出检查通过，固定工作量得到一致校验值；休眠型耗时不少于请求休眠 tick 总量；脚本能够保留失败证据。先验收上述行为，不要求某一种模式“性能更好”。

## 源码与参数

- xv6 程序：[user/schedbench.c](../../user/schedbench.c)。
- 构建：根 Makefile 的 UPROGS 增加 `_schedbench`；内核不变。
- 宿主运行入口：[scripts/run.py](scripts/run.py)。
- 默认配置：[configs/suite.json](configs/suite.json)。

在 xv6 shell 内：

```text
schedbench MODE WORKERS ROUNDS WORK SLEEP_TICKS
schedbench cpu 3 100 2000000 0
schedbench sleep 3 10 200000 2
schedbench mixed 4 20 10000000 2
```

| 参数 | 含义和范围 |
| --- | --- |
| MODE | cpu、sleep 或 mixed |
| WORKERS | 1–8；mixed 至少 2 个 |
| ROUNDS | 1–1000，每个 worker 的轮数 |
| WORK | 1–10000000，每轮计算迭代次数 |
| SLEEP_TICKS | 0–100；cpu 必须为 0，sleep/mixed 必须大于 0 |

计算采用固定种子的 unsigned 递推，每个 worker 做 `ROUNDS × WORK` 次迭代；volatile 防止计算被消除。checksum 用于核对固定计算完成，不是性能分数。大参数可能运行很久；宿主默认每条负载超时 120 秒，可通过 `--timeout` 调整。

开始屏障保证全部进程创建完毕后才能开始工作，**不保证它们在同一 tick 真正运行**，启动令牌按管道读取，由原版调度器安排。

## 从 Ubuntu 运行

```sh
# 默认 CPUS=1，三类负载各重复三次
python3 phase/phase1/scripts/run.py

# 同时验证 xv6 端非法参数被拒绝
python3 phase/phase1/scripts/run.py --verify-inputs

# 再运行同一源码快照的完整上游 usertests
python3 phase/phase1/scripts/run.py --verify-inputs --upstream-tests

# 指定自己的 JSON 配置
python3 phase/phase1/scripts/run.py --config phase/phase1/configs/suite.json --timeout 180
```

宿主配置限定 CPUS=1。每次重复重启 QEMU；磁盘从本次构建的镜像启动，负载不写文件。源码复制与构建只进行一次；当前工作区的镜像不变。若用户自行修改内核，脚本不会自动证明它仍是原版 RR，必须结合源码清单及基线 diff 核对。

## 如何读结果

- `runs/<运行编号>/metadata.json`：配置、源码与运行脚本校验和、Git 状态、工具版本、总状态和失败原因。
- `console.log`：所有启动、命令、worker 行、成功/错误标记的原始记录。
- `summary.csv`：每个负载每次重复的整体 elapsed_ticks。
- `workers.csv`：每个 worker 的角色、耗时和计算校验值。
- `build.log`：构建输出；启用回归时另有 `usertests.log`。
- [report.md](report.md)、`results/`：整理后的验收结论与精选 CSV。

`elapsed_ticks` 是墙钟经过时间：worker 从拿到令牌后读取 uptime，到完成计算/休眠后再次读取 uptime；整体耗时从父进程发放令牌前，到收集结果并等待全部 worker 退出后计算。因此包含排队、休眠、系统调用等时间，不是纯 CPU 执行时间，也不含 fork 创建阶段。

当前没有 tracing，不能据此精确计算首次响应、就绪等待、切换次数或公平性。默认参数仅建立负载，CPU/休眠/混合之间工作量不同，不能直接用总耗时排名算法优劣。ticks 保留原单位，短任务可能为 0 tick；不据单次结果作统计结论。Phase 5 才按相同负载、相同记录方式比较算法，并增加重复次数。
