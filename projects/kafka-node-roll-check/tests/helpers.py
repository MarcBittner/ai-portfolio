from noderoll.model import Broker, Cluster, Group, Params, Partition, Pdb

ONE_AWAY = Pdb("kafka", "maxUnavailable", 1)


def three_brokers(partitions=None, rate=10.0, pdb=ONE_AWAY, **group):
    """Brokers 0, 1, 2 in three zones, one node and one node group each, all groups in one plan."""
    parts = partitions or [Partition("events", 0, (0, 1, 2), (0, 1, 2), 2)]
    return Cluster(
        brokers=[Broker(i, f"kafka-{i}", f"node-{i}", f"grp-{i}", "abc"[i], pdbs=("kafka",) if pdb else ())
                 for i in range(3)],
        partitions=parts,
        groups=[Group(f"grp-{i}", f"aws_eks_node_group.g{i}", **group) for i in range(3)],
        pdbs=[pdb] if pdb else [],
        rates={p.topic: rate for p in parts},
    )


# Worked by hand for three_brokers() with a 10 MB/s topic:
#   every broker holds a copy, so it takes in 10 MB/s
#   down 40 + 60 = 100 s, so it comes back 100 x 10 = 1000 MB behind
#   it can take in 20 MB/s, 10 are needed for new data, so 1000 / 10 = 100 s to catch up
PARAMS = Params(stop_s=40, start_s=60, catchup_mbps=20, drain_timeout_s=900, settle_s=60)
