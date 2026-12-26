"""The generated files are applied, or read by the real tool, not compared with a string."""
import json
import shutil
import subprocess

import pytest
import yaml
from helpers import DESIGN, run, without

from pathdesk.report import analyze


def patched_leaf(capture, patch):
    head, rest = capture.split("##> switch config_db.json\n")
    body, tail = rest.split("##> change log")
    config = json.loads(body)
    for op in patch:
        *path, last = op["path"].strip("/").split("/")
        node = config
        for part in path:
            node = node[part]
        assert op["op"] in ("add", "replace")
        assert op["op"] == "add" or last in node
        node[last] = op["value"]
    return head + "##> switch config_db.json\n" + json.dumps(config, indent=2) + "\n##> change log" + tail


def test_switch_patch_removes_the_finding():
    r = analyze(DESIGN, run(1))
    patch = json.loads(r["files"]["switch"])
    after = analyze(DESIGN, patched_leaf(run(1), patch))
    assert not [f for f in after["findings"] if f["id"].startswith("pfc")]


def test_switch_patch_does_not_drop_a_class_that_was_paused():
    patch = json.loads(analyze(DESIGN, run(1))["files"]["switch"])
    assert patch == [{"op": "replace", "path": "/PORT_QOS_MAP/Ethernet24/pfc_enable", "value": "3,4"}]


def test_playbook_makes_the_acs_fix_survive_a_boot():
    play = yaml.safe_load(analyze(DESIGN, run(2))["files"]["host"])
    text = json.dumps(play)
    assert "WantedBy=multi-user.target" in text
    for bdf in ("0000:16:00.0", "0000:16:02.0", "0000:38:01.0"):
        assert f"setpci -s {bdf} ECAP_ACS+0x6.w=0000" in text
    assert "0000:98:" not in text


def test_playbook_leaves_out_what_the_plan_leaves():
    assert "mtu" not in analyze(DESIGN, run(1))["files"]["host"]
    assert "802-3-ethernet.mtu" in analyze(DESIGN, run(1), promise=23)["files"]["host"]


def test_ansible_accepts_every_playbook(tmp_path):
    ansible = shutil.which("ansible-playbook")
    if not ansible:
        pytest.skip("ansible-core is not installed")
    broken = run(1).replace("trust state: dscp", "trust state: pcp").replace("IOMMU: disabled", "IOMMU: enabled")
    for i, (capture, promise) in enumerate([(run(1), 22), (run(2), 23), (broken, 23)]):
        book = tmp_path / f"{i}.yml"
        book.write_text(analyze(DESIGN, capture, promise=promise)["files"]["host"])
        done = subprocess.run([ansible, "--syntax-check", "-i", "gpu_nodes,", str(book)], check=False,
                              capture_output=True, text=True,
                              env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
        assert done.returncode == 0, done.stderr


def test_names_from_a_capture_cannot_smuggle_a_command_into_the_files():
    evil = run(1).replace("netdev ens4np0", "netdev ens4np0;reboot").replace("mlnx_qos -i ens4np0", "mlnx_qos -i $(reboot)")
    evil = evil.replace("Priority trust state: dscp", "Priority trust state: pcp")
    r = analyze(DESIGN, evil, promise=23)
    assert "reboot)" not in r["files"]["host"] and ";reboot" not in r["files"]["host"]


def test_no_files_when_nothing_is_to_be_done():
    assert analyze(DESIGN, run(3))["files"] == {}


def test_each_partner_gets_only_their_own_work():
    notes = {n["owner"]: n["text"] for n in analyze(DESIGN, run(1))["messages"]}
    assert set(notes) == {"server", "network", "platform"}
    assert "Ethernet24" in notes["network"] and "riser" not in notes["network"]
    assert "Width x8 (downgraded)" in notes["server"]
    assert "alone" in notes["network"], "tells them their fix will not show yet"


def test_capture_without_any_fix_target_still_answers():
    r = analyze(DESIGN, without(run(1), "lspci"))
    assert not r["signable"]
