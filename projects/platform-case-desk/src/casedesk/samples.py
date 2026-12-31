"""Made-up cases; no real cluster, customer or serial number."""

SAMPLES = [
    {"id": 'san', "title": 'API is slow since last night', "note": 'A control plane node keeps changing etcd leader.', "text": """$ oc get clusterversion
NAME      VERSION   AVAILABLE   PROGRESSING
version   4.16.21   True        False
$ oc get co
NAME                  VERSION   AVAILABLE   PROGRESSING   DEGRADED
authentication        4.16.21   True        False         False
etcd                  4.16.21   True        False         True
kube-apiserver        4.16.21   True        False         True
machine-config        4.16.21   True        False         False
network               4.16.21   True        False         False
openshift-apiserver   4.16.21   True        False         False
storage               4.16.21   True        False         False
$ oc get nodes
NAME       STATUS   ROLES           AGE    VERSION
master-0   Ready    control-plane   214d   v1.29.10
master-1   Ready    control-plane   214d   v1.29.10
master-2   Ready    control-plane   214d   v1.29.10
worker-0   Ready    worker          214d   v1.29.10
worker-1   Ready    worker          214d   v1.29.10
worker-2   Ready    worker          214d   v1.29.10
$ oc get mcp
NAME     UPDATED   UPDATING   DEGRADED   MACHINECOUNT   READYMACHINECOUNT
master   True      False      False      3              3
worker   True      False      False      3              3
$ oc get pdb -A
NAMESPACE        NAME             MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
case-index       search           2               N/A               1                     90d
openshift-etcd   etcd-guard-pdb   N/A             1                 1                     214d
$ multipath -ll
mpatha (360002ac0000000000000001200001f3a) dm-2 HPE,MSA 2060 FC
size=1.0T features='1 queue_if_no_path' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 1:0:0:1 sdb 8:16 active ready running
| `- 2:0:0:1 sdd 8:48 failed faulty offline
`-+- policy='service-time 0' prio=10 status=enabled
  |- 1:0:1:1 sdc 8:32 active ready running
  `- 2:0:1:1 sde 8:64 failed faulty offline
$ journalctl -k
Dec 30 23:41:02 master-1 kernel: lpfc 0000:3b:00.1: 1:1305 Link Down Event x2 received
Dec 30 23:41:07 master-1 kernel: rport-2:0-1: blocked FC remote port time out: removing target and saving binding
Dec 30 23:41:07 master-1 kernel: device-mapper: multipath: 253:2: Failing path 8:48.
$ oc get events -A
openshift-etcd   4m   Warning   EtcdLeaderChangeMetrics   Detected leader change increase of 5 over 5 minutes
openshift-etcd   3m   Warning   Unhealthy   etcd fsync took too long (2.1s)
$ ipmitool sel list
 1 | 12/01/2026 | 02:00:00 | Event Logging Disabled #0x72 | Log area reset/cleared | Asserted
"""},
    {"id": 'drain', "title": 'Upgrade stuck on one worker', "note": 'The worker pool has said updating for two hours.', "text": """$ oc get clusterversion
NAME      VERSION   AVAILABLE   PROGRESSING
version   4.16.21   True        False
$ oc get co
NAME                  VERSION   AVAILABLE   PROGRESSING   DEGRADED
authentication        4.16.21   True        False         False
etcd                  4.16.21   True        False         False
kube-apiserver        4.16.21   True        False         False
machine-config        4.16.21   True        False         False
network               4.16.21   True        False         False
openshift-apiserver   4.16.21   True        False         False
storage               4.16.21   True        False         False
$ oc get nodes
NAME       STATUS   ROLES           AGE    VERSION
master-0   Ready    control-plane   214d   v1.29.10
master-1   Ready    control-plane   214d   v1.29.10
master-2   Ready    control-plane   214d   v1.29.10
worker-0   Ready    worker          214d   v1.29.10
worker-1   Ready    worker          214d   v1.29.10
worker-2   Ready    worker          214d   v1.29.10
$ oc get mcp
NAME     UPDATED   UPDATING   DEGRADED   MACHINECOUNT   READYMACHINECOUNT
master   True      False      False      3              3
worker   False     True       False      3              1
$ oc get pdb -A
NAMESPACE        NAME             MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
case-index       search           2               N/A               0                     90d
openshift-etcd   etcd-guard-pdb   N/A             1                 1                     214d
$ multipath -ll
mpatha (360002ac0000000000000001200001f3a) dm-2 HPE,MSA 2060 FC
size=1.0T features='1 queue_if_no_path' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 1:0:0:1 sdb 8:16 active ready running
| `- 2:0:0:1 sdd 8:48 active ready running
`-+- policy='service-time 0' prio=10 status=enabled
  |- 1:0:1:1 sdc 8:32 active ready running
  `- 2:0:1:1 sde 8:64 active ready running
$ oc get events -A
openshift-machine-config-operator   2m   Warning   FailedToDrain   node worker-1: cannot evict pod case-index/search-1 as it would violate the pod's disruption budget
$ oc get vmi -A -o wide
NAMESPACE   NAME             AGE   PHASE     NODENAME   READY   LIVE-MIGRATABLE
lab         licence-server   63d   Running   worker-1   True    False
lab         jump-host        12d   Running   worker-0   True    True
$ oc get applications.argoproj.io -A
NAMESPACE          NAME         SYNC STATUS   HEALTH STATUS
openshift-gitops   case-index   OutOfSync     Degraded
openshift-gitops   logging      Synced        Healthy
$ ipmitool sel list
 1 | 12/01/2026 | 02:00:00 | Event Logging Disabled #0x72 | Log area reset/cleared | Asserted
"""},
    {"id": 'memory', "title": 'A worker dropped out overnight', "note": 'One node is NotReady after an unplanned restart.', "text": """$ oc get clusterversion
NAME      VERSION   AVAILABLE   PROGRESSING
version   4.16.21   True        False
$ oc get co
NAME                  VERSION   AVAILABLE   PROGRESSING   DEGRADED
authentication        4.16.21   True        False         False
etcd                  4.16.21   True        False         False
kube-apiserver        4.16.21   True        False         False
machine-config        4.16.21   True        False         False
network               4.16.21   True        False         False
openshift-apiserver   4.16.21   True        False         False
storage               4.16.21   True        False         False
$ oc get nodes
NAME       STATUS     ROLES           AGE    VERSION
master-0   Ready      control-plane   214d   v1.29.10
master-1   Ready      control-plane   214d   v1.29.10
master-2   Ready      control-plane   214d   v1.29.10
worker-0   Ready      worker          214d   v1.29.10
worker-1   Ready      worker          214d   v1.29.10
worker-2   NotReady   worker          214d   v1.29.10
$ oc get mcp
NAME     UPDATED   UPDATING   DEGRADED   MACHINECOUNT   READYMACHINECOUNT
master   True      False      False      3              3
worker   True      False      False      3              3
$ oc get pdb -A
NAMESPACE        NAME             MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
case-index       search           2               N/A               1                     90d
openshift-etcd   etcd-guard-pdb   N/A             1                 1                     214d
$ multipath -ll
mpatha (360002ac0000000000000001200001f3a) dm-2 HPE,MSA 2060 FC
size=1.0T features='1 queue_if_no_path' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 1:0:0:1 sdb 8:16 active ready running
| `- 2:0:0:1 sdd 8:48 active ready running
`-+- policy='service-time 0' prio=10 status=enabled
  |- 1:0:1:1 sdc 8:32 active ready running
  `- 2:0:1:1 sde 8:64 active ready running
$ ipmitool sel list
 41 | 12/30/2026 | 21:14:07 | Memory #0x87 | Uncorrectable ECC (DIMM_A3) | Asserted
 42 | 12/30/2026 | 21:14:09 | System Event | OEM System boot event | Asserted
$ journalctl -k
Dec 30 21:13:58 worker-2 kernel: mce: [Hardware Error]: Machine check events logged
Dec 30 21:13:58 worker-2 kernel: EDAC MC0: 1 UE memory read error on CPU_SrcID#0_Ha#0_Chan#0_DIMM#2
$ oc get managedcluster
NAME            HUB ACCEPTED   JOINED   AVAILABLE   AGE
local-cluster   true           True     True        214d
field-site-2    true           True     Unknown     101d
"""},
    {"id": 'nic', "title": 'Intermittent timeouts on one host', "note": 'Nothing is down, but requests stall now and then.', "text": """$ oc get clusterversion
NAME      VERSION   AVAILABLE   PROGRESSING
version   4.16.21   True        False
$ oc get co
NAME                  VERSION   AVAILABLE   PROGRESSING   DEGRADED
authentication        4.16.21   True        False         False
etcd                  4.16.21   True        False         False
kube-apiserver        4.16.21   True        False         False
machine-config        4.16.21   True        False         False
network               4.16.21   True        False         False
openshift-apiserver   4.16.21   True        False         False
storage               4.16.21   True        False         False
$ oc get nodes
NAME       STATUS   ROLES           AGE    VERSION
master-0   Ready    control-plane   214d   v1.29.10
master-1   Ready    control-plane   214d   v1.29.10
master-2   Ready    control-plane   214d   v1.29.10
worker-0   Ready    worker          214d   v1.29.10
worker-1   Ready    worker          214d   v1.29.10
worker-2   Ready    worker          214d   v1.29.10
$ oc get mcp
NAME     UPDATED   UPDATING   DEGRADED   MACHINECOUNT   READYMACHINECOUNT
master   True      False      False      3              3
worker   True      False      False      3              3
$ oc get pdb -A
NAMESPACE        NAME             MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
case-index       search           2               N/A               1                     90d
openshift-etcd   etcd-guard-pdb   N/A             1                 1                     214d
$ multipath -ll
mpatha (360002ac0000000000000001200001f3a) dm-2 HPE,MSA 2060 FC
size=1.0T features='1 queue_if_no_path' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 1:0:0:1 sdb 8:16 active ready running
| `- 2:0:0:1 sdd 8:48 active ready running
`-+- policy='service-time 0' prio=10 status=enabled
  |- 1:0:1:1 sdc 8:32 active ready running
  `- 2:0:1:1 sde 8:64 active ready running
$ ipmitool sel list
 1 | 12/01/2026 | 02:00:00 | Event Logging Disabled #0x72 | Log area reset/cleared | Asserted
$ ip -s link
4: ens1f0: <BROADCAST,MULTICAST,SLAVE,UP,LOWER_UP> mtu 9000 qdisc mq master bond0 state UP
    link/ether 02:00:00:00:00:01 brd ff:ff:ff:ff:ff:ff
    RX:    bytes  packets errors dropped  missed   mcast
    912837465 8812345  48213       0       0   12044
    TX:    bytes  packets errors dropped carrier collsns
    712837465 6812345      0       0       0       0
"""},
    {"id": 'healthy', "title": 'Ready for the upgrade window?', "note": 'A check before the next patch release.', "text": """$ oc get clusterversion
NAME      VERSION   AVAILABLE   PROGRESSING
version   4.16.21   True        False
$ oc get co
NAME                  VERSION   AVAILABLE   PROGRESSING   DEGRADED
authentication        4.16.21   True        False         False
etcd                  4.16.21   True        False         False
kube-apiserver        4.16.21   True        False         False
machine-config        4.16.21   True        False         False
network               4.16.21   True        False         False
openshift-apiserver   4.16.21   True        False         False
storage               4.16.21   True        False         False
$ oc get nodes
NAME       STATUS   ROLES           AGE    VERSION
master-0   Ready    control-plane   214d   v1.29.10
master-1   Ready    control-plane   214d   v1.29.10
master-2   Ready    control-plane   214d   v1.29.10
worker-0   Ready    worker          214d   v1.29.10
worker-1   Ready    worker          214d   v1.29.10
worker-2   Ready    worker          214d   v1.29.10
$ oc get mcp
NAME     UPDATED   UPDATING   DEGRADED   MACHINECOUNT   READYMACHINECOUNT
master   True      False      False      3              3
worker   True      False      False      3              3
$ oc get pdb -A
NAMESPACE        NAME             MIN AVAILABLE   MAX UNAVAILABLE   ALLOWED DISRUPTIONS   AGE
case-index       search           2               N/A               1                     90d
openshift-etcd   etcd-guard-pdb   N/A             1                 1                     214d
$ multipath -ll
mpatha (360002ac0000000000000001200001f3a) dm-2 HPE,MSA 2060 FC
size=1.0T features='1 queue_if_no_path' hwhandler='1 alua' wp=rw
|-+- policy='service-time 0' prio=50 status=active
| |- 1:0:0:1 sdb 8:16 active ready running
| `- 2:0:0:1 sdd 8:48 active ready running
`-+- policy='service-time 0' prio=10 status=enabled
  |- 1:0:1:1 sdc 8:32 active ready running
  `- 2:0:1:1 sde 8:64 active ready running
$ ipmitool sel list
 1 | 12/01/2026 | 02:00:00 | Event Logging Disabled #0x72 | Log area reset/cleared | Asserted
"""},
]
