# Phase 3 Implementation Plan

> 本会话按 executing-plans 实施；先写失败测试，再实现，最后 verification-before-completion 与 requesting-code-review。用户已授权按既定目标推进。

**Goal:** 以可信的 RR 轨迹生成可手算核对的指标与首份时间线。
**Architecture:** trace_dataset.py 严格装载/验证；metrics.py 重建状态区间；visualize.py 绘图；阶段入口批量评测与归档。
**Tech Stack:** Python 标准库、已安装 Matplotlib；采集复用 Phase 2 QEMU 工具。
**Spec:** [design.md](design.md)。

## Global Constraints

- 不改 kernel/、user/、Makefile 或 Phase 2 ABI。
- 保留用户暂存状态和项目规划文件，不提交/推送。
- 两套时间单位明确分开；溢出、失败、不完整数据必须拒绝。
- 控制器边界不计算完整生命周期；固定 worker 人群计算份额与 Jain。
- 跨算法正式比较、五次以上重复和 LLM 留给后续阶段。

## Review Focus

- 不能用 turnaround-runtime 冒充等待；setup/sleep 必须独立分区。
- 同 tick 的零时长合法，零分母不产生 NaN/Infinity。
- worker 完全遗漏、身份伪造、坏元数据不能绕过入口校验。
- 切换边数与 PID 替换、吞吐单位、公平性含义不可混淆。
- CSV/meta/来源文件与分析器有哈希，失败运行不能残留成功标记或完整指标表。

## Task 1: 失败测试与手算样例

Files: tests/test_phase3.py、phase/phase3/fixtures/。
- [x] 编写 CLI 缺少入口的失败测试，以及立即/延迟/抢占/睡眠/重叠生命周期字面量期望。
- [x] 编写错误输入、缺失生命周期、零时长和份额/切换数测试。

## Task 2: 解析与指标

Files: tools/trace_dataset.py、tools/metrics.py。
- [x] 按 Phase 2 合约重新验证并核对源配置与独立目标清单。
- [x] 重建区间、计算两种单位的指标、验证分区恒等式。
- [x] 计算明确定义的人群份额/Jain/吞吐与长等待告警。

## Task 3: 运行、绘图与评测

Files: tools/visualize.py、phase/phase3/{scripts/run.py,configs/suite.json}。
- [x] 每次独立目录与输入拷贝/哈希，输出 process_metrics、experiment_summary、intervals。
- [x] Matplotlib 时间线输出 PNG/SVG；报错数据不产生指标。
- [x] 分析已归档十份轨迹；再采集并分析一组新的真实轨迹；故意溢出拒绝。

## Task 4: 完整验证、独立审查与报告

- [x] 运行完整 unittest（含既有真实 QEMU 测试），修正重要审查问题。
- [x] 保存手算核对、RR 结果表、图表和结果解释，更新导航与验收状态。
- [x] 核对本阶段没有改动内核/用户程序，保留已知限制。

## 执行记录

- 沿用当前功能分支和工作区；不重新询问已授权的阶段范围。
- 指标口径是本阶段明确写下的实现选择，不假称用户逐项指定。

## 最终执行记录

- Task 1 complete：入口与模块缺失时先记录失败；手算 fixtures 明确期望，33 项完整测试最后通过。
- Task 2 complete：两套时间域直接区间累加，41 条手算断言、人群分母与零分母验证通过。
- Task 3 complete：归档十份 + 新采集十份真实轨迹均重新校验并计算，各输出41个完整目标、首份RR表和4张PNG/SVG时间线，溢出拒绝。
- Task 4 complete：独立审查发现并修正CSV结束标记截断、宽松EOF引号和后期绘图失败发布问题；均有先失败后通过的回归测试，复查无重要问题。报告/精选输入/哈希/手算表与图已归档。
- Ruling：不重复未受本阶段改动影响的75项完整native回归，以逐文件SHA-256核对与新QEMU采集、既有集成测试保持证据；不把历史回归说成本阶段新执行。
- Ruling：共享 trace_format.py 提取严格整文件 CSV 解析，保留 Phase2 控制台接口；指标生成暂存后发布，避免无效尾部或后期失败留下看似完整表。
- Ruling：原始 time 计数不转换秒；长等待告警与累计 Jain 有明确适用范围，不宣称饥饿或过程公平得到证明。
