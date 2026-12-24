// Package checks holds the readiness rules. Every rule is a pure function of the
// inputs: what it cannot see it reports as not checked, never as a pass.
package checks

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"slices"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

type Verdict string

const (
	Fail       Verdict = "fail"
	Warn       Verdict = "warn"
	Pass       Verdict = "pass"
	NotChecked Verdict = "not checked"
)

const (
	NotReady  = "Not ready"
	WithRisks = "Ready with risks"
	Ready     = "Ready"
	FilesOnly = "No risk found in the files given"
	NotProven = "Not proven ready"
)

type Source struct {
	Text string `json:"text"`
	URL  string `json:"url,omitempty"`
	Ours bool   `json:"ours"`
}

type Finding struct {
	ID        string   `json:"id"`
	Title     string   `json:"title"`
	Verdict   Verdict  `json:"verdict"`
	Summary   string   `json:"summary"`
	Measured  string   `json:"measured,omitempty"`
	Threshold string   `json:"threshold"`
	Sources   []Source `json:"sources"`
	Evidence  []string `json:"evidence,omitempty"`
	Fix       string   `json:"fix,omitempty"`
	NotProven string   `json:"does_not_prove"`
	Unchecked []string `json:"not_checked_parts,omitempty"`
	Proof     string   `json:"proof,omitempty"`
	// Incomplete marks an input that should have been there and was not.
	Incomplete bool `json:"incomplete,omitempty"`
}

type Report struct {
	Overall    string    `json:"overall"`
	Peak       float64   `json:"peak_multiplier"`
	At         time.Time `json:"reviewed_at"`
	Inputs     []string  `json:"inputs"`
	NotChecked []string  `json:"not_checked"`
	Findings   []Finding `json:"findings"`
	Fails      int       `json:"fails"`
	Warns      int       `json:"warns"`
	Passes     int       `json:"passes"`
	Incomplete int       `json:"incomplete"`
	// Basis says how little the load figures rest on, when they rest on the sample alone.
	Basis       string     `json:"basis,omitempty"`
	SnapshotAge string     `json:"snapshot_age,omitempty"`
	TakenAt     *time.Time `json:"snapshot_taken_at,omitempty"`
}

// Thresholds marked "ours" in a finding are these, and can be changed.
type Thresholds struct {
	MemoryWarnRatio   float64 `json:"memory_warn_ratio"`
	NoEvictionMaxUsed float64 `json:"noeviction_max_used_ratio"`
	VolatileMinTTL    float64 `json:"volatile_min_ttl_share"`
	SkewWarn          float64 `json:"skew_warn"`
	SkewFail          float64 `json:"skew_fail"`
	SkewMinOps        float64 `json:"skew_min_ops_per_sec"`
	TagShareWarn      float64 `json:"tag_share_warn"`
	BigKeyBytes       int64   `json:"big_key_bytes"`
	CPUWarn           float64 `json:"engine_cpu_warn"`
	CPUFail           float64 `json:"engine_cpu_fail"`
	ReplBytesWarn     int64   `json:"unreplicated_bytes_warn"`
	SlowWindowMin     int     `json:"slowlog_window_minutes"`
}

func Defaults() Thresholds {
	return Thresholds{MemoryWarnRatio: 0.8, NoEvictionMaxUsed: 0.8, VolatileMinTTL: 0.2, SkewWarn: 1.5, SkewFail: 2.0,
		SkewMinOps: 1000, TagShareWarn: 0.2, BigKeyBytes: 1 << 20, CPUWarn: 70, CPUFail: 90, ReplBytesWarn: 1 << 20, SlowWindowMin: 15}
}

// ReadThresholds overlays a JSON file on t. A misspelled name or a limit that
// cannot work is an error, not a limit silently ignored.
func ReadThresholds(b []byte, t *Thresholds) error {
	d := json.NewDecoder(bytes.NewReader(b))
	d.DisallowUnknownFields()
	if err := d.Decode(t); err != nil {
		return err
	}
	return t.Validate()
}

func (t Thresholds) Validate() error {
	for name, v := range map[string]float64{"memory_warn_ratio": t.MemoryWarnRatio, "noeviction_max_used_ratio": t.NoEvictionMaxUsed, "tag_share_warn": t.TagShareWarn} {
		if !(v > 0 && v <= 1) {
			return fmt.Errorf("%s must be above 0 and at most 1", name)
		}
	}
	for name, v := range map[string]float64{"skew_warn": t.SkewWarn, "skew_fail": t.SkewFail, "engine_cpu_warn": t.CPUWarn, "engine_cpu_fail": t.CPUFail,
		"big_key_bytes": float64(t.BigKeyBytes), "unreplicated_bytes_warn": float64(t.ReplBytesWarn), "slowlog_window_minutes": float64(t.SlowWindowMin)} {
		if !(v > 0) {
			return fmt.Errorf("%s must be above 0", name)
		}
	}
	if !(t.VolatileMinTTL >= 0 && t.VolatileMinTTL <= 1) || !(t.SkewMinOps >= 0) || t.CPUFail > 100 {
		return errors.New("volatile_min_ttl_share, skew_min_ops_per_sec or engine_cpu_fail is out of range")
	}
	return nil
}

type Input struct {
	Snap    *snapshot.Snapshot
	Plan    *plan.Declared
	Metrics *metrics.Series
	// Peak is the expected traffic as a multiple of what was observed.
	Peak float64
	// GrowthBytes is data growth per shard expected before the peak.
	GrowthBytes int64
	// NodeTimeoutMS is cluster-node-timeout, self-managed clusters only.
	NodeTimeoutMS int
	// NodeCores picks the CPU rule: at 2 vCPUs or fewer AWS says to watch host CPU.
	NodeCores int
	T         Thresholds
	Now       time.Time
	// Clock is the wall time a file's age is judged against.
	Clock time.Time
}

const (
	docFailover = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/AutoFailover.html"
	docMemory   = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html"
	docMetrics  = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html"
	docEviction = "https://redis.io/docs/latest/develop/reference/eviction/"
	docSpec     = "https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/"
	docSlowlog  = "https://redis.io/docs/latest/commands/slowlog/"
	docCommands = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/SupportedCommands.html"
	docParams   = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html"
)

func src(text, url string) Source { return Source{Text: text, URL: url} }
func ours(text string) Source     { return Source{Text: "Ours, editable: " + text, Ours: true} }

type rule struct {
	id, title, proof, notProven string
	run                         func(Input, *Finding)
	perShard                    bool
}

var rules = []rule{
	{"FO1", "Every shard can fail over", "failover", "That the failover finishes fast enough for your callers. Run the failover proof, then test-failover on your own cluster.", fo1, false},
	{"FO2", "Replicas sit in another zone", "failover", "That the zones are independent for your network path or your client hosts.", fo2, false},
	{"FO3", "Acknowledged writes at risk", "failover", "How many writes a real failure loses. Replication is asynchronous, so the lag at one moment is not the lag at the moment of failure.", fo3, true},
	{"FO4", "Detection and election time", "failover", "Client-side recovery: topology refresh, reconnects and timeouts add to this.", fo4, false},
	{"MEM1", "Memory room at peak", "eviction", "Fragmentation, fork copy-on-write and output buffers during the peak itself.", mem1, true},
	{"MEM2", "Reserved memory", "", "That the reserve is large enough for your write rate during a sync or a resize.", mem2, false},
	{"MEM3", "Eviction policy fits the data", "eviction", "Which keys your application can afford to lose. It only sees whether they expire.", mem3, true},
	{"MEM4", "Memory pressure now", "eviction", "Pressure outside the window looked at.", mem4, true},
	{"CPU1", "Engine CPU at peak", "scaling", "That CPU grows in a straight line with traffic. Slow commands and connection storms do not.", cpu1, true},
	{"SK1", "Load and data spread across shards", "hotkey", "Skew at another hour. It is one window and one sample.", sk1, true},
	{"SK2", "Big or hot keys", "hotkey", "Keys outside the sample, and request rate per key.", sk2, true},
	{"SL1", "Slow commands", "", "That nothing is slow: the log only holds commands over its threshold, and is bounded.", sl1, true},
	{"TF1", "Change safety of the plan", "scaling", "How long a change takes or whether clients ride through it. Test on a copy first.", tf1, false},
	{"TF2", "Declared and real cluster agree", "", "Settings that neither the file nor the cluster exposes.", tf2, false},
}

// IDs lists every rule in report order.
func IDs() []string {
	var out []string
	for _, r := range rules {
		out = append(out, r.id)
	}
	return out
}

// Review runs every rule.
func Review(in Input) Report {
	if in.T == (Thresholds{}) {
		in.T = Defaults()
	}
	if !(in.Peak > 0) {
		in.Peak = 1.5
	}
	in.Peak = max(in.Peak, 1)
	if in.Clock.IsZero() {
		in.Clock = time.Now()
	}
	if in.Now.IsZero() {
		in.Now = in.Clock
		if in.Snap != nil {
			in.Now = in.Snap.TakenAt
		}
	}
	rep := Report{Peak: in.Peak, At: in.Now.UTC(), NotChecked: []string{}, Inputs: []string{}}
	if in.Snap != nil {
		rep.Inputs = append(rep.Inputs, fmt.Sprintf("cluster snapshot of %s (%d shards)", in.Snap.TakenAt.UTC().Format("2006-01-02 15:04:05 UTC"), len(in.Snap.Primaries())))
		if !in.Snap.TakenAt.IsZero() {
			t := in.Snap.TakenAt.UTC()
			rep.TakenAt, rep.SnapshotAge = &t, span(max(0, in.Clock.Sub(t)))
		}
	}
	if in.Plan != nil {
		rep.Inputs = append(rep.Inputs, "terraform "+in.Plan.Kind+" JSON")
	}
	if in.Metrics != nil {
		rep.Inputs = append(rep.Inputs, "metrics from "+in.Metrics.Source)
	}
	silent, shardCount := silentShards(in)
	add := func(f Finding) {
		switch f.Verdict {
		case Fail:
			rep.Fails++
		case Warn:
			rep.Warns++
		case Pass:
			rep.Passes++
		case NotChecked:
			f.Fix = ""
			rep.NotChecked = append(rep.NotChecked, f.ID+" "+f.Title+": "+f.Summary)
		}
		if f.Incomplete {
			rep.Incomplete++
		}
		for _, u := range f.Unchecked {
			rep.NotChecked = append(rep.NotChecked, f.ID+" (part): "+u)
		}
		rep.Findings = append(rep.Findings, f)
	}
	for _, f := range inputFindings(in) {
		add(f)
	}
	for _, r := range rules {
		f := Finding{ID: r.id, Title: r.title, Proof: r.proof, NotProven: r.notProven, Sources: []Source{}}
		r.run(in, &f)
		if f.Verdict == "" {
			f.Verdict = NotChecked
		}
		if r.perShard && len(silent) > 0 {
			missing(&f, fmt.Sprintf("%d of %d shards could not be read", len(silent), shardCount), silent...)
		}
		add(f)
	}
	rep.Basis = basis(in)
	switch {
	case rep.Fails > 0:
		rep.Overall = NotReady
	case rep.Passes+rep.Warns == 0:
		rep.Overall = "Nothing could be checked"
	case rep.Incomplete > 0: // before the warnings: a known risk must not hide that something could not be checked
		rep.Overall = NotProven
	case rep.Warns > 0:
		rep.Overall = WithRisks
	case in.Snap == nil:
		// Without the cluster itself, the absence of a failure is not readiness.
		rep.Overall = FilesOnly
	default:
		rep.Overall = Ready
	}
	return rep
}

// missing records an input a check needed and did not get. What was seen can
// still fail or warn; it can no longer pass.
func missing(f *Finding, why string, parts ...string) {
	f.Incomplete = true
	for _, p := range parts {
		if !slices.Contains(f.Unchecked, p) {
			f.Unchecked = append(f.Unchecked, p)
		}
	}
	if f.Verdict == Pass || f.Verdict == "" || f.Verdict == NotChecked {
		if f.Verdict == Pass {
			f.Summary = "Not checked: " + why + ". What was read showed no problem."
		} else if f.Summary == "" {
			f.Summary = "Not checked: " + why + "."
		}
		f.Verdict = NotChecked
	}
}

func gap(f *Finding, why string) {
	skip(f, why)
	f.Incomplete = true
}

func silentShards(in Input) (out []string, total int) {
	if in.Snap == nil {
		return nil, 0
	}
	for i, s := range in.Snap.Shards {
		switch {
		case s.Primary == nil && len(s.Slots) > 0:
			out = append(out, fmt.Sprintf("slots %d to %d: no healthy primary", s.Slots[0].From, s.Slots[0].To))
		case s.Primary == nil || in.Snap.ClusterMode && len(s.Slots) == 0:
			continue
		case !s.Primary.Reachable:
			out = append(out, fmt.Sprintf("shard %d (%s): the primary did not answer", i+1, s.Primary.Addr))
		}
		total++
	}
	return out, total
}

const staleAfter = 24 * time.Hour

// inputFindings reports files that cannot speak for the cluster as it is now.
func inputFindings(in Input) []Finding {
	var out []Finding
	bad := func(title, summary string) {
		out = append(out, Finding{ID: fmt.Sprintf("IN%d", len(out)+1), Title: title, Verdict: NotChecked, Summary: summary, Incomplete: true,
			Threshold: "inputs under 24 hours old that name this cluster's nodes", Sources: []Source{ours("the 24 hour limit")},
			NotProven: "Anything about the cluster as it is now."})
	}
	if s := in.Snap; s != nil {
		switch age := in.Clock.Sub(s.TakenAt); {
		case s.TakenAt.IsZero():
			bad("How old the snapshot is", "The snapshot does not say when it was taken.")
		case age > staleAfter:
			bad("The snapshot is current", fmt.Sprintf("The snapshot is %s old. The cluster may have changed since. Collect again.", span(age)))
		case age < -10*time.Minute:
			bad("The snapshot is current", "The snapshot is dated in the future.")
		}
	}
	if m := in.Metrics; m != nil {
		ref := in.Clock
		if in.Snap != nil && !in.Snap.TakenAt.IsZero() {
			ref = in.Snap.TakenAt
		}
		if end := m.End(); end.IsZero() || ref.Sub(end) > staleAfter {
			bad("The metrics are current", fmt.Sprintf("The newest metric point is from %s, over a day before the review's other inputs.", end.UTC().Format("2006-01-02 15:04 UTC")))
		}
		if nodes := addrs(in.Snap); len(nodes) > 0 && !slices.ContainsFunc(nodes, func(a string) bool { _, ok := m.Match(a); return ok }) {
			bad("The metrics are about this cluster", fmt.Sprintf("No metric row matches a node of this cluster. Rows name %s; the cluster's nodes are %s.", few(m.Nodes()), few(nodes)))
		}
	}
	return out
}

func few(v []string) string {
	if len(v) > 3 {
		return strings.Join(v[:3], ", ") + " and more"
	}
	return strings.Join(v, ", ")
}

func addrs(s *snapshot.Snapshot) []string {
	var out []string
	if s == nil {
		return nil
	}
	for _, sh := range s.Shards {
		if sh.Primary != nil {
			out = append(out, sh.Primary.Addr)
		}
		for _, r := range sh.Replicas {
			out = append(out, r.Addr)
		}
	}
	return out
}

func basis(in Input) string {
	if in.Snap == nil {
		return ""
	}
	if m := in.Metrics; m != nil && m.Has(metrics.EngineCPU) {
		for _, a := range addrs(in.Snap) {
			if _, ok := m.Match(a); ok {
				return ""
			}
		}
	}
	return fmt.Sprintf("based on %.0f seconds of traffic: no CPU history was read", float64(in.Snap.WindowMS)/1000)
}

func window(d time.Duration) string {
	if d < 2*time.Minute {
		return "the last minute"
	}
	return span(d)
}

func span(d time.Duration) string {
	switch {
	case d >= 48*time.Hour:
		return fmt.Sprintf("%.0f days", d.Hours()/24)
	case d >= 90*time.Minute:
		return fmt.Sprintf("%.0f h", d.Hours())
	case d >= 90*time.Second:
		return fmt.Sprintf("%.0f min", d.Minutes())
	}
	return fmt.Sprintf("%.0f s", d.Seconds())
}

func skip(f *Finding, why string) { f.Verdict, f.Summary = NotChecked, why }

func set(f *Finding, v Verdict, format string, a ...any) {
	f.Verdict, f.Summary = v, fmt.Sprintf(format, a...)
}

// worse keeps the more severe of two verdicts.
func worse(f *Finding, v Verdict) {
	rank := map[Verdict]int{"": 0, NotChecked: 0, Pass: 1, Warn: 2, Fail: 3}
	if rank[v] > rank[f.Verdict] {
		f.Verdict = v
	}
}

func primaries(in Input) []snapshot.Shard {
	if in.Snap == nil {
		return nil
	}
	var out []snapshot.Shard
	for _, s := range in.Snap.Primaries() {
		if len(s.Slots) > 0 || !in.Snap.ClusterMode {
			out = append(out, s)
		}
	}
	return out
}

func name(i int, s snapshot.Shard) string {
	if s.Primary != nil {
		return fmt.Sprintf("shard %d (%s)", i+1, s.Primary.Addr)
	}
	return fmt.Sprintf("shard %d", i+1)
}

func fo1(in Input, f *Finding) {
	f.Threshold = "cluster state ok with all 16384 slots; every primary answers and has its replicas linked; declared: automatic failover and Multi-AZ on"
	f.Sources = []Source{src("AWS, automatic failover and Multi-AZ", docFailover), src("Redis Cluster: cluster_state and the 16384 slots", docSpec)}
	f.Fix = "replicas_per_node_group = 1 (or more)\nautomatic_failover_enabled = true\nmulti_az_enabled = true"
	declared, unknown := false, []string{}
	if in.Plan != nil {
		for _, g := range in.Plan.Groups {
			declared = true
			if g.AutoFailover == nil || !*g.AutoFailover {
				f.Evidence = append(f.Evidence, g.Address+": automatic_failover_enabled is not true")
				worse(f, Fail)
			}
			if g.MultiAZ == nil || !*g.MultiAZ {
				f.Evidence = append(f.Evidence, g.Address+": multi_az_enabled is not true")
				worse(f, Fail)
			}
			if g.AutoFailover != nil && !*g.AutoFailover && g.Shards != nil && *g.Shards > 1 {
				f.Evidence = append(f.Evidence, "AWS requires automatic failover in cluster mode, so it would refuse this at apply")
			}
			switch {
			case g.Replicas == nil:
				unknown = append(unknown, g.Address+": the replica count is not in the file")
			case *g.Replicas < 1:
				f.Evidence = append(f.Evidence, g.Address+": declares 0 replicas per shard")
				worse(f, Fail)
			}
		}
	} else {
		f.Unchecked = append(f.Unchecked, "automatic_failover_enabled and multi_az_enabled: no plan or state file")
	}
	var down []string
	sh := primaries(in)
	bad := 0
	if s := in.Snap; s != nil {
		var owned [16384]bool
		slots, clustered := 0, s.ClusterMode || len(s.Shards) > 1
		for _, x := range s.Shards {
			for _, r := range x.Slots {
				clustered = true
				for n := max(r.From, 0); n <= min(r.To, 16383); n++ {
					if !owned[n] {
						owned[n], slots = true, slots+1
					}
				}
			}
			// A shard whose primary is gone has nothing to fail over to until it is replaced.
			if x.Primary == nil && len(x.Slots) > 0 {
				bad++
				f.Evidence = append(f.Evidence, fmt.Sprintf("slots %d to %d have no healthy primary", x.Slots[0].From, x.Slots[0].To))
				worse(f, Fail)
			}
		}
		if clustered {
			switch s.ClusterState {
			case "ok":
			case "":
				unknown = append(unknown, "cluster_state: not in the snapshot")
			default:
				down = append(down, "the cluster reports cluster_state "+s.ClusterState)
			}
			switch {
			case s.SlotsAssigned == 0:
				unknown = append(unknown, "slots assigned: not in the snapshot")
			case s.SlotsAssigned != 16384:
				down = append(down, fmt.Sprintf("only %d of 16384 slots are assigned", s.SlotsAssigned))
			}
			if slots != 16384 {
				down = append(down, fmt.Sprintf("the shards listed own %d of 16384 slots", slots))
			}
		}
	}
	short := 0
	for i, s := range sh {
		if !s.Primary.Reachable {
			down = append(down, "primary "+s.Primary.Addr+" did not answer")
		}
		up := 0
		for _, r := range s.Replicas {
			if r.Reachable && r.LinkUp && r.Health != "fail" {
				up++
			}
		}
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: replicas connected: %d of %d", name(i, s), up, len(s.Replicas)))
		switch {
		case up == 0:
			bad++
			worse(f, Fail)
		case up < len(s.Replicas):
			short++
			worse(f, Warn)
		}
	}
	if len(down) > 0 {
		f.Evidence = append(down, f.Evidence...)
		worse(f, Fail)
	}
	if len(sh) == 0 && !declared && f.Verdict != Fail {
		if in.Snap != nil {
			gap(f, "the snapshot lists no primary")
		} else {
			skip(f, "needs a cluster snapshot or a plan")
		}
		return
	}
	if len(sh) == 0 {
		f.Unchecked = append(f.Unchecked, "replicas actually connected: no cluster snapshot")
	} else {
		f.Measured = fmt.Sprintf("%d of %d shards without a usable replica", bad, len(sh))
	}
	worse(f, Pass)
	switch {
	case len(down) > 0:
		f.Summary = strings.ToUpper(down[0][:1]) + down[0][1:] + "."
		if len(down) > 1 {
			f.Summary += fmt.Sprintf(" More problems are in the evidence: %d.", len(down)-1)
		}
	case bad > 0:
		have := "shards have"
		if bad == 1 {
			have = "shard has"
		}
		f.Summary = fmt.Sprintf("%d %s no replica to fail over to. If a primary there dies, its slots are lost until a node is replaced.", bad, have)
	case f.Verdict == Fail:
		f.Summary = "The declared configuration does not fail over on its own."
	case short > 0:
		have := "shards have"
		if short == 1 {
			have = "shard has"
		}
		f.Summary = fmt.Sprintf("%d %s a replica that is not connected.", short, have)
	case in.Snap == nil && in.Plan.Kind == "state":
		f.Summary = "The state file records a replica and automatic failover for each shard."
	case in.Snap == nil:
		f.Summary = "The plan declares a replica and automatic failover for each shard."
	default:
		f.Summary = "Each shard has a replica that can take over."
	}
	if len(unknown) > 0 {
		missing(f, unknown[0], unknown...)
	}
}

func fo2(in Input, f *Finding) {
	f.Threshold = "primary and at least one replica in different zones"
	f.Sources = []Source{src("AWS, Multi-AZ needs a replica in another zone", docFailover)}
	f.Fix = "multi_az_enabled = true and preferred_cache_cluster_azs spread over 2 or more zones"
	seen := false
	for i, s := range primaries(in) {
		if s.Primary.Zone == "" {
			continue
		}
		seen = true
		other := false
		for _, r := range s.Replicas {
			if r.Zone != "" && r.Zone != s.Primary.Zone {
				other = true
			}
		}
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s in %s, replica elsewhere: %v", name(i, s), s.Primary.Zone, other))
		if !other {
			worse(f, Fail)
		}
	}
	if !seen && in.Plan != nil {
		for _, g := range in.Plan.Groups {
			if len(g.Zones) < 2 {
				continue
			}
			seen = true
			uniq := map[string]bool{}
			for _, z := range g.Zones {
				uniq[z] = true
			}
			f.Evidence = append(f.Evidence, fmt.Sprintf("%s: preferred zones %s", g.Address, strings.Join(g.Zones, ", ")))
			if len(uniq) < 2 {
				worse(f, Fail)
			}
		}
	}
	if !seen {
		skip(f, "no zone information: the cluster reports none and the file lists none")
		return
	}
	worse(f, Pass)
	f.Summary = "Zones of primaries and replicas as reported above."
}

func fo3(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("warn above %s behind, fail if a replica link is down", human(in.T.ReplBytesWarn))
	f.Sources = []Source{src("Redis Cluster spec: asynchronous replication can lose acknowledged writes", docSpec), ours("the byte limit")}
	f.Fix = "Check replica CPU and network. For writes that must survive, use WAIT and treat a short answer as a failure. WAIT narrows the window; it does not close it."
	sh := primaries(in)
	var worst int64
	checked := 0
	var absent []string
	for i, s := range sh {
		if !s.Primary.Reachable {
			continue
		}
		for _, l := range s.Primary.Links {
			if l.State != "online" {
				f.Evidence = append(f.Evidence, fmt.Sprintf("%s -> %s: link state %s", name(i, s), l.Addr, l.State))
				worse(f, Fail)
				checked++
			}
		}
		if len(s.Replicas) == 0 {
			absent = append(absent, name(i, s)+": no replica to measure")
		}
		if len(s.Primary.Links) < len(s.Replicas) {
			absent = append(absent, fmt.Sprintf("%s: replicas on the primary's replication links: %d of %d", name(i, s), len(s.Primary.Links), len(s.Replicas)))
		}
		for _, r := range s.Replicas {
			if !r.Reachable || r.ReplOffset <= 0 {
				absent = append(absent, fmt.Sprintf("%s: replica %s gave no offset", name(i, s), r.Addr))
				continue
			}
			checked++
			// The primary is read after its replicas, so the gap is an upper bound.
			lag := max(0, s.Primary.ReplOffset-r.ReplOffset)
			worst = max(worst, lag)
			f.Evidence = append(f.Evidence, fmt.Sprintf("%s -> %s: at most %s behind", name(i, s), r.Addr, human(lag)))
			if lag > in.T.ReplBytesWarn {
				worse(f, Warn)
			}
		}
	}
	switch {
	case checked == 0 && in.Snap == nil:
		skip(f, "needs a cluster snapshot")
		return
	case checked == 0:
		gap(f, "no replication offsets to compare")
		f.Unchecked = absent
		return
	}
	worse(f, Pass)
	f.Measured = "furthest replica: at most " + human(worst) + " behind"
	switch f.Verdict {
	case Fail:
		f.Summary = "A replica is not receiving writes. A failover now would lose what it has not seen."
	default:
		f.Summary = fmt.Sprintf("No replica is more than %s behind its primary. Offsets are read one after the other, so this is an upper bound.", human(worst))
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func fo4(in Input, f *Finding) {
	f.Threshold = "information: idle nodes are pinged every timeout/2 and marked PFAIL after cluster-node-timeout without an answer; the replica then waits 500 ms + up to 500 ms + rank x 1000 ms before asking for votes"
	f.Sources = []Source{src("Redis Cluster spec, replica election delay", docSpec), src("ElastiCache: writes resume within seconds, measure with test-failover", docFailover)}
	if in.NodeTimeoutMS <= 0 {
		skip(f, "needs cluster-node-timeout (--node-timeout-ms, self-managed only). On ElastiCache measure it with test-failover")
		return
	}
	lo, hi := in.NodeTimeoutMS+500, in.NodeTimeoutMS*3/2+1000
	f.Measured = fmt.Sprintf("computed %d to %d ms plus gossip, first-ranked replica", lo, hi)
	if in.NodeTimeoutMS > 15000 {
		set(f, Warn, "A dead primary is not replaced for at least %.1f s.", float64(lo)/1000)
		f.Fix = "Lower cluster-node-timeout. Too low causes false failovers on a busy or lossy network."
		return
	}
	set(f, Pass, "Expect about %.1f to %.1f s without a primary, plus the time for a majority to agree. Proof 1 measures it.", float64(lo)/1000, float64(hi)/1000)
}

func mem1(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("fail if projected memory reaches maxmemory, warn above %.0f%%", in.T.MemoryWarnRatio*100)
	f.Sources = []Source{ours("projection = highest used + that x (peak - 1) x share of bytes that expire + growth. Expiring data is made by traffic, so it grows with traffic"), ours("the warning line")}
	f.Fix = "Add shards (num_node_groups) or move to a larger node type before the peak. Check what can expire sooner."
	worst, worstAt, checked := 0.0, "", 0
	var absent []string
	for i, s := range primaries(in) {
		p := s.Primary
		if !p.Reachable {
			continue
		}
		if p.MaxMemory <= 0 || p.UsedMemory <= 0 {
			absent = append(absent, name(i, s)+": no maxmemory or memory reading, so there is no limit to compare with")
			continue
		}
		checked++
		share := 0.0
		if s.Sample != nil && s.Sample.Bytes > 0 {
			share = float64(s.Sample.Bytes-s.Sample.NoTTLBytes) / float64(s.Sample.Bytes)
		} else if p.Keys > 0 {
			share = float64(p.Expires) / float64(p.Keys)
		}
		used, seen := float64(p.UsedMemory), ""
		if m := in.Metrics; m != nil && m.Has(metrics.MemoryPct) {
			if node, ok := m.Match(p.Addr); ok {
				if pk := m.Peak(node, metrics.MemoryPct); pk.N > 0 {
					seen = fmt.Sprintf("; peak seen %s, %.0f%% over %s", pk.At.UTC().Format("15:04"), pk.Value, window(pk.Span))
					used = max(used, pk.Value/100*float64(p.MaxMemory))
				}
			}
			if seen == "" {
				absent = append(absent, name(i, s)+": no memory history row for this node")
			}
		}
		proj := used*(1+(in.Peak-1)*share) + float64(in.GrowthBytes)
		r := proj / float64(p.MaxMemory)
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: used %s of %s now%s, %.0f%% expires, projected %s (%.0f%%)",
			name(i, s), human(p.UsedMemory), human(p.MaxMemory), seen, share*100, human(int64(proj)), r*100))
		if r > worst {
			worst, worstAt = r, name(i, s)
		}
	}
	if checked == 0 {
		if in.Snap == nil {
			skip(f, "needs a cluster snapshot")
		} else {
			gap(f, "no primary reports a maxmemory, so there is no limit to compare with")
		}
		return
	}
	f.Measured = fmt.Sprintf("fullest at peak: %.0f%% of maxmemory", worst*100)
	switch {
	case worst >= 1:
		set(f, Fail, "%s runs out of memory at %.1fx traffic.", worstAt, in.Peak)
	case worst >= in.T.MemoryWarnRatio:
		set(f, Warn, "%s reaches %.0f%% of maxmemory at %.1fx traffic.", worstAt, worst*100, in.Peak)
	default:
		set(f, Pass, "Every primary stays under %.0f%% at %.1fx traffic.", in.T.MemoryWarnRatio*100, in.Peak)
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func mem2(in Input, f *Finding) {
	f.Threshold = "reserved-memory-percent >= 25"
	f.Sources = []Source{src("AWS: defaults to 25%, \"Do not reduce this value\"", docMemory)}
	f.Fix = "parameter {\n  name  = \"reserved-memory-percent\"\n  value = \"25\"\n}"
	if in.Plan == nil {
		skip(f, "reserved-memory-percent is an ElastiCache setting: it needs a plan or state file")
		return
	}
	var absent []string
	for _, g := range in.Plan.Groups {
		if !g.ParamsFound && strings.HasPrefix(g.ParamGroup, "default.") {
			f.Evidence = append(f.Evidence, g.Address+": "+g.ParamGroup+", AWS default 25")
			worse(f, Pass)
			continue
		}
		if !g.ParamsFound {
			absent = append(absent, g.Address+": its parameter group is not in the file")
			continue
		}
		v, ok := g.Params["reserved-memory-percent"]
		if !ok {
			v = "25"
			f.Evidence = append(f.Evidence, g.Address+": not set, AWS default 25")
		} else {
			f.Evidence = append(f.Evidence, g.Address+": "+v)
		}
		f.Measured = v + " percent"
		var n int
		if _, err := fmt.Sscan(v, &n); err != nil {
			absent = append(absent, g.Address+": reserved-memory-percent is not a number")
			continue
		}
		if n < 25 {
			worse(f, Fail)
		} else {
			worse(f, Pass)
		}
	}
	switch f.Verdict {
	case Fail:
		f.Summary = "The reserve is below what AWS says not to go under. Syncs and resizes can then lose data."
	case Pass:
		f.Summary = "The reserve is at or above the default."
	default:
		skip(f, "no parameter group in the file to read")
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func mem3(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("fail: allkeys-* with keys that never expire, or noeviction above %.0f%% full; warn: volatile-* with under %.0f%% expiring keys",
		in.T.NoEvictionMaxUsed*100, in.T.VolatileMinTTL*100)
	f.Sources = []Source{src("Redis eviction policies", docEviction), src("ElastiCache default maxmemory-policy is volatile-lru", docParams), ours("both percentages")}
	f.Fix = "parameter {\n  name  = \"maxmemory-policy\"\n  value = \"volatile-lru\"\n}\nBetter: keep records that must not vanish in their own replication group with noeviction, and counters and caches in another."
	var policies []string
	var noTTL int64
	var keys, expires int64
	worstUsed, checked := 0.0, 0
	var absent []string
	for i, s := range primaries(in) {
		p := s.Primary
		if !p.Reachable {
			continue
		}
		if p.Policy == "" {
			absent = append(absent, name(i, s)+": no eviction policy reported")
			continue
		}
		if p.Policy == "noeviction" && p.MaxMemory <= 0 {
			absent = append(absent, name(i, s)+": noeviction with no maxmemory reported")
		}
		checked++
		policies = append(policies, p.Policy)
		keys, expires = keys+p.Keys, expires+p.Expires
		noTTL += max(0, p.Keys-p.Expires)
		used := 0.0
		if p.MaxMemory > 0 {
			used = float64(p.UsedMemory) / float64(p.MaxMemory)
		}
		worstUsed = max(worstUsed, used)
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: %s, %d keys, %d never expire, %.0f%% full", name(i, s), p.Policy, p.Keys, max(0, p.Keys-p.Expires), used*100))
		switch {
		case strings.HasPrefix(p.Policy, "allkeys-") && p.Keys > p.Expires:
			worse(f, Fail)
		case p.Policy == "noeviction" && used > in.T.NoEvictionMaxUsed:
			worse(f, Fail)
		case strings.HasPrefix(p.Policy, "volatile-") && p.Keys > 0 && float64(p.Expires)/float64(p.Keys) < in.T.VolatileMinTTL:
			worse(f, Warn)
		}
	}
	declared := ""
	if in.Plan != nil {
		declared = in.Plan.Groups[0].Params["maxmemory-policy"]
	}
	if strings.HasPrefix(declared, "allkeys-") {
		f.Evidence = append(f.Evidence, "the file sets maxmemory-policy "+declared)
	}
	if checked == 0 {
		if strings.HasPrefix(declared, "allkeys-") {
			set(f, Warn, "The file sets %s. If any record has no TTL, it can be evicted. Join a cluster snapshot to see whether such keys exist.", declared)
			f.Measured = "declared policy " + declared
			return
		}
		if in.Snap == nil {
			skip(f, "needs a cluster snapshot")
		} else {
			gap(f, "no primary reports an eviction policy")
		}
		return
	}
	if strings.HasPrefix(declared, "allkeys-") && noTTL > 0 {
		worse(f, Fail)
	}
	worse(f, Pass)
	sort.Strings(policies)
	pol := policies[0]
	if policies[len(policies)-1] != pol {
		pol += " and " + policies[len(policies)-1]
	}
	f.Measured = fmt.Sprintf("policy %s; %d of %d keys never expire", pol, noTTL, keys)
	switch {
	case f.Verdict == Fail && strings.HasPrefix(declared, "allkeys-") && !strings.HasPrefix(pol, "allkeys-"):
		f.Summary = fmt.Sprintf("The file sets %s while %d keys have no TTL. After the change, an identity record can be evicted.", declared, noTTL)
	case f.Verdict == Fail && strings.HasPrefix(pol, "allkeys-"):
		f.Summary = fmt.Sprintf("%d keys without a TTL can be evicted under memory pressure. If any of them is an identity record, a returning device is treated as new.", noTTL)
	case f.Verdict == Fail:
		f.Summary = "noeviction with little room left: writes start failing with OOM errors."
	case f.Verdict == Warn:
		f.Summary = "volatile-* has little it may evict, so it behaves close to noeviction."
	case pol == "noeviction":
		f.Summary = "noeviction: nothing is evicted, writes fail when memory is full. There is room now."
	case strings.HasPrefix(pol, "allkeys-"):
		f.Summary = "Every key has a TTL, so whatever is evicted was going to expire."
	default:
		f.Summary = "The policy protects keys without a TTL and has keys it may evict."
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func mem4(in Input, f *Finding) {
	f.Threshold = "no evictions now or anywhere in the metrics window; SwapUsage below FreeableMemory; FreeableMemory at least 100 MB"
	f.Sources = []Source{src("AWS, which metrics to monitor", docMetrics)}
	f.Fix = "Find what grew. Set TTLs, add shards, or use a larger node."
	seen, now, live := false, 0.0, 0
	for i, s := range primaries(in) {
		if !s.Primary.Reachable || in.Snap.WindowMS <= 0 {
			continue
		}
		seen = true
		live++
		now += s.Primary.EvictedRate
		if s.Primary.EvictedRate > 0 {
			f.Evidence = append(f.Evidence, fmt.Sprintf("%s: evicting %.0f keys/s during the %d ms sample", name(i, s), s.Primary.EvictedRate, in.Snap.WindowMS))
		}
	}
	var worst metrics.Peak
	var absent []string
	m := in.Metrics
	if m != nil {
		nodes := m.Nodes()
		if in.Snap != nil {
			nodes = nil
			for _, a := range addrs(in.Snap) {
				if n, ok := m.Match(a); ok && !slices.Contains(nodes, n) {
					nodes = append(nodes, n)
				}
			}
			if m.Has(metrics.Evictions) {
				for i, s := range primaries(in) {
					if n, ok := m.Match(s.Primary.Addr); !ok || len(m.Data[n][metrics.Evictions]) == 0 {
						absent = append(absent, name(i, s)+": no eviction history for this node")
					}
				}
			}
		}
		for _, n := range nodes {
			if pk := m.Peak(n, metrics.Evictions); pk.N > 0 {
				seen = true
				if pk.Value > 0.5 {
					f.Evidence = append(f.Evidence, fmt.Sprintf("%s: peak %.0f evictions at %s, highest minute over %s (%s)", n, pk.Value, pk.At.UTC().Format("15:04"), window(pk.Span), m.Source))
					if pk.Value > worst.Value {
						worst = pk
					}
				}
			}
			sw, hasSwap := m.Extreme(n, metrics.Swap, true)
			fr, hasFree := m.Extreme(n, metrics.Freeable, false)
			if hasFree && (fr < 100e6 || hasSwap && sw > fr) {
				seen = true
				f.Evidence = append(f.Evidence, fmt.Sprintf("%s: lowest FreeableMemory %s, highest SwapUsage %s", n, human(int64(fr)), human(int64(sw))))
				worse(f, Fail)
			}
		}
	}
	if m == nil || !m.Has(metrics.Freeable) {
		f.Unchecked = append(f.Unchecked, "SwapUsage and FreeableMemory: host metrics, only in CloudWatch data")
	}
	if !seen {
		if in.Snap == nil && m == nil {
			skip(f, "needs a live sample or metrics")
		} else {
			gap(f, "no eviction reading from a sample or from metrics")
		}
		return
	}
	short := f.Verdict == Fail
	switch {
	case now > 0:
		worse(f, Fail)
		f.Measured = fmt.Sprintf("%.0f evictions/s during the sample", now)
		f.Summary = "Keys are being evicted now. The cache is already over its limit."
	case worst.Value > 0 && live == 0:
		worse(f, Fail)
		f.Measured = fmt.Sprintf("peak %.0f evictions at %s, over %s", worst.Value, worst.At.UTC().Format("15:04"), window(worst.Span))
		f.Summary = "The metrics show evictions, and no live sample says they have stopped."
	case worst.Value > 0:
		worse(f, Warn)
		f.Measured = fmt.Sprintf("peak %.0f evictions at %s, over %s; 0 during the sample", worst.Value, worst.At.UTC().Format("15:04"), window(worst.Span))
		f.Summary = fmt.Sprintf("Keys were evicted at %s. Find out what filled the cache before the next peak does it again.", worst.At.UTC().Format("15:04 UTC"))
	default:
		worse(f, Pass)
		f.Measured = "0 evictions in the window"
		f.Summary = "No evictions in the window looked at."
	}
	if short {
		f.Summary = "The host is short of memory."
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func cpu1(in Input, f *Finding) {
	warn, fail, metric := in.T.CPUWarn, in.T.CPUFail, metrics.EngineCPU
	f.Sources = []Source{src("AWS: alarm at 90% of available CPU; with 2 vCPUs or fewer watch CPUUtilization at 90/cores", docMetrics), ours("90% applied to engine CPU, and the warning line")}
	if in.NodeCores > 0 && in.NodeCores <= 2 && in.Metrics != nil && in.Metrics.Has(metrics.HostCPU) {
		metric, fail = metrics.HostCPU, 90/float64(in.NodeCores)
		warn = fail * 0.8
	}
	f.Threshold = fmt.Sprintf("fail at %.0f%%, warn at %.0f%% (highest %s x peak)", fail, warn, metric)
	f.Fix = "Add shards for writes, replicas for reads. Find expensive commands first (SL1)."
	worst, worstAt, checked, matched := 0.0, "", 0, false
	var absent []string
	m := in.Metrics
	history := m != nil && m.Has(metric)
	if m != nil && !history {
		f.Unchecked = append(f.Unchecked, "history of CPU: the metrics have no "+metric)
	}
	take := func(who string, now float64, from string) {
		checked++
		at := now * in.Peak
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: %.1f%% (%s), %.1f%% at peak", who, now, from, at))
		if at >= worst {
			worst, worstAt = at, who
		}
	}
	for i, s := range primaries(in) {
		p := s.Primary
		if !p.Reachable {
			continue
		}
		now, from := p.CPUPct, fmt.Sprintf("main thread over a %d ms sample", in.Snap.WindowMS)
		ok := in.Snap.WindowMS > 0 && now > 0
		if history {
			node, found := m.Match(p.Addr)
			matched = matched || found
			pk := m.Peak(node, metric)
			switch {
			case !found:
				absent = append(absent, name(i, s)+": no metric row matches this node")
				continue
			case pk.N == 0:
				absent = append(absent, name(i, s)+": the metrics hold no "+metric+" for this node")
				continue
			}
			if !ok || pk.Value >= now {
				now, ok, from = pk.Value, true, fmt.Sprintf("peak seen %s over %s, %s", pk.At.UTC().Format("15:04"), window(pk.Span), m.Source)
			}
		}
		if !ok {
			absent = append(absent, name(i, s)+": no CPU reading")
			continue
		}
		take(name(i, s), now, from)
	}
	if in.Snap == nil && history {
		for _, n := range m.Nodes() {
			if pk := m.Peak(n, metric); pk.N > 0 {
				take(n, pk.Value, fmt.Sprintf("peak seen %s over %s", pk.At.UTC().Format("15:04"), window(pk.Span)))
			}
		}
	}
	if checked == 0 {
		switch {
		case in.Snap == nil && m == nil:
			skip(f, "needs a cluster snapshot or CPU metrics")
		case history && !matched:
			gap(f, "no metric row matches these nodes")
		case history:
			gap(f, "the metrics hold no CPU history for these nodes")
		default:
			gap(f, "no CPU reading for any primary")
		}
		f.Unchecked = append(f.Unchecked, absent...)
		return
	}
	f.Measured = fmt.Sprintf("busiest at peak: %.1f%%", worst)
	switch {
	case worst >= fail:
		set(f, Fail, "%s would need %.0f%% of its CPU at %.1fx.", worstAt, worst, in.Peak)
	case worst >= warn:
		set(f, Warn, "%s would reach %.0f%% CPU at %.1fx.", worstAt, worst, in.Peak)
	default:
		set(f, Pass, "The busiest primary would use %.1f%% of one core at %.1fx.", worst, in.Peak)
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func sk1(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("max / mean across primaries: warn at %.1f, fail at %.1f (with 2 shards the ratio cannot pass 2.0, so fail is at 1.8 there)", in.T.SkewWarn, in.T.SkewFail)
	f.Sources = []Source{ours("both ratios, and ops are ignored under " + fmt.Sprintf("%.0f", in.T.SkewMinOps) + " ops/s")}
	f.Fix = "Find the hot hash tag (SK2). Adding shards does not split one tag: change the key so the big customer spreads over several tags, for example {cust:42:07}."
	sh := primaries(in)
	if len(sh) < 2 {
		skip(f, "needs at least 2 shards")
		return
	}
	failAt := min(in.T.SkewFail, 1+0.8*float64(len(sh)-1))
	var ops, keys, mem []float64
	for i, s := range sh {
		p := s.Primary
		if !p.Reachable {
			gap(f, "a primary did not answer")
			return
		}
		ops, keys, mem = append(ops, p.OpsPerSec), append(keys, float64(p.Keys)), append(mem, float64(p.DatasetSize))
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: %.0f ops/s, %d keys, %s of data", name(i, s), p.OpsPerSec, p.Keys, human(p.DatasetSize)))
	}
	ratio := func(v []float64) (float64, int, float64) {
		var sum, m float64
		at := 0
		for i, x := range v {
			sum += x
			if x > m {
				m, at = x, i
			}
		}
		if sum == 0 {
			return 1, at, 0
		}
		return m / (sum / float64(len(v))), at, sum
	}
	worst, what, at := 0.0, "", 0
	consider := func(label string, v []float64, minSum float64) {
		r, i, sum := ratio(v)
		if sum < minSum {
			f.Unchecked = append(f.Unchecked, fmt.Sprintf("%s skew: only %.0f in total, too little to judge", label, sum))
			return
		}
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s skew %.2f", label, r))
		if r > worst {
			worst, what, at = r, label, i
		}
	}
	consider("ops", ops, in.T.SkewMinOps)
	consider("keys", keys, 1)
	consider("data", mem, 1)
	if what == "" {
		gap(f, "no load and no data to compare")
		return
	}
	f.Measured = fmt.Sprintf("worst max/mean %.2f (%s), shard %d", worst, what, at+1)
	switch {
	case worst >= failAt:
		set(f, Fail, "Shard %d carries %.1f times the average %s.", at+1, worst, what)
	case worst >= in.T.SkewWarn:
		set(f, Warn, "Shard %d carries %.1f times the average %s.", at+1, worst, what)
	default:
		set(f, Pass, "Shards are within %.2f of the average.", worst)
	}
}

func sk2(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("warn if one hash tag holds %.0f%% of sampled bytes, or one key is over %s", in.T.TagShareWarn*100, human(in.T.BigKeyBytes))
	f.Sources = []Source{ours("both limits")}
	f.Fix = "Split the tag into buckets, or move the big value out of one key."
	var sampled, total, byt int64
	var top snapshot.TagStat
	var big snapshot.KeyStat
	shardOf := 0
	var absent []string
	for i, s := range primaries(in) {
		if s.Primary.Reachable && s.Primary.Keys > 0 && (s.Sample == nil || s.Sample.Scanned == 0) {
			absent = append(absent, name(i, s)+": its keys were not sampled")
		}
		if s.Sample == nil {
			continue
		}
		sampled, total, byt = sampled+int64(s.Sample.Scanned), total+s.Sample.Total, byt+s.Sample.Bytes
		if s.Sample.Partial {
			absent = append(absent, name(i, s)+": the key walk stopped early, so only the lower slots were sampled")
		}
		for _, t := range s.Sample.Tags {
			if t.Bytes > top.Bytes {
				top, shardOf = t, i+1
			}
		}
		for _, k := range s.Sample.Top {
			if k.Bytes > big.Bytes {
				big = k
			}
		}
	}
	if sampled == 0 {
		why := "no key sample"
		if in.Snap != nil {
			if w, ok := in.Snap.Gap("key sample"); ok {
				why += ": " + w
			}
		}
		if in.Snap == nil {
			skip(f, "needs a cluster snapshot")
		} else {
			gap(f, why)
		}
		f.Unchecked = append(f.Unchecked, absent...)
		return
	}
	frac := 1.0
	if total > 0 {
		frac = math.Min(1, float64(sampled)/float64(total))
	}
	share := float64(top.Bytes) / float64(byt)
	f.Evidence = append(f.Evidence, fmt.Sprintf("sampled %d of %d keys (%.0f%%), %s", sampled, total, frac*100, human(byt)))
	if top.Tag != "" {
		f.Evidence = append(f.Evidence, fmt.Sprintf("largest hash tag {%s}: %d keys, %s, %.0f%% of sampled bytes, slot %d on shard %d",
			top.Tag, top.Keys, human(top.Bytes), share*100, top.Slot, shardOf))
	}
	f.Evidence = append(f.Evidence, fmt.Sprintf("largest key %s (%s): %s", big.Pattern, big.Type, human(big.Bytes)))
	f.Measured = fmt.Sprintf("largest tag %.0f%% of sampled bytes, largest key %s", share*100, human(big.Bytes))
	switch {
	case share >= in.T.TagShareWarn:
		set(f, Warn, "One hash tag, {%s}, holds %.0f%% of the sampled data in a single slot.", top.Tag, share*100)
	case big.Bytes >= in.T.BigKeyBytes:
		set(f, Warn, "A key of %s: commands on it block the shard longer.", human(big.Bytes))
	default:
		set(f, Pass, "No hash tag or key stands out in the sample.")
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

var linear = map[string]bool{"KEYS": true, "SMEMBERS": true, "HGETALL": true, "HVALS": true, "HKEYS": true, "LRANGE": true, "SORT": true,
	"SUNION": true, "SINTER": true, "SDIFF": true, "ZRANGE": true, "ZRANGEBYSCORE": true, "ZUNIONSTORE": true, "DEL": true, "FLUSHALL": true, "FLUSHDB": true, "EVAL": true, "EVALSHA": true}

func sl1(in Input, f *Finding) {
	f.Threshold = fmt.Sprintf("warn on O(N) commands in the slow log within %d minutes", in.T.SlowWindowMin)
	f.Sources = []Source{src("Redis SLOWLOG; ElastiCache default threshold 10000 microseconds", docSlowlog), src("ElastiCache supported commands: SLOWLOG works on node-based, not serverless", docCommands), ours("the time window")}
	f.Fix = "Replace whole-collection reads with SSCAN, HSCAN or bounded ranges; use UNLINK for big deletes."
	if in.Snap == nil {
		skip(f, "needs a cluster snapshot")
		return
	}
	if why, ok := in.Snap.Gap("slowlog"); ok {
		gap(f, "SLOWLOG GET: "+why)
		return
	}
	if in.Snap.Slowlog == nil {
		gap(f, "the snapshot holds no slow log")
		return
	}
	type g struct {
		n     int
		worst int64
	}
	groups := map[string]*g{}
	for _, e := range in.Snap.Slowlog {
		if in.Now.Sub(e.At) > time.Duration(in.T.SlowWindowMin)*time.Minute {
			continue
		}
		x := groups[e.Command]
		if x == nil {
			x = &g{}
			groups[e.Command] = x
		}
		x.n, x.worst = x.n+1, max(x.worst, e.Micros)
	}
	var names []string
	bad := 0
	for n, x := range groups {
		names = append(names, fmt.Sprintf("%s: seen %d, worst %.1f ms", n, x.n, float64(x.worst)/1000))
		if linear[strings.Fields(n)[0]] {
			bad += x.n
		}
	}
	sort.Strings(names)
	f.Evidence = names
	f.Measured = fmt.Sprintf("slow commands: %d, O(N) entries: %d", len(groups), bad)
	if bad > 0 {
		set(f, Warn, "O(N) commands are running slowly and block their shard while they do.")
		return
	}
	set(f, Pass, "No O(N) command in the slow log window.")
}

func tf1(in Input, f *Finding) {
	f.Threshold = "fail if the replication group is destroyed and recreated or encryption in transit is turned off; warn on node type, engine version, shard count, fewer replicas or parameter changes"
	f.Sources = []Source{src("Terraform plan actions", "https://developer.hashicorp.com/terraform/internals/json-format"), ours("which changes need a test failover first")}
	if in.Plan == nil || in.Plan.Kind != "plan" {
		skip(f, "needs a plan file (terraform show -json of a saved plan)")
		return
	}
	replaced, plaintext, grown := false, false, false
	var flagged, absent []string
	destroyed := []string{}
	for _, o := range in.Plan.Other {
		line := fmt.Sprintf("%s (%s): actions %s. This tool does not review that resource type.", o.Address, o.Type, strings.Join(o.Actions, ", "))
		switch {
		case slices.Contains(o.Actions, "delete"):
			destroyed = append(destroyed, o.Address)
			f.Evidence = append(f.Evidence, line)
		case slices.Equal(o.Actions, []string{"no-op"}):
			f.Unchecked = append(f.Unchecked, line)
		default:
			absent = append(absent, line)
		}
	}
	for _, g := range in.Plan.Groups {
		del, create := false, false
		for _, a := range g.Actions {
			del, create = del || a == "delete", create || a == "create"
		}
		f.Evidence = append(f.Evidence, fmt.Sprintf("%s: actions %s", g.Address, strings.Join(g.Actions, ", ")))
		if del {
			replaced = true
			if len(g.ReplacePaths) > 0 {
				f.Evidence = append(f.Evidence, "replacement forced by: "+strings.Join(g.ReplacePaths, ", "))
			}
			if !create {
				f.Evidence = append(f.Evidence, "the replication group is deleted")
			}
			continue
		}
		if create {
			continue
		}
		for _, c := range g.Changed {
			switch {
			// Adding replicas moves no slot and takes no node away.
			case c.Name == "replicas_per_node_group" && more(c.From, c.To):
				grown = true
				f.Evidence = append(f.Evidence, fmt.Sprintf("replicas per shard: %s -> %s, added alongside", c.From, c.To))
			case c.Name == "tags" || c.Name == "tags_all" || c.Name == "description":
			default:
				plaintext = plaintext || c.Name == "transit_encryption_enabled" && c.From == "true" && (c.To == "false" || c.To == "(unset)")
				flagged = append(flagged, fmt.Sprintf("%s: %s -> %s", c.Name, c.From, c.To))
			}
		}
		for _, c := range g.ParamChanges {
			flagged = append(flagged, fmt.Sprintf("parameter %s: %s -> %s", c.Name, c.From, c.To))
		}
	}
	sort.Strings(flagged)
	f.Evidence = append(f.Evidence, flagged...)
	switch {
	case len(destroyed) > 0 && !replaced:
		set(f, Fail, "Applying this plan destroys %s.", strings.Join(destroyed, ", "))
		f.Measured = "another cache deleted"
		f.Fix = "Stop. Confirm nothing reads or writes it, and take a snapshot first."
	case replaced:
		set(f, Fail, "Applying this plan destroys the replication group. Everything held only in it is lost.")
		f.Measured = "replacement"
		f.Fix = "Stop. Find the attribute that forces replacement. If it must change, make a new group, copy or warm it, then switch clients.\nlifecycle {\n  prevent_destroy = true\n}"
	case plaintext:
		set(f, Fail, "This plan turns encryption in transit off. Passwords and data would cross the network in the clear.")
		f.Measured = fmt.Sprintf("changes to review: %d", len(flagged))
		f.Fix = "Keep transit_encryption_enabled = true. If a client cannot use TLS yet, fix that client first."
	case len(flagged) > 0:
		set(f, Warn, "The plan changes a running cluster. Test failover and client behaviour first, then apply in a quiet window.")
		f.Measured = fmt.Sprintf("changes to review: %d", len(flagged))
		f.Fix = "Apply to a staging group first. aws elasticache test-failover before and after."
	case grown:
		set(f, Pass, "The plan adds replicas alongside the running nodes. It replaces nothing and moves no slot.")
		f.Measured = "no risky action"
	default:
		set(f, Pass, "Nothing in the plan replaces or changes the cluster, tags and description aside.")
		f.Measured = "no risky action"
	}
	if len(absent) > 0 {
		missing(f, absent[0], absent...)
	}
}

func tf2(in Input, f *Finding) {
	f.Threshold = "declared shards, replicas and eviction policy match the cluster"
	f.Sources = []Source{ours("any difference in shape is a failure, a policy difference a warning")}
	f.Fix = "Bring the file and the cluster back together: import or apply, after reading the plan."
	sh := primaries(in)
	if in.Plan == nil || len(sh) == 0 {
		skip(f, "needs both a plan or state file and a cluster snapshot")
		return
	}
	g := in.Plan.Groups[0]
	// A plan describes the future; compare with what it says exists today.
	shards, replicas, policy, nodeType := g.Shards, g.Replicas, g.Params["maxmemory-policy"], g.NodeType
	before := map[string]string{}
	for _, c := range append(append([]plan.Change{}, g.Changed...), g.ParamChanges...) {
		before[c.Name] = c.From
	}
	old := func(key string, p *int) *int {
		if v, ok := before[key]; ok {
			var n int
			if _, err := fmt.Sscan(v, &n); err == nil {
				return &n
			}
		}
		return p
	}
	shards, replicas = old("num_node_groups", shards), old("replicas_per_node_group", replicas)
	if v, ok := before["maxmemory-policy"]; ok {
		policy = v
		if v == "" {
			policy = "volatile-lru"
		}
	}
	if len(in.Plan.Groups) > 1 {
		f.Unchecked = append(f.Unchecked, "only the first replication group in the file is compared with this cluster")
	}
	compared := 0
	if shards != nil {
		compared++
		f.Evidence = append(f.Evidence, fmt.Sprintf("shards: declared %d, running %d", *shards, len(sh)))
		if *shards != len(sh) {
			worse(f, Fail)
		}
	}
	if replicas != nil {
		compared++
		lo, hi := 1<<30, 0
		for _, s := range sh {
			lo, hi = min(lo, len(s.Replicas)), max(hi, len(s.Replicas))
		}
		f.Evidence = append(f.Evidence, fmt.Sprintf("replicas per shard: declared %d, running %d to %d", *replicas, lo, hi))
		if lo != *replicas || hi != *replicas {
			worse(f, Fail)
		}
	}
	if policy != "" && sh[0].Primary.Policy != "" {
		compared++
		f.Evidence = append(f.Evidence, fmt.Sprintf("maxmemory-policy: declared %s, running %s", policy, sh[0].Primary.Policy))
		if policy != sh[0].Primary.Policy {
			worse(f, Warn)
		}
	}
	if nodeType != "" {
		f.Unchecked = append(f.Unchecked, "node type "+nodeType+": the engine does not report its node type")
	}
	if compared == 0 {
		skip(f, "the file declares nothing that can be compared")
		return
	}
	worse(f, Pass)
	f.Measured = fmt.Sprintf("settings compared: %d", compared)
	switch {
	case f.Verdict == Pass && in.Plan.Kind == "plan":
		f.Summary = "The cluster is what the file expects before this change."
	case f.Verdict == Pass:
		f.Summary = "What is declared is what runs."
	default:
		f.Summary = "The cluster is not what the file says it is."
	}
}

func more(from, to string) bool {
	a, err1 := strconv.Atoi(from)
	b, err2 := strconv.Atoi(to)
	return err1 == nil && err2 == nil && b > a
}

func human(n int64) string {
	switch {
	case n >= 1<<30:
		return fmt.Sprintf("%.2f GiB", float64(n)/(1<<30))
	case n >= 1<<20:
		return fmt.Sprintf("%.1f MiB", float64(n)/(1<<20))
	case n >= 1<<10:
		return fmt.Sprintf("%.1f KiB", float64(n)/(1<<10))
	}
	return fmt.Sprintf("%d B", n)
}
