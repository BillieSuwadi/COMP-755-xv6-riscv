# 第一轮固定示例核对

批次20261118T225119Z-3758ce93。所有数字直接取自对应trial CSV/metrics，不按结果选择轮次。

## CPU优先级

[009-cpu-1-PRIORITY](trials/009-cpu-1-PRIORITY/trace.csv)：worker PID5/6/7对应index0/1/2、priority4/16/28。EXIT分别为sequence56/71/88，符合4→16→28；PID4是命令进程，不纳入worker均值。

PID7从sequence42的WAKE到sequence74的RUN，RUNNABLE区间3,639,527→13,963,622，差10,324,095原始CSR计数、10ticks。此区间包含gate唤醒，不称纯I/O响应。

## 有限压力

[006-pressure-1-PRIORITY](trials/006-pressure-1-PRIORITY/trace.csv)：PID5 priority0、PID6 priority31。sequence40在time4,144,779对PID5记录TIMER PREEMPT；sequence41在time4,145,169再次RUN同一PID5。PID6此时已是RUNNABLE，说明timer抢占不保证切给低者。

PID6的最长连续就绪等待是sequence37→70、time3,756,441→16,252,485，差12,496,044计数、13ticks，最终在sequence96退出。有限任务最终完成不能证明持续高优先级负载下不存在饥饿。

## 混合与同级

[008-mixed-1-PRIORITY](trials/008-mixed-1-PRIORITY/workers.json)：PID5/6优先级4，角色cpu/sleep；PID7/8优先级24，角色cpu/sleep。PID8在sequence49→120的就绪等待为12,136,945计数。对应[时间线](mixed-PRIORITY-timeline.png)的长橙色段直观显示推迟。

[002-equal-1-PRIORITY](trials/002-equal-1-PRIORITY/rules.json)：同级循环检查15次，timer PREEMPT15次，priority违规0。全60次规则与身份重算见[audit.json](audit.json)。

复算命令（不启动QEMU，不改写采集文件；仅更新audit.json）：

```sh
python3 phase/phase5/results/post-capture-audit.py "$PWD" phase/phase5/results
```

源包中的源码与哈希在采集前冻结；本核对文档、审计脚本与报告是采集后产物，由artifact-sha256.json另行覆盖。
