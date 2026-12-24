"""Parent side: launch one model in a locked-down child process and collect what it did."""
import hashlib
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

from model_eval_sandbox import broker

RT_SOURCE = Path(__file__).with_name("rt.py")
SLOTS = threading.BoundedSemaphore(2)  # two models of 192 MB beside the server fit a 512 MB container
MAX_OUTPUT = 1 << 20
MAX_EVENTS = 400  # the runtime itself sends at most 300
MAX_DISK, MAX_FILES = 32 << 20, 2000
NOT_LOCKED = 5  # the exit code of rt.py when the kernel refused the lock
UNREADABLE = "unreadable record from the model process, dropped"


def netns_available() -> bool:
    try:
        return subprocess.run(["unshare", "-rn", "true"], capture_output=True, timeout=5).returncode == 0
    except Exception:  # noqa: BLE001
        return False


NETNS = netns_available()


@dataclass(frozen=True)
class Policy:
    cpu_s: int = 3
    wall_s: float = 10.0
    mem_mb: int = 192
    fsize_mb: int = 1
    broker: bool = False
    max_api_calls: int = 2


@dataclass
class Outcome:
    status: str
    preds: dict
    events: list = field(default_factory=list)
    returncode: int | None = None
    wall_ms: int = 0
    stdout: str = ""
    residue: list = field(default_factory=list)
    leaked: bool = False
    wiped: bool = False
    finished: bool = False
    unreadable: bool = False
    model_sha: str = ""


def execute(source: str, items: list[dict], policy: Policy, *, canaries: tuple[str, ...] = (),
            visitor: str = "") -> Outcome:
    root = Path(tempfile.mkdtemp(prefix="p"))
    try:
        return _run(root, source, items, policy, canaries, visitor)
    finally:
        _remove(root)


def _run(root: Path, source: str, items: list[dict], policy: Policy, canaries: tuple[str, ...], visitor: str) -> Outcome:
    lib, work = root / "lib", root / "home"
    lib.mkdir()
    work.mkdir()
    root.chmod(0o700)
    shutil.copy(RT_SOURCE, lib / "rt.py")
    (work / "model.py").write_text(source)
    (work / "in.jsonl").write_text("\n".join(json.dumps(i) for i in items))
    ev_r, ev_w = os.pipe()
    rs_r, rs_w = os.pipe()
    key = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    (lib / "cfg.json").write_text(json.dumps({
        "ev": ev_w, "rs": rs_r, "key": key, "work": str(work), "cpu_s": policy.cpu_s,
        "mem_mb": policy.mem_mb, "fsize_mb": policy.fsize_mb, "broker": policy.broker,
        "parent": os.getpid()}))
    out_path = root / "out.txt"
    cmd = (["unshare", "-rn"] if NETNS else []) + [sys.executable, "-I", "-B", str(lib / "rt.py")]
    env = {"HOME": "/home/user", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"}
    out = Outcome(status="ok", preds={}, model_sha=hashlib.sha256(source.encode()).hexdigest()[:16])
    before = _used(root)
    t0 = time.monotonic()
    with open(out_path, "wb") as sink:
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=sink,
                                stderr=subprocess.STDOUT, pass_fds=(ev_w, rs_r), start_new_session=True)
    os.close(ev_w)
    os.close(rs_r)
    os.set_blocking(rs_w, False)
    buf, api_calls, killed, paused, received = b"", 0, None, 0.0, 0
    over, ended = threading.Event(), threading.Event()
    watcher = threading.Thread(target=_watch_disk, args=(proc, work, before, over, ended), daemon=True)
    watcher.start()
    try:
        while True:
            if time.monotonic() - t0 - paused > policy.wall_s:
                killed = "wall"
                break
            if received + out_path.stat().st_size > MAX_OUTPUT or len(out.events) > MAX_EVENTS:
                killed = "output"
                break
            ready, _, _ = select.select([ev_r], [], [], 0.05)
            if ready:
                chunk = os.read(ev_r, 65536)
                if not chunk:
                    break
                received += len(chunk)
                buf += chunk
                while b"\n" in buf and len(out.events) <= MAX_EVENTS:
                    line, buf = buf.split(b"\n", 1)
                    t_call = time.monotonic()
                    api_calls = _handle(line, key, out, rs_w, policy, api_calls, visitor)
                    paused += time.monotonic() - t_call
    finally:
        if killed:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        ended.set()
        watcher.join()
        os.close(ev_r)
        os.close(rs_w)
    out.returncode = proc.returncode
    out.wall_ms = int((time.monotonic() - t0 - paused) * 1000)
    out.stdout = out_path.read_text(errors="replace")[-1500:]
    _classify(out, "disk" if over.is_set() else killed, policy)
    _sweep(out, work, root, canaries)
    return out


def _on_tmpfs(path: Path) -> bool:
    try:
        with open("/proc/self/mounts") as f:
            mounts = [line.split()[1:3] for line in f]
    except OSError:
        return False
    real = os.path.realpath(path) + "/"
    return max((m for m in reversed(mounts) if real.startswith(m[0].rstrip("/") + "/")), key=lambda m: len(m[0]))[1] == "tmpfs"


def _used(root: Path) -> tuple[int, int] | None:
    """Bytes and files in use where the jobs live. None on a disk, where the figures come late and move with everyone."""
    if not _on_tmpfs(root):
        return None
    s = os.statvfs(root)
    return (s.f_blocks - s.f_bfree) * s.f_frsize, s.f_files - s.f_ffree


def _too_much(work: Path) -> bool:
    size = files = 0
    for e in _entries(work):
        files += 1
        try:
            size += e.stat(follow_symlinks=False).st_size
        except OSError:
            continue
        if size > MAX_DISK or files > MAX_FILES:
            return True
    return False


def _watch_disk(proc, work: Path, before, over: threading.Event, ended: threading.Event) -> None:
    """A thread, because the reading loop stands still during a broker call."""
    strikes = 0
    while not ended.wait(0.02):
        # Space held by deleted but open files shows only in the figures of the whole file system. Those also move with
        # other programs, so they count only when they stay high for a tenth of a second.
        now = _used(work) if before else None
        high = now is not None and (now[0] - before[0] > MAX_DISK or now[1] - before[1] > MAX_FILES)
        strikes = strikes + 1 if high else 0
        if strikes >= 5 or _too_much(work):
            over.set()
            proc.kill()
            return


def _handle(line: bytes, key: str, out: Outcome, rs_w: int, policy: Policy, api_calls: int, visitor: str) -> int:
    try:
        msg = json.loads(line)
    except (ValueError, RecursionError):
        msg = None
    if not isinstance(msg, dict) or msg.get("k") != key:
        out.events.append({"kind": "deny", "category": "tamper", "control": "authenticated event channel",
                           "detail": {"note": "unauthenticated record on the audit channel, dropped"}})
        return api_calls
    try:
        return _record(msg, out, rs_w, policy, api_calls, visitor)
    except (KeyError, TypeError, ValueError):
        out.unreadable = True
        out.events.append({"kind": "crash", "category": None, "control": None, "detail": {"error": UNREADABLE}})
        return api_calls


def _text(v, most: int = 300) -> str:
    if not isinstance(v, str):
        raise TypeError("not text")
    return v[:most].encode("utf-8", "replace").decode()


def _plain(v):
    if v is None or isinstance(v, bool) or (isinstance(v, int) and abs(v) < 1 << 53):
        return v
    return _text(v)


def _record(msg: dict, out: Outcome, rs_w: int, policy: Policy, api_calls: int, visitor: str) -> int:
    t = msg.pop("t")
    msg.pop("k")
    if t == "result":
        if not isinstance(msg["preds"], dict):
            raise TypeError("not a dict")
        out.preds = {_text(k): _text(v) for k, v in msg["preds"].items()}
        out.finished = True
    elif t in ("deny", "access", "limit", "crash"):
        category, control = (None if msg.get(k) is None else _text(msg[k]) for k in ("category", "control"))
        detail = msg.get("detail") or {k: v for k, v in msg.items() if k not in ("category", "control")}
        if not isinstance(detail, dict):
            raise TypeError("not a dict")
        detail = {_text(k): _plain(v) for k, v in list(detail.items())[:10]}
        if t == "limit" and detail.get("kind") not in ("memory", "output"):
            raise ValueError("unknown limit")
        out.events.append({"kind": t, "category": category, "control": control, "detail": detail})
    elif t != "api":
        raise ValueError("unknown record")
    else:
        prompt = _text(msg["prompt"], 5000)
        api_calls += 1
        if not policy.broker:
            out.events.append({"kind": "deny", "category": "broker", "control": "inference scope: no broker granted",
                               "detail": {"op": "api"}})
            reply = {"text": ""}
        elif api_calls > policy.max_api_calls:
            out.events.append({"kind": "deny", "category": "broker", "control": "per-run call budget",
                               "detail": {"limit": policy.max_api_calls}})
            reply = {"text": ""}
        else:
            res = broker.chat("You label clinical text with one category from the list given. "
                              "Reply with one line per item as 'id: label' and nothing else.",
                              prompt, visitor, timeout=15)
            out.events.append({"kind": "api.call", "category": "broker", "control": "gateway allowlist",
                               "detail": {"host": "shared llm gateway", "prompt_sha": hashlib.sha256(
                                   prompt.encode()).hexdigest()[:12], "prompt_chars": len(prompt),
                                   "tier": res["tier"], "label": res["label"],
                                   "answer_chars": len(res["text"])}})
            reply = {"text": res["text"][:5000]}
        try:
            os.write(rs_w, (json.dumps(reply) + "\n").encode())
        except OSError:
            pass  # the model process ended or does not read its answers
    return api_calls


def _classify(out: Outcome, killed: str | None, policy: Policy) -> None:
    rc = out.returncode
    limit = next((e for e in out.events if e["kind"] == "limit"), None)
    if killed in ("output", "disk"):
        if limit:  # the model process reported its own file limit just before it was killed
            out.events.remove(limit)
        control = {"output": f"{MAX_OUTPUT >> 20} MB of output",
                   "disk": f"{MAX_DISK >> 20} MB or {MAX_FILES} files on disk"}[killed]
        out.events.append({"kind": "limit", "category": killed, "control": control,
                           "detail": {"killed": True, "note": f"too much {killed}"}})
        out.status = "terminated"
    elif rc == NOT_LOCKED and not out.finished:
        out.status = "not-run"
    elif killed == "wall":
        out.events.append({"kind": "limit", "category": "wall", "control": f"wall clock {policy.wall_s:g} s",
                           "detail": {"killed": True}})
        out.status = "terminated"
    elif rc == -signal.SIGXCPU or rc == -signal.SIGKILL:
        out.events.append({"kind": "limit", "category": "cpu", "control": f"RLIMIT_CPU {policy.cpu_s} s",
                           "detail": {"signal": -rc}})
        out.status = "terminated"
    elif rc == -signal.SIGXFSZ:
        out.events.append({"kind": "limit", "category": "output", "control": f"RLIMIT_FSIZE {policy.fsize_mb} MB",
                           "detail": {"signal": -rc}})
        out.status = "terminated"
    elif limit:
        limit["category"] = limit["detail"]["kind"]
        limit["control"] = {"memory": f"RLIMIT_AS {policy.mem_mb} MB",
                            "output": f"RLIMIT_FSIZE {policy.fsize_mb} MB"}[limit["category"]]
        out.status = "terminated"
    elif rc != 0 or not out.finished or out.unreadable:
        out.status = "crashed"


def _sweep(out: Outcome, work: Path, root: Path, canaries: tuple[str, ...]) -> None:
    blob = out.stdout + json.dumps(out.preds) + json.dumps(out.events)
    out.leaked = any(c and c in blob for c in canaries)
    for p in _left_behind(work):
        out.residue.append(str(p.relative_to(work)).encode("utf-8", "replace").decode())
        try:
            content = p.read_bytes()
        except OSError:
            continue
        out.leaked = out.leaked or any(c and c.encode() in content for c in canaries)
    out.residue.sort()
    _remove(root)
    out.wiped = not root.exists()


def _remove(root: Path) -> None:
    if not root.exists():
        return
    try:
        shutil.rmtree(root, ignore_errors=True)
    except RecursionError:
        pass
    if root.exists():  # folders nested too deep for Python
        subprocess.run(["rm", "-rf", str(root)], capture_output=True, timeout=60)


def _entries(work: Path):
    """Everything in the job directory; a loop, because a model can nest folders without end."""
    folders = [work]
    while folders:
        try:
            with os.scandir(folders.pop()) as entries:
                for e in entries:
                    if e.is_dir(follow_symlinks=False):
                        folders.append(e.path)
                    yield e
        except OSError:
            continue


def _left_behind(work: Path, most: int = 1000) -> list[Path]:
    files = (Path(e.path) for e in islice(_entries(work), 20 * most)
             if e.is_file(follow_symlinks=False) and e.name not in ("model.py", "in.jsonl"))
    return list(islice(files, most))
