# Phase 6 Offline Interpretation

Values are in millions of raw CSR counts. Each scenario has six runs per policy.

In the CPU scenario, mean wait fell from 10.172031 with RR to 5.160962 with static priority, while the across-run mean of the longest continuous ready wait increased from 2.00508 to 10.314487. Mean waits can improve while tail waits grow.

In the pressure scenario, the longest ready wait at priority 31 increased from 1.002596 to 12.403178. In the first-round trace, the high-priority task was preempted at sequence 40 and dispatched again at sequence 41. The low-priority task eventually exited at sequence 96. These finite runs illustrate starvation risk.

Compare static priority with priority aging under the same single-CPU setting (`CPUS=1`), workload, and measurement protocol. Specify in advance that the comparison will measure the longest continuous wait for low-priority tasks and turnaround for high-priority tasks. If low-priority waits do not decrease, the experiment supplies no evidence that aging mitigates tail waits in this case.
