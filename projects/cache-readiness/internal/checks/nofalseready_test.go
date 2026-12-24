package checks

import (
	"bytes"
	"encoding/json"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

// hour is one hour of one-minute points per node: high until five minutes ago, then low.
func hour(metric string, high, low float64, nodes ...string) *metrics.Series {
	s := &metrics.Series{Source: "CSV file", Data: map[string]map[string][]metrics.Point{}}
	for _, n := range nodes {
		var pts []metrics.Point
		for m := 60; m >= 0; m-- {
			v := low
			if m > 5 {
				v = high
			}
			pts = append(pts, metrics.Point{At: now.Add(-time.Duration(m) * time.Minute), Value: v})
		}
		s.Data[n] = map[string][]metrics.Point{metric: pts}
	}
	return s
}

func encryptionOff(t *testing.T) *plan.Declared {
	raw, err := os.ReadFile("../../infra/plans/safe-add-replica/plan.json")
	if err != nil {
		t.Fatal(err)
	}
	var doc map[string]any
	if err := json.Unmarshal(raw, &doc); err != nil {
		t.Fatal(err)
	}
	for _, r := range doc["resource_changes"].([]any) {
		rc := r.(map[string]any)
		if rc["type"] != "aws_elasticache_replication_group" {
			continue
		}
		ch := rc["change"].(map[string]any)
		before, after := ch["before"].(map[string]any), ch["after"].(map[string]any)
		after["replicas_per_node_group"] = before["replicas_per_node_group"]
		before["transit_encryption_enabled"], after["transit_encryption_enabled"] = true, false
	}
	b, _ := json.Marshal(doc)
	d, err := plan.Read(bytes.NewReader(b))
	if err != nil {
		t.Fatal(err)
	}
	return d
}

func TestEncryptionOffIsNamed(t *testing.T) {
	r := Review(Input{Snap: healthy(), Peak: 1.5, Plan: encryptionOff(t)})
	if f := find(t, r, "TF1"); r.Overall != NotReady || !strings.Contains(f.Summary, "encryption in transit off") {
		t.Fatalf("%s: %s", r.Overall, f.Summary)
	}
}

// A missing, stale or unread input is never a pass.
func TestNoFalseReady(t *testing.T) {
	if got := Review(Input{Snap: healthy(), Peak: 1.5}).Overall; got != Ready {
		t.Fatalf("control: a healthy snapshot reads %q", got)
	}
	nodes := []string{"a:1", "b:1", "c:1"}
	for _, c := range []struct {
		name string
		in   func() Input
	}{
		{"1 a primary that did not answer", func() Input {
			s := healthy()
			s.Shards[1].Primary.Reachable = false
			return Input{Snap: s}
		}},
		{"2 the cluster reports itself down and a shard is gone", func() Input {
			s := healthy()
			s.ClusterState, s.SlotsAssigned, s.Shards = "fail", 10922, s.Shards[:2]
			return Input{Snap: s}
		}},
		{"3 metric rows that match no node", func() Input {
			return Input{Snap: healthy(), Metrics: hour(metrics.EngineCPU, 97, 97, "prod-0001-001", "prod-0002-001", "prod-0003-001")}
		}},
		{"4a CPU at 95% until five minutes ago", func() Input {
			return Input{Snap: healthy(), Metrics: hour(metrics.EngineCPU, 95, 3, nodes...)}
		}},
		{"4b evictions until five minutes ago", func() Input {
			return Input{Snap: healthy(), Metrics: hour(metrics.Evictions, 50000, 0, nodes...)}
		}},
		{"4c memory at 99% in the metrics", func() Input {
			return Input{Snap: healthy(), Metrics: hour(metrics.MemoryPct, 99, 99, nodes...)}
		}},
		{"10 a plan that turns encryption off", func() Input {
			return Input{Snap: healthy(), Plan: encryptionOff(t)}
		}},
		{"12 a snapshot from June 2025", func() Input {
			s := healthy()
			s.TakenAt = time.Date(2025, 6, 1, 0, 0, 0, 0, time.UTC)
			return Input{Snap: s}
		}},
		{"14 no CPU field, stored as zero", func() Input {
			s := healthy()
			for i := range s.Shards {
				s.Shards[i].Primary.CPUPct = 0
			}
			return Input{Snap: s}
		}},
		{"more: cluster_mode missing and cluster_state fail", func() Input {
			s := healthy()
			s.ClusterMode, s.ClusterState = false, "fail"
			return Input{Snap: s}
		}},
		{"more: no cluster_state at all", func() Input {
			s := healthy()
			s.ClusterState, s.SlotsAssigned = "", 0
			return Input{Snap: s}
		}},
		{"more: one of two replicas is down", func() Input {
			s := healthy()
			s.Shards[0].Replicas = append(s.Shards[0].Replicas, snapshot.Node{Addr: "r:2"})
			return Input{Snap: s}
		}},
		{"more: a metrics file from last month", func() Input {
			m := hour(metrics.EngineCPU, 3, 3, nodes...)
			for _, n := range m.Data {
				for _, pts := range n {
					for i := range pts {
						pts[i].At = pts[i].At.Add(-30 * 24 * time.Hour)
					}
				}
			}
			return Input{Snap: healthy(), Metrics: m}
		}},
		{"more: CPU rows for only two of three shards", func() Input {
			return Input{Snap: healthy(), Metrics: hour(metrics.EngineCPU, 3, 3, "a:1", "b:1")}
		}},
		{"more: one shard's keys were never sampled", func() Input {
			s := healthy()
			s.Shards[2].Sample = nil
			return Input{Snap: s}
		}},
		{"more: the key walk stopped early", func() Input {
			s := healthy()
			s.Shards[2].Sample.Partial = true
			return Input{Snap: s}
		}},
		{"more: no slow log in the file", func() Input {
			s := healthy()
			s.Slowlog = nil
			return Input{Snap: s}
		}},
		{"more: one primary has no maxmemory", func() Input {
			s := healthy()
			s.Shards[0].Primary.MaxMemory = 0
			return Input{Snap: s}
		}},
		{"more: no snapshot date", func() Input {
			s := healthy()
			s.TakenAt = time.Time{}
			return Input{Snap: s}
		}},
		{"more: no sample window", func() Input {
			s := healthy()
			s.WindowMS = 0
			return Input{Snap: s}
		}},
		{"more: the same shard listed three times", func() Input {
			s := healthy()
			s.Shards[1], s.Shards[2] = s.Shards[0], s.Shards[0]
			return Input{Snap: s}
		}},
		{"more: a plan that deletes a second cache of another type", func() Input {
			d := &plan.Declared{Kind: "plan", Other: []plan.Other{{Address: "aws_elasticache_cluster.sessions", Type: "aws_elasticache_cluster", Actions: []string{"delete"}}}}
			d.Groups = encryptionOff(t).Groups
			d.Groups[0].Changed, d.Groups[0].Actions = nil, []string{"no-op"}
			return Input{Snap: healthy(), Plan: d}
		}},
	} {
		t.Run(c.name, func(t *testing.T) {
			in := c.in()
			in.Peak = 1.5
			r := Review(in)
			if r.Overall == Ready || r.Overall == FilesOnly {
				t.Errorf("false %q: %d fail, %d warn, %d pass", r.Overall, r.Fails, r.Warns, r.Passes)
			}
		})
	}
}

func TestAWarningDoesNotHideMissingData(t *testing.T) {
	s := healthy()
	s.Slowlog = []snapshot.SlowEntry{{At: now.Add(-time.Minute), Command: "SMEMBERS", Micros: 20000}}
	if got := Review(Input{Snap: s, Peak: 1.5}).Overall; got != WithRisks {
		t.Fatalf("one warning: %s", got)
	}
	in := Input{Snap: s, Peak: 1.5, Metrics: hour("EngineCPUUtilization", 97, 97, "prod-0001-001")}
	if got := Review(in).Overall; got != NotProven {
		t.Fatalf("one warning and metrics of another cluster: %s", got)
	}
}
