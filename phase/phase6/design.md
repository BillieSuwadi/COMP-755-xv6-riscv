# Phase 6 Experimental Design

Use the Phase 5 single-CPU batch verified by recalculation. The script checks the archive hashes and run ledger and generates a JSON summary with units, sample sizes, and locations in source files. It retains means, measures of variability, observations by priority, and a pressure timeline with trace references.

One prompt contains four questions. Record DeepSeek's actual answer and check evidence IDs, numerical values, and task coverage with the script. Then review the prose and the scope of causal claims by hand. Save the request, raw response, and check results. The overall judgment draws on both manual review and structured checks.

The summary uses schema version 1. The top-level `context` records CPU count, scenario configuration, run counts, methods, and limits of interpretation. `thresholds` stores thresholds in raw counts. `facts` indexes individual evidence values by stable ID and includes the fields `value`, `unit`, `source`, and `scope`. Statistics across runs also include `n_runs`. `input_sha256` records every Phase 5 input read by the script.

| Question | Manual acceptance criteria |
| --- | --- |
| tradeoff | Identify the decrease in mean wait and turnaround alongside longer tail waits in the CPU scenario, and the decrease in wait without a turnaround improvement in the mixed scenario. Explain how averages can hide costs for individual tasks. |
| timeline | Explain the preemption and redispatch of the same high-priority PID at sequence 40→41. Describe how the low-priority PID waits after becoming ready and eventually exits. |
| limits | Distinguish cumulative shares from fairness during execution, finite delays from indefinite starvation, and startup response from WAKE delay, which covers several kinds of waits. |
| experiment | Propose a controlled comparison of scheduling policies. Explain how to measure low-priority waits and costs to high-priority tasks, and identify a result that could overturn the expected outcome. |

Flag any response that uses numbers at odds with the source, confuses units, or presents speculation as a measurement. Passing the structured checks still requires manual assessment.

The user chose local Ollama. By default, the script uses the Python standard library to generate the report and prompt offline. An explicit model option calls only the local loopback interface and records model identity and parameters. Each batch makes one model request. If the connection or model fails, the offline outputs and failure status are retained for reproduction. The two comprehensive prompts were each evaluated once. After errors in the comprehensive questions, a separate pressure-trace retest focused on one question and set its own output scope and minimum citation count. Evaluating model stability requires separate repeated trials.
