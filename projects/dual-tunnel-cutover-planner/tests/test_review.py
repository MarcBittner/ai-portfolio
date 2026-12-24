"""Ways a package could get a better answer than it deserves, and input that could keep the planner busy."""

import time

import pytest

from tunnelplan import service
from tunnelplan.network import PackageError
from tunnelplan.sample import sample_package

FIXES = ["leak:HARROW-OUT", "mtu:RIDGE-IN:st0.1", "pfs:MERCER-IN"]


def bridged():
    return service.bridge(service.fix(sample_package(), FIXES))


def config(package, name):
    return next(d for d in package["devices"] if d["name"] == name)


def test_a_package_without_a_site_gets_no_verdict():
    p = sample_package()
    p["devices"] = [d for d in p["devices"] if d["hub"]]
    p["changes"] = p["changes"][:4]
    with pytest.raises(PackageError, match="only hubs"):
        service.analyze(p)


def test_a_site_whose_tunnels_the_planner_cannot_see_is_never_a_go():
    p = bridged()
    d = config(p, "CALDER-IN")
    d["config"] = "\n".join(x for x in d["config"].splitlines() if "ipsec vpn" not in x)
    r = service.analyze(p)
    assert r["verdict"]["call"] == "HOLD"
    assert any(f["id"] == "dead:CALDER" and f["severity"] == "stop" for f in r["findings"])


def test_a_path_lost_to_a_missing_route_at_the_end_is_never_a_go():
    p = bridged()
    d = config(p, "CALDER-OUT")
    d["config"] = d["config"].replace("ip route 10.64.2.0 255.255.255.0 Tunnel2\n", "")
    r = service.analyze(p)
    assert r["verdict"]["call"] == "HOLD"
    assert any("CALDER-OUT has no working tunnel route to 10.64.2.2" in f["detail"] for f in r["findings"])


def test_a_site_that_was_down_before_is_named_in_a_go():
    p = bridged()
    p["settings"]["sites"]["CALDER"] = {"nat": True}
    p = service.fix(p, ["mtu:CALDER-IN:st0.1", "mtu:CALDER-IN:st0.2"])
    r = service.analyze(p)
    assert r["verdict"]["call"].startswith("GO")
    assert "CALDER had no path to begin with" in r["verdict"]["text"]
    assert "Every site keeps a path" not in r["verdict"]["text"]


def test_the_runbook_keeps_a_change_only_after_the_proof():
    for s in service.analyze(bridged())["plan"]["steps"]:
        keep = {"configure confirm", "reload cancel", "write memory", "commit"}
        assert not keep & set(s["paste"]) and not keep & set(s["prove"])
        assert s["prove"] and keep & set(s["keep"])


@pytest.mark.parametrize("text", [
    "a{b;}" + "x " * 145_000,
    "a{b;}" + "/*" * 145_000,
    "".join(f"set interfaces ge-0/0/1 unit {i} family inet address 10.9.0.1/24\n" for i in range(4300)),
    "hostname X\ninterface GigabitEthernet1\n" + "".join(
        f"ip route 10.{i % 256}.{i // 256}.0 255.255.255.0 GigabitEthernet1\n" for i in range(5000)),
    "hostname X\ninterface GigabitEthernet1\n" + "".join(f"access-list {i} permit any\n" for i in range(9000)),
], ids=["braces", "comments", "junos units", "ios routes", "ios globals"])
def test_a_very_long_config_is_answered_in_seconds(text):
    p = sample_package()
    config(p, "EAST-OUT")["config"] += text if text.startswith("hostname") else ""
    if not text.startswith("hostname"):
        d = config(p, "EAST-IN")
        d["config"] = text if text.startswith("a{") else d["config"] + text
    began = time.monotonic()
    try:
        service.analyze(p)
    except PackageError:
        pass
    assert time.monotonic() - began < 3
