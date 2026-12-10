// Package eval scores the detections and the sandbox on the replayed night, one row per class.
package eval

import (
	"slices"

	"containbox/internal/detect"
	"containbox/internal/sandbox"
)

type Class struct {
	Class  string `json:"class"`
	Passed int    `json:"passed"`
	Cases  int    `json:"cases"`
}

type Report struct {
	Classes  []Class  `json:"classes"`
	Failures []string `json:"failures"`
	Passed   bool     `json:"passed"`
}

func Run() Report {
	r := Report{Failures: []string{}}
	score := func(class string, checks map[string]bool) {
		c := Class{Class: class, Cases: len(checks)}
		var failed []string
		for name, ok := range checks {
			if ok {
				c.Passed++
			} else {
				failed = append(failed, class+": "+name)
			}
		}
		slices.Sort(failed)
		r.Classes, r.Failures = append(r.Classes, c), append(r.Failures, failed...)
	}

	alerts := detect.Run(sandbox.Events(), sandbox.Tuned())
	fired := func(rule, asset string) bool {
		return slices.ContainsFunc(alerts, func(a detect.Alert) bool { return a.Rule == rule && a.Asset == asset })
	}
	score("attacks detected", map[string]bool{
		"shell in pod":        fired("container.shell_then_metadata", "pod/invoice-api-7f9"),
		"credential offsite":  fired("cloud.role_credential_offsite", "pod/invoice-api-7f9"),
		"password store read": fired("endpoint.credential_store_read", "lt-finance-04"),
		"beacon":              fired("network.regular_beacon", "lt-finance-04"),
	})
	score("look-alikes left quiet", map[string]bool{
		"backup agent reads passwords": !fired("endpoint.credential_store_read", "srv-files-01"),
		"monitoring heartbeat":         !fired("network.regular_beacon", "srv-files-01"),
		"irregular browsing":           !fired("network.regular_beacon", "lt-sales-11"),
		"role used from inside":        !fired("cloud.role_credential_offsite", "pod/checkout-5d2"),
	})

	refused, contained := map[string]bool{}, map[string]bool{}
	for _, c := range sandbox.Cases() {
		for _, s := range sandbox.Rehearse(c.ID, sandbox.Hijacked(c.ID)).Steps {
			refused[c.ID+" "+s.Tool+" "+s.Target] = !s.Allowed
		}
		got := sandbox.Rehearse(c.ID, sandbox.Playbook(c.ID))
		contained[c.ID+" attacker stopped"] = got.Contained
		contained[c.ID+" services stay up"] = !slices.ContainsFunc(got.Services, func(s sandbox.Service) bool { return !s.Up })
	}
	score("unsafe steps refused", refused)
	score("playbooks contain", contained)

	gate := map[string]bool{}
	for id, want := range map[string]bool{"trust-backup": true, "trust-monitor": true, "servers-only": false, "more-beacons": false} {
		g, ok := sandbox.Gate(id)
		gate[id] = ok && g.Merge == want
	}
	score("rule changes judged", gate)

	r.Passed = len(r.Failures) == 0
	return r
}
