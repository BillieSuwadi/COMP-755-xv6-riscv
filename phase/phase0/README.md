# Phase 0：环境与原版基线

目标：确认官方原版 xv6 可以构建、启动和执行上游测试，保存后续判断回归问题所需的证据。

## 任务与状态

- [x] 记录 Ubuntu、工具版本、仓库来源和权限。
- [x] 固定官方原版提交和 `baseline-xv6-verified` 标签。
- [x] 干净构建，CPUS=1 启动，执行 forktest 和完整 usertests。
- [x] 将首次验证的五份日志从 `/tmp` 归档，保存校验和及历史结果。
- [x] 提供可重复执行的基线验证入口，失败时返回非零。
- [ ] 进一步定位单 CPU 日志 crash 测试未触发恢复的具体原因。

验收状态：核心验证通过，带有已知 crash 测试限制。不得表述为所有配置、所有测试全部通过。

## 如何运行

从仓库根目录执行，默认 CPU 数量为 1：

```sh
# 工具检查、make clean、make、make fs.img、启动和 forktest
python3 phase/phase0/scripts/run.py

# 以上步骤 + 完整 usertests（含慢速测试）
python3 phase/phase0/scripts/run.py --suite usertests

# 完整上游验证；单 CPU crash 可能重现已知失败
python3 phase/phase0/scripts/run.py --suite all --cpus 1

# 与上游默认 CPU 配置对照
python3 phase/phase0/scripts/run.py --suite crash --cpus 3
```

脚本核对基线标签指向记录中的官方提交，随后通过 `git archive` 导出该源码，在临时目录构建，**不会把新增 schedbench 当成原版基线的一部分**。不会安装软件、创建标签、改动 Git 暂存区或推送远程。

运行需要 Git、Make、宿主 GCC、RISC-V GCC/binutils、QEMU、GDB、Perl 和 bc。测试通常需要几分钟；单个上游测试驱动最多等待 900 秒，并保留驱动自身更短的超时。返回码 0 为选定套件通过，1 为失败；all 会尝试执行两类上游测试并汇总失败。

## 产物和问题排查

- [report.md](report.md)：首次验证的完整报告和后续复验入口。
- [runs/initial-baseline/metadata.json](runs/initial-baseline/metadata.json)：历史日志来源、校验和、已知退出码；不是一次新运行。
- 每次 `runs/<运行编号>/`：`metadata.json`、`os-release.txt`、构建日志、`console.log` 和选定的上游测试日志。
- `results/verification.json`：本次整理时实际执行的复验结果索引。

对 crash 问题下一步应先采集断电前和重启后的完整控制台，确认负载执行情况及恢复触发条件；在原版上做有记录的单 CPU/多 CPU 对照。不得通过忽略失败、仅延长超时或修改内核来把基线标成通过。本入口保持上游测试脚本原样，尚未实现额外 crash 诊断采集。
