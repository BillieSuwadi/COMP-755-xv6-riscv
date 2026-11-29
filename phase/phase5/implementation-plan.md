# Phase 5 Implementation Plan

> 使用 writing-plans、executing-plans、TDD、verification-before-completion 与 requesting-code-review；用户已授权按既定目标推进。

**Goal:** 串行、顺序平衡、可复验的RR/Priority重复实验与变异分析。
**Architecture:** experiment_stats.py负责顺序/分组统计，host_observer.py负责可见干扰抽样与独占，阶段runner复用Phase4验证与Phase3指标，采集结束后绘图/发布。
**Tech Stack:** Python标准库、已安装Matplotlib、原有xv6工具链/QEMU。
**Spec:** [design.md](design.md)。

## Global Constraints
- Native与Phase4最终源码哈希一致；不更改用户文件/暂存区，不提交推送。
- CPUS1、默认6次共60；正式至少5；固定种子、配对相邻、每场景策略先后平衡。
- 先测试/编译/API/rehearsal，再测量；不并行QEMU、不自动补跑失败、不按结果剔除样本。
- 使用原始CSR/tick单位；启动response和观察WAKE延迟明确分开；独立样本是运行，不是worker/事件。

## Review Focus
- 配对、样本数、ddof=1、缺失值和零分母不能误处理。
- 每次重置同一初始磁盘、显式策略，原始输出与源码/工具哈希齐全。
- 阈值/统计/绘图发生在测量后，不在观察性能后改变采集协议。
- 锁/可见QEMU/监控范围正确，失败/未开始账本保留，失败批次不发布汇总。
- 不将Jain、短样本均值、有限等待、包含初始化的响应作超范围结论。

## Task 1: 方法与失败测试
- [x] 写种子顺序/先后平衡、字面量统计/配对差值、wake配对、坏数据与smoke端到端失败测试。

## Task 2: 工具与采集入口
- [x] 顺序/统计模块、host监控/独占模块。
- [x] 冻结与验证Phase4源码，构建两镜像、API/rehearsal，串行测量并存失败账本。

## Task 3: 后处理与正式实验
- [x] 按运行聚合、配对差值、按优先级/角色表；发布前完成全部绘图。
- [x] 全套测试在正式采集前结束；默认60次正式测量和源码/镜像/监控检查。

## Task 4: 独立审查与报告
- [x] 审查/修正重要问题、纯分析复算，不与正式采集并行运行QEMU。
- [x] 逐次值、离散程度、时间线、取舍与限制，归档源包和报告，更新导航。

## 执行记录
- 默认6次的选择使每场景先后严格3/3平衡；不改变Phase4五个负载。
- 保留当前未提交状态，以源包/哈希冻结实验版本，不自动创建提交。
- RED：初始7测试因模块/入口缺失失败；实现后7/7通过。新增失败路径测试先确认collect_trials缺失，拆出串行循环后再次验证。
- 接口检查：顺序条目以case/repetition配对，汇总以一次运行为单位；WORKER报告提供index/priority/role，trace独立校验PID/优先级，后处理复用Phase3指标。
- 独立审查：5项Important、0项Critical。全部用6个新增回归先复现失败，再在一次修正中处理：锁覆盖preflight并继承FD、工具/测试失败前已有完整not_started账本、deferred检查回写单次失败且继续核对其他单次、startup host身份核对、源包补齐上游阶段测试输入。6/6回归已通过；随后重跑全套与正式矩阵。
- Final: minor (deferred): 监控只检测qemu-system-riscv64，不检测riscv32；本项目guest是RV64，文档明确范围。
- Final: Ruling: 审查时正式结果/报告尚未完成 — 作者在最终采集后逐份核对原始输出与全部表格/哈希 — 若核对遗漏会影响结论可信度，保留逐次证据供复查。
- 首批20261118T224333Z-5c590984：60/60有效，作为修正前历史保留；最终报告使用修正后新批次，不将两个版本混成12次样本。
- 最终批次20261118T225119Z-3758ce93：preflight 56/56；正式60/60、10027事件、180worker/240目标、dropped0；全部单次初始磁盘一致、源码未变、2160抽样未发现外部可见RV64 QEMU。
- Final: fixed 5项Important — 对应6个ReviewRegressionTests均RED→GREEN，最终全套56/56；已完成一次修正，不进行重复review委派。
- 作者最终核对：全部原始输出/CSV/meta/身份/规则/metrics一致；独立重算n=6统计与配对差值一致；10条第一轮时间线、4幅重复分布图（各PNG/SVG）；核对源包全部文件SHA-256。结果归档results并更新阶段导航，不改动用户暂存区。
