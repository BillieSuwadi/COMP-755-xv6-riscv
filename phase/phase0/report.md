# Phase 0: Environment and Upstream xv6 Baseline Verification

[Tasks and verification commands](README.md) · [Phase overview](../README.md)

This report records the initial run. The archive holds the five original logs and their SHA-256 checksums. The exact start and end times are unknown. [Initial baseline archive](runs/initial-baseline/metadata.json)

Verification took place on 2026-11-16 (America/New_York) and covered Phase 0 of the handoff document.

## Environment and Source

- Ubuntu 26.04.1 LTS (Resolute Raccoon), x86_64.
- `uname -a` reported `Linux UR2080374L1V28SNXHG 7.0.0-38-generic #38-Ubuntu SMP PREEMPT_DYNAMIC Fri Sep 4 09:10:14 UTC 2026 x86_64 GNU/Linux`.
- The repository was at `/home/biolab_374/CLionProjects/COMP-755-xv6-riscv` and belonged to the current user, `biolab_374`.
- The upstream commit was `fa2ddcb7ca87a77af579380a6eafd5aff163b44f`.
- The initial inspection found the `riscv` branch with all tracked files clean. The only untracked directory was `.idea/`, which was retained.
- `git ls-remote https://github.com/mit-pdos/xv6-riscv.git refs/heads/riscv` returned the same commit, so the existing clone was reused.
- The existing `origin` remote remained `https://github.com/BillieSuwadi/COMP-755-xv6-riscv.git`.
- The run added `https://github.com/mit-pdos/xv6-riscv.git` as the `upstream` remote.
- The baseline branch is `project/baseline`. The annotated tag `baseline-xv6-verified` points to the upstream commit above.
- `kernel/`, `user/`, the Makefile, and the upstream test scripts were unchanged. The work required no Conda, analyzer, or LLM dependencies and added no tracing or scheduling algorithms.

## Tool Versions

| Command | Verified version |
| --- | --- |
| `git --version` | 2.53.0 |
| `make --version` | GNU Make 4.4.1 |
| `gcc --version` | Ubuntu 15.2.0-16ubuntu1, 15.2.0 |
| `riscv64-unknown-elf-gcc --version` | (14.2.0+19) 14.2.0 |
| `riscv64-unknown-elf-ld --version` | (2.45.50.20251209-1ubuntu1+7build1) 2.45.50.20251209 |
| `qemu-system-riscv64 --version` | 10.2.1 (Debian 1:10.2.1+ds-1ubuntu3.3) |
| `gdb-multiarch --version` | Ubuntu 17.1-2ubuntu1, 17.1 |

Python 3.14.3, Perl 5.40.1, and bc 1.07.1 were already installed. The initial inspection found that the cross-toolchain, QEMU, and GDB were missing. The user installed them in a local terminal. Git, project files, and Conda required no `sudo`.

The user ran these installation commands.

```sh
sudo apt-get update
sudo apt-get install -y build-essential gcc-riscv64-unknown-elf \
  binutils-riscv64-unknown-elf qemu-system-riscv gdb-multiarch bc
```

## Build and Boot Evidence

```sh
make clean
make
make fs.img
make CPUS=1 qemu
```

The clean build and disk-image build both exited with status 0. The default `make` target builds the kernel. The additional `make fs.img` step builds the user programs and disk image.
The linker emitted warnings about LOAD segments with RWX permissions for `kernel/kernel` and `user/_forktest`. Compilation finished without errors, and the upstream sources were left as written.

The actual QEMU command included `-machine virt -bios none -m 128M -smp 1 -nographic`. The console showed the successful boot and fork test.

```text
xv6 kernel is booting
init: starting sh
$ forktest
fork test
fork test OK
$
```

Ctrl-A followed by x exited QEMU normally.

## Upstream Test Evidence

| Command | Result |
| --- | --- |
| `forktest` in the xv6 shell with CPUS=1 | `fork test OK` |
| `CPUS=1 python3 test-xv6.py usertests` | Exit status 0. All 75 tests, including the slow tests, completed with `ALL TESTS PASSED`. |
| `CPUS=1 python3 test-xv6.py crash` | Exit status 1. No log recovery trigger was observed, and the test reported `FAIL` after 20 attempts. The subsequent orphan tests were skipped. |
| `CPUS=3 python3 test-xv6.py crash` | Exit status 0. Log recovery and both orphan file recovery checks reported `OK`. |
| Separate CPUS=1 run of `forphan` and `dorphan` (shown below) | Exit status 0. Both orphan file recovery checks reported `OK`. |

The single-CPU orphan tests used this command.

```sh
CPUS=1 python3 test-xv6.py '^test_(forphan|dorphan)$'
```

The full `usertests` run ended with the following output.

```text
test bigdir: OK
test manywrites: OK
test badwrite: OK
test execout: OK
test diskfull: balloc: out of blocks
test outofinodes: ialloc: no inodes
ALL TESTS PASSED
```

The invalid-address, disk exhaustion, and inode exhaustion tests deliberately trigger kernel diagnostics. The test driver's final result was a pass.

The upstream `crash_log()` function sends `logstress`, waits two seconds, and forcibly stops QEMU. The `test_log()` function tries up to 20 times to observe `^recovering` on the next boot. The `CPUS=1` run never met that condition. With the same source and the upstream default of `CPUS=3`, log recovery occurred on the fourth attempt and the full crash suite passed. The comparison shows that the trigger depends on configuration or timing. The cause of the single-CPU failure remains unknown, and the passing result applies to `CPUS=3`. The test wait times, kernel, and scheduler were left as written.

The original run logs were in the local temporary directory. A Git clone does not preserve these paths.

- `/tmp/xv6-phase0-build.log`
- `/tmp/xv6-phase0-usertests.log`
- `/tmp/xv6-phase0-crash.log`
- `/tmp/xv6-phase0-crash-cpus3.log`
- `/tmp/xv6-phase0-orphans-cpus1.log`

The baseline evidence covers a clean build, a single-CPU boot, the full `usertests` suite, and the crash suite under the upstream CI default CPU configuration. The single-CPU crash log trigger remains unresolved. Later implementation should start on a feature branch based on this baseline. This run ended at Phase 0.


## Verification After Directory Reorganization

Run `20261116T232437Z-7c56e986` executed `python3 phase/phase0/scripts/run.py --suite usertests`. The script exported the source from the upstream baseline tag and built it in a temporary directory. Booting with `CPUS=1`, `forktest`, and all 75 tests in `usertests` passed. The script exited with status 0.

The rerun covered the selected user tests. The historical single-CPU crash limitation remains open. [Metadata and source manifest](results/verification.json), [Boot and fork test](results/console.log), [Full upstream user tests](results/usertests.log)

After the final host script correction, the default smoke test passed in run `20261116T233014Z-c7da3b4a` with exit status 0. [Final smoke test metadata](results/smoke-metadata.json)
