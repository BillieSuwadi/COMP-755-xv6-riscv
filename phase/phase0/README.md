# Phase 0: Environment and Upstream Baseline

Confirm that unmodified upstream xv6 builds, boots, and runs its upstream tests. Preserve the evidence needed to identify regressions in later phases.

## Tasks and Status

- [x] Record the Ubuntu version, tool versions, repository source, and permissions.
- [x] Pin the upstream commit and the `baseline-xv6-verified` tag.
- [x] Perform a clean build, boot with `CPUS=1`, and run `forktest` and the full `usertests` suite.
- [x] Archive the five logs from the initial verification in `/tmp`, preserving checksums and historical results.
- [x] Provide a repeatable baseline verification command that returns a nonzero status on failure.
- [ ] Determine why the single-CPU crash test failed to trigger log recovery.

The core checks passed. The crash test has a known limitation, so the result applies only to the configurations and tests that passed.

## How to Run

Run these commands from the repository root. The default CPU count is 1.

```sh
# Check tools, run make clean, make, and make fs.img, then boot and run forktest
python3 phase/phase0/scripts/run.py

# Run the same steps plus the full usertests suite, including slow tests
python3 phase/phase0/scripts/run.py --suite usertests

# Run all upstream checks. The crash test may reproduce the known single-CPU failure.
python3 phase/phase0/scripts/run.py --suite all --cpus 1

# Compare against the upstream default CPU configuration
python3 phase/phase0/scripts/run.py --suite crash --cpus 3
```

The script verifies that the baseline tag points to the recorded upstream commit. It uses `git archive` to export that source and builds it in a temporary directory. **The baseline archive predates the addition of `schedbench`.** The script leaves software installation, tag creation, Git staging, and remote pushes to the operator.

The run requires Git, Make, host GCC, RISC-V GCC and binutils, QEMU, GDB, Perl, and bc. Tests typically take a few minutes. The script waits at most 900 seconds per upstream test driver and honors any shorter timeout set by the driver itself. Exit status 0 indicates that the selected suite passed, and 1 indicates failure. The `all` option attempts both kinds of upstream tests and summarizes failures.

## Artifacts and Troubleshooting

- The full initial verification report includes commands for rerunning the checks. [report.md](report.md)
- The initial run metadata records the sources of the historical logs, their checksums, and known exit codes. [metadata.json](runs/initial-baseline/metadata.json)
- Each `runs/<run-id>/` directory contains `metadata.json`, `os-release.txt`, build logs, `console.log`, and the logs from the selected upstream tests.
- `results/verification.json` indexes the verification runs performed during the documentation cleanup.

To investigate the crash test, first capture the full console before simulated power loss and after reboot. Check how the workload ran and whether the recovery trigger conditions were met. Record a comparison between single-CPU and multi-CPU runs on the upstream source. A passing result requires the original test to pass as written. Ignoring failures, extending timeouts alone, or modifying the kernel would invalidate that result. The current command runs the upstream scripts as written. Additional crash diagnostics remain to be implemented.
