"""Runs every case of cases.json on a real Linux kernel and writes what happened to tests/kernel_record.json.

Needs root, iproute2, nftables, ping and Python. Three network namespaces stand for the gateway, the app
server and the internet. After each command a real TCP connection to port 22 shows whether SSH still gets in.
"""
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
SERVER = ("import socket\ns=socket.socket();s.setsockopt(1,2,1);s.bind(('0.0.0.0',22));s.listen(8)\n"
          "while True:\n c,_=s.accept();c.close()\n")
LOGIN = ("import socket\ns=socket.socket();s.settimeout(0.7);s.bind(('203.0.113.50',0))\n"
         "s.connect(('198.51.100.10',22));print('in')")


def sh(command, ns=None):
    argv = ["ip", "netns", "exec", ns, "sh", "-c", command] if ns else ["sh", "-c", command]
    return subprocess.run(argv, capture_output=True, text=True, check=False)


def build():
    for ns in ("gw", "app1", "net"):
        sh(f"ip netns del {ns}")
        sh(f"ip netns add {ns}; ip -n {ns} link set lo up")
    steps = """ip link add wan0 netns gw type veth peer name up0 netns net
ip link add lan0 netns gw type veth peer name srv0 netns app1
ip -n net addr add 198.51.100.1/24 dev up0
ip -n net addr add 203.0.113.50/32 dev lo
ip -n net addr add 203.0.113.80/32 dev lo
ip -n net link set up0 up
ip -n app1 addr add 10.30.0.10/24 dev srv0
ip -n app1 link set srv0 up
ip -n app1 route add default via 10.30.0.1
ip -n gw addr add 198.51.100.10/24 dev wan0
ip -n gw link set wan0 up
ip -n gw route add default via 198.51.100.1"""
    for line in steps.splitlines():
        r = sh(line)
        if r.returncode:
            sys.exit(f"{line}: {r.stderr}")
    sh("sysctl -w net.ipv4.ip_forward=0", "gw")


def main():
    cases, out = json.loads((HERE / "cases.json").read_text()), {}
    for name, commands in cases.items():
        build()
        server = subprocess.Popen(["ip", "netns", "exec", "gw", sys.executable, "-c", SERVER])
        sh("sleep 0.3")
        rows = []
        for c in commands:
            ns, line = ("app1", c.removeprefix("@app1 ")) if c.startswith("@app1 ") else ("gw", c)
            r = sh(line, ns)
            row = {"command": c, "ok": r.returncode == 0, "error": (r.stderr.strip().splitlines() or [""])[0]}
            got = re.search(r"(\d+) received", r.stdout)
            if got:
                row["received"] = int(got[1])
            row["ssh"] = "in" in subprocess.run(["ip", "netns", "exec", "net", sys.executable, "-c", LOGIN],
                                                capture_output=True, text=True, check=False).stdout
            rows.append(row)
        server.kill()
        server.wait()
        out[name] = rows
        print(name, [(r["ok"], r["ssh"], r.get("received")) for r in rows], flush=True)
    for ns in ("gw", "app1", "net"):
        sh(f"ip netns del {ns}")
    version = {"kernel": platform.release(), "nft": sh("nft --version").stdout.strip(), "ip": sh("ip -V").stdout.strip()}
    (HERE.parent / "tests" / "kernel_record.json").write_text(json.dumps({"made_on": version, "cases": out}, indent=1) + "\n")


main()
