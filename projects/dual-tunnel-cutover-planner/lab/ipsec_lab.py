"""Ground truth for the planner's rules, taken from two real strongSwan gateways.

Needs root, network namespaces, /dev/net/tun and the packages strongswan-swanctl, charon-systemd,
libcharon-extra-plugins, iproute2, iputils-ping and tcpdump. ESP runs in user space, inside UDP.
Run `python3 lab/ipsec_lab.py > lab/results.json`. tests/test_lab.py compares the planner with that file.
"""

import json
import os
import re
import shutil
import subprocess
import time

ROOT = "/tmp/ipsec-lab"
LEGACY = {"ike": "aes256-sha256-modp2048", "esp": "aes256-sha256"}
CNSA = {"ike": "aes256gcm16-prfsha384-ecp384", "esp": "aes256gcm16"}
SITE, HUB = "labsite", "labhub"
BLACK = {SITE: "198.51.100.11", HUB: "192.0.2.1"}
GRAY = {SITE: "10.64.11.1", HUB: "10.64.1.1"}
SIZES = list(range(1360, 1393))
daemons = []


def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"{cmd}\n{r.stdout}{r.stderr}")
    return r.stdout + r.stderr


def ns(node, cmd, check=True):
    return sh(f"ip netns exec {node} {cmd}", check)


def swanctl(node, args, check=True):
    return ns(node, f"swanctl {args} --uri unix://{ROOT}/{node}/vici", check)


def peer(node):
    return HUB if node == SITE else SITE


def topology():
    for n in (SITE, HUB):
        sh(f"ip netns add {n}")
    sh(f"ip link add black netns {SITE} type veth peer name black netns {HUB}")
    for n in (SITE, HUB):
        ns(n, "ip link set lo up")
        ns(n, f"ip addr add {BLACK[n]}/32 peer {BLACK[peer(n)]} dev black")
        ns(n, f"ip addr add {GRAY[n]}/24 dev lo")
        ns(n, "ip link set black mtu 1500 up")


def daemon(node):
    d = f"{ROOT}/{node}"
    os.makedirs(d)
    with open(f"{d}/strongswan.conf", "w") as f:
        f.write(f"""charon-systemd {{
  load = random nonce pem openssl aes sha2 hmac gcm kdf kernel-libipsec kernel-netlink socket-default vici
  retransmit_tries = 2
  retransmit_timeout = 1.0
  plugins {{ vici {{ socket = unix://{d}/vici }} }}
}}
""")
    env = os.environ | {"STRONGSWAN_CONF": f"{d}/strongswan.conf"}
    daemons.append(subprocess.Popen(["ip", "netns", "exec", node, "/usr/sbin/charon-systemd"], env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    for _ in range(50):
        if os.path.exists(f"{d}/vici"):
            return
        time.sleep(0.1)
    raise SystemExit(f"{node}: charon did not start")


def load(node, ike, esp):
    """Replace the node's configuration, as an operator's edit does. Running SAs are left alone."""
    d = f"{ROOT}/{node}"
    with open(f"{d}/swanctl.conf", "w") as f:
        f.write(f"""connections {{ t {{
  version = 2
  local_addrs = {BLACK[node]}
  remote_addrs = {BLACK[peer(node)]}
  proposals = {ike}
  rekey_time = 0
  encap = yes
  local {{
    auth = psk
    id = {node}
  }}
  remote {{
    auth = psk
    id = {peer(node)}
  }}
  children {{ c {{
    local_ts = {GRAY[node]}/32
    remote_ts = {GRAY[peer(node)]}/32
    esp_proposals = {esp}
    rekey_time = 0
  }} }}
}} }}
secrets {{ ike-1 {{ secret = "lab-only-throwaway" }} }}
""")
    swanctl(node, f"--load-all --clear --file {d}/swanctl.conf")


def clear_and_connect():
    for n in (SITE, HUB):
        swanctl(n, "--terminate --ike t --force --timeout 2", check=False)
    return "initiate completed successfully" in swanctl(SITE, "--initiate --child c --timeout 8", check=False)


def carries():
    out = ns(SITE, f"ping -c 2 -W 1 -I {GRAY[SITE]} {GRAY[HUB]}", check=False)
    return " 0% packet loss" in out


def rekeyed(what):
    """True when a forced rekey really produced a new SA."""
    pattern = r"in\s+([0-9a-f]{8})" if what == "child" else r"\bt: #(\d+)"

    def ids():
        return set(re.findall(pattern, swanctl(SITE, "--list-sas")))

    before = ids()
    swanctl(SITE, f"--rekey --{what} {'c' if what == 'child' else 't'}", check=False)
    time.sleep(1.5)
    return bool(ids() - before)


def wire_sizes():
    """IPv4 length on the black wire for each IPv4 length sent into the tunnel."""
    dump = subprocess.Popen(["ip", "netns", "exec", SITE, "tcpdump", "-lnvi", "black", "-Q", "out", "udp port 4500"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    time.sleep(1)
    for size in SIZES:
        ns(SITE, f"ping -c 1 -W 1 -s {size - 28} -I {GRAY[SITE]} {GRAY[HUB]}", check=False)
    time.sleep(0.5)
    dump.terminate()
    lengths = [int(x) for x in re.findall(r"proto UDP \(17\), length (\d+)", dump.stdout.read())]
    lengths = [x for x in lengths if x > 1000]
    if len(lengths) != len(SIZES):
        raise SystemExit(f"expected {len(SIZES)} packets, saw {lengths}")
    return dict(zip(SIZES, lengths, strict=True))


def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    topology()
    for n in (SITE, HUB):
        daemon(n)
    r = {}

    def both(ike, esp):
        load(HUB, ike, esp)
        load(SITE, ike, esp)

    both(**LEGACY)
    r["legacy_pair_comes_up"] = clear_and_connect()
    wire = {"legacy": wire_sizes()}

    load(HUB, **CNSA)
    r["hub_edited_old_sa_still_carries"] = carries()
    r["hub_edited_ike_rekey_works"] = rekeyed("ike")
    r["hub_edited_after_clear_comes_up"] = clear_and_connect()

    load(HUB, f"{CNSA['ike']},{LEGACY['ike']}", f"{CNSA['esp']},{LEGACY['esp']}")
    r["bridged_hub_accepts_legacy_site"] = clear_and_connect()
    load(SITE, **CNSA)
    r["bridged_hub_accepts_cnsa_site"] = clear_and_connect()
    wire["cnsa"] = wire_sizes()

    load(HUB, **CNSA)
    load(SITE, CNSA["ike"], CNSA["esp"] + "-ecp384")
    r["pfs_only_at_site_comes_up"] = clear_and_connect()
    r["pfs_only_at_site_child_rekey_works"] = rekeyed("child")
    load(HUB, CNSA["ike"], CNSA["esp"] + "-ecp384")
    r["pfs_at_both_comes_up"] = clear_and_connect()
    r["pfs_at_both_child_rekey_works"] = rekeyed("child")
    version = sh("dpkg-query -W -f '${Version}' strongswan-swanctl")
    print(json.dumps({"strongswan": version, "observed": r, "wire_length_in_udp": wire}, indent=1))


try:
    main()
finally:
    for p in daemons:
        p.terminate()
    time.sleep(1)
    for name in (SITE, HUB):
        sh(f"ip netns del {name}", check=False)
