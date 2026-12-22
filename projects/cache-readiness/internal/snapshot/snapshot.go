// Package snapshot is what the tool knows about a running cluster. It is plain
// JSON so it can be collected inside a network and reviewed somewhere else.
package snapshot

import (
	"encoding/json"
	"fmt"
	"io"
	"time"
)

const Version = 1

type Snapshot struct {
	Version       int            `json:"version"`
	TakenAt       time.Time      `json:"taken_at"`
	ClusterMode   bool           `json:"cluster_mode"`
	ClusterState  string         `json:"cluster_state,omitempty"`
	SlotsAssigned int            `json:"slots_assigned,omitempty"`
	Shards        []Shard        `json:"shards"`
	Slowlog       []SlowEntry    `json:"slowlog"`
	Gaps          []Gap          `json:"not_collected"`
	Issued        map[string]int `json:"commands_issued"`
	WindowMS      int64          `json:"sample_window_ms"`
	DurationMS    int64          `json:"duration_ms"`
}

type Shard struct {
	Slots    []SlotRange `json:"slots"`
	Primary  *Node       `json:"primary"`
	Replicas []Node      `json:"replicas"`
	Sample   *Sample     `json:"key_sample,omitempty"`
}

type SlotRange struct {
	From int `json:"from"`
	To   int `json:"to"`
}

type Node struct {
	ID        string `json:"id,omitempty"`
	Addr      string `json:"addr"`
	Zone      string `json:"zone,omitempty"`
	Health    string `json:"health,omitempty"`
	Reachable bool   `json:"reachable"`

	Version     string        `json:"redis_version,omitempty"`
	UsedMemory  int64         `json:"used_memory"`
	MaxMemory   int64         `json:"maxmemory"`
	DatasetSize int64         `json:"used_memory_dataset"`
	Policy      string        `json:"maxmemory_policy,omitempty"`
	Keys        int64         `json:"keys"`
	Expires     int64         `json:"keys_with_ttl"`
	OpsPerSec   float64       `json:"ops_per_sec"`
	Evicted     int64         `json:"evicted_keys"`
	EvictedRate float64       `json:"evicted_per_sec"`
	Clients     int64         `json:"connected_clients"`
	CPUPct      float64       `json:"main_thread_cpu_pct"`
	ReplOffset  int64         `json:"repl_offset"`
	LinkUp      bool          `json:"master_link_up,omitempty"`
	Links       []ReplicaLink `json:"replica_links,omitempty"`
}

type ReplicaLink struct {
	Addr   string `json:"addr"`
	State  string `json:"state"`
	Offset int64  `json:"offset"`
	LagSec int    `json:"lag_sec"`
}

type Sample struct {
	From       string    `json:"scanned_on"`
	Scanned    int       `json:"keys_sampled"`
	Total      int64     `json:"keys_total"`
	Partial    bool      `json:"walk_stopped_early,omitempty"`
	Bytes      int64     `json:"bytes_sampled"`
	NoTTL      int       `json:"keys_without_ttl"`
	NoTTLBytes int64     `json:"bytes_without_ttl"`
	Tags       []TagStat `json:"tags"`
	Top        []KeyStat `json:"largest_keys"`
}

type TagStat struct {
	Tag   string `json:"tag"`
	Slot  int    `json:"slot"`
	Keys  int    `json:"keys"`
	Bytes int64  `json:"bytes"`
}

type KeyStat struct {
	Pattern string `json:"key_pattern"`
	Type    string `json:"type"`
	Bytes   int64  `json:"bytes"`
	TTL     bool   `json:"has_ttl"`
}

type SlowEntry struct {
	Node    string    `json:"node"`
	At      time.Time `json:"at"`
	Micros  int64     `json:"micros"`
	Command string    `json:"command"`
	Args    int       `json:"args"`
}

type Gap struct {
	What string `json:"what"`
	Why  string `json:"why"`
}

// Primaries returns the shards that have a primary.
func (s *Snapshot) Primaries() []Shard {
	var out []Shard
	for _, sh := range s.Shards {
		if sh.Primary != nil {
			out = append(out, sh)
		}
	}
	return out
}

func (s *Snapshot) Gap(what string) (string, bool) {
	for _, g := range s.Gaps {
		if g.What == what {
			return g.Why, true
		}
	}
	return "", false
}

// Read parses an uploaded or saved snapshot and rejects anything that is not one.
func Read(r io.Reader) (*Snapshot, error) {
	var s Snapshot
	d := json.NewDecoder(r)
	if err := d.Decode(&s); err != nil {
		return nil, fmt.Errorf("snapshot is not valid JSON: %w", err)
	}
	if s.Version != Version {
		return nil, fmt.Errorf("snapshot version %d, this tool reads version %d: make it with `cachecheck collect`", s.Version, Version)
	}
	if len(s.Shards) == 0 || len(s.Shards) > 500 {
		return nil, fmt.Errorf("snapshot has %d shards", len(s.Shards))
	}
	return &s, nil
}
