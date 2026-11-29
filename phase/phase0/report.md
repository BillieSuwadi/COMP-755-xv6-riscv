# Phase 0：环境与原版 xv6 基线验证

[任务与复验入口](README.md) · [阶段总览](../README.md)

以下是首次运行的历史记录。五份原始日志现已归档到 [runs/initial-baseline/](runs/initial-baseline/metadata.json)，并记录 SHA-256；历史缺失的精确起止时间不补造。

验证日期：2026-11-16（America/New_York）。本次仅执行交接文档 Phase 0。

## 环境与源码

- Ubuntu 26.04.1 LTS (Resolute Raccoon)，x86_64。
- `uname -a`：`Linux UR2080374L1V28SNXHG 7.0.0-38-generic #38-Ubuntu SMP PREEMPT_DYNAMIC Fri Sep 4 09:10:14 UTC 2026 x86_64 GNU/Linux`。
- 仓库目录：`/home/biolab_374/CLionProjects/COMP-755-xv6-riscv`，归当前用户 `biolab_374` 所有。
- 原版提交：`fa2ddcb7ca87a77af579380a6eafd5aff163b44f`。
- 首次检查时分支为 `riscv`，跟踪文件无修改，只有未跟踪的 `.idea/`；该目录已保留。
- 已通过 `git ls-remote https://github.com/mit-pdos/xv6-riscv.git refs/heads/riscv` 核对，返回上述同一提交，无需重复 clone。
- `origin`：`https://github.com/BillieSuwadi/COMP-755-xv6-riscv.git`（保留）。
- `upstream`：`https://github.com/mit-pdos/xv6-riscv.git`（本次补充）。
- 基线分支：`project/baseline`；注释标签：`baseline-xv6-verified`，指向上述原版提交。
- 未修改 `kernel/`、`user/`、Makefile 或上游测试脚本。未安装 Conda/分析器/LLM 依赖，未实现 tracing 或新调度算法。

## 工具版本

| 命令 | 已验证版本 |
| --- | --- |
| `git --version` | 2.53.0 |
| `make --version` | GNU Make 4.4.1 |
| `gcc --version` | Ubuntu 15.2.0-16ubuntu1, 15.2.0 |
| `riscv64-unknown-elf-gcc --version` | (14.2.0+19) 14.2.0 |
| `riscv64-unknown-elf-ld --version` | (2.45.50.20251209-1ubuntu1+7build1) 2.45.50.20251209 |
| `qemu-system-riscv64 --version` | 10.2.1 (Debian 1:10.2.1+ds-1ubuntu3.3) |
| `gdb-multiarch --version` | Ubuntu 17.1-2ubuntu1, 17.1 |

Python 3.14.3、Perl 5.40.1、bc 1.07.1 已有。首次检查缺少交叉工具链、QEMU 和 GDB，用户随后在本机终端完成安装；未对 Git、项目文件或 Conda 使用 sudo。

安装命令：

```sh
sudo apt-get update
sudo apt-get install -y build-essential gcc-riscv64-unknown-elf \
  binutils-riscv64-unknown-elf qemu-system-riscv gdb-multiarch bc
```

## 构建与启动证据

```sh
make clean
make
make fs.img
make CPUS=1 qemu
```

干净构建及镜像构建退出码均为 0。默认 `make` 目标构建内核，额外的 `make fs.img` 构建用户程序和镜像。
链接器分别针对 `kernel/kernel`、`user/_forktest` 报告 LOAD 段有 RWX 权限的 warning；没有编译错误，未为消除警告修改上游源码。

实际 QEMU 命令包括 `-machine virt -bios none -m 128M -smp 1 -nographic`，启动输出：

```text
xv6 kernel is booting
init: starting sh
$ forktest
fork test
fork test OK
$
```

使用 Ctrl-A、x 正常退出 QEMU。

## 上游测试证据

| 命令 | 结果 |
| --- | --- |
| xv6 shell 中的 `forktest`，CPUS=1 | `fork test OK` |
| `CPUS=1 python3 test-xv6.py usertests` | 退出码 0；75 个测试，包含慢速测试；`ALL TESTS PASSED` |
| `CPUS=1 python3 test-xv6.py crash` | 退出码 1；日志恢复触发未命中，20 次尝试后 `FAIL`；后续孤儿测试未执行 |
| `CPUS=3 python3 test-xv6.py crash` | 退出码 0；日志恢复及两项孤儿文件恢复均 `OK` |
| CPUS=1 单独运行 forphan、dorphan（命令见下） | 退出码 0；两项孤儿文件恢复均 `OK` |

单 CPU 孤儿测试的实际命令：

```sh
CPUS=1 python3 test-xv6.py '^test_(forphan|dorphan)$'
```

完整 usertests 的末尾输出：

```text
test bigdir: OK
test manywrites: OK
test badwrite: OK
test execout: OK
test diskfull: balloc: out of blocks
test outofinodes: ialloc: no inodes
ALL TESTS PASSED
```

非法地址、磁盘用尽和 inode 用尽测试会主动触发内核诊断；测试驱动最终检查结果为通过。

单 CPU 日志恢复失败的已知限制：上游 `crash_log()` 在发送 `logstress` 后固定等待两秒再强制终止 QEMU；`test_log()` 要求随后启动时观察到 `^recovering`，最多尝试 20 次。本次 CPUS=1 没有命中该条件。相同源码在上游默认 CPUS=3 下第 4 次尝试观察到日志恢复，整个 crash 套件通过。该对照说明测试触发对配置/时序敏感，但尚未证明单 CPU 未触发的具体原因；不能将 CPUS=3 通过表述为 CPUS=1 crash 通过。未修改测试等待时间、内核或调度器。

原始运行日志位于本机临时目录（不会随 Git clone 保留）：

- `/tmp/xv6-phase0-build.log`
- `/tmp/xv6-phase0-usertests.log`
- `/tmp/xv6-phase0-crash.log`
- `/tmp/xv6-phase0-crash-cpus3.log`
- `/tmp/xv6-phase0-orphans-cpus1.log`

基线具备干净构建、单 CPU 启动和完整 usertests 通过的证据；上游 CI 默认 CPU 配置的 crash 套件也通过。单 CPU crash 日志触发限制如上，尚未关闭。后续实现应从基线另建功能分支；本次停在 Phase 0。


## 目录整理后的复验

运行编号：`20261116T232437Z-7c56e986`。执行 `python3 phase/phase0/scripts/run.py --suite usertests`，从原版标签导出源码，临时构建，CPUS=1 启动、forktest 及完整 75 项 usertests 均通过，脚本退出码 0。

精选证据：[元数据与源码清单](results/verification.json)、[启动与 forktest](results/console.log)、[完整 usertests](results/usertests.log)。本轮未选择 crash，历史单 CPU crash 限制仍未关闭。

最终宿主脚本修正后再次运行默认 smoke，运行编号 `20261116T233014Z-c7da3b4a`，退出码 0；[最终 smoke 元数据](results/smoke-metadata.json)。
