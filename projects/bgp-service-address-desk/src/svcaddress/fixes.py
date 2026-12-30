"""Each finding, and the edit that answers it. An edit is applied to the text the visitor has in the boxes."""

import yaml

from .check import accepts, pods_of, pool_of, session
from .model import HEADER, documents, matches


def _dump(docs: list[dict]) -> str:
    return yaml.safe_dump_all(docs, sort_keys=False, default_flow_style=None, width=100)


def _yaml_edit(edit):
    def apply(files):
        docs = documents(files["cluster"])
        edit(docs)
        return {**files, "cluster": _dump(docs)}
    return apply


def _router_edit(router: str, edit):
    def apply(files):
        blocks, name = [["", []]], ""
        for line in files["routers"].splitlines():
            if head := HEADER.match(line.strip()):
                name = head[1]
                blocks.append([name, []])
            blocks[-1][1].append(line)
        for block in blocks:
            if block[0] == router:
                while block[1] and not block[1][-1].strip():
                    block[1].pop()
                block[1][:] = edit(block[1]) + [""]
        return {**files, "routers": "\n".join(x for _, lines in blocks for x in lines).rstrip() + "\n"}
    return apply


def _after_bgp(lines: list[str], new: list[str]) -> list[str]:
    at = next(i for i, x in enumerate(lines) if x.strip().startswith("router bgp")) + 1
    return lines[:at] + new + lines[at:]


def finding(title, why, fix_id=None, change="", apply=None):
    fix = {"id": fix_id, "change": change} if apply else None
    return {"title": title, "why": why, "fix": fix, "apply": apply}


def findings(m: dict) -> list[dict]:
    out = []
    advertised = {p for ad in m["ads"] for p in ad["pools"]}
    every = any(not ad["pools"] for ad in m["ads"])
    for pool in sorted({pool_of(m, s["vip"]) for s in m["services"]} - {None}):
        if every or pool in advertised:
            continue
        users = ", ".join(s["name"] for s in m["services"] if pool_of(m, s["vip"]) == pool)

        def edit(docs, pool=pool):
            ad = next((d for d in docs if d["kind"] == "BGPAdvertisement"), None)
            if ad is None:
                ad = {"apiVersion": "metallb.io/v1beta1", "kind": "BGPAdvertisement", "metadata": {"name": "announce"},
                      "spec": {"ipAddressPools": []}}
                docs.append(ad)
            ad.setdefault("spec", {}).setdefault("ipAddressPools", []).append(pool)

        out.append(finding(
            f"Pool '{pool}' is never announced",
            f"MetalLB hands out the address for {users}, but no BGPAdvertisement lists the pool, so no router "
            "learns where it is. kubectl still shows an external IP.",
            f"advertise:{pool}", f"BGPAdvertisement spec.ipAddressPools: add {pool}", _yaml_edit(edit)))
    for s in m["services"]:
        if pool_of(m, s["vip"]) is None:
            out.append(finding(f"{s['name']}: {s['vip']} is in no address pool", "MetalLB will not announce it."))

    for rname, router in m["routers"].items():
        peers = [p for p in m["peers"] if p["addr"] == router["addr"]]
        if not peers:
            out.append(finding(f"No BGPPeer points at {rname}", f"MetalLB never talks to {router['addr']}."))
            continue
        selected = {n: next((p for p in peers if matches(p["selectors"], i["labels"])), None)
                    for n, i in m["nodes"].items()}
        left_out = [n for n, p in selected.items() if p is None]
        if left_out:
            def edit(docs, addr=router["addr"]):
                for d in docs:
                    if d["kind"] == "BGPPeer" and str(d["spec"]["peerAddress"]) == addr:
                        d["spec"].pop("nodeSelectors", None)

            heard = ", ".join(n for n in m["nodes"] if n not in left_out) or "no node"
            out.append(finding(
                f"{rname} only hears from {heard}",
                f"A nodeSelector on its BGPPeer leaves out {', '.join(left_out)}. A service whose pods sit only "
                "there disappears from this router.",
                f"selector:{rname}", f"BGPPeer for {router['addr']}: remove spec.nodeSelectors", _yaml_edit(edit)))
        wrong = {n: p for n, p in selected.items() if p and not session(m, router, n)}
        if wrong:
            peer = next(iter(wrong.values()))
            ips = [m["nodes"][n]["ip"] for n in wrong]
            seen = sorted({str(router["neighbors"].get(i, {}).get("as", "no line")) for i in ips})

            def lines(block, ips=ips, peer=peer):
                kept = [x for x in block if not any(x.strip().startswith(f"neighbor {i} remote-as ") for i in ips)
                        and not x.strip().startswith("router bgp")]
                at = 1
                return kept[:at] + [f"router bgp {peer['peer']}"] + [
                    f" neighbor {i} remote-as {peer['my']}" for i in ips] + kept[at:]

            out.append(finding(
                f"{rname} refuses the BGP session with {', '.join(wrong)}",
                f"MetalLB speaks as AS {peer['my']} and expects the router to be AS {peer['peer']}. The router is AS "
                f"{router['asn']} and has for these nodes: {', '.join(seen)}.",
                f"asn:{rname}",
                "\n".join([f"router bgp {peer['peer']}"] + [f" neighbor {i} remote-as {peer['my']}" for i in ips]),
                _router_edit(rname, lines)))

        blocked = {}
        for node, info in m["nodes"].items():
            n = router["neighbors"].get(info["ip"])
            if not n or not selected.get(node):
                continue
            for s in m["services"]:
                if not accepts(router, info["ip"], s["vip"]):
                    blocked.setdefault(s["vip"], set()).add(info["ip"])
        if blocked:
            vips = sorted(blocked)
            ips = sorted(set().union(*blocked.values()))
            names = {router["neighbors"][i].get("list") for i in ips}
            name = next((x for x in names if x), "FROM-CLUSTER")
            new = [f"ip prefix-list {name} permit {v}/32" for v in vips]
            bind = [f" neighbor {i} prefix-list {name} in" for i in ips if "list" not in router["neighbors"][i]]

            def lines(block, new=new, bind=bind):
                return (_after_bgp(block, bind) if bind else block) + new

            out.append(finding(
                f"{rname} throws away {', '.join(vips)}",
                "Its inbound filter does not let the address in. FRR also drops every route from an outside AS when a "
                "neighbor has no inbound policy at all.",
                f"filter:{rname}", "\n".join(bind + new), _router_edit(rname, lines)))

        if router["max_paths"] < 2 and len(m["nodes"]) - len(left_out) > 1:
            def lines(block):
                return _after_bgp([x for x in block if not x.strip().startswith("maximum-paths")], [" maximum-paths 8"])

            out.append(finding(
                f"{rname} sends everything to one node",
                "Without maximum-paths the router keeps one next hop, so one node carries all the traffic and the "
                "others stand idle until it fails.",
                f"paths:{rname}", " maximum-paths 8", _router_edit(rname, lines)))

    for s in m["services"]:
        hosting = sorted({p["node"] for p in pods_of(m, s, None)})
        if not hosting:
            out.append(finding(f"{s['name']} has no pod on any node", "Nothing answers behind the address."))
        elif len(hosting) == 1 and len(m["nodes"]) > 1:
            other = next(n for n in m["nodes"] if n != hosting[0])

            def edit(docs, s=s, other=other):
                docs.append({"apiVersion": "v1", "kind": "Pod",
                             "metadata": {"name": f"{s['name']}-spare", "labels": dict(s["selector"])},
                             "spec": {"nodeName": other}})

            out.append(finding(
                f"{s['name']} runs on {hosting[0]} only", "Draining that node for an upgrade stops the service.",
                f"spread:{s['name']}", f"one more replica on {other} (replicas and pod anti-affinity)",
                _yaml_edit(edit)))

        if s["dns"]:
            record = m["dns"].get(s["dns"])
            if record is None or record[1] != s["vip"]:
                ttl = record[0] if record else 60
                new = f"{s['dns']} 60 A {s['vip']}"

                def apply(files, name=s["dns"], new=new):
                    kept = [x for x in files["dns"].splitlines()
                            if not x.split() or x.split()[0].rstrip(".") != name]
                    return {**files, "dns": "\n".join(kept + [new]) + "\n"}

                out.append(finding(
                    f"{s['dns']} points to {record[1] if record else 'nothing'}",
                    f"The service answers on {s['vip']}. Players using the name never reach it"
                    + (f", and caches keep the old answer for {ttl} seconds." if record else "."),
                    f"dns:{s['name']}", new, apply))
    return out
