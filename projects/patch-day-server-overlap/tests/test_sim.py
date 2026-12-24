"""Numbers worked out by hand from the sample files."""

import pytest

from patchday import sim
from patchday.files import load


def at(plan, result, clock):
    minute = next(m for m in range(0, plan.minutes + 1, 5) if plan.clock(m).strftime("%d %H:%M") == clock)
    return result["rows"][minute // 5]


def test_servers_per_node_by_hand(files):
    # F16s_v2: 16,000m - 260m for AKS - 300m for daemonsets = 15,440m. A server takes 500m + 30m sidecar: 29.1.
    assert sim.servers_per_node(load(files)) == (29, "CPU")


def test_memory_can_be_the_limit(edit):
    # 32 GiB = 32,768 Mi, minus 20 x 60 + 50 = 1,250 and 100 for eviction = 31,418 Mi. At 2 Gi each: 15.3.
    assert sim.servers_per_node(load(edit(fleets=("900Mi", "2Gi")))) == (15, "memory")


def test_quota_caps_the_pool(files):
    r = sim.simulate(load(files))
    # (864 - 64) / 16 = 50 nodes by quota, 48 by max_count, 48 x 29 = 1,392 servers.
    assert (r["by_quota"], r["nodes_max"], r["slots"]) == (50, 48, 1392)


def test_players_without_a_server(files):
    plan = load(files)
    r = sim.simulate(plan)
    # 23:00: Switch has 10% of 24,000 players, still on the old build, and the old fleet is gone.
    assert at(plan, r, "10 23:00")["locked"] == 2400
    assert at(plan, r, "10 22:55")["locked"] == 0
    assert at(plan, r, "11 15:00")["locked"] == 0


def test_overlap_at_the_evening_peak(files):
    plan = load(files)
    row = at(plan, sim.simulate(plan), "10 23:00")
    # New: 24,000 x (45% + 45%) x 1.1 = 23,760 players = 1,188 matches.
    assert row["new"] == 1188
    # Old: the longest match still running began at 22:20, when a third of the consoles had switched:
    # 24,000 x (0.45 x 1.1 x 2/3 + 0.10) = 10,320 players = 516 matches.
    assert row["old"] == 516
    assert row["waiting"] == (516 + 1188 - 1392) * 20 == 6240


def test_same_protocol_needs_no_overlap(edit):
    plan = load(edit(release=("protocol: 42", "protocol: 41")))
    assert not any(r["locked"] for r in sim.simulate(plan)["rows"])


def test_scale_to_zero_leaves_running_matches(files, edit):
    plan = load(files)
    assert at(plan, sim.simulate(plan), "10 23:00")["old"] > 0
    gone = load(edit(release=("scale-to-zero", "delete")))
    r = sim.simulate(gone)
    assert at(gone, r, "10 23:00")["old"] == 0
    assert [c["kind"] for c in r["cut"]].count("delete") == 1


def test_eviction_and_drain(files, edit):
    assert [c["kind"] for c in sim.simulate(load(files))["cut"]] == ["evicted"]
    safe = edit(fleets=("safe: Always", "safe: Never"))
    assert [c["kind"] for c in sim.simulate(load(safe))["cut"]] == ["stalled"]
    patient = {**safe, "cluster": safe["cluster"].replace("drain_timeout_in_minutes = 30", "drain_timeout_in_minutes = 60")}
    # 39 nodes, 4 at a time, are 10 rounds. With 45 minutes each that is 7.5 hours in a window of 4.
    late = sim.simulate(load(patient))["cut"]
    assert [(c["kind"], c["nodes"], c["surge"], c["minutes"]) for c in late] == [("overrun", 39, 4, 450)]
    # Half of the pool at a time is quick enough, but 20 extra nodes need room in the Azure limit.
    half = {**patient, "cluster": patient["cluster"].replace('"10%"', '"50%"')}
    assert [(c["kind"], c["minutes"]) for c in sim.simulate(load(half))["cut"]] == [("no-surge", 90)]
    half["release"] = half["release"].replace("vcpuLimit: 864", "vcpuLimit: 2000")
    assert sim.simulate(load(half))["cut"] == []
    # A server that gets as long as a match takes is not cut off either.
    long = {**half, "fleets": files["fleets"].replace("terminationGracePeriodSeconds: 60", "terminationGracePeriodSeconds: 2700")}
    assert sim.simulate(load(long))["cut"] == []


def test_evictions_count_the_fullest_minute_of_the_window(edit):
    p = load(edit(cluster=('"02:00"', '"16:00"')))
    r = sim.simulate(p)
    cut = r["cut"][0]
    assert cut["players"] == max(min(x["new"] * 20, x["playing"]) for x in r["rows"] if cut["at"] <= x["t"] < cut["until"])
    assert cut["players"] > r["rows"][cut["at"] // 5]["playing"]


def test_a_store_release_needs_more_servers_than_stand_ready(files):
    p = load(files)
    x = sim.rush(p, sim.simulate(p))
    # PC at 17:00: 18,300 x 45% x 1.1 / 20 = 452.9 servers at once. The new fleet keeps 150 ready.
    assert (p.clock(x["at"]).strftime("%H:%M"), x["need"], x["ready"]) == ("17:00", 453, 150)


@pytest.mark.parametrize("offset,day,expected", [("+00:00", "Wednesday", (840, 1080)), ("-05:00", "Wednesday", (1140, 1380)),
                                                 ("+00:00", "Friday", None)])
def test_maintenance_window_in_utc(edit, offset, day, expected):
    plan = load(edit(cluster=('day_of_week = "Wednesday"\n    start_time  = "02:00"\n    utc_offset  = "+00:00"',
                              f'day_of_week = "{day}"\n    start_time  = "02:00"\n    utc_offset  = "{offset}"')))
    assert plan.maintenance == ([expected] if expected else [])


def test_percentage_buffer_is_a_share_of_all_servers(edit):
    plan = load(edit(fleets=("bufferSize: 150", 'bufferSize: "20%"')))
    # 800 busy servers are 80% of 1,000.
    assert sim.replicas(plan.new, 800) == 1000
