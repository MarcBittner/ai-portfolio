// Package review holds the change allowlist, the rules advisor, the design record and the change-control gate.
package review

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
	"sync"

	"loadreview/internal/sim"
)

type Changes map[string]any

type knob struct {
	Name, Values, Gain, Cost, Rollback string
	OneWay                             bool
	apply                              func(*sim.Config, any) bool
}

func boolKnob(field func(*sim.Config) *bool) func(*sim.Config, any) bool {
	return func(c *sim.Config, v any) bool {
		b, ok := v.(bool)
		if ok {
			*field(c) = b
		}
		return ok
	}
}

func intKnob(field func(*sim.Config) *int, lo, hi int) func(*sim.Config, any) bool {
	return func(c *sim.Config, v any) bool {
		f, ok := v.(float64)
		if i, isInt := v.(int); isInt {
			f, ok = float64(i), true
		}
		if !ok || f != math.Trunc(f) || f < float64(lo) || f > float64(hi) {
			return false
		}
		*field(c) = int(f)
		return true
	}
}

func enumKnob(field func(*sim.Config) *string, allowed ...string) func(*sim.Config, any) bool {
	return func(c *sim.Config, v any) bool {
		s, _ := v.(string)
		for _, a := range allowed {
			if s == a {
				*field(c) = s
				return true
			}
		}
		return false
	}
}

var knobs = []knob{
	{Name: "dataloader", Values: "true|false", Gain: "batches the per-lender resolver calls (removes N+1)", Cost: "one more layer in the resolver; batch errors affect every lender in the batch", Rollback: "flag off",
		apply: boolKnob(func(c *sim.Config) *bool { return &c.Dataloader })},
	{Name: "offer_cache", Values: "true|false", Gain: "fewer lender calls", Cost: "offers can be stale; needs disclosure and compliance sign-off", Rollback: "flag off, flush keys",
		apply: boolKnob(func(c *sim.Config) *bool { return &c.OfferCache })},
	{Name: "pool_size", Values: "20..200", Gain: "more concurrent backend calls", Cost: "pushes load onto lender services", Rollback: "previous Helm revision",
		apply: intKnob(func(c *sim.Config) *int { return &c.PoolSize }, 20, 200)},
	{Name: "consumers", Values: "1..24", Gain: "more consumer throughput, up to one consumer per partition", Cost: "more pods; no help for one hot partition", Rollback: "previous replica count",
		apply: intKnob(func(c *sim.Config) *int { return &c.Consumers }, 1, 24)},
	{Name: "partitions", Values: "12..48", Gain: "more parallelism", Cost: "cannot be reduced; key-to-partition mapping changes", Rollback: "none: needs a new topic", OneWay: true,
		apply: intKnob(func(c *sim.Config) *int { return &c.Partitions }, 12, 48)},
	{Name: "async_notify", Values: "true|false", Gain: "email-vendor call leaves the consumer loop and is batched", Cost: "needs an outbox and idempotent retries", Rollback: "flag off",
		apply: boolKnob(func(c *sim.Config) *bool { return &c.AsyncNotify })},
	{Name: "partition_key", Values: "partner_id|application_id", Gain: "application_id spreads load evenly", Cost: "ordering holds per application, no longer per partner", Rollback: "switch key back after draining",
		apply: enumKnob(func(c *sim.Config) *string { return &c.Key }, "partner_id", "application_id")},
	{Name: "rebalance", Values: "eager|cooperative-sticky", Gain: "cooperative-sticky keeps most partitions consuming during a rollout", Cost: "two-step rollout to switch protocol", Rollback: "two-step rollout back",
		apply: enumKnob(func(c *sim.Config) *string { return &c.Rebalance }, "eager", "cooperative-sticky")},
}

func Allowed() string {
	var b []string
	for _, k := range knobs {
		b = append(b, k.Name+"="+k.Values+" ("+k.Gain+")")
	}
	return strings.Join(b, "; ")
}

// Apply rejects the whole set on any unknown name or out-of-range value.
func Apply(c sim.Config, ch Changes) (sim.Config, error) {
	if len(ch) == 0 {
		return c, errors.New("no changes")
	}
	start := c
	for name, v := range ch {
		found := false
		for _, k := range knobs {
			if k.Name == name {
				found = true
				if !k.apply(&c, v) {
					return start, fmt.Errorf("%s: value %v outside %s", name, v, k.Values)
				}
			}
		}
		if !found {
			return start, fmt.Errorf("%q is not an allowed change", name)
		}
	}
	if c.Partitions < start.Partitions {
		return start, errors.New("partitions cannot be reduced")
	}
	return c, nil
}

// Rules is the deterministic advisor: the labelled fallback and the eval baseline.
func Rules(sc sim.Scenario, cfg sim.Config) (Changes, string) {
	ch, why := Changes{}, []string{}
	r := sim.Run(sc, cfg)
	if (r.P95 > sim.SLOP95MS || r.ErrorPct > sim.SLOErrorPct) && !cfg.Dataloader {
		ch["dataloader"], cfg.Dataloader = true, true
		why = append(why, "resolvers call each lender one by one")
		r = sim.Run(sc, cfg)
	}
	if r.PeakLag <= sim.SLOPeakLag && r.FinalLag <= sim.SLOFinalLag {
		return ch, strings.Join(why, "; ")
	}
	switch {
	case len(sc.Deploys) > 0 && cfg.Rebalance == "eager":
		ch["rebalance"] = "cooperative-sticky"
		why = append(why, "every rollout step stops the whole consumer group")
	case r.HotShareSeen > 0.3:
		ch["partition_key"], cfg.Key = "application_id", "application_id"
		why = append(why, "one partition takes most of the traffic, so adding consumers cannot help")
		if after := sim.Run(sc, cfg); !after.Pass {
			ch["async_notify"] = true
			why = append(why, "the slow vendor call inside the consumer still limits throughput")
		}
	default:
		ch["async_notify"] = true
		why = append(why, "the consumer waits on the email vendor for every record")
	}
	return ch, strings.Join(why, "; ")
}

type RecordLine struct {
	Change   string `json:"change"`
	Gain     string `json:"gain"`
	Cost     string `json:"cost"`
	Rollback string `json:"rollback"`
	OneWay   bool   `json:"one_way"`
}

func Record(ch Changes) []RecordLine {
	var out []RecordLine
	for _, k := range knobs {
		if v, ok := ch[k.Name]; ok {
			out = append(out, RecordLine{fmt.Sprintf("%s = %v", k.Name, v), k.Gain, k.Cost, k.Rollback, k.OneWay})
		}
	}
	return out
}

func HelmValues(c sim.Config) string {
	return fmt.Sprintf("gateway:\n  dataloader: %t\n  offerCache: %t\n  backendPoolSize: %d\nconsumer:\n  replicas: %d\n  asyncNotify: %t\n  partitionAssignment: %s\ntopic:\n  partitions: %d\n  key: %s\n",
		c.Dataloader, c.OfferCache, c.PoolSize, c.Consumers, c.AsyncNotify, c.Rebalance, c.Partitions, c.Key)
}

type Entry struct {
	Seq      int     `json:"seq"`
	Scenario string  `json:"scenario"`
	Changes  Changes `json:"changes"`
	Proposer string  `json:"proposer"`
	Approver string  `json:"approver"`
	Prev     string  `json:"prev_hash"`
	Hash     string  `json:"hash"`
}

type Log struct {
	mu      sync.Mutex
	entries []Entry
}

const maxEntries = 200

// Approve re-runs the load test itself: a client's claim of a passing run is never trusted.
func (l *Log) Approve(sc sim.Scenario, ch Changes, proposer, approver string, ackOneWay bool) (Entry, error) {
	approver, proposer = strings.TrimSpace(approver), strings.TrimSpace(proposer)
	if approver == "" || len(approver) > 60 || len(proposer) > 60 {
		return Entry{}, errors.New("approver name required (60 characters at most)")
	}
	if strings.EqualFold(approver, proposer) {
		return Entry{}, errors.New("segregation of duties: the proposer cannot approve their own change")
	}
	cfg, err := Apply(sc.Start, ch)
	if err != nil {
		return Entry{}, err
	}
	if r := sim.Run(sc, cfg); !r.Pass {
		var f []string
		for _, c := range r.Checks {
			if !c.Pass {
				f = append(f, c.Name)
			}
		}
		sort.Strings(f)
		return Entry{}, fmt.Errorf("SLO gate: still failing %s", strings.Join(f, ", "))
	}
	for _, line := range Record(ch) {
		if line.OneWay && !ackOneWay {
			return Entry{}, errors.New("one-way change: tick the acknowledgement first")
		}
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	e := Entry{Seq: 1, Scenario: sc.ID, Changes: ch, Proposer: proposer, Approver: approver}
	if n := len(l.entries); n > 0 {
		e.Seq, e.Prev = l.entries[n-1].Seq+1, l.entries[n-1].Hash
	}
	e.Hash = hash(e)
	l.entries = append(l.entries, e)
	if len(l.entries) > maxEntries {
		l.entries = l.entries[1:]
	}
	return e, nil
}

func hash(e Entry) string {
	e.Hash = ""
	b, _ := json.Marshal(e)
	s := sha256.Sum256(b)
	return hex.EncodeToString(s[:])
}

func (l *Log) Entries() []Entry {
	l.mu.Lock()
	defer l.mu.Unlock()
	return append([]Entry{}, l.entries...)
}

func Verify(es []Entry) bool {
	for i, e := range es {
		if hash(e) != e.Hash || (i > 0 && e.Prev != es[i-1].Hash) {
			return false
		}
	}
	return true
}

type EvalRow struct {
	Scenario string `json:"scenario"`
	Case     string `json:"case"`
	Want     bool   `json:"want_pass"`
	Got      bool   `json:"got_pass"`
	OK       bool   `json:"ok"`
}

// Eval is the regression gate: baselines must fail, the rules fix must pass, the obvious wrong fix must not.
func Eval() ([]EvalRow, bool) {
	var rows []EvalRow
	ok := true
	add := func(sc sim.Scenario, name string, cfg sim.Config, want bool) {
		got := sim.Run(sc, cfg).Pass
		rows = append(rows, EvalRow{sc.ID, name, want, got, got == want})
		ok = ok && got == want
	}
	for _, sc := range sim.Scenarios() {
		add(sc, "as deployed", sc.Start, false)
		more := sc.Start
		more.Consumers = 12
		add(sc, "only add consumers (12)", more, false)
		ch, _ := Rules(sc, sc.Start)
		fixed, err := Apply(sc.Start, ch)
		if err != nil {
			ok = false
			continue
		}
		add(sc, "rules advisor change set", fixed, true)
	}
	return rows, ok
}
