from ehb.engine import BY_ID, HOSTS, assess, validate_host
from ehb.guard import check_script, normalise


def host(name):
    return next(h for h in HOSTS if h["name"] == name)


def fails(a):
    return [f["id"] for f in a["findings"] if f["status"] == "fail"]


def test_hardened_host_is_clean():
    a = assess(host("FIN-WS-014"))
    assert a["summary"]["fail"] == 0 and a["summary"]["pass"] == len(BY_ID)


def test_server_gaps_and_sla():
    a = assess(host("APP-SRV-02"))
    by = {f["id"]: f for f in a["findings"]}
    assert by["W06"]["status"] == "fail" and by["W06"]["due_days"] == 30
    assert by["W09"]["due_days"] == 90 and by["W12"]["due_days"] == 180
    assert "CC6.1" in a["summary"]["soc2_gaps"]


def test_fixed_control_is_marked_simulated():
    a = assess(host("APP-SRV-02"), frozenset({"W05"}))
    f = next(x for x in a["findings"] if x["id"] == "W05")
    assert f["status"] == "pass" and f["simulated"]


def test_rdp_off_needs_no_nla():
    h = dict(host("FIN-WS-014"), rdp_enabled=False, rdp_nla=False)
    assert "W06" not in fails(assess(h))


def test_password_boundaries():
    h = host("FIN-WS-014")
    assert "W09" in fails(assess(dict(h, min_password_length=11)))
    assert "W09" in fails(assess(dict(h, lockout_threshold=0)))
    assert "W09" not in fails(assess(dict(h, min_password_length=12, lockout_threshold=10)))


def test_validate_host():
    assert validate_host([]) and validate_host({"name": "x"}).startswith("missing")
    assert validate_host(host("FIN-WS-014")) is None


def c(i):
    return BY_ID[i]


def test_guard_accepts_standard_and_fenced():
    for cid, ctl in BY_ID.items():
        assert check_script(ctl["standard"], ctl)[0], cid
    assert check_script("```powershell\n" + c("W01")["standard"] + "\n```", c("W01"))[0]
    assert normalise("```ps\nA\n```") == "A"


def test_guard_blocks_unsafe():
    cases = [
        ("W01", c("W01")["standard"] + "\nInvoke-Expression $x"),
        ("W02", "Set-MpPreference -DisableRealtimeMonitoring $true"),
        ("W04", "Set-NetFirewallProfile -Profile Domain,Private,Public -Enabled False"),
        ("W06", c("W06")["standard"].replace("-Value 1", "-Value 0")),
        ("W10", "Install-WindowsUpdate -AcceptAll\nRestart-Computer"),
        ("W03", "Please run Update-MpSignature"),
        ("W05", "Set-SmbServerConfiguration -EnableSMB1Protocol $false\ncurl http://x"),
        ("W09", "net accounts /minpwlen:3"),
        ("W08", "Remove-Item -Recurse C:\\"),
        ("W01", ""),
        ("W12", "auditpol /set /subcategory:'Logon' /success:enable /failure:enable\nnet user a b /add"),
    ]
    for cid, s in cases:
        assert not check_script(s, c(cid))[0], (cid, s)


def test_endpoint_controls_on_each_host():
    assert {"W14", "W15", "W16", "W17", "W18"} <= set(fails(assess(host("APP-SRV-02"))))
    assert {"W14", "W16", "W18"} <= set(fails(assess(host("DEV-LAPTOP-31"))))
    assert not {"W14", "W15", "W16", "W17", "W18"} & set(fails(assess(host("FIN-WS-014"))))


def test_every_control_names_where_it_is_set():
    assert len(BY_ID) == 18 and all(c["deliver"] for c in BY_ID.values())


def test_vulnerability_age_boundary():
    h = host("FIN-WS-014")
    assert "W18" in fails(assess(dict(h, critical_vulns_over_14d=1)))
    assert "W18" not in fails(assess(dict(h, critical_vulns_over_14d=0)))
