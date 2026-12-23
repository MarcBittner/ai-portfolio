from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Readings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    disk_used_gb: float = Field(ge=0, le=1e7)
    disk_total_gb: float = Field(gt=0, le=1e7)
    daily_growth_gb: float = Field(ge=0, le=1e6)


class Elasticsearch(Readings):
    status: Literal["green", "yellow", "red"]
    data_nodes: int = Field(ge=1, le=1000)
    ram_gb_per_node: float = Field(gt=0, le=4096)
    heap_gb_per_node: float = Field(gt=0, le=4096)
    shards: int = Field(ge=0, le=10**6)
    unassigned_shards: int = Field(ge=0, le=10**6)
    indices_without_ilm: int = Field(ge=0, le=10**6)
    snapshot_age_hours: float = Field(ge=0, le=10**6)


class Redis(Readings):
    role: Literal["cache", "store"]
    node_memory_gb: float = Field(gt=0, le=4096)
    used_memory_gb: float = Field(ge=0, le=4096)
    maxmemory_gb: float = Field(ge=0, le=4096)
    maxmemory_policy: Literal["noeviction", "allkeys-lru", "allkeys-lfu", "volatile-lru", "volatile-ttl",
                              "allkeys-random", "volatile-random", "volatile-lfu"]
    evicted_keys_per_min: int = Field(ge=0, le=10**9)
    keyspace_hits: int = Field(ge=0)
    keyspace_misses: int = Field(ge=0)
    aof_enabled: bool
    rdb_last_save_age_min: int = Field(ge=0, le=10**6)
    connected_replicas: int = Field(ge=0, le=100)
    sentinels: int = Field(ge=0, le=100)


class Kafka(Readings):
    topic: str = Field(pattern=r"^[a-zA-Z0-9._-]{1,100}$")
    consumer_group: str = Field(pattern=r"^[a-z0-9-]{1,63}$")
    partitions: int = Field(ge=1, le=100000)
    replication_factor: int = Field(ge=1, le=10)
    min_insync_replicas: int = Field(ge=1, le=10)
    under_replicated_partitions: int = Field(ge=0, le=100000)
    unclean_leader_election: bool
    consumers: int = Field(ge=1, le=100000)
    consumer_lag: int = Field(ge=0, le=10**12)
    produce_rate_per_s: int = Field(ge=0, le=10**9)
    consume_rate_per_s: int = Field(ge=0, le=10**9)
    retention_hours: int = Field(ge=1, le=10**5)


MODELS = {"elasticsearch": Elasticsearch, "redis": Redis, "kafka": Kafka}
