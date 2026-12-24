package checks

import (
	"bytes"
	"strings"
	"testing"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

var now = time.Now().UTC().Truncate(time.Second)

func healthy() *snapshot.Snapshot {
	s := &snapshot.Snapshot{Version: 1, TakenAt: now, ClusterMode: true, ClusterState: "ok", SlotsAssigned: 16384, WindowMS: 2000, Slowlog: []snapshot.SlowEntry{}, Gaps: []snapshot.Gap{}}
	for i := 0; i < 3; i++ {
		p := &snapshot.Node{Addr: []string{"a:1", "b:1", "c:1"}[i], Reachable: true, UsedMemory: 40, MaxMemory: 100, DatasetSize: 30, Policy: "volatile-lru",
			Keys: 100, Expires: 50, OpsPerSec: 1000, CPUPct: 10, ReplOffset: 1000, Links: []snapshot.ReplicaLink{{Addr: "r:1", State: "online", Offset: 990}}}
		s.Shards = append(s.Shards, snapshot.Shard{Slots: []snapshot.SlotRange{[]snapshot.SlotRange{{From: 0, To: 5460}, {From: 5461, To: 10922}, {From: 10923, To: 16383}}[i]}, Primary: p,
			Replicas: []snapshot.Node{{Addr: "r:1", Reachable: true, LinkUp: true, ReplOffset: 990}},
			Sample: &snapshot.Sample{Scanned: 100, Total: 100, Bytes: 10000, NoTTL: 50, NoTTLBytes: 6000,
				Tags: []snapshot.TagStat{{Tag: "x", Keys: 2, Bytes: 200}}, Top: []snapshot.KeyStat{{Pattern: "id:{*}", Bytes: 150}}}})
	}
	return s
}

func find(t *testing.T, r Report, id string) Finding {
	t.Helper()
	for _, f := range r.Findings {
		if f.ID == id {
			return f
		}
	}
	t.Fatalf("no finding %s", id)
	return Finding{}
}

func TestEveryRule(t *testing.T) {
	group := func(mut func(*plan.Group)) *plan.Declared {
		yes, three, one := true, 3, 1
		g := plan.Group{Address: "aws_elasticache_replication_group.c", Actions: []string{"no-op"}, Shards: &three, Replicas: &one,
			AutoFailover: &yes, MultiAZ: &yes, Zones: []string{"z-a", "z-b"}, ParamsFound: true, Params: map[string]string{"maxmemory-policy": "volatile-lru"}}
		if mut != nil {
			mut(&g)
		}
		return &plan.Declared{Kind: "plan", Groups: []plan.Group{g}}
	}
	series := func(metric string, v float64) *metrics.Series {
		return &metrics.Series{Source: "test", Data: map[string]map[string][]metrics.Point{"a:1": {metric: {{At: now, Value: v}}}}}
	}
	for _, c := range []struct {
		id, name string
		want     Verdict
		in       func() Input
	}{
		{"FO1", "replicas linked", Pass, func() Input { return Input{Snap: healthy()} }},
		{"FO1", "a replica link down", Fail, func() Input { s := healthy(); s.Shards[1].Replicas[0].LinkUp = false; return Input{Snap: s} }},
		{"FO1", "primary gone", Fail, func() Input { s := healthy(); s.Shards[0].Primary = nil; return Input{Snap: s} }},
		{"FO1", "plan turns failover off", Fail, func() Input {
			no := false
			return Input{Snap: healthy(), Plan: group(func(g *plan.Group) { g.AutoFailover = &no })}
		}},
		{"FO1", "nothing to look at", NotChecked, func() Input { return Input{} }},
		{"FO2", "plan has two zones", Pass, func() Input { return Input{Plan: group(nil)} }},
		{"FO2", "replica in the same zone", Fail, func() Input {
			s := healthy()
			s.Shards[0].Primary.Zone, s.Shards[0].Replicas[0].Zone = "z-a", "z-a"
			return Input{Snap: s}
		}},
		{"FO2", "no zones anywhere", NotChecked, func() Input { return Input{Snap: healthy()} }},
		{"FO3", "small lag", Pass, func() Input { return Input{Snap: healthy()} }},
		{"FO3", "lag over limit", Warn, func() Input { s := healthy(); s.Shards[0].Primary.ReplOffset = 5 << 20; return Input{Snap: s} }},
		{"FO3", "replica syncing", Fail, func() Input {
			s := healthy()
			s.Shards[0].Primary.Links[0].State = "wait_bgsave"
			return Input{Snap: s}
		}},
		{"FO3", "no links", NotChecked, func() Input {
			s := healthy()
			for i := range s.Shards {
				s.Shards[i].Primary.Links = nil
			}
			return Input{Snap: s}
		}},
		{"FO4", "timeout given", Pass, func() Input { return Input{NodeTimeoutMS: 2000} }},
		{"FO4", "very long timeout", Warn, func() Input { return Input{NodeTimeoutMS: 30000} }},
		{"FO4", "not given", NotChecked, func() Input { return Input{Snap: healthy()} }},
		{"MEM1", "room", Pass, func() Input { return Input{Snap: healthy()} }},
		{"MEM1", "exactly at the warning line", Warn, func() Input {
			s := healthy()
			s.Shards[0].Primary.UsedMemory = 80
			return Input{Snap: s, Peak: 1}
		}},
		// used 80, 40% of bytes expire, peak 2: 80 + 80*1*0.4 = 112 of 100.
		{"MEM1", "traffic grows the expiring share", Fail, func() Input {
			s := healthy()
			s.Shards[0].Primary.UsedMemory = 80
			return Input{Snap: s, Peak: 2}
		}},
		{"MEM1", "no limit set", NotChecked, func() Input {
			s := healthy()
			for i := range s.Shards {
				s.Shards[i].Primary.MaxMemory = 0
			}
			return Input{Snap: s}
		}},
		{"MEM2", "default reserve", Pass, func() Input { return Input{Plan: group(nil)} }},
		{"MEM2", "reserve lowered", Fail, func() Input {
			return Input{Plan: group(func(g *plan.Group) { g.Params["reserved-memory-percent"] = "10" })}
		}},
		{"MEM2", "no plan", NotChecked, func() Input { return Input{Snap: healthy()} }},
		{"MEM3", "volatile with room", Pass, func() Input { return Input{Snap: healthy()} }},
		{"MEM3", "allkeys with keys that never expire", Fail, func() Input { s := healthy(); s.Shards[2].Primary.Policy = "allkeys-lru"; return Input{Snap: s} }},
		{"MEM3", "noeviction nearly full", Fail, func() Input {
			s := healthy()
			s.Shards[0].Primary.Policy, s.Shards[0].Primary.UsedMemory = "noeviction", 81
			return Input{Snap: s}
		}},
		{"MEM3", "noeviction with room", Pass, func() Input { s := healthy(); s.Shards[0].Primary.Policy = "noeviction"; return Input{Snap: s} }},
		{"MEM3", "little to evict", Warn, func() Input { s := healthy(); s.Shards[0].Primary.Expires = 19; return Input{Snap: s} }},
		{"MEM3", "no data", NotChecked, func() Input { return Input{Plan: group(nil)} }},
		{"MEM4", "quiet", Pass, func() Input { return Input{Snap: healthy()} }},
		{"MEM4", "evicting in the sample", Fail, func() Input { s := healthy(); s.Shards[0].Primary.EvictedRate = 4; return Input{Snap: s} }},
		{"MEM4", "evictions in metrics", Fail, func() Input { return Input{Metrics: series(metrics.Evictions, 20)} }},
		{"MEM4", "host short of memory", Fail, func() Input { return Input{Snap: healthy(), Metrics: series(metrics.Freeable, 50e6)} }},
		{"MEM4", "evicted a moment ago, not now", Warn, func() Input { return Input{Snap: healthy(), Metrics: series(metrics.Evictions, 20)} }},
		{"MEM4", "nothing", NotChecked, func() Input { return Input{} }},
		{"CPU1", "idle", Pass, func() Input { return Input{Snap: healthy()} }},
		{"CPU1", "warn", Warn, func() Input { return Input{Snap: healthy(), Metrics: series(metrics.EngineCPU, 50), Peak: 1.5} }},
		{"CPU1", "over at peak", Fail, func() Input { return Input{Snap: healthy(), Metrics: series(metrics.EngineCPU, 60), Peak: 1.5} }},
		{"CPU1", "two cores use host CPU", Fail, func() Input {
			return Input{Snap: healthy(), Metrics: series(metrics.HostCPU, 30), NodeCores: 2, Peak: 1.5}
		}},
		{"CPU1", "no snapshot", NotChecked, func() Input { return Input{} }},
		{"SK1", "even", Pass, func() Input { return Input{Snap: healthy()} }},
		{"SK1", "one shard busy", Fail, func() Input { s := healthy(); s.Shards[0].Primary.OpsPerSec = 9000; return Input{Snap: s} }},
		{"SK1", "more data on one", Warn, func() Input { s := healthy(); s.Shards[0].Primary.DatasetSize = 70; return Input{Snap: s} }},
		{"SK1", "one shard", NotChecked, func() Input { s := healthy(); s.Shards = s.Shards[:1]; return Input{Snap: s} }},
		{"SK2", "nothing stands out", Pass, func() Input { return Input{Snap: healthy()} }},
		{"SK2", "one tag", Warn, func() Input { s := healthy(); s.Shards[0].Sample.Tags[0].Bytes = 9000; return Input{Snap: s} }},
		{"SK2", "big key", Warn, func() Input { s := healthy(); s.Shards[0].Sample.Top[0].Bytes = 2 << 20; return Input{Snap: s} }},
		{"SK2", "no sample", NotChecked, func() Input {
			s := healthy()
			for i := range s.Shards {
				s.Shards[i].Sample = nil
			}
			return Input{Snap: s}
		}},
		{"SL1", "empty log", Pass, func() Input { return Input{Snap: healthy()} }},
		{"SL1", "O(N) recently", Warn, func() Input {
			s := healthy()
			s.Slowlog = []snapshot.SlowEntry{{At: now.Add(-time.Minute), Command: "SMEMBERS", Micros: 20000}}
			return Input{Snap: s}
		}},
		{"SL1", "O(N) long ago", Pass, func() Input {
			s := healthy()
			s.Slowlog = []snapshot.SlowEntry{{At: now.Add(-time.Hour), Command: "KEYS", Micros: 20000}}
			return Input{Snap: s}
		}},
		{"SL1", "not allowed", NotChecked, func() Input {
			s := healthy()
			s.Gaps = []snapshot.Gap{{What: "slowlog", Why: "NOPERM"}}
			return Input{Snap: s}
		}},
		{"TF1", "no change", Pass, func() Input { return Input{Plan: group(nil)} }},
		{"TF1", "replaced", Fail, func() Input {
			return Input{Plan: group(func(g *plan.Group) { g.Actions = []string{"delete", "create"} })}
		}},
		{"TF1", "node type change", Warn, func() Input {
			return Input{Plan: group(func(g *plan.Group) {
				g.Actions, g.Changed = []string{"update"}, []plan.Change{{Name: "node_type", From: "a", To: "b"}}
			})}
		}},
		{"TF1", "encryption in transit turned off", Fail, func() Input {
			return Input{Plan: group(func(g *plan.Group) {
				g.Actions, g.Changed = []string{"update"}, []plan.Change{{Name: "transit_encryption_enabled", From: "true", To: "false"}}
			})}
		}},
		{"TF1", "encryption in transit turned on", Warn, func() Input {
			return Input{Plan: group(func(g *plan.Group) {
				g.Actions, g.Changed = []string{"update"}, []plan.Change{{Name: "transit_encryption_enabled", From: "false", To: "true"}}
			})}
		}},
		{"TF1", "a state file", NotChecked, func() Input { p := group(nil); p.Kind = "state"; return Input{Plan: p} }},
		{"TF2", "agrees", Pass, func() Input { return Input{Snap: healthy(), Plan: group(nil)} }},
		{"TF2", "fewer shards running than declared", Fail, func() Input {
			return Input{Snap: healthy(), Plan: group(func(g *plan.Group) { four := 4; g.Shards = &four })}
		}},
		{"TF2", "policy differs", Warn, func() Input {
			return Input{Snap: healthy(), Plan: group(func(g *plan.Group) { g.Params["maxmemory-policy"] = "noeviction" })}
		}},
		{"TF2", "compares with the value before the change", Pass, func() Input {
			return Input{Snap: healthy(), Plan: group(func(g *plan.Group) {
				four := 4
				g.Shards, g.Changed = &four, []plan.Change{{Name: "num_node_groups", From: "3", To: "4"}}
			})}
		}},
		{"TF2", "no cluster", NotChecked, func() Input { return Input{Plan: group(nil)} }},
	} {
		in := c.in()
		in.Now = now
		got := find(t, Review(in), c.id)
		if got.Verdict != c.want {
			t.Errorf("%s %s: got %q (%s), want %q", c.id, c.name, got.Verdict, got.Summary, c.want)
		}
	}
}

func TestOverallAndNotChecked(t *testing.T) {
	r := Review(Input{Snap: healthy()})
	if r.Overall != Ready || r.Fails+r.Warns != 0 {
		t.Fatalf("healthy: %s, %d fail %d warn", r.Overall, r.Fails, r.Warns)
	}
	if !strings.Contains(strings.Join(r.NotChecked, "\n"), "MEM2") {
		t.Error("a check without its input must be listed as not checked")
	}
	if got := Review(Input{}); got.Overall != "Nothing could be checked" {
		t.Errorf("no input must not read as ready: %s", got.Overall)
	}
	if got := Review(Input{NodeTimeoutMS: 2000}); got.Overall != FilesOnly {
		t.Errorf("no cluster snapshot must not read as ready: %s", got.Overall)
	}
	s := healthy()
	s.Shards[0].Primary.Policy = "allkeys-lru"
	r = Review(Input{Snap: s})
	var text, md bytes.Buffer
	r.WriteText(&text)
	r.WriteMarkdown(&md)
	if r.Overall != NotReady || strings.Index(text.String(), "NOT CHECKED") > strings.Index(text.String(), "[FAIL]") || !strings.Contains(md.String(), "## MEM3") {
		t.Errorf("report: %s", text.String())
	}
	for _, f := range r.Findings {
		if len(f.Sources) == 0 && f.Verdict != NotChecked {
			t.Errorf("%s shows no source for its threshold", f.ID)
		}
	}
}

func TestThresholdsAreEditable(t *testing.T) {
	th := Defaults()
	th.MemoryWarnRatio = 0.3
	if got := find(t, Review(Input{Snap: healthy(), T: th, Peak: 1}), "MEM1").Verdict; got != Warn {
		t.Fatalf("got %s", got)
	}
}

// The page puts these sentences in its headline, so none may hide what a plan does.
func TestPlanSentences(t *testing.T) {
	const same = "What is declared is what runs."
	three, one := 3, 1
	plan3 := func(kind string, actions []string, changed ...plan.Change) Input {
		return Input{Snap: healthy(), Plan: &plan.Declared{Kind: kind, Groups: []plan.Group{{Address: "g", Actions: actions, Shards: &three, Replicas: &one, Changed: changed}}}}
	}
	if got := find(t, Review(plan3("state", nil)), "TF2").Summary; got != same {
		t.Errorf("state: %s", got)
	}
	if got := find(t, Review(plan3("plan", []string{"delete", "create"})), "TF2").Summary; got == same {
		t.Error("a plan that replaces the cluster says that what is declared is what runs")
	}
	if got := find(t, Review(plan3("plan", []string{"update"}, plan.Change{Name: "replicas_per_node_group", From: "1", To: "2"})), "TF1"); got.Verdict != Pass || !strings.Contains(got.Summary, "adds replicas") {
		t.Errorf("a plan that adds replicas: %s %s", got.Verdict, got.Summary)
	}
}
