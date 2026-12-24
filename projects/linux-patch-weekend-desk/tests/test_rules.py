"""Expected values here were worked out by hand from the sample files, not copied from a run."""
import pathlib
import re
from datetime import datetime

import pytest
import yaml

from weekend import desk, parse, rules
from weekend.evr import cmp_evr, vercmp

K = "5.14.0-427.{}.1.el9_4"


def plan(after=0, **change):
    q = desk.sample()
    q["after"] = [x["text"] for x in q["steps"][:after]]
    q.update(change)
    a = desk.answer(q)
    return a, {h["name"]: h for h in a["hosts"]}


def plan_after(text):
    q = desk.sample()
    q["after"] = [text]
    a = desk.answer(q)
    return a, {h["name"]: h for h in a["hosts"]}


def states(h):
    return {f["cve"][-4:]: f["state"] for f in h["findings"]}


@pytest.mark.parametrize("line", (pathlib.Path(__file__).parent / "rpm_vercmp.txt").read_text().splitlines())
def test_versions_sort_as_rpm_sorts_them(line):
    # The third column is what `rpm.vercmp` of rpm 4.16 on a RHEL 9 rebuild printed.
    a, b, want = line.split()
    assert vercmp(a, b) == int(want)
    assert vercmp(b, a) == -int(want)


def test_epoch_beats_version():
    assert cmp_evr("1:3.0.7-28.el9", "0:3.2.0-1.el9") == 1


def test_scanner_false_alarm_is_named_when_the_vendor_backported_the_fix():
    _, h = plan()
    f = h["web-01"]["findings"][0]
    assert (f["state"], f["open"]) == ("fixed", False)
    assert "scanner looked for 9.8p1" in f["why"]
    assert h["web-01"]["verdict"] == "none"


def test_installed_but_not_running_is_still_open_even_when_the_scan_is_silent():
    a, h = plan()
    login = h["login-01"]
    assert states(login)["1001"] == "reboot" and states(login)["1008"] == "reboot"
    assert not next(f for f in login["findings"] if f["cve"].endswith("1001"))["scanned"]
    assert login["steps"] == ["nothing to install; reboot into kernel " + K.format(42)]
    # login-01 kernel twice, files-01 openssl once
    assert a["totals"]["missed"] == 3


def test_library_replaced_on_disk_needs_the_service_restarted():
    _, h = plan()
    assert states(h["files-01"])["3003"] == "restart"
    assert h["files-01"]["steps"] == ["restart smb.service, winbind.service"]
    assert h["files-01"]["target"] is None


def test_gpu_host_takes_the_newest_kernel_its_driver_has_a_module_for():
    _, h = plan()
    t = h["gpu-train-01"]
    assert t["target"] == K.format(35)
    assert t["rejected"] == [{"kernel": K.format(42), "why": "no kmod-nvidia package for driver 550.90.07"}]
    assert (t["clears"], t["leaves"]) == (["CVE-2099-1001"], ["CVE-2099-1008"])
    assert h["gpu-infer-02"]["target"] == K.format(42)  # DKMS builds its own module


def test_gpu_host_without_any_module_is_held_and_needs_an_exception():
    a, h = plan()
    assert h["gpu-infer-01"]["verdict"] == "hold"
    assert "Driver 550.90.07 has a module for " + K.format(35) in h["gpu-infer-01"]["unblock"]
    assert [(e["host"], e["cve"]) for e in a["exceptions"]] == [("gpu-infer-01", "CVE-2099-1001")]


def test_dkms_needs_the_matching_devel_package():
    q = desk.sample()
    repo = "\n".join(x for x in q["repository"].splitlines() if not ("devel" in x and "427.42" in x))
    _, h = plan(repository=repo)
    assert h["gpu-infer-02"]["target"] == K.format(35)


def test_a_lower_build_of_another_release_does_not_count_as_the_fix():
    fixes = parse.updateinfo("CVE-2099-1 Important/Sec. kernel-core-5.14.0-427.35.1.el9_4.x86_64\n"
                             "CVE-2099-1 Important/Sec. kernel-core-5.14.0-503.15.1.el9_5.x86_64\n")
    h = parse.bundles("### host a\n### uname -r\n5.14.0-503.11.1.el9_5.x86_64\n### rpm -qa\n"
                      "kernel-core 0:5.14.0-503.11.1.el9_5.x86_64\n")[0]
    f = rules.findings(h, rules.Known(fixes, []))[0]
    assert f.state == "patch" and "503.15.1" in f.why


def test_full_boot_removes_a_spare_kernel_or_holds():
    _, h = plan()
    assert "remove 5.14.0-427.11.1.el9_4 first" in h["build-01"]["steps"][0]
    q = desk.sample()
    head, tail = q["evidence"].split("### host build-01")
    tail = tail.replace("kernel-core 0:5.14.0-427.11.1.el9_4.x86_64\n", "", 1)
    _, h = plan(evidence=head + "### host build-01" + tail)
    # The package fix still goes; the kernel does not.
    assert h["build-01"]["target"] is None and "no old kernel to remove" in h["build-01"]["reason"]


def test_running_job_asks_for_a_decision_and_the_advice_follows_the_dates():
    _, h = plan()
    t = h["gpu-train-02"]
    assert t["verdict"] == "decide"
    # 21:00 on 11 Nov to 20:00 on 14 Nov is 71 hours, on 8 cards.
    stop = next(o for o in t["options"] if o["id"] == "stop")
    assert "568 GPU-hours (8 cards for 71 hours)" in stop["effect"]
    assert t["options"][0]["id"] == "after_job" and "Sun 15 Nov at 10:00" in t["options"][0]["label"]
    assert "gpu-train-03" in h and h["gpu-train-03"]["verdict"] == "go"  # its job ends before the window

    _, h = plan(next="2026-11-18T20:00")
    assert h["gpu-train-02"]["options"][0]["id"] == "next"
    late = desk.sample()["jobs"].replace("2026-11-15T09:00", "2026-11-22T09:00")
    _, h = plan(jobs=late)
    assert h["gpu-train-02"]["options"][0]["id"] == "stop"


def test_each_decision_changes_the_plan():
    _, h = plan(decisions={"gpu-train-02": "stop"})
    assert h["gpu-train-02"]["verdict"] == "go"
    a, h = plan(decisions={"gpu-train-02": "after_job"})
    assert h["gpu-train-02"]["verdict"] == "later" and len(a["exceptions"]) == 1
    a, _ = plan(decisions={"gpu-train-02": "next"})
    assert ("gpu-train-02", "CVE-2099-1001") in {(e["host"], e["cve"]) for e in a["exceptions"]}


def test_waves_send_one_of_each_kind_first_and_split_the_pair():
    a, h = plan()
    assert a["waves"][0]["hosts"] == ["build-01", "gpu-infer-02", "gpu-train-01"]
    assert h["db-01"]["wave"] != h["db-02"]["wave"]
    assert a["waves"][0]["end"] == datetime(2026, 11, 14, 21, 30)
    assert h["gpu-train-03"]["gate"] == "waiting"


def test_failed_canary_stops_only_the_hosts_that_share_the_cause():
    a, h = plan(after=1)
    assert h["gpu-train-01"]["verdict"] == "failed" and "Secure Boot refused" in h["gpu-train-01"]["reason"]
    assert "vmlinuz-5.14.0-427.13.1.el9_4.x86_64" in h["gpu-train-01"]["unblock"]
    assert h["gpu-train-03"]["verdict"] == "hold"
    assert (h["gpu-train-04"]["verdict"], h["gpu-train-04"]["gate"]) == ("go", "released")
    assert h["db-01"]["gate"] == "released" and h["db-02"]["gate"] == "waiting"
    assert h["build-01"]["verdict"] == "done"
    assert "gpu-train-03" not in a["playbook"]
    # A host without its cards goes back to the old kernel, so nothing on it counts as closed.
    assert states(h["gpu-train-01"])["1001"] == "patch"
    assert a["totals"]["closed"] == 5
    assert "gpu-train-01" in {e["host"] for e in a["exceptions"]}
    assert states(h["build-01"])["1001"] == "closed"
    assert h["build-01"]["boot_free"] == 121


def test_failure_of_unknown_cause_stops_the_whole_group():
    q = desk.sample()
    text = q["steps"][0]["text"].replace("Key was rejected by service", "Exec format error")
    _, h = plan_after(text)
    assert h["gpu-train-03"]["verdict"] == h["gpu-train-04"]["verdict"] == "hold"
    assert h["db-01"]["gate"] == "released"


def test_rollback_returns_the_host_to_service_but_not_to_done():
    a, h = plan(after=2)
    assert h["gpu-train-01"]["verdict"] == "rolled_back"
    # The fixed kernel stays on its disk; what runs is the old one.
    assert states(h["gpu-train-01"])["1001"] == "reboot"
    assert {e["host"] for e in a["exceptions"]} == {"gpu-infer-01", "gpu-train-01", "gpu-train-03"}


def test_the_weekend_ends_with_what_was_proved():
    a, h = plan(after=3, decisions={"gpu-train-02": "after_job"})
    assert [n for n, x in h.items() if x["verdict"] == "done"] == [
        "gpu-train-04", "gpu-infer-02", "db-01", "db-02", "login-01", "files-01", "build-01"]
    # Closed: train-04 1, infer-02 2, db-01 2, db-02 2, login-01 2, files-01 1, build-01 3.
    assert a["totals"]["closed"] == 13
    assert "Still open for now: CVE-2099-1008." in h["gpu-train-04"]["reason"]
    assert "Still open" not in h["db-01"]["reason"]
    assert "gpu-train-02 (Sun 15 Nov 10:00)" in a["change"]


def test_evidence_from_before_the_window_proves_nothing():
    q = desk.sample()
    old = q["steps"][0]["text"].replace("2026-11-14T21", "2026-11-13T21")
    a, h = plan_after(old)
    assert h["build-01"]["verdict"] == "go"
    assert any("before the window opened" in w for w in a["warnings"])


def test_old_evidence_is_refused_and_missing_evidence_is_named():
    _, h = plan(today="2026-11-16T09:00", start="2026-11-16T20:00")
    assert h["db-01"]["verdict"] == "unknown" and "4 days old" in h["db-01"]["reason"]
    _, h = plan(inventory=desk.sample()["inventory"] + "\n[shared]\nghost-01\n")
    assert h["ghost-01"]["verdict"] == "unknown"


def test_a_short_window_moves_the_last_waves_to_the_next_one():
    a, h = plan(hours=2.5)  # 90 minutes of canary, then one wave of 45
    assert len(a["waves"]) == 2
    assert h["db-02"]["verdict"] == "later"
    assert ("db-02", "CVE-2099-1001") in {(e["host"], e["cve"]) for e in a["exceptions"]}


def test_golden_image_is_flagged_with_what_new_hosts_would_inherit():
    _, h = plan()
    i = h["el9-gpu-base-2026-10"]
    assert i["verdict"] == "rebuild" and "3 open CVEs" in i["reason"]


def test_playbook_names_exact_builds_and_a_way_back():
    a, _ = plan()
    plays = yaml.safe_load(a["playbook"])
    one = plays[0]["vars"]["patch"]["gpu-train-01"]
    assert one["packages"] == ["kernel-" + K.format(35), "kmod-nvidia-550.90.07-5.14.0-427.35.1"]
    assert one["old_kernel"] == K.format(13) + ".x86_64"
    rescue = [t["name"] for t in plays[0]["tasks"][0]["rescue"]]
    assert rescue.index("Collect evidence failed") < rescue.index("Reboot into the old kernel")


def test_a_driver_repaired_on_the_spot_opens_the_gate_again():
    q = desk.sample()
    bad = q["steps"][0]["text"].replace("Key was rejected by service", "Exec format error")
    good = q["steps"][1]["text"].replace("### uname -r\n5.14.0-427.13.1", "### uname -r\n5.14.0-427.35.1")
    _, h = plan_after(bad + good)
    assert h["gpu-train-01"]["verdict"] == "done" and h["gpu-train-03"]["gate"] == "released"


def test_slurm_ranges():
    assert parse.nodelist("gpu-[01-03,07],login") == ["gpu-01", "gpu-02", "gpu-03", "gpu-07", "login"]


def swap(text, host, old, new):
    """Change the evidence of one host only."""
    head, tail = text.split(f"### host {host}\n")
    return f"{head}### host {host}\n" + tail.replace(old, new, 1)


def test_unknown_failure_also_stops_like_hosts_planned_for_after_the_window():
    text = desk.sample()["steps"][0]["text"]
    unknown = text.replace("Key was rejected by service", "Exec format error")
    for decisions in ({}, {"gpu-train-02": "after_job"}, {"gpu-train-02": "next"}):
        _, h = _with(unknown, decisions)
        assert (h["gpu-train-02"]["verdict"], h["gpu-train-02"]["gate"]) == ("hold", "held")
        assert h["gpu-train-02"]["options"] == []
    # A refused key does not touch it: Secure Boot is off there.
    assert _with(text, {"gpu-train-02": "after_job"})[1]["gpu-train-02"]["verdict"] == "later"


def _with(text, decisions):
    q = {**desk.sample(), "after": [text], "decisions": decisions}
    a = desk.answer(q)
    return a, {h["name"]: h for h in a["hosts"]}


def test_a_canary_that_kept_an_old_package_does_not_open_the_next_wave():
    text = swap(desk.sample()["steps"][0]["text"], "build-01", "1:3.0.7-28.el9_4", "1:3.0.7-27.el9")
    _, h = plan_after(text)
    assert h["build-01"]["verdict"] == "failed" and "CVE-2099-3003" in h["build-01"]["reason"]
    assert "Install" in h["build-01"]["unblock"]
    assert states(h["build-01"])["1001"] == "closed" and states(h["build-01"])["3003"] == "patch"
    assert {h[n]["verdict"] for n in ("db-01", "db-02", "login-01")} == {"hold"}


def test_a_host_already_on_the_old_kernel_is_not_told_to_go_back_to_it():
    _, h = plan_after(desk.sample()["steps"][1]["text"])
    assert h["gpu-train-01"]["verdict"] == "failed"
    assert "grubby" not in h["gpu-train-01"]["unblock"]


def test_the_choices_for_a_busy_host_say_only_what_is_true():
    jobs = desk.sample()["jobs"].replace("2026-11-15T09:00", "2026-11-14T21:00")
    _, h = plan(jobs=jobs)
    assert "still inside the window" in h["gpu-train-02"]["options"][0]["effect"]
    _, h = plan(scan="")
    assert "deadline" not in h["gpu-train-02"]["options"][0]["effect"].replace("has no deadline", "")
    assert "deadline" not in h["gpu-train-02"]["options"][0]["why"]


def test_silent_driver_is_named_from_its_package():
    text = swap(desk.sample()["evidence"], "gpu-train-01", "### nvidia-smi\n550.90.07", "### nvidia-smi\nNVIDIA-SMI has failed")
    a, h = plan(evidence=text)
    assert "install kmod-nvidia-550.90.07-5.14.0-427.35.1 with it" in h["gpu-train-01"]["steps"]
    assert "None" not in a["playbook"]


def test_unknown_secure_boot_is_held_but_not_called_on():
    q = desk.sample()
    _, h = plan(evidence=swap(q["evidence"], "gpu-train-03", "SecureBoot enabled", ""), after=1)
    assert h["gpu-train-03"]["verdict"] == "hold" and "did not report" in h["gpu-train-03"]["reason"]


def test_one_cve_in_many_packages_is_one_finding():
    adv = "".join(f"CVE-2098-1 Low/Sec. {p}-1.0-1.el9_4.x86_64\n" for p in ("bash", "sudo", "python3"))
    a, _ = plan(advisories=adv, scan="host,cve,package,fixed_version,due\nweb-01,CVE-2098-1,bash,1,\n")
    assert (a["totals"]["scan_rows"], a["totals"]["false_alarms"]) == (1, 1)


def test_the_image_is_not_counted_as_a_host():
    a, _ = plan(today="2026-11-16T09:00", start="2026-11-16T20:00")
    assert (a["totals"]["hosts"], a["totals"]["unknown"]) == (12, 12)


@pytest.mark.parametrize("change", [
    {"start": "9999-12-31T20:00", "next": "9999-12-31T23:00"}, {"today": "0001-01-01T00:00"},
    {"evidence": '### host we"b 01\n'}, {"evidence": "### host\n"}])
def test_impossible_dates_and_names_are_named(change):
    with pytest.raises(parse.InputError):
        plan(**change)


def test_evidence_newer_than_today_is_pointed_out():
    a, _ = plan(today="2026-11-11T09:00")
    assert any("newer than Today" in w for w in a["warnings"])


def test_an_arm_host_gets_arm_kernel_names():
    q = desk.sample()
    a, _ = plan(evidence=q["evidence"].replace("x86_64", "aarch64"))
    assert "x86_64" not in a["playbook"] + a["change"]


def test_the_partner_of_a_failed_host_is_held_whatever_its_place_in_the_order():
    q = desk.sample()
    inventory = q["inventory"].replace("ha_pair=db", "").replace("gpu-train-01 gpus=8", "gpu-train-01 gpus=8 ha_pair=x")
    for mate in ("db-01", "login-01", "files-01", "gpu-infer-02"):
        _, h = _paired(inventory, mate)
        assert (h[mate]["verdict"], h[mate]["gate"]) == ("hold", "held"), mate
        assert "partner gpu-train-01 failed" in h[mate]["reason"]


def _paired(inventory, mate):
    q = desk.sample()
    canary = q["steps"][0]["text"].split("### host gpu-infer-02")[0]
    q.update(after=[canary], inventory=re.sub(rf"(?m)^{mate}", f"{mate} ha_pair=x", inventory))
    a = desk.answer(q)
    return a, {h["name"]: h for h in a["hosts"]}
