"""Runs the program twice behind real nginx, as each side would set it up, and sends both the same requests.

Side A is set up from the Beanstalk files. Side B is set up only from the generated manifests.
"""

import contextlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .beanstalk import ENV, RDS
from .translate import APP_PORT, CRON, MKDIR, REF, TIME_ZONE, resource_value, secret_id

MB = 1024 * 1024


@dataclass
class Side:
    env: dict
    folders: list
    nginx: list
    health_path: str
    accepts: set
    jobs: list = field(default_factory=list)
    reachable: bool = True


def beanstalk_side(config, service):
    env = {"ASPNETCORE_ENVIRONMENT": "Production", "TZ": "Etc/UTC"}
    folders, jobs = [], []
    for s in config.group(ENV):
        ref = REF.fullmatch(s.value)
        env[s.name] = resource_value(config, ref[1]) if ref else s.value
    if config.group(RDS):
        # Beanstalk sets these itself for a database attached to the environment.
        env.update(RDS_HOSTNAME=f"{service}.attached-database.internal", RDS_PORT="1433",
                   RDS_USERNAME=config.find(RDS, "DBUser").value,
                   RDS_PASSWORD=config.find(RDS, "DBPassword").value)
    for s in config.group("commands") + config.group("container_commands"):
        if found := MKDIR.match(s.value):
            folders.append(found[1])
        if found := TIME_ZONE.match(s.value):
            env["TZ"] = found[1]
    for s in config.group("files"):
        if found := CRON.match(s.value):
            jobs.append(found[2])
    nginx = [f"{s.name} {s.value};" for s in config.group("nginx")]
    process = "aws:elasticbeanstalk:environment:process:default"
    path, codes = config.find(process, "HealthCheckPath"), config.find(process, "MatcherHTTPCode")
    accepts = set()
    for part in (codes.value if codes else "200").split(","):
        low, _, high = part.partition("-")
        accepts.update(range(int(low), int(high or low) + 1))
    return Side(env, folders, nginx, path.value if path else "/", accepts, jobs)


def eks_side(files, secret_store):
    """Only the generated files and the stand-in for Secrets Manager go in."""
    docs = {d["kind"]: d for name, text in files.items() if name.startswith("k8s/")
            for d in yaml.safe_load_all(text)}
    pod = docs["Deployment"]["spec"]["template"]["spec"]
    container = pod["containers"][0]
    env = {"TZ": "Etc/UTC"}
    for ref in container.get("envFrom", []):
        if ref["configMapRef"]["name"] == docs["ConfigMap"]["metadata"]["name"]:
            env.update(docs["ConfigMap"].get("data") or {})
    provider = docs["SecretProviderClass"]["spec"]
    objects = {o["objectAlias"]: o["objectName"]
               for o in yaml.safe_load(provider["parameters"]["objects"]) or []}
    synced = {(s["secretName"], d["key"]): objects.get(d["objectName"])
              for s in provider["secretObjects"] for d in s["data"]}
    for item in container["env"]:
        if "value" in item:
            env[item["name"]] = item["value"]
        else:
            ref = item["valueFrom"]["secretKeyRef"]
            env[item["name"]] = secret_store.get(synced.get((ref["name"], ref["key"])), "")
    empty = {v["name"] for v in pod["volumes"] if "emptyDir" in v}
    folders = [m["mountPath"] for m in container["volumeMounts"] if m["name"] in empty]
    annotations = docs["Ingress"]["metadata"].get("annotations", {})
    # 1m is the controller's default when the annotation is absent.
    nginx = [f"client_max_body_size {annotations.get('nginx.org/client-max-body-size', '1m')};",
             annotations.get("nginx.org/server-snippets", "")]
    jobs = []
    if "CronJob" in docs:
        url = docs["CronJob"]["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["args"][-1]
        jobs.append(re.sub(r"^http://[^/]+", "", url))
    probe = container["readinessProbe"]["httpGet"]
    port = docs["Service"]["spec"]["ports"][0]["targetPort"]
    reachable = port == probe["port"] == int(env.get("ASPNETCORE_HTTP_PORTS", APP_PORT))
    return Side(env, folders, nginx, probe["path"], set(range(200, 400)), jobs, reachable)


def secret_store(config, service):
    names = {"DBPassword": "RDS_PASSWORD"}
    return {secret_id(service, names.get(s.name, s.name)): s.value for s in config.secrets()}


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(port, process, what):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), 0.2):
            return
        time.sleep(0.05)
    raise RuntimeError(f"{what} did not start")


def _service_command(service):
    binary = os.environ.get("SERVICE_BIN", "/app/service/lending-service")
    return [*(["dotnet"] if binary.endswith(".dll") else []), binary, service]


@contextlib.contextmanager
def running(side, service):
    """The program and its proxy for one side; yields the proxy's port."""
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        for folder in side.folders:
            (work / "root" / folder.lstrip("/")).mkdir(parents=True)
        app_port, proxy_port = _free_port(), _free_port()
        env = {k: os.environ[k] for k in ("PATH", "DOTNET_ROOT", "HOME") if k in os.environ}
        env.update(side.env)
        env.update(ASPNETCORE_URLS=f"http://127.0.0.1:{app_port}", SANDBOX_ROOT=str(work / "root"),
                   DOTNET_GCHeapHardLimit="0x4000000", DOTNET_gcServer="0", DOTNET_EnableDiagnostics="0")
        upstream = app_port if side.reachable else 9
        conf = work / "nginx.conf"
        temp = "".join(f"{kind}_temp_path {work}/{kind};"
                       for kind in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))
        conf.write_text(
            # As root (a developer's machine) the workers would not reach the private temp folder.
            f"{'user root; ' if os.geteuid() == 0 else ''}"
            f"daemon off; pid {work}/nginx.pid; error_log {work}/error.log; worker_processes 1;\n"
            f"events {{ worker_connections 32; }}\n"
            f"http {{ access_log off; {temp}\n"
            f"server {{ listen 127.0.0.1:{proxy_port};\n{chr(10).join(side.nginx)}\n"
            f"location / {{ proxy_pass http://127.0.0.1:{upstream}; proxy_set_header Host $host; }} }} }}\n")
        started = []
        try:
            program = subprocess.Popen(_service_command(service), env=env, cwd=work,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            started.append(program)
            _wait(app_port, program, "the program")
            proxy = subprocess.Popen(
                [shutil.which("nginx") or "/usr/sbin/nginx", "-p", str(work), "-c", str(conf),
                 "-e", str(work / "error.log")],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            started.append(proxy)
            _wait(proxy_port, proxy, "nginx")
            yield proxy_port
        finally:
            for process in reversed(started):
                process.terminate()
            for process in started:
                try:
                    process.wait(10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def send(port, method, path, size=0):
    """One HTTP request. A body waits for "100 Continue", so a proxy can refuse it first."""
    head = f"{method} {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
    if method == "POST":
        head += f"Content-Length: {size}\r\n" + ("Expect: 100-continue\r\n" if size else "")
    with socket.create_connection(("127.0.0.1", port), 20) as sock:
        sock.sendall(head.encode() + b"\r\n")
        if size:
            first = sock.recv(25, socket.MSG_PEEK)
            if b" 100 " in first:
                sock.recv(len(b"HTTP/1.1 100 Continue\r\n\r\n"), socket.MSG_WAITALL)
                sock.sendall(b"x" * size)
        response = http.client.HTTPResponse(sock, method=method)
        response.begin()
        raw = response.read()
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        return {"status": response.status, "body": body,
                "frame": response.getheader("X-Frame-Options")}


# id, what is asked, method, path, body size, the fix that answers a difference
REQUESTS = {
    "loan-docs": [
        ("large-upload", "Upload a 12 MB closing document", "POST", "/api/documents", 12 * MB,
         "upload-limit"),
        ("preview", "Make a page preview of a pay stub", "POST", "/api/page-previews", 200 * 1024,
         "preview-folder"),
        ("scan", "Send a document to the virus scan", "POST", "/api/scan-requests", 0, "scan-queue"),
        ("info", "Read the branch settings", "GET", "/api/info", 0, "info"),
    ],
    "payoff-quote": [
        ("quote", "Ask for a loan's payoff quote", "GET", "/api/quote?loan=LN-1001", 0, "database"),
        ("payoff-date", "Date a quote asked at 8:30 PM Chicago time", "GET",
         "/api/payoff-date?at=2027-01-15T02:30:00Z", 0, "time-zone"),
        ("quote-page", "Open the quote page", "GET", "/quote-page", 0, "frame-header"),
        ("info", "Read the service settings", "GET", "/api/info", 0, "info"),
    ],
    "rate-import": [
        ("night", "Let one night pass, then read the rates' date", "GET", "/api/rates", 0, "nightly-job"),
        ("rate-sheet", "Send a rate sheet by hand", "POST", "/api/rate-sheets", 40 * 1024, "archive-folder"),
        ("alert", "Report a failed import", "POST", "/api/alerts/test", 0, "alert-topic"),
        ("info", "Read the service settings", "GET", "/api/info", 0, "info"),
    ],
}


def _run(side, service):
    answers = {}
    with running(side, service) as port:
        health = send(port, "GET", side.health_path)
        health["healthy"] = health["status"] in side.accepts
        health["path"] = side.health_path
        answers["health"] = health
        for key, _, method, path, size, _ in REQUESTS[service]:
            if key == "night":
                for job in side.jobs:
                    send(port, "POST", job)
            answers[key] = send(port, method, path, size)
    return answers


def compare(beanstalk, eks, service):
    first, second = _run(beanstalk, service), _run(eks, service)
    titles = [("health", "The health check", "GET", beanstalk.health_path, 0, "health")]
    results = []
    for key, title, method, path, size, cause in titles + REQUESTS[service]:
        a, b = first[key], second[key]
        if key == "health":
            differs = a["healthy"] != b["healthy"]
            shown = eks.health_path
            path = path if path == shown else f"{path} then {shown}"
        else:
            differs = (a["status"], a["body"]) != (b["status"], b["body"])
            # The added header rides on every answer; only the page that can be framed is judged by it.
            differs = differs or (key == "quote-page" and a["frame"] != b["frame"])
        results.append({"id": key, "title": title, "sent": f"{method} {path}", "bytes": size,
                        "differs": differs, "beanstalk": a, "eks": b, "cause": cause if differs else None})
    return results
