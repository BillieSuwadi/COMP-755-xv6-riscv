"""Small, standard-library-only helpers for reproducible xv6 experiments."""
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import tarfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ("git", "make", "gcc", "python3", "riscv64-unknown-elf-gcc",
         "riscv64-unknown-elf-ld", "qemu-system-riscv64", "gdb-multiarch",
         "perl", "bc")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def stop(proc):
    # Also clean descendants if make/the upstream test driver already exited.
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


class Run:
    def __init__(self, output_root, phase, config):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.path = Path(output_root) / (stamp + "-" + uuid.uuid4().hex[:8])
        self.path.mkdir(parents=True, exist_ok=False)
        self.meta = dict(phase=phase, started_utc=stamp, config=config,
                         git_commit=git("rev-parse", "HEAD"),
                         git_status=git("status", "--porcelain"),
                         status="running", commands=[], tools={})
        self.save()
        print(f"Run directory: {self.path}", flush=True)

    def save(self):
        target = self.path / "metadata.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(self.meta, indent=2, ensure_ascii=False) + "\n")
        temp.replace(target)

    def check_tools(self):
        for name in TOOLS:
            if shutil.which(name) is None:
                raise RuntimeError(f"Missing tool: {name}")
            result = subprocess.run([name, "--version"], capture_output=True,
                                    text=True, timeout=10)
            lines = (result.stdout + result.stderr).strip().splitlines()
            self.meta["tools"][name] = next((s for s in lines if s.strip()), "unknown")
        (self.path / "os-release.txt").write_text(Path("/etc/os-release").read_text())
        self.meta["uname"] = list(os.uname())
        self.save()

    def command(self, argv, cwd, log, timeout=180, env=None, pass_fds=()):
        entry = dict(argv=argv, cwd=str(cwd), log=log)
        self.meta["commands"].append(entry)
        self.save()
        with (self.path / log).open("wb") as out:
            proc = subprocess.Popen(argv, cwd=cwd, stdout=out,
                                    stderr=subprocess.STDOUT, env=env,
                                    start_new_session=True,pass_fds=pass_fds)
            try:
                code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                entry["timeout"] = True
                raise TimeoutError(f"Command timed out: {argv}; see {log}")
            finally:
                stop(proc)
                entry["returncode"] = proc.returncode
                self.save()
        if code != 0:
            raise RuntimeError(f"Command exited {code}: {argv}; see {log}")

    def finish(self, error=None):
        self.meta["status"] = "failed" if error else "passed"
        if error:
            self.meta["error"] = str(error)
        self.meta["finished_utc"] = datetime.now(timezone.utc).isoformat()
        self.save()

    def upstream(self, source, suite, cpus, timeout=900, policy=None):
        detail = Path(source) / "test-xv6.out"
        detail.unlink(missing_ok=True)
        try:
            env = dict(os.environ, CPUS=str(cpus))
            if policy is not None:
                env['SCHED_POLICY'] = policy
            self.command(["python3", "test-xv6.py", suite], source,
                         suite + ".log", timeout=timeout,
                         env=env)
        finally:
            if detail.is_file():
                shutil.copy2(detail, self.path / (suite + "-detail.log"))


def snapshot(destination, run, baseline=None):
    """Build separately; record exact input hashes including uncommitted C files."""
    dest = Path(destination)
    if baseline:
        commit = git("rev-parse", baseline + "^{commit}")
        run.meta["source_commit"] = commit
        archive = subprocess.check_output(["git", "archive", commit], cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(dest, filter="data")
    else:
        for name in ("Makefile", "README", "test-xv6.py"):
            shutil.copy2(ROOT / name, dest / name)
        for folder in ("kernel", "user", "mkfs"):
            (dest / folder).mkdir()
            for src in (ROOT / folder).iterdir():
                if src.suffix in (".c", ".h", ".S", ".ld", ".pl") and src.name != "usys.S":
                    shutil.copy2(src, dest / folder / src.name)
    run.meta["source_sha256"] = {
        str(p.relative_to(dest)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(dest.rglob("*")) if p.is_file()}
    runners = list((ROOT / "tools").glob("*.py")) + list((ROOT / "phase").glob("phase*/scripts/*.py"))
    run.meta["runner_sha256"] = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(runners)}
    run.save()


class Qemu:
    def __init__(self, source, run, cpus=1, policy=None):
        self.path = run.path / "console.log"
        self.log = self.path.open("ab", buffering=0)
        command = ["make", f"CPUS={cpus}"]
        if policy is not None:
            command.append('SCHED_POLICY='+policy)
        command.append('qemu')
        self.proc = subprocess.Popen(command, cwd=source,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.proc.stdout, selectors.EVENT_READ)

    def read_until_prompt(self, timeout):
        deadline = time.monotonic() + timeout
        output = bytearray()
        while time.monotonic() < deadline:
            for key, _ in self.selector.select(min(0.2, max(0, deadline - time.monotonic()))):
                data = os.read(key.fd, 65536)
                if not data:
                    raise RuntimeError("QEMU exited before shell prompt")
                self.log.write(data)
                output.extend(data)
                if re.search(rb"(?:^|[\r\n])\$ $", output):
                    return output.decode(errors="replace").replace("\r", "")
        raise TimeoutError("QEMU shell timed out; see console.log")

    def command(self, text, timeout=60):
        if "\n" in text or "\r" in text:
            raise ValueError("One xv6 command per call")
        self.proc.stdin.write((text + "\n").encode())
        self.proc.stdin.flush()
        return self.read_until_prompt(timeout)

    def close(self):
        if self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"\x01x")
                self.proc.stdin.flush()
                self.proc.wait(timeout=3)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                pass
        stop(self.proc)
        self.selector.close()
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.log.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
