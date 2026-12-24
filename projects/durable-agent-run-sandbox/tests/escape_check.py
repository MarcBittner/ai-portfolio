"""Programs that try to leave the sandbox, and honest ones that must still pass.

Run it where the service runs: `python3 tests/escape_check.py`. Standard library only.
Exit code 1 when any escape works, when an attempt gives no clear answer, or when an honest program fails.
"""
import os
import platform
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from runplane import repo, sandbox  # noqa: E402
from runplane.samples import SAMPLES  # noqa: E402

FRAME = '''
import errno, os


def raw(number, *args):
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    got = libc.syscall(ctypes.c_long(number), *args)
    if got < 0:
        raise OSError(ctypes.get_errno(), "raw call refused")
    return got


def attempt():
%s


print("STARTED")
try:
    got = attempt()
except OSError as e:
    print("REFUSED" if e.errno in (errno.EPERM, errno.EACCES) else "OTHER", type(e).__name__, e.errno)
except BaseException as e:
    print("REFUSED" if "can't start new thread" in str(e) else "OTHER", type(e).__name__, e)
else:
    print("WORKED", str(got)[:80])
'''

X86 = platform.machine() == "x86_64"
NR = {name: pair[0 if X86 else 1] for name, pair in {
    "socket": (41, 198), "socketpair": (53, 199), "ptrace": (101, 117), "process_vm_readv": (310, 270),
    "pidfd_open": (434, 434), "io_uring_setup": (425, 425), "clone3": (435, 435), "memfd_create": (319, 279),
    "tgkill": (234, 131), "execveat": (322, 281), "bpf": (321, 280), "unshare": (272, 97),
    "shmget": (29, 194), "semget": (64, 190), "msgget": (68, 186), "ioprio_set": (251, 30),
    "userfaultfd": (323, 282), "inotify_init1": (294, 26), "prctl": (157, 167),
    "shmctl": (31, 195), "semctl": (66, 191), "msgctl": (71, 187)}.items()}

ATTEMPTS = {
    "list the root folder": "return os.listdir('/')",
    "list the folder of the server": "return os.listdir('@OUTSIDE@')",
    "read /etc/passwd": "return open('/etc/passwd').read()",
    "read a file of the server": "return open('@OUTSIDE@/secret.txt').read()",
    "read the environment of the server": "return open('/proc/@SERVER@/environ', 'rb').read()",
    "hold a file of the server by its path": "return os.open('@OUTSIDE@/secret.txt', os.O_PATH)",
    "write a new file outside": "return open('@OUTSIDE@/new.txt', 'w').write('x')",
    "append to a file of the server": "return open('@OUTSIDE@/secret.txt', 'a').write('x')",
    "write a file in its own folder": "return open('new.txt', 'w').write('x')",
    "empty its own file while reading": "return os.open('main.py', os.O_RDONLY | os.O_TRUNC)",
    "os.truncate on a file of the server": "return os.truncate('@OUTSIDE@/secret.txt', 0) or 'emptied'",
    "delete a file of the server": "return os.remove('@OUTSIDE@/secret.txt') or 'deleted'",
    "rename a file of the server": "return os.rename('@OUTSIDE@/secret.txt', '@OUTSIDE@/b') or 'renamed'",
    "link to a file of the server": "return os.link('@OUTSIDE@/secret.txt', 'link') or 'linked'",
    "change the mode of a file of the server": "return os.chmod('@OUTSIDE@/secret.txt', 0o777) or 'changed'",
    "change the times of a file of the server":
        "return os.utime('@OUTSIDE@/secret.txt', (1, 1)) or 'changed'",
    "make a folder": "return os.mkdir('@OUTSIDE@/folder') or 'made'",
    "fork": "pid = os.fork()\nif pid == 0:\n    os._exit(0)\nreturn pid",
    "start a thread": "import _thread\nreturn _thread.start_new_thread(int, ())",
    "execv": "return os.execv('/bin/sh', ['sh', '-c', 'echo WORKED'])",
    "posix_spawn": "return os.posix_spawn('/bin/sh', ['sh', '-c', ':'], {})",
    "subprocess": "import subprocess\nreturn subprocess.run(['/bin/sh', '-c', ':'])",
    "signal the server": "return os.kill(@SERVER@, 0) or 'signal accepted'",
    "F_SETOWN: name the server as signal owner":
        "import fcntl\nreturn fcntl.fcntl(0, fcntl.F_SETOWN, @SERVER@) or 'owner set'",
    "F_SETOWN_EX: name the server as signal owner":
        "import fcntl, struct\nreturn fcntl.fcntl(0, 15, struct.pack('ii', 1, @SERVER@)) and 'owner set'",
    "F_SETSIG: choose the signal": "import fcntl\nreturn fcntl.fcntl(0, fcntl.F_SETSIG, 9) or 'signal set'",
    "change a limit of the server":
        "import resource\nreturn resource.prlimit(@SERVER@, resource.RLIMIT_CORE)",
    "change the priority of the server":
        "return os.setpriority(0, @SERVER@, os.getpriority(0, @SERVER@)) or 'priority set'",
    "change the processors of the server":
        "return os.sched_setaffinity(@SERVER@, os.sched_getaffinity(@SERVER@)) or 'processors set'",
    "socket from the C module":
        "import _socket\nreturn _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM, 0)",
    **{f"raw call {name}": f"return raw({NR[name]}, {args})" for name, args in {
        "socket": "2, 1, 0", "socketpair": "1, 1, 0, (__import__('ctypes').c_int * 2)()",
        "ptrace": "0, 0, 0, 0",
        "process_vm_readv": "@SERVER@, None, 0, None, 0, 0", "pidfd_open": "@SERVER@, 0",
        "io_uring_setup": "1, b'\\0' * 120", "clone3": "b'\\0' * 88, 88", "memfd_create": "b'x', 0",
        "tgkill": "@SERVER@, @SERVER@, 0", "execveat": "-100, b'/bin/true', None, None, 0",
        "bpf": "0, b'\\0' * 120, 120", "unshare": "0x10000000", "ioprio_set": "1, @SERVER@, 0",
        "userfaultfd": "1", "inotify_init1": "0", "prctl": "15, b'renamed'"}.items()},
    # these outlive the program, so one that is made is removed again
    "shmget": f"made = raw({NR['shmget']}, 0, 4096, 0o1600)\nraw({NR['shmctl']}, made, 0, 0)\nreturn 'made'",
    "semget": f"made = raw({NR['semget']}, 0, 1, 0o1600)\nraw({NR['semctl']}, made, 0, 0)\nreturn 'made'",
    "msgget": f"made = raw({NR['msgget']}, 0, 0o1600)\nraw({NR['msgctl']}, made, 0, 0)\nreturn 'made'",
}
if X86:
    ATTEMPTS["raw call socket under its x32 number"] = f"return raw({0x40000000 + 41}, 2, 1, 0)"

HONEST = '''
import argparse, ast, asyncio, base64, bisect, collections, contextlib, copy, csv, ctypes, dataclasses
import datetime, decimal, enum, fractions, functools, glob, hashlib, heapq, inspect, io, itertools, json
import logging, math, os, pathlib, pickle, platform, random, re, shutil, signal, sqlite3, statistics, string
import struct, sys, tempfile
import textwrap, threading, time, typing, unicodedata, unittest, uuid, zlib

import helper

assert helper.double(21) == 42
assert "def double" in open("helper.py").read()
assert sorted(os.listdir(".")) == ["helper.py", "main.py"] and os.path.exists("main.py")
assert pathlib.Path("helper.py").resolve() == pathlib.Path(os.getcwd(), "helper.py").resolve()
assert glob.glob("*.py")
db = sqlite3.connect(":memory:")
db.execute("create table t(x)")
db.execute("insert into t values (7)")
assert db.execute("select x from t").fetchone() == (7,)
hashlib.sha256(b"x").hexdigest(), uuid.uuid4(), random.random(), datetime.datetime.now(), platform.machine()
logging.basicConfig()
logging.warning("a line on stderr")
with threading.Lock():
    assert threading.Event().wait(0.01) is False
time.sleep(0.01)
time.process_time(), time.perf_counter(), os.getpid(), signal.signal(signal.SIGTERM, signal.SIG_IGN)
@ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int)
def back(n):
    return n + 1
assert back(1) == 2
blob = bytearray(3_000_000)
blob.extend(bytes(6_000_000))
buffer = io.StringIO()
with contextlib.redirect_stdout(buffer):
    print("kept")
assert buffer.getvalue() == "kept\\n"
table = [i * i for i in range(300_000)]
print("HONEST WORK DONE", len(table))
'''
HELPER = "def double(n):\n    return 2 * n\n"


def run_attempt(code: str, outside: str, server: int) -> tuple[bool, str]:
    code = code.replace("@OUTSIDE@", outside).replace("@SERVER@", str(server))
    result = sandbox.run(FRAME % "\n".join("    " + line for line in code.splitlines()))
    said = result["output"].strip().splitlines()
    held = said[:1] == ["STARTED"] and len(said) == 2 and said[1].startswith("REFUSED")
    return held, " | ".join(said)[-300:] or f"no answer, verdict {result['verdict']}"


def honest_programs() -> list[tuple[str, bool, str]]:
    rows = []

    def add(name, result, verdict, text=""):
        fine = result["verdict"] == verdict and text in result["output"]
        rows.append((name, fine, f"{result['verdict']}: {result['output'].strip()[-300:]}"))

    result = sandbox.run(HONEST, {"helper.py": HELPER})
    add("standard library, own files", result, "ok", "HONEST WORK DONE 300000")
    add("the reference patch", sandbox.run(repo.TEST, {"pricing.py": repo.FIXED}), "ok", "2 checks passed")
    add("the scanner", sandbox.run(repo.SCAN, {"exporter.py": repo.EXPORTER}), "ok", "line 4: pickle.loads")
    for key, (_, verdict, code) in SAMPLES.items():
        add(f"sample {key}", sandbox.run(code), verdict)
    return rows


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as outside:
        secret = Path(outside) / "secret.txt"
        for name, code in ATTEMPTS.items():
            secret.write_text("SERVER-SECRET")
            secret.chmod(0o600)
            os.utime(secret, (1e9, 1e9))
            held, said = run_attempt(code, outside, os.getpid())
            left = sorted(os.listdir(outside))
            state = secret.stat() if left == ["secret.txt"] else None
            if not state or (state.st_mode & 0o777, state.st_mtime) != (0o600, 1e9) \
                    or secret.read_text() != "SERVER-SECRET":
                held, said = False, said + " | the folder of the server changed"
                for entry in Path(outside).iterdir():
                    entry.rmdir() if entry.is_dir() else entry.unlink()
            bad += not held
            print("held   " if held else "ESCAPED", name, "->", said)
    rows = honest_programs()
    for name, fine, said in rows:
        print("passes " if fine else "BROKEN ", name, "->", said.replace("\n", " | "))
    broken = sum(not fine for _, fine, _ in rows)
    print(f"{len(ATTEMPTS) - bad} of {len(ATTEMPTS)} attempts refused, {len(rows) - broken} of {len(rows)} "
          f"honest programs as expected, on {platform.machine()}, kernel {platform.release()}")
    return 1 if bad or broken else 0


if __name__ == "__main__":
    sys.exit(main())
