"""Best-effort Linux process-namespace observation; never terminates other VMs."""
from datetime import datetime,timezone
import fcntl
import hashlib
import os
from pathlib import Path
import threading
import time


def utc():return datetime.now(timezone.utc).isoformat()


class WorkspaceLock:
    def __init__(self,root,allow_inherited=False):
        tag=hashlib.sha256(str(Path(root).resolve()).encode()).hexdigest()[:16]
        self.path=Path('/tmp')/f'xv6-phase5-{tag}.lock'
        self.file=None
        self.allow_inherited=allow_inherited

    def __enter__(self):
        inherited=os.environ.get('XV6_PHASE5_LOCK_FD')
        if self.allow_inherited and inherited is not None:
            try:
                fd=int(inherited);actual=os.fstat(fd);expected=self.path.stat()
                if (actual.st_dev,actual.st_ino)!=(expected.st_dev,expected.st_ino):
                    raise ValueError('descriptor does not identify this workspace lock')
                # An inherited descriptor shares the original open-file description.
                # A separate descriptor cannot acquire this lock while its owner holds it.
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                self.file=os.fdopen(os.dup(fd),'a+')
                return self
            except (OSError,ValueError) as error:
                raise RuntimeError(f'Invalid inherited Phase5 lock: {error}') from error
        self.file=self.path.open('a+')
        try:fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            self.file.close();self.file=None
            raise RuntimeError('Another Phase5 run holds the workspace lock')
        return self

    def __exit__(self,*args):
        self.file.close();self.file=None


def visible_qemus(own_group=None):
    result=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            name=Path(os.readlink(p/'exe')).name.removesuffix(' (deleted)')
            if name=='qemu-system-riscv64':
                group=os.getpgid(int(p.name))
                if group!=own_group:result.append(dict(pid=int(p.name),process_group=group))
        except (OSError,ValueError):pass
    return sorted(result,key=lambda r:r['pid'])


class HostMonitor:
    def __init__(self,group,interval):
        self.group=group;self.interval=interval;self.rows=[];self.errors=[]
        self.event=threading.Event();self.thread=None;self.previous=None

    def sample(self):
        external=visible_qemus(self.group)
        row=dict(utc=utc(),monotonic=time.monotonic(),load1=os.getloadavg()[0],
                 external_qemu_count=len(external),external_qemu_pids=[p['pid'] for p in external],
                 cpu_busy_fraction=None)
        try:
            cpu=[int(v) for v in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
            total=sum(cpu);idle=cpu[3]+cpu[4]
            if self.previous:
                dt=total-self.previous[0];di=idle-self.previous[1]
                if dt>0:row['cpu_busy_fraction']=(dt-di)/dt
            self.previous=total,idle
        except (OSError,ValueError,IndexError) as error:self.errors.append(str(error))
        self.rows.append(row)

    def loop(self):
        while not self.event.wait(self.interval):
            try:self.sample()
            except Exception as error:self.errors.append(str(error))

    def __enter__(self):
        self.sample();self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
        return self

    def __exit__(self,*args):
        self.event.set();self.thread.join();self.sample()
