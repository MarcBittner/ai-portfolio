package sandbox

import (
	"slices"

	"containbox/internal/detect"
)

type Change struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	apply func(*detect.Tuning)
}

// Changes are proposed edits to the rules, starting from a configuration that has not been tuned yet.
var Changes = []Change{
	{"trust-backup", "Trust the signed backup agent", func(t *detect.Tuning) { t.TrustedReaders = Tuned().TrustedReaders }},
	{"trust-monitor", "Ignore the monitoring server's heartbeat", func(t *detect.Tuning) { t.TrustedBeacons = Tuned().TrustedBeacons }},
	{"servers-only", "Only watch credential reads on servers", func(t *detect.Tuning) { t.ServersOnly = true }},
	{"more-beacons", "Require 10 connections before calling it a beacon", func(t *detect.Tuning) { t.MinBeacons = 10 }},
}

type GateResult struct {
	Change      string   `json:"change"`
	FalseBefore int      `json:"falseBefore"`
	FalseAfter  int      `json:"falseAfter"`
	Missed      []string `json:"missed"`
	Merge       bool     `json:"merge"`
	Reason      string   `json:"reason"`
}

// Gate replays the night with and without the change. It merges only if no attack goes quiet and noise drops.
func Gate(id string) (GateResult, bool) {
	i := slices.IndexFunc(Changes, func(c Change) bool { return c.ID == id })
	if i < 0 {
		return GateResult{}, false
	}
	var t detect.Tuning
	before := detect.Run(Events(), t)
	Changes[i].apply(&t)
	after := detect.Run(Events(), t)
	r := GateResult{Change: Changes[i].Title, FalseBefore: falseAlerts(before), FalseAfter: falseAlerts(after), Missed: []string{}}
	for _, a := range before {
		if isAttack(a) && !slices.ContainsFunc(after, func(b detect.Alert) bool { return b.Rule == a.Rule && b.Asset == a.Asset }) {
			r.Missed = append(r.Missed, a.Rule+" on "+a.Asset)
		}
	}
	switch {
	case len(r.Missed) > 0:
		r.Reason = "blocked: a real attack would stop alerting"
	case r.FalseAfter >= r.FalseBefore:
		r.Reason = "blocked: it does not reduce false alerts"
	default:
		r.Merge, r.Reason = true, "ready to merge: fewer false alerts, every attack still alerts"
	}
	return r, true
}

func isAttack(a detect.Alert) bool {
	return slices.ContainsFunc(a.Evidence, func(id string) bool { return slices.Contains(attackEvidence, id) })
}

func falseAlerts(alerts []detect.Alert) int {
	n := 0
	for _, a := range alerts {
		if !isAttack(a) {
			n++
		}
	}
	return n
}
