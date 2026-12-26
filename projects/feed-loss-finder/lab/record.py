#!/usr/bin/env python3
"""Records the sample captures. Linux, root, Python 3.12+, iproute2, nftables, tcpdump and ffmpeg.

  camera -- switch -- edge ==(tunnel over a poor link)== hub -- post

Five network namespaces. ffmpeg on "camera" sends real H.264 video to "post". The kernel routes and translates
addresses; the tunnel between edge and hub is this process, which delays, queues and drops packets and writes down
what it dropped and why. tcpdump runs on the LAN side of edge and of hub. The app never sees the drop log: the
tests compare its findings with it.
"""
import argparse
import fcntl
import heapq
import json
import os
import random
import select
import struct
import subprocess as sp
import sys
import time

POST = "172.20.8.40"


def sh(cmd, **kw):
    return sp.run(cmd, shell=True, check=True, capture_output=True, text=True, **kw).stdout


def build(tag):
    ns = {n: f"{n}{tag}" for n in ("cam", "sw", "edge", "hub", "post")}
    for n in ns.values():
        sh(f"ip netns add {n} && ip -n {n} link set lo up")
        sh(f"ip netns exec {n} sysctl -qw net.ipv4.ip_forward=1")
    for a, ia, b, ib in (("cam", "eth0", "sw", "cam0"), ("sw", "up0", "edge", "lan0"), ("hub", "lan0", "post", "eth0")):
        sh(f"ip link add {ia} netns {ns[a]} type veth peer name {ib} netns {ns[b]}")
        sh(f"ip -n {ns[a]} link set {ia} up; ip -n {ns[b]} link set {ib} up")
    addr = {"cam": [("eth0", "192.168.50.20/25")], "sw": [("cam0", "192.168.50.1/25"), ("up0", "192.168.50.129/30")],
            "edge": [("lan0", "192.168.50.130/30")], "hub": [("lan0", "172.20.8.1/24")], "post": [("eth0", POST + "/24")]}
    for n, items in addr.items():
        for dev, a in items:
            sh(f"ip -n {ns[n]} addr add {a} dev {dev}")
    sh(f"ip -n {ns['cam']} route add default via 192.168.50.1")
    sh(f"ip -n {ns['sw']} route add default via 192.168.50.130")
    sh(f"ip -n {ns['edge']} route add 192.168.50.0/25 via 192.168.50.129")
    sh(f"ip -n {ns['post']} route add default via 172.20.8.1")
    return ns


def tun(namespace, address):
    with open(f"/run/netns/{namespace}") as target, open("/proc/self/ns/net") as home:
        os.setns(target.fileno(), os.CLONE_NEWNET)
        fd = os.open("/dev/net/tun", os.O_RDWR | os.O_NONBLOCK)
        fcntl.ioctl(fd, 0x400454CA, struct.pack("16sH22s", b"tun0", 0x1001, b""))
        os.setns(home.fileno(), os.CLONE_NEWNET)
    sh(f"ip -n {namespace} addr add {address} dev tun0 && ip -n {namespace} link set tun0 mtu 1500 up")
    return fd


class Link:
    """One direction of the poor link."""

    def __init__(s, o, seed, shaped, log):
        s.o, s.rng, s.shaped, s.log = o, random.Random(seed), shaped, log
        s.busy_until = s.latest = 0.0

    def offer(s, p, now, t0):
        """Time of arrival, or None when the packet is dropped."""
        why, at = None, now
        if len(p) > s.o.inner_max:
            why = "size"
        elif any(a <= now - t0 < b for a, b in s.o.outage):
            why = "outage"
        elif s.shaped and s.o.rate:
            wait = max(0.0, s.busy_until - now)
            if wait * s.o.rate * 125 + len(p) > s.o.queue:
                why = "queue"
            else:
                s.busy_until = max(now, s.busy_until) + len(p) / (s.o.rate * 125)
                at = s.busy_until
        if not why and s.rng.random() < s.o.loss / 100:
            why = "loss"
        if s.shaped and p[9] == 17:
            s.log.append([key(p), len(p), why])
        if why:
            return None
        # A tunnel over one path keeps the order.
        s.latest = max(s.latest, at + s.o.delay / 1000 + s.rng.random() * s.o.jitter / 1000)
        return s.latest


def key(p):
    """RTP or SRT sequence number, enough to find the packet again in the captures."""
    u = p[(p[0] & 15) * 4 + 8:]
    return struct.unpack(">H", u[2:4])[0] if u[0] >> 6 == 2 and u[1] & 127 == 96 else struct.unpack(">I", u[:4])[0]


def carry(a, b, o, stop, log):
    ways = {a: (b, Link(o, 7, True, log)), b: (a, Link(o, 8, False, log))}
    heap, n, t0 = [], 0, None
    ep = select.epoll()
    ep.register(a, select.EPOLLIN)
    ep.register(b, select.EPOLLIN)
    while not stop():
        now = time.monotonic()
        while heap and heap[0][0] <= now:
            _, _, out, p = heapq.heappop(heap)
            os.write(out, p)
        wait = min(0.05, max(0.0, heap[0][0] - now)) if heap else 0.05
        for fd, _ in ep.poll(wait):
            while True:
                try:
                    p = os.read(fd, 2048)
                except BlockingIOError:
                    break
                if p[0] >> 4 != 4:
                    continue
                now = time.monotonic()
                if t0 is None and p[9] == 17:
                    t0 = now
                out, link = ways[fd]
                at = link.offer(p, now, t0 or now)
                if at is not None:
                    n += 1
                    heapq.heappush(heap, (at, n, out, p))


def shift_clock(path, seconds):
    """The second laptop's clock is wrong on purpose: the app may not rely on equal clocks."""
    d = bytearray(open(path, "rb").read())
    at = 24
    while at < len(d):
        s, us, n, _ = struct.unpack("<IIII", d[at:at + 16])
        t = s * 1_000_000 + us + round(seconds * 1e6)
        d[at:at + 8] = struct.pack("<II", *divmod(t, 1_000_000))
        at += 16 + n
    open(path, "wb").write(d)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("name")
    a.add_argument("--out", default="web/public/samples")
    a.add_argument("--mode", choices=["rtp", "srt"], default="rtp")
    a.add_argument("--seconds", type=float, default=14)
    a.add_argument("--bitrate", type=int, default=1400, help="video, kbit/s")
    a.add_argument("--bufsize", type=int, default=0, help="encoder rate buffer, kbit; half the bitrate when 0")
    a.add_argument("--pkt", type=int, default=1472, help="UDP payload for RTP, SRT payload for SRT")
    a.add_argument("--latency", type=int, default=120, help="SRT latency, ms")
    a.add_argument("--inner-max", type=int, default=1500, help="largest IP packet the path passes")
    a.add_argument("--rate", type=float, default=0, help="link rate, kbit/s, 0 for no limit")
    a.add_argument("--queue", type=int, default=40000, help="bytes the link buffers")
    a.add_argument("--loss", type=float, default=0, help="percent")
    a.add_argument("--outage", type=lambda s: tuple(map(float, s.split("-"))), action="append", default=[])
    a.add_argument("--delay", type=float, default=40, help="one way, ms")
    a.add_argument("--jitter", type=float, default=2)
    a.add_argument("--switch-loss", type=int, default=0, help="per mille, dropped before the camera-side capture")
    a.add_argument("--snap", type=int, default=96)
    a.add_argument("--clock", type=float, default=-2.4)
    o = a.parse_args()
    import threading
    tag = f"{os.getpid() % 100000}"
    os.makedirs(o.out, exist_ok=True)
    ns, procs, log, done = build(tag), [], [], threading.Event()
    try:
        ea, hb = tun(ns["edge"], "10.77.0.1/30"), tun(ns["hub"], "10.77.0.2/30")
        sh(f"ip -n {ns['edge']} route add 172.20.8.0/24 dev tun0")
        nat = "table ip n { chain p { type nat hook postrouting priority 100; oifname tun0 masquerade; }; }"
        sh(f"ip netns exec {ns['edge']} nft '{nat}'")
        t = threading.Thread(target=carry, args=(ea, hb, o, done.is_set, log))
        t.start()
        cam, post = (["ip", "netns", "exec", ns[n]] for n in ("cam", "post"))
        ping = sp.run([*cam, "ping", "-c", "5", "-i", "0.2", POST], capture_output=True, text=True).stdout
        big = sp.run([*cam, "ping", "-c", "3", "-i", "0.2", "-W", "1", "-M", "do", "-s", "1472", POST],
                     capture_output=True, text=True).stdout
        if o.switch_loss:
            rule = ("table ip w { chain f { type filter hook forward priority 0; "
                    f"meta l4proto udp numgen random mod 1000 < {o.switch_loss} drop; }}; }}")
            sh(f"ip netns exec {ns['sw']} nft '{rule}'")
        files = {}
        for side, dev in (("edge", "lan0"), ("hub", "lan0")):
            files[side] = f"{o.out}/{o.name}-{'camera' if side == 'edge' else 'post'}.pcap"
            procs.append(sp.Popen(["ip", "netns", "exec", ns[side], "tcpdump", "-i", dev, "-s", str(o.snap), "-U",
                                   "-Z", "root", "-w", files[side], "udp"], stderr=sp.DEVNULL))
        if o.mode == "rtp":
            sink = "import socket,time\ns=[socket.socket(2,2) for _ in 'ab']\ns[0].bind(('',5004));s[1].bind(('',5005))\n"
            procs.append(sp.Popen([*post, sys.executable, "-c", sink + "time.sleep(999)"]))
            out = ["-f", "rtp", f"rtp://{POST}:5004?pkt_size={o.pkt}"]
        else:
            us = o.latency * 1000
            procs.append(sp.Popen([*post, "ffmpeg", "-v", "error", "-i", f"srt://0.0.0.0:7001?mode=listener&latency={us}",
                                   "-c", "copy", "-f", "null", "-"], stderr=sp.DEVNULL))
            out = ["-f", "mpegts", f"srt://{POST}:7001?pkt_size={o.pkt}&latency={us}&connect_timeout=8000"]
        time.sleep(1)
        k = o.bitrate
        run = sp.run([*cam, "ffmpeg", "-v", "error", "-readrate", "1", "-readrate_initial_burst", "0.01", "-f", "lavfi", "-i",
                      "testsrc2=size=640x360:rate=25,noise=alls=14:allf=t", "-t", str(o.seconds), "-c:v", "libx264",
                      "-preset", "veryfast", "-tune", "zerolatency", "-threads", "1", "-pix_fmt", "yuv420p", "-bf", "0", "-g", "50", "-sc_threshold", "0", "-b:v",
                      f"{k}k", "-maxrate", f"{k}k", "-bufsize", f"{o.bufsize or k // 2}k", *out], capture_output=True, text=True)
        time.sleep(2)
        if run.stderr.strip():
            print("ffmpeg:", run.stderr.strip()[-400:])
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait()
        done.set()
        t.join()
        for n in ns.values():
            sp.run(["ip", "netns", "del", n])
    shift_clock(files["hub"], o.clock)
    count = {}
    for _, _, why in log:
        count[why or "delivered"] = count.get(why or "delivered", 0) + 1
    link = {k: getattr(o, k) for k in ("mode", "bitrate", "bufsize", "pkt", "latency", "inner_max", "rate", "queue", "loss",
                                       "outage", "delay", "jitter", "switch_loss", "clock")}
    truth = {"recorded": time.strftime("%Y-%m-%d"), "link": link, "count": count, "ping": ping.strip().split("\n")[-2:],
             "bigPing": big.strip().split("\n")[-1 if "rtt" not in big else -2], "log": log}
    os.makedirs("lab/truth", exist_ok=True)
    json.dump(truth, open(f"lab/truth/{o.name}.json", "w"), separators=(",", ":"))
    print(o.name, count, truth["ping"], truth["bigPing"], {f: os.path.getsize(f) for f in files.values()})


main()
