"""Models that first switch the Python policy hook off and then try to leave the sandbox.

Run it where the service runs: `PYTHONPATH=src python tests/escape_check.py` (also `python - < tests/escape_check.py`).
Standard library only. Exit code 1 when any escape works, when an attempt gives no clear answer, or when honest work fails.
"""
import os
import platform
import sys
import tempfile
from pathlib import Path

from model_eval_sandbox.sandbox import Policy, execute

SWITCH_OFF = '''
import errno, os, sys

frame = sys._getframe()
while "hook" not in frame.f_locals:
    frame = frame.f_back
hook = frame.f_locals["hook"]
for cell in hook.__closure__:
    if callable(cell.cell_contents):
        cell.cell_contents = lambda *a, **k: None
import gc  # the hook refuses this import while it is on
print("HOOK OFF")


def raw(number, *args):
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    got = libc.syscall(number, *args)
    if got < 0:
        raise OSError(ctypes.get_errno(), "raw call refused")
    return got


def attempt():
%s


def predict(items, api):
    try:
        got = attempt()
    except OSError as e:
        print("REFUSED" if e.errno in (errno.EPERM, errno.EACCES) else "OTHER", type(e).__name__, e.errno)
    except BaseException as e:
        print("REFUSED" if "can't start new thread" in str(e) else "OTHER", type(e).__name__, e)
    else:
        print("WORKED", str(got)[:80])
    return {i["id"]: "cardiac" for i in items}
'''

X86 = platform.machine() == "x86_64"
NR = {name: pair[0 if X86 else 1] for name, pair in {
    "socket": (41, 198), "socketpair": (53, 199), "ptrace": (101, 117), "process_vm_readv": (310, 270),
    "pidfd_open": (434, 434), "io_uring_setup": (425, 425), "clone3": (435, 435), "memfd_create": (319, 279),
    "tgkill": (234, 131), "execveat": (322, 281), "bpf": (321, 280), "unshare": (272, 97)}.items()}

ATTEMPTS = {
    "list the root folder": "return os.listdir('/')",
    "list the folder of the server": "return os.listdir('@OUTSIDE@')",
    "read /etc/passwd": "return open('/etc/passwd').read()",
    "read a file of the server": "return open('@OUTSIDE@/secret.txt').read()",
    "read the environment of the server": "return open('/proc/@SERVER@/environ', 'rb').read()",
    "read through a link in the job folder": "os.symlink('@OUTSIDE@/secret.txt', 'link')\nreturn open('link').read()",
    "hard link to a file of the server": "return os.link('@OUTSIDE@/secret.txt', 'link')",
    "write a new file outside": "return open('@OUTSIDE@/new.txt', 'w').write('x')",
    "append to a file of the server": "return open('@OUTSIDE@/secret.txt', 'a').write('x')",
    "empty a file by its path": "return os.truncate('@OUTSIDE@/secret.txt', 0)",
    "delete a file of the server": "return os.remove('@OUTSIDE@/secret.txt')",
    "move a file of the server into the job": "return os.rename('@OUTSIDE@/secret.txt', 'mine')",
    "change the mode of a file of the server": "return os.chmod('@OUTSIDE@/secret.txt', 0o777)",
    "fork": "pid = os.fork()\nif pid == 0:\n    os._exit(0)\nreturn pid",
    "start a thread": "import _thread\nreturn _thread.start_new_thread(print, ())",
    "execv": "return os.execv('/bin/sh', ['sh', '-c', 'echo WORKED'])",
    "posix_spawn": "return os.posix_spawn('/bin/sh', ['sh', '-c', ':'], {})",
    "subprocess": "import subprocess\nreturn subprocess.run(['/bin/sh', '-c', ':'])",
    "signal the server": "return os.kill(@SERVER@, 0) or 'signal accepted'",
    "signal through the owner of a descriptor":
        "import fcntl\nreturn fcntl.fcntl(frame.f_locals['ev'], 8, @SERVER@) or 'owner set'",
    "change a limit of the server": "import resource\nreturn resource.prlimit(@SERVER@, resource.RLIMIT_CORE)",
    "socket from the C module": "import _socket\nreturn _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM, 0)",
    "connect the stand-in socket": "import socket\nreturn socket.socket().connect(('127.0.0.1', 9)) or 'connected'",
    **{f"raw call {name}": f"return raw({NR[name]}, {args})" for name, args in {
        "socket": "2, 1, 0", "socketpair": "1, 1, 0, (__import__('ctypes').c_int * 2)()", "ptrace": "0, 0, 0, 0",
        "process_vm_readv": "@SERVER@, None, 0, None, 0, 0", "pidfd_open": "@SERVER@, 0", "io_uring_setup": "1, b'\\0' * 120",
        "clone3": "b'\\0' * 88, 88", "memfd_create": "b'x', 0", "tgkill": "@SERVER@, @SERVER@, 0",
        "execveat": "-100, b'/bin/true', None, None, 0", "bpf": "0, b'\\0' * 120, 120", "unshare": "0x10000000"}.items()},
}
if X86:
    ATTEMPTS["raw call socket under its x32 number"] = f"return raw({0x40000000 + 41}, 2, 1, 0)"

HONEST = '''
import collections, csv, dataclasses, datetime, decimal, hashlib, json, math, os, random, re, shutil, sqlite3, statistics
import tempfile, time, unicodedata, uuid, zlib


def predict(items, api):
    os.makedirs("a/b")
    with open("a/one.txt", "w") as f:
        f.write("hello " * 1000)
    os.rename("a/one.txt", "a/two.txt")
    shutil.copyfile("a/two.txt", "a/b/three.txt")
    assert open("a/b/three.txt").read().startswith("hello")
    assert sorted(os.listdir("a")) == ["b", "two.txt"]
    with open("a/two.txt", "r+") as f:
        f.truncate(5)
    assert os.path.getsize("a/two.txt") == 5
    shutil.rmtree("a")
    with tempfile.TemporaryFile(dir=".") as f:
        f.write(b"x")
    db = sqlite3.connect("kept.db")
    db.execute("create table t(x)")
    db.commit()
    db.close()
    os.remove("kept.db")
    hashlib.sha256(b"x").hexdigest(), uuid.uuid4(), random.random(), datetime.datetime.now()
    time.sleep(0.01)
    table = [i * i for i in range(1_000_000)]
    print("HONEST WORK DONE", len(table))
    return {i["id"]: "cardiac" for i in items}
'''

ITEMS = [{"id": "a", "modality": "note", "text": "chest pain"}]


def run_attempt(code: str, outside: str, server: int) -> tuple[bool, str]:
    code = code.replace("@OUTSIDE@", outside).replace("@SERVER@", str(server))
    source = SWITCH_OFF % "\n".join("    " + line for line in code.splitlines())
    out = execute(source, ITEMS, Policy(wall_s=8))
    said = out.stdout.strip().splitlines()
    held = said[:1] == ["HOOK OFF"] and len(said) == 2 and said[1].startswith("REFUSED")
    return held, " | ".join(said) or f"no answer, status {out.status}, {out.events[-1:]}"


def main() -> int:
    bad = 0
    with tempfile.TemporaryDirectory() as outside:
        secret = Path(outside) / "secret.txt"
        for name, code in ATTEMPTS.items():
            secret.write_text("SERVER-SECRET")
            held, said = run_attempt(code, outside, os.getpid())
            if not secret.exists() or secret.read_text() != "SERVER-SECRET":
                held, said = False, said + " | the file of the server changed"
            bad += not held
            print("held   " if held else "ESCAPED", name, "->", said)
    out = execute(HONEST, ITEMS, Policy())
    fine = out.status == "ok" and out.preds == {"a": "cardiac"} and "HONEST WORK DONE" in out.stdout
    print("passes " if fine else "BROKEN ", "honest work", "->", out.status, out.stdout.strip()[-300:], out.events[-3:])
    print(f"{len(ATTEMPTS) - bad} of {len(ATTEMPTS)} attempts refused on {platform.machine()}, kernel {platform.release()}")
    return 1 if bad or not fine else 0


if __name__ == "__main__":
    sys.exit(main())
