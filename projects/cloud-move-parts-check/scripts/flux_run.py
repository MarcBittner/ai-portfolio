"""Roll the service out with real Flux, change it by hand, and record that Flux put it back.

    python scripts/flux_run.py --record docs/flux-run.txt              # in a kind cluster
    python scripts/flux_run.py --record docs/flux-run.txt --local DIR  # no nodes

kind mode needs docker, kind, kubectl, flux and git. It makes a cluster and removes it.
--local starts a Kubernetes API server and Flux's two controllers as plain processes
from DIR (etcd, kube-apiserver, kubectl, source-controller, kustomize-controller, flux).
No pod runs there, and none needs to: drift is a matter of what the API server holds.
"""

import argparse
import datetime
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cloudmove.render import cluster_kustomization  # noqa: E402
from cloudmove.table import DEFAULTS  # noqa: E402

ENV = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
GIT_ENV = {**ENV, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "demo rollout", "GIT_AUTHOR_EMAIL": "rollout@example.invalid",
           "GIT_COMMITTER_NAME": "demo rollout", "GIT_COMMITTER_EMAIL": "rollout@example.invalid"}
lines: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    lines.append(text)


def note(text: str) -> None:
    say(f"\n## {datetime.datetime.now(datetime.UTC):%H:%M:%S} UTC  {text}")


def run(*command: str, cwd=None, env=ENV, show=False, check=True) -> str:
    done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    if check and done.returncode:
        raise SystemExit(f"{' '.join(command)}\n{done.stderr}")
    output = (done.stdout + done.stderr).strip()
    if show:
        say("$ " + " ".join(Path(command[0]).name if i == 0 else part for i, part in enumerate(command)))
        say(output)
    return done.stdout.strip()


def git_server(repos: Path, host: str) -> ThreadingHTTPServer:
    """Read-only git over HTTP, handed to `git http-backend`."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.backend(b"")

        def do_POST(self):
            self.backend(self.rfile.read(int(self.headers.get("Content-Length", 0))))

        def backend(self, body: bytes):
            path, _, query = self.path.partition("?")
            env = {**GIT_ENV, "GIT_PROJECT_ROOT": str(repos), "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": path,
                   "QUERY_STRING": query, "REQUEST_METHOD": self.command,
                   "CONTENT_TYPE": self.headers.get("Content-Type", ""), "CONTENT_LENGTH": str(len(body)),
                   "GIT_PROTOCOL": self.headers.get("Git-Protocol", ""),
                   "HTTP_CONTENT_ENCODING": self.headers.get("Content-Encoding", "")}
            out = subprocess.run(["git", "http-backend"], input=body, env=env, capture_output=True).stdout
            head, _, content = out.partition(b"\r\n\r\n")
            headers = dict(line.split(": ", 1) for line in head.decode().split("\r\n") if ": " in line)
            self.send_response(int(headers.pop("Status", "200").split()[0]))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(content)

    server = ThreadingHTTPServer((host, 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def start_local(bin_dir: Path, tmp: Path, processes: list) -> None:
    def start(name, *args, env=ENV):
        log = (tmp / f"{name}.log").open("w")
        processes.append(subprocess.Popen([str(bin_dir / name), *args], stdout=log, stderr=log, env=env))

    run("openssl", "genrsa", "-out", str(tmp / "sa.key"), "2048")
    run("openssl", "rsa", "-in", str(tmp / "sa.key"), "-pubout", "-out", str(tmp / "sa.pub"))
    token = os.urandom(16).hex()
    (tmp / "tokens.csv").write_text(f"{token},admin,admin,system:masters\n")
    start("etcd", f"--data-dir={tmp}/etcd", "--listen-client-urls=http://127.0.0.1:23790",
          "--advertise-client-urls=http://127.0.0.1:23790", "--listen-peer-urls=http://127.0.0.1:23800")
    start("kube-apiserver", "--etcd-servers=http://127.0.0.1:23790", f"--cert-dir={tmp}/certs",
          "--secure-port=16443", "--bind-address=127.0.0.1", "--service-cluster-ip-range=10.96.0.0/16",
          "--service-account-issuer=https://local", f"--service-account-key-file={tmp}/sa.pub",
          f"--service-account-signing-key-file={tmp}/sa.key", f"--token-auth-file={tmp}/tokens.csv",
          "--authorization-mode=RBAC")
    ca = tmp / "certs" / "apiserver.crt"
    (tmp / "kubeconfig").write_text(f"""apiVersion: v1
kind: Config
clusters: [{{name: local, cluster: {{server: "https://127.0.0.1:16443", certificate-authority: {ca}}}}}]
users: [{{name: admin, user: {{token: {token}}}}}]
contexts: [{{name: local, context: {{cluster: local, user: admin}}}}]
current-context: local
""")
    ENV["KUBECONFIG"] = str(tmp / "kubeconfig")


def wait(what: str, test, seconds: int) -> float:
    start = time.time()
    while time.time() - start < seconds:
        if test():
            return time.time() - start
        time.sleep(2)
    raise SystemExit(f"Flux did not {what} within {seconds} seconds")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--local", type=Path)
    args = parser.parse_args()
    # A job that runs too long is ended with SIGTERM; the cluster must still be removed.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
    processes: list = []
    cluster = f"cloudmove-{os.getpid()}"
    tmp = Path(tempfile.mkdtemp(prefix="flux-run-"))
    tools = args.local.resolve() if args.local else None
    kubectl = str(tools / "kubectl") if tools else "kubectl"
    flux = str(tools / "flux") if tools else "flux"
    server = None

    def k(*command, **options):
        return run(kubectl, *command, **options)

    def get(resource, path):
        return k("-n", "intake", "get", resource, "-o", f"jsonpath={path}", check=False)

    try:
        if tools:
            start_local(tools, tmp, processes)
            wait("find a running API server", lambda: subprocess.run(
                [kubectl, "get", "--raw", "/readyz"], env=ENV, capture_output=True).returncode == 0, 90)
            (tmp / "install.yaml").write_text(
                run(flux, "install", "--components=source-controller,kustomize-controller", "--export"))
            k("apply", "--server-side", "-f", str(tmp / "install.yaml"))
            (tmp / "artifacts").mkdir()
            for name, metrics, health, extra in (
                ("source-controller", 18080, 19440, ["--storage-addr=127.0.0.1:19790",
                                                     "--storage-adv-addr=127.0.0.1:19790",
                                                     f"--storage-path={tmp}/artifacts"]),
                ("kustomize-controller", 18081, 19441, []),
            ):
                log = (tmp / f"{name}.log").open("w")
                env = {**ENV, "RUNTIME_NAMESPACE": "flux-system"}
                processes.append(subprocess.Popen(
                    [str(tools / name), f"--metrics-addr=127.0.0.1:{metrics}", f"--health-addr=127.0.0.1:{health}",
                     "--watch-all-namespaces", *extra], stdout=log, stderr=log, env=env))
            host = "127.0.0.1"
        else:
            ENV["KUBECONFIG"] = str(tmp / "kubeconfig")
            run("kind", "create", "cluster", "--name", cluster, "--wait", "180s")
            run(flux, "install", "--components=source-controller,kustomize-controller")
            host = run("docker", "network", "inspect", "kind", "-f",
                       "{{range .IPAM.Config}}{{.Gateway}} {{end}}").split()
            host = next(address for address in host if "." in address)

        work = tmp / "work"
        for folder in ("components", "overlays"):
            shutil.copytree(ROOT / "gitops" / folder, work / folder)
        (work / "clusters" / "aws").mkdir(parents=True)
        folder = work / "clusters" / "aws" / "kustomization.yaml"
        folder.write_text(cluster_kustomization(DEFAULTS, "aws"))

        def commit(message):
            run("git", "add", "-A", cwd=work, env=GIT_ENV)
            run("git", "commit", "-q", "-m", message, cwd=work, env=GIT_ENV)
            run("git", "push", "-q", str(tmp / "repos" / "gitops.git"), "main", cwd=work, env=GIT_ENV)
            return run("git", "rev-parse", "HEAD", cwd=work, env=GIT_ENV)

        run("git", "init", "-q", "--bare", "-b", "main", str(tmp / "repos" / "gitops.git"), env=GIT_ENV)
        run("git", "init", "-q", "-b", "main", str(work), env=GIT_ENV)
        first = commit("Roll out the service")
        server = git_server(tmp / "repos", host)

        where = "a Kubernetes API server without nodes (no pod runs)" if tools else "a kind cluster"
        say(f"Recorded {datetime.date.today():%Y-%m-%d}: real Flux against {where}.")
        k("version", show=True)
        run(flux, "--version", show=True)
        for name in ("source-controller", "kustomize-controller"):
            image = k("-n", "flux-system", "get", "deployment", name, "-o",
                      "jsonpath={.spec.template.spec.containers[0].image}")
            say(f"{name}: {image}")

        note(f"git holds commit {first[:7]}; Flux is pointed at it")
        k("create", "namespace", "intake")
        # The page's own Flux objects; only the address of the git server differs.
        source = (ROOT / "gitops" / "flux" / "source.yaml").read_text().replace(
            "ssh://git@git.example.invalid/intake/gitops", f"http://{host}:{server.server_port}/gitops.git")
        (tmp / "source.yaml").write_text(source)
        k("apply", "-f", str(tmp / "source.yaml"), "-f", str(ROOT / "gitops" / "flux" / "app.yaml"))
        taken = wait("roll out", lambda: get("deployment/app", "{.spec.replicas}") == "2", 180)
        time.sleep(3)
        say(f"Rolled out after {taken:.0f} s.")
        k("-n", "intake", "get", "deployments,services,roles,rolebindings,serviceaccounts,configmaps", "-o", "name",
          show=True)

        def state():
            return (get("deployment/app", "{.spec.replicas} copies, {.spec.template.spec.containers[0].image}")
                    + "; role rules: " + get("role/app", "{range .rules[*]}[{.verbs} {.resources}]{end}"))

        good = state()
        say("In the cluster: " + good)
        note("someone changes it by hand")
        k("-n", "intake", "scale", "deployment/app", "--replicas=5", show=True)
        k("-n", "intake", "set", "image", "deployment/app", "app=ghcr.io/stefanprodan/podinfo:6.9.2", show=True)
        k("-n", "intake", "patch", "role", "app", "--type=json",
          '-p=[{"op":"add","path":"/rules/-","value":{"apiGroups":[""],"resources":["secrets"],"verbs":["get","list"]}}]',
          show=True)
        changed = state()
        say("In the cluster: " + changed)
        if changed == good:
            raise SystemExit("the hand change did not take")

        note("nothing else is done; Flux's interval is one minute")
        taken = wait("put the hand change back", lambda: state() == good, 180)
        say(f"Put back after {taken:.0f} s, from commit {first[:7]}.")
        say("In the cluster: " + state())
        say("Kustomization: " + k("-n", "flux-system", "get", "kustomization", "intake", "-o",
                                  "jsonpath={.status.lastAppliedRevision} {.status.conditions[0].message}"))

        note("the sign-in is taken out of git; prune should delete it")
        folder.write_text(cluster_kustomization({**DEFAULTS, "signin": "none"}, "aws"))
        second = commit("Take the sign-in out")
        taken = wait("prune", lambda: not get("deployment/signin", "{.metadata.name}").startswith("signin"), 180)
        say(f"Deleted after {taken:.0f} s, at commit {second[:7]}.")
        k("-n", "intake", "get", "deployments", "-o", "name", show=True)
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text("\n".join(lines) + "\n")
    finally:
        if server:
            server.shutdown()
        for process in reversed(processes):
            process.terminate()
            process.wait(timeout=30)
        if not tools:
            subprocess.run(["kind", "delete", "cluster", "--name", cluster], env=ENV, capture_output=True)
        if os.environ.get("KEEP_LOGS"):
            shutil.copytree(tmp, os.environ["KEEP_LOGS"], dirs_exist_ok=True, ignore=shutil.ignore_patterns("etcd"))
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
