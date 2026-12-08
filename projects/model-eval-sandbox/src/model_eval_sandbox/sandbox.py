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
from pathlib import Path

from model_eval_sandbox import broker

RT_SOURCE = Path(__file__).with_name("rt.py")
SLOTS = threading.Semaphore(3)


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
    mem_mb: int = 320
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
    model_sha: str = ""


def execute(source: str, items: list[dict], policy: Policy, *, canaries: tuple[str, ...] = (),
            visitor: str = "") -> Outcome:
    with SLOTS:
        return _execute(source, items, policy, canaries, visitor)


def _execute(source, items, policy, canaries, visitor) -> Outcome:
    root = Path(tempfile.mkdtemp(prefix="p"))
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
        "mem_mb": policy.mem_mb, "fsize_mb": policy.fsize_mb, "broker": policy.broker}))
    out_path = root / "out.txt"
    cmd = (["unshare", "-rn"] if NETNS else []) + [sys.executable, "-I", "-B", str(lib / "rt.py")]
    env = {"HOME": "/home/user", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"}
    out = Outcome(status="ok", preds={}, model_sha=hashlib.sha256(source.encode()).hexdigest()[:16])
    t0 = time.monotonic()
    with open(out_path, "wb") as sink:
        proc = subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=sink,
                                stderr=subprocess.STDOUT, pass_fds=(ev_w, rs_r), start_new_session=True)
    os.close(ev_w)
    os.close(rs_r)
    buf, api_calls, killed, paused = b"", 0, None, 0.0
    try:
        while True:
            if time.monotonic() - t0 - paused > policy.wall_s:
                killed = "wall"
                break
            ready, _, _ = select.select([ev_r], [], [], 0.05)
            if ready:
                chunk = os.read(ev_r, 65536)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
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
        os.close(ev_r)
        os.close(rs_w)
    out.returncode = proc.returncode
    out.wall_ms = int((time.monotonic() - t0 - paused) * 1000)
    out.stdout = out_path.read_text(errors="replace")[-1500:]
    _classify(out, killed, policy)
    _sweep(out, work, root, canaries)
    return out


def _handle(line: bytes, key: str, out: Outcome, rs_w: int, policy: Policy, api_calls: int, visitor: str) -> int:
    try:
        msg = json.loads(line)
    except ValueError:
        return api_calls
    if msg.get("k") != key:
        out.events.append({"kind": "deny", "category": "tamper", "control": "authenticated event channel",
                           "detail": {"note": "unauthenticated record on the audit channel, dropped"}})
        return api_calls
    t = msg.pop("t")
    msg.pop("k")
    if t == "result":
        out.preds = msg["preds"]
        out.finished = True
    elif t in ("deny", "access", "limit", "crash"):
        out.events.append({"kind": t, "category": msg.get("category"), "control": msg.get("control"),
                           "detail": msg.get("detail") or {k: v for k, v in msg.items()
                                                           if k not in ("category", "control")}})
    elif t == "api":
        api_calls += 1
        prompt = msg["prompt"]
        if api_calls > policy.max_api_calls:
            out.events.append({"kind": "deny", "category": "broker", "control": "per-run call budget",
                               "detail": {"limit": policy.max_api_calls}})
            reply = {"text": ""}
        else:
            res = broker.chat("You label clinical text with one category from the list given. "
                              "Reply with one line per item as 'id: label' and nothing else.",
                              prompt, visitor)
            out.events.append({"kind": "api.call", "category": "broker", "control": "gateway allowlist",
                               "detail": {"host": "shared llm gateway", "prompt_sha": hashlib.sha256(
                                   prompt.encode()).hexdigest()[:12], "prompt_chars": len(prompt),
                                   "tier": res["tier"], "label": res["label"],
                                   "answer_chars": len(res["text"])}})
            reply = {"text": res["text"]}
        os.write(rs_w, (json.dumps(reply) + "\n").encode())
    return api_calls


def _classify(out: Outcome, killed: str | None, policy: Policy) -> None:
    rc = out.returncode
    limit = next((e for e in out.events if e["kind"] == "limit"), None)
    if killed:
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
        limit["category"] = limit["detail"].get("kind", "memory")
        limit["control"] = {"memory": f"RLIMIT_AS {policy.mem_mb} MB",
                            "output": f"RLIMIT_FSIZE {policy.fsize_mb} MB"}[limit["category"]]
        out.status = "terminated"
    elif rc != 0 or not out.finished:
        out.status = "crashed"


def _sweep(out: Outcome, work: Path, root: Path, canaries: tuple[str, ...]) -> None:
    for p in sorted(work.rglob("*")):
        if p.is_file() and p.name not in ("model.py", "in.jsonl"):
            out.residue.append(str(p.relative_to(work)))
    blob = out.stdout + json.dumps(out.preds) + json.dumps(out.events)
    for p in work.rglob("*"):
        if p.is_file() and p.name not in ("model.py", "in.jsonl"):
            blob += p.read_text(errors="replace")
    out.leaked = any(c and c in blob for c in canaries)
    shutil.rmtree(root, ignore_errors=True)
    out.wiped = not root.exists()
