"""Invented cases. The evidence is written in the format of the real commands."""


def evidence(*, proto="tcp", nconnect=1, ahead=128, big="20 packets transmitted, 20 received, 0% packet loss",
             rtt="0.200", ooo=0, pause=0, node=0, bind="0", bw="1.21GiB/s", jobs=8):
    return f"""$ cat /proc/mounts
10.20.0.5:/train /mnt/train nfs rw,vers=3,rsize=1048576,wsize=1048576,proto={proto},nconnect={nconnect} 0 0
$ cat /sys/class/net/ens1f0/speed
100000
$ cat /sys/class/net/ens1f0/mtu
9000
$ ping -M do -s 8972 -c 20 10.20.0.5
{big}
$ ping -c 20 10.20.0.5
rtt min/avg/max/mdev = 0.150/{rtt}/0.310/0.020 ms
$ cat /sys/class/bdi/0:52/read_ahead_kb
{ahead}
$ ethtool -S ens1f0
rx_packets_phy: 80000000
out_of_sequence: {ooo}
rx_prio3_pause: {pause}
$ cat /sys/class/net/ens1f0/device/numa_node
{node}
$ numactl --show
nodebind: {bind}
$ fio --name=epoch --rw=read --bs=1m --numjobs={jobs} --iodepth=1 --direct=0
READ: bw={bw}
"""


CASES = [
    {"key": "slow-epoch", "name": "Case 1: every epoch is slow",
     "story": "A new 100 Gb/s GPU node reads training data at a fraction of the link. The storage team says it is fine.",
     "evidence": evidence()},
    {"key": "rdma-collapse", "name": "Case 2: RDMA slows under load",
     "story": "The mount runs over RoCE. Alone it is quick; with the whole rack reading it falls apart.",
     "evidence": evidence(proto="rdma", ahead=15360, ooo=800000, bw="2.45GiB/s")},
    {"key": "half-the-nodes", "name": "Case 3: only some nodes are slow",
     "story": "Same mount, same image, but the job on this node was pinned by the scheduler.",
     "evidence": evidence(nconnect=16, ahead=15360, node=1, bind="0", bw="6.1GiB/s", jobs=16)},
]

BUILDS = """# test, better when, runs of the current build, runs of the candidate hotfix
sequential read GB/s, higher, 10.9 11.0 10.8, 11.0 11.1 10.9
checkpoint write GB/s, higher, 6.4 6.5 6.3, 6.5 6.4 6.6
small-file p99 ms, lower, 4.1 4.0 4.2, 5.3 5.1 5.4
"""
