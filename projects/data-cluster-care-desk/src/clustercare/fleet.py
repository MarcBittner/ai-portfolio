"""Invented clients and readings."""

FLEET = {
    "freight-search": {
        "client": "Bramblewick Freight", "name": "Shipment search", "engine": "elasticsearch", "env": "AWS",
        "slo": (99.9, 31.0, 1.2),
        "alerts": [("Cluster status yellow", 22, 3), ("CPU above 70%", 140, 0), ("Disk above 85%", 9, 8),
                   ("JVM old GC over 1s", 31, 4)],
        "readings": {"status": "yellow", "data_nodes": 3, "ram_gb_per_node": 64, "heap_gb_per_node": 16,
                     "shards": 1860, "unassigned_shards": 14, "indices_without_ilm": 212,
                     "snapshot_age_hours": 97, "disk_used_gb": 5270, "disk_total_gb": 6000, "daily_growth_gb": 58},
    },
    "clinic-sessions": {
        "client": "Larkspur Clinics", "name": "Patient portal sessions", "engine": "redis", "env": "Azure",
        "slo": (99.95, 14.0, 0.4),
        "alerts": [("Memory above 80%", 17, 15), ("Connected clients spike", 64, 1),
                   ("Replica link down", 2, 2), ("Slowlog entry", 410, 0)],
        "readings": {"role": "store", "node_memory_gb": 16, "used_memory_gb": 11.3, "maxmemory_gb": 12,
                     "maxmemory_policy": "allkeys-lru", "evicted_keys_per_min": 340, "keyspace_hits": 9120000,
                     "keyspace_misses": 410000, "aof_enabled": False, "rdb_last_save_age_min": 52,
                     "connected_replicas": 1, "sentinels": 3, "disk_used_gb": 41, "disk_total_gb": 128,
                     "daily_growth_gb": 0.2},
    },
    "retail-orders": {
        "client": "Tidewell Retail", "name": "Order event stream", "engine": "kafka", "env": "GCP",
        "slo": (99.9, 52.0, 1.5),
        "alerts": [("Consumer lag above 1,000", 530, 6), ("Under-replicated partitions", 4, 4),
                   ("Broker disk above 75%", 12, 2)],
        "readings": {"topic": "orders.events", "consumer_group": "order-fulfilment", "partitions": 24,
                     "replication_factor": 3, "min_insync_replicas": 1, "under_replicated_partitions": 12,
                     "unclean_leader_election": True, "consumers": 6, "consumer_lag": 18400000,
                     "produce_rate_per_s": 2600, "consume_rate_per_s": 1900, "retention_hours": 72,
                     "disk_used_gb": 2900, "disk_total_gb": 4000, "daily_growth_gb": 22},
    },
    "press-logs": {
        "client": "Juniper Press", "name": "Application logs", "engine": "elasticsearch", "env": "AWS",
        "slo": (99.5, 40.0, 0.0),
        "alerts": [("Cluster status yellow", 1, 1), ("Disk above 85%", 0, 0)],
        "readings": {"status": "green", "data_nodes": 3, "ram_gb_per_node": 64, "heap_gb_per_node": 30,
                     "shards": 900, "unassigned_shards": 0, "indices_without_ilm": 0, "snapshot_age_hours": 7,
                     "disk_used_gb": 2900, "disk_total_gb": 6000, "daily_growth_gb": 14},
    },
}
