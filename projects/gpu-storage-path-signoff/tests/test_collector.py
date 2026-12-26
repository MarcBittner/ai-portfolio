import os
import subprocess
from pathlib import Path

from helpers import DESIGN

import pathdesk
from pathdesk.report import analyze

SCRIPT = Path(pathdesk.__file__).parent / "collect.sh"


def test_collector_on_a_machine_without_the_tools_reports_gaps_not_a_pass(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "TMPDIR": str(tmp_path)}
    done = subprocess.run(["bash", str(SCRIPT)], check=False, capture_output=True, text=True, env=env, timeout=60)
    assert done.returncode == 0, done.stderr
    r = analyze(DESIGN, done.stdout)
    assert not r["signable"]


def test_collector_puts_each_tool_under_the_heading_the_parser_reads(tmp_path):
    """Stand-in tools print the sample text; the script itself is real."""
    from helpers import run
    sections = {}
    for part in run(3).split("##> ")[1:]:
        head, _, body = part.partition("\n")
        sections[head] = body
    tools = tmp_path / "bin"
    tools.mkdir()

    def tool(name, body):
        (tools / name).write_text(f"#!/bin/bash\n{body}\n")
        os.chmod(tools / name, 0o755)

    def says(name, head):
        (tmp_path / f"{name}.txt").write_text(sections[head])
        tool(name, f"cat {tmp_path}/{name}.txt")

    for name in ("ofed_info", "ibv_devinfo", "lspci", "lsmod", "gdscheck"):
        says(name, next(h for h in sections if h.startswith(name)))
    says("nvidia-smi", next(h for h in sections if h.startswith("nvidia-smi")))
    says("rdma", "rdma link")
    says("mlnx_qos", "mlnx_qos -i ens1np0")
    says("kubectl", "kubelet configz")
    leaf = tmp_path / "leaf.json"
    leaf.write_text(sections["switch config_db.json"])
    log = tmp_path / "changes.txt"
    log.write_text("# none\n")
    for g in range(8):
        (tmp_path / f"gds{g}").write_text(next(b for h, b in sections.items() if h.startswith("gdsio") and f"-d {g} " in h))
    tool("gdsio", f'while [ "$1" != -d ]; do shift; done; cat {tmp_path}/gds$2')
    env = {"PATH": f"{tools}:/usr/bin:/bin", "HOME": str(tmp_path), "TMPDIR": str(tmp_path), "WARMUP": "0",
           "BENCH_DIR": str(tmp_path), "NODE": "lab-7", "LEAF_JSON": str(leaf), "CHANGE_LOG": str(log)}
    done = subprocess.run(["bash", str(SCRIPT)], check=False, capture_output=True, text=True, env=env, timeout=60)
    assert done.returncode == 0, done.stderr
    r = analyze(DESIGN, done.stdout)
    assert r["gpus"][0]["measured"] == 23.62
    missing = next(g for g in r["gates"] if g["key"] == "captured")["detail"]
    # Only /sys belongs to the kernel and cannot be stood in for here
    assert "rdma sysfs" in missing
    for name in ("lspci", "gdsio", "mlnx_qos", "switch", "kubelet", "gdscheck", "nvidia-smi"):
        assert name not in missing
