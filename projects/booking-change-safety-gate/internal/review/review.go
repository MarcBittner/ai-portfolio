// Package review assembles the facts of one analysed incident and the deterministic review text and follow-ups built from them.
package review

import (
	"fmt"
	"strings"

	"rolloutgate/internal/burn"
	"rolloutgate/internal/correlate"
	"rolloutgate/internal/gate"
	"rolloutgate/internal/sim"
)

type Analysis struct {
	Scenario   string                `json:"scenario"`
	Title      string                `json:"title"`
	Blurb      string                `json:"blurb"`
	Service    string                `json:"service"`
	SLO        float64               `json:"slo"`
	Burn       burn.Result           `json:"burn"`
	OnsetMin   int                   `json:"onsetMinute"`
	OnsetClock string                `json:"onset"`
	Culprit    string                `json:"culprit"`
	Candidates []correlate.Candidate `json:"candidates"`
	Gate       gate.Decision         `json:"gate"`
	Action     Action                `json:"proposedAction"`
	FollowUps  []FollowUp            `json:"followUps"`
	Events     []sim.Event           `json:"events"`
}

// Action is the remediation proposed to a human. Nothing executes until approved.
type Action struct {
	Kind   string `json:"kind"` // rollback, revert_pr, open_ticket, none
	Target string `json:"target"`
	Detail string `json:"detail"`
}

type FollowUp struct {
	Title       string `json:"title"`
	Why         string `json:"why"`
	ToilMinPerQ int    `json:"toilMinutesPerQuarter"`
}

// Analyze runs burn evaluation, onset detection, correlation and the rollout gate on one scenario.
func Analyze(sc *sim.Scenario) Analysis {
	end := sim.Minutes - 1
	b := burn.Evaluate(sc.All, sc.SLO, end)
	a := Analysis{Scenario: sc.ID, Title: sc.Title, Blurb: sc.Blurb, Service: sc.Service, SLO: sc.SLO, Burn: b, Events: sc.Events, OnsetMin: -1}
	on := burn.Onset(sc.All, end)
	paging := b.Severity == "page"
	a.Gate = gate.Decide(sc.CanaryS, sc.BaselineS, end, 14, paging)
	if on >= 0 {
		a.OnsetMin, a.OnsetClock = on, sim.Clock(on)
		a.Candidates = correlate.Rank(sc.Events, sc.Service, on, sc.CanaryS != nil)
		a.Culprit = correlate.Culprit(a.Candidates)
	}
	a.Action = propose(a)
	a.FollowUps = followUps(a)
	return a
}

func find(a Analysis, id string) sim.Event {
	for _, e := range a.Events {
		if e.ID == id {
			return e
		}
	}
	return sim.Event{}
}

func propose(a Analysis) Action {
	c := find(a, a.Culprit)
	switch {
	case a.Burn.Severity == "page" && a.Gate.Action == "rollback":
		return Action{"rollback", c.ID, "Abort the canary and point the Argo CD application back at the previous image. Traffic returns to baseline pods."}
	case a.Burn.Severity == "page" && a.Gate.Action == "revert":
		return Action{"revert_pr", c.ID, "Open a revert pull request for the blamed change and let the GitOps controller sync it. Pause further syncs of this service."}
	case a.Burn.Severity == "ticket":
		return Action{"open_ticket", c.ID, "Open a ticket for the owning team with the blamed change attached; no page, fix within the error-budget policy window."}
	}
	return Action{"none", "", "No page and no ticket: nothing to approve. Keep watching the short window."}
}

func followUps(a Analysis) []FollowUp {
	c := find(a, a.Culprit)
	switch {
	case c.Kind == "gitops_sync" && c.Scope == "canary":
		return []FollowUp{
			{"Automate the canary verdict", "The decision took a person reading two dashboards; the gate already computes it from canary versus baseline errors.", 180},
			{"Abort the sync on a failed verdict", "Hook the gate result into the sync so a failing canary never reaches 100%.", 90},
		}
	case c.Kind == "gitops_sync":
		return []FollowUp{
			{"Run migrations in an expand-then-contract step", "A schema change shipped with the image, so rolling back the image alone does not undo it.", 240},
			{"Require a canary stage for this service", "The change went to every pod at once, so there was no baseline to compare with.", 150},
		}
	case c.Kind == "config_merge":
		return []FollowUp{
			{"Alert on slow burn per change", "Only the 3-day rule saw this; a per-change error delta would have pointed at the merge within an hour.", 120},
			{"Validate config limits against load in CI", "A pool size lower than peak concurrency should fail before merge.", 200},
		}
	case c.Kind == "infra_event":
		return []FollowUp{
			{"Drain with a budget check", "Make the drain job read the error budget and the long window before it starts, and pace itself.", 60},
		}
	}
	return nil
}

// Facts renders the computed numbers and event ids the model is allowed to use. It is kept short: the CPU model reads it every call.
func Facts(a Analysis) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Service %s, SLO %.1f%%. Alert: %s", a.Service, a.SLO*100, a.Burn.Severity)
	if a.Burn.Fired != "" {
		for _, r := range a.Burn.Rules {
			if r.Name == a.Burn.Fired {
				fmt.Fprintf(&b, " (%s rule, burn %.1fx over %d min)", r.Name, r.ShortBurn, r.Short)
			}
		}
	}
	fmt.Fprintf(&b, ". Began %s.\n", a.OnsetClock)
	if c := find(a, a.Culprit); c.ID != "" {
		fmt.Fprintf(&b, "Blamed change [%s]: %s.\n", c.ID, c.Title)
	}
	for _, c := range a.Candidates {
		if c.Verdict != "blamed" {
			fmt.Fprintf(&b, "Not blamed [%s]: %s.\n", c.ID, c.Why)
		}
	}
	fmt.Fprintf(&b, "Gate: %s. Action: %s.\n", a.Gate.Action, a.Action.Kind)
	return b.String()
}

// Template is the deterministic review used when no model answers or its reply is rejected.
func Template(a Analysis) string {
	c := find(a, a.Culprit)
	var b strings.Builder
	fmt.Fprintf(&b, "Summary: %s on %s began %s. ", strings.ToUpper(a.Burn.Severity[:1])+a.Burn.Severity[1:], a.Service, a.OnsetClock)
	if a.Burn.Fired != "" {
		fmt.Fprintf(&b, "The %s rule fired. ", a.Burn.Fired)
	} else {
		b.WriteString("No paging rule had both windows over its limit. ")
	}
	if c.ID != "" {
		fmt.Fprintf(&b, "The change that fits best in time, service and scope is [%s], %s. ", c.ID, c.Title)
	} else {
		b.WriteString("No recorded change fits. ")
	}
	fmt.Fprintf(&b, "Rollout gate: %s. Action: %s. ", a.Gate.Action, a.Action.Kind)
	b.WriteString("This review assigns no blame to a person; each follow-up below targets the process.")
	return b.String()
}
