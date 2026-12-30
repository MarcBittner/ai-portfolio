"""The invented site: a small game platform on its own racks. All names and addresses are made up."""

NODES = [("cp-1", "10.20.0.11", "a"), ("wk-1", "10.20.0.21", "a"), ("wk-2", "10.20.0.22", "b"),
         ("wk-3", "10.20.0.23", "b")]
PODS = [("game-api", "wk-1"), ("game-api", "wk-2"), ("results-feed", "wk-2"), ("results-feed", "wk-3"),
        ("video-edge", "wk-2"), ("video-edge", "wk-3")]


def _cluster() -> str:
    docs = []
    for name, ip, rack in NODES:
        role = "control-plane" if name.startswith("cp") else "worker"
        docs.append(f"""apiVersion: v1
kind: Node
metadata:
  name: {name}
  labels: {{rack: {rack}, role: {role}}}
status:
  addresses: [{{type: InternalIP, address: {ip}}}]""")
    docs.append("""apiVersion: metallb.io/v1beta1
kind: IPAddressPool
metadata: {name: public}
spec:
  addresses: [198.51.100.32/28]""")
    docs.append("""apiVersion: metallb.io/v1beta1
kind: IPAddressPool
metadata: {name: video}
spec:
  addresses: [198.51.100.64/28]""")
    docs.append("""apiVersion: metallb.io/v1beta1
kind: BGPAdvertisement
metadata: {name: announce}
spec:
  ipAddressPools: [public]""")
    for name, addr in (("edge-a", "10.20.0.1"), ("edge-b", "10.20.0.2")):
        sel = "\n  nodeSelectors: [{matchLabels: {rack: a}}]" if name == "edge-b" else ""
        docs.append(f"""apiVersion: metallb.io/v1beta2
kind: BGPPeer
metadata: {{name: {name}}}
spec:
  myASN: 64512
  peerASN: 64500
  peerAddress: {addr}{sel}""")
    for name, vip, policy in (("game-api", "198.51.100.34", "Cluster"), ("results-feed", "198.51.100.35", "Local"),
                              ("video-edge", "198.51.100.66", "Local")):
        docs.append(f"""apiVersion: v1
kind: Service
metadata:
  name: {name}
  annotations: {{dns: {name}.play.example}}
spec:
  type: LoadBalancer
  externalTrafficPolicy: {policy}
  selector: {{app: {name}}}
status:
  loadBalancer:
    ingress: [{{ip: {vip}}}]""")
    seen: dict[str, int] = {}
    for app, node in PODS:
        seen[app] = seen.get(app, 0) + 1
        docs.append(f"""apiVersion: v1
kind: Pod
metadata: {{name: {app}-{seen[app]}, labels: {{app: {app}}}}}
spec: {{nodeName: {node}}}""")
    return "\n---\n".join(docs) + "\n"


def _router(name: str, addr: str, neighbours: list[str], max_paths: bool) -> str:
    lines = [f"# router {name} {addr}", "router bgp 64500"]
    for ip in neighbours:
        lines.append(f" neighbor {ip} remote-as 64512")
    for ip in neighbours:
        lines.append(f" neighbor {ip} prefix-list FROM-CLUSTER in")
    if max_paths:
        lines.append(" maximum-paths 8")
    lines.append("ip prefix-list FROM-CLUSTER permit 198.51.100.32/28 le 32")
    return "\n".join(lines) + "\n"


def sample() -> dict[str, str]:
    ips = [ip for _, ip, _ in NODES]
    routers = _router("edge-a", "10.20.0.1", ips, True) + "\n" + _router("edge-b", "10.20.0.2", ips[:2], False)
    dns = """game-api.play.example     60  A  198.51.100.34
results-feed.play.example 60  A  198.51.100.35
video-edge.play.example   3600 A 198.51.100.50
"""
    return {"cluster": _cluster(), "routers": routers, "dns": dns}
