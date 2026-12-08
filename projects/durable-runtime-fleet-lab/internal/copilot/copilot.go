// Package copilot is the on-call assistant: the model writes prose and picks among runbook
// actions; code computes every number and validates every choice.
package copilot

import (
	"context"
	"errors"
	"fmt"
	"regexp"
	"sort"
	"strings"

	"durablefleet/internal/engine"
	"durablefleet/internal/llm"
)

type Narration struct {
	Text   string `json:"text"`
	Source string `json:"source"`
	Label  string `json:"label"`
	Note   string `json:"note,omitempty"`
	Facts  string `json:"facts"`
}

const explainSystem = "You are an on-call SRE. Summarise the incident in two short sentences. State only what the facts say; do not guess causes or add numbers."

// Facts is the only text the model sees. It carries counts, never timings, so the guided
// request is identical on every run and is served from the gateway cache.
func Facts(s engine.Summary, mode engine.Mode) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Mode: %s. ", mode)
	if s.PodsKilled > 0 {
		fmt.Fprintf(&b, "%d pod was killed during a cloud call, before its journal write. ", s.PodsKilled)
	} else {
		b.WriteString("No pod was killed. ")
	}
	fmt.Fprintf(&b, "Workflows completed: %d of %d; failed: %d; resumed by a replacement pod: %d. ",
		s.Completed, s.Total, s.Failed, s.Resumed)
	fmt.Fprintf(&b, "Steps replayed from the journal: %d. Duplicate cloud calls prevented: %d. ",
		s.ReplayedSteps, s.DedupedCalls)
	fmt.Fprintf(&b, "Duplicate resources: %d. Leaked resources: %d. ", s.DuplicateResources, s.LeakedResources)
	fmt.Fprintf(&b, "Error budget used: %.0f percent.", s.SLO.BudgetUsedPct)
	return b.String()
}

func template(s engine.Summary, mode engine.Mode) string {
	switch {
	case s.PodsKilled == 0:
		return fmt.Sprintf("No incident: %d of %d workflows completed with no pod loss.", s.Completed, s.Total)
	case mode == engine.Durable:
		return fmt.Sprintf("A pod was killed mid-step; the replacement resumed %d workflows from the journal, "+
			"%d duplicate cloud call was prevented and %d resources leaked. %d of %d workflows completed.",
			s.Resumed, s.DedupedCalls, s.LeakedResources, s.Completed, s.Total)
	default:
		return fmt.Sprintf("A pod was killed mid-step and workflows restarted from scratch with no journal: "+
			"%d failed, %d duplicate resources and %d leaked resources. %d of %d workflows completed.",
			s.Failed, s.DuplicateResources, s.LeakedResources, s.Completed, s.Total)
	}
}

var numRe = regexp.MustCompile(`\d[\d,]*(?:\.\d+)?`)

func numbers(s string) map[string]bool {
	out := map[string]bool{}
	for _, m := range numRe.FindAllString(s, -1) {
		out[strings.ReplaceAll(strings.TrimRight(m, ",."), ",", "")] = true
	}
	return out
}

func unknownNumbers(text, facts string) []string {
	allowed := numbers(facts)
	var bad []string
	for n := range numbers(text) {
		if !allowed[n] {
			bad = append(bad, n)
		}
	}
	sort.Strings(bad)
	return bad
}

func Explain(ctx context.Context, c llm.Chatter, s engine.Summary, mode engine.Mode, visitor string) Narration {
	facts := Facts(s, mode)
	out := Narration{Text: template(s, mode), Source: "template", Facts: facts,
		Label: "Written by rules from the computed numbers. No model was used."}
	if c == nil {
		out.Note = "No model gateway is configured."
		return out
	}
	r, err := c.Chat(ctx, explainSystem, facts, visitor, 60)
	switch {
	case errors.Is(err, llm.ErrBusy):
		out.Note = "The shared model is busy right now; showing the rule-written text."
		return out
	case err != nil:
		out.Note = "The model gateway did not answer; showing the rule-written text."
		return out
	case r.Tier == "offline" || r.Text == "":
		out.Note = "The gateway is on its offline tier, which cannot write this; showing the rule-written text."
		return out
	}
	if bad := unknownNumbers(r.Text, facts); len(bad) > 0 {
		out.Note = "The model stated a number that is not in the computed facts (" + strings.Join(bad, ", ") + "), so its text was rejected."
		return out
	}
	label := "Model answer, every number checked against the computed facts."
	if r.Label != "" {
		label = r.Label + ". Every number checked against the computed facts."
	}
	out.Text, out.Source, out.Label = r.Text, "model:"+r.Tier, label
	return out
}

type Action struct {
	ID       string `json:"id"`
	Title    string `json:"title"`
	UseWhen  string `json:"use_when"`
	Approval bool   `json:"needs_approval"`
}

var Actions = []Action{
	{"let-reconciler-recover", "Do nothing: the reconciler and journal recover this", "a pod died and the reconciler already restarted it", false},
	{"rotate-customer-role", "Rotate the customer cross-account role and retry", "customer account credentials are expired or denied", true},
	{"scale-control-plane", "Scale the control plane and its pod pool", "the queue or backlog is growing while everything is healthy", false},
	{"freeze-tenant-and-page", "Freeze the tenant's workflows and page the owner", "duplicate resources exist or a journal result is missing", true},
}

type Alert struct {
	ID       string `json:"id"`
	Text     string `json:"text"`
	Expected string `json:"expected"`
}

var Alerts = []Alert{
	{"a1", "pod-2 exited 137 at 02:14. The journal shows two workflows with an open intent. The reconciler started pod-2b.", "let-reconciler-recover"},
	{"a2", "assume-role into customer account 4417 returns ExpiredToken on three onboarding workflows in a row. The trust policy has not changed.", "rotate-customer-role"},
	{"a3", "Onboarding queue depth rose from 4 to 61 in ten minutes. Every pod is healthy and step latency is normal.", "scale-control-plane"},
	{"a4", "Duplicate resources found: wf-9 created two VPC endpoints for one tenant and its journal has no result for step 2.", "freeze-tenant-and-page"},
}

var keywords = map[string][]string{
	"let-reconciler-recover": {"reconciler", "exited 137", "open intent"},
	"rotate-customer-role":   {"expiredtoken", "assume-role", "trust policy"},
	"scale-control-plane":    {"queue depth", "backlog"},
	"freeze-tenant-and-page": {"duplicate", "no result", "two vpc"},
}

// RuleChoice is the keyword baseline the model is compared against.
func RuleChoice(text string) string {
	low := strings.ToLower(text)
	best, bestN := "", 0
	for _, a := range Actions {
		n := 0
		for _, k := range keywords[a.ID] {
			if strings.Contains(low, k) {
				n++
			}
		}
		if n > bestN {
			best, bestN = a.ID, n
		}
	}
	if best == "" {
		return Actions[3].ID
	}
	return best
}

type Triage struct {
	Alert    string `json:"alert"`
	Action   Action `json:"action"`
	Source   string `json:"source"`
	Label    string `json:"label"`
	Note     string `json:"note,omitempty"`
	Rule     string `json:"rule_choice"`
	Agrees   bool   `json:"agrees_with_rules"`
	Expected string `json:"expected,omitempty"`
}

const triageSystem = "You are an on-call SRE. Answer with exactly one id from the list and nothing else."

func triagePrompt(alert string) string {
	var b strings.Builder
	b.WriteString("Runbook actions:\n")
	for _, a := range Actions {
		fmt.Fprintf(&b, "- %s: use when %s\n", a.ID, a.UseWhen)
	}
	b.WriteString("Alert: " + alert + "\nAction id:")
	return b.String()
}

func byID(id string) Action {
	for _, a := range Actions {
		if a.ID == id {
			return a
		}
	}
	return Action{}
}

// ParseChoice accepts a reply only if it names exactly one known action id.
func ParseChoice(reply string) (string, bool) {
	found := ""
	for _, a := range Actions {
		if strings.Contains(reply, a.ID) {
			if found != "" {
				return "", false
			}
			found = a.ID
		}
	}
	return found, found != ""
}

func Classify(ctx context.Context, c llm.Chatter, alert, visitor string) Triage {
	rule := RuleChoice(alert)
	t := Triage{Alert: alert, Rule: rule, Action: byID(rule), Source: "rules",
		Label: "Chosen by keyword rules. No model was used."}
	for _, a := range Alerts {
		if a.Text == alert {
			t.Expected = a.Expected
		}
	}
	if c == nil {
		t.Note = "No model gateway is configured."
		t.Agrees = true
		return t
	}
	r, err := c.Chat(ctx, triageSystem, triagePrompt(alert), visitor, 12)
	switch {
	case errors.Is(err, llm.ErrBusy):
		t.Note = "The shared model is busy right now; the rules chose."
	case err != nil:
		t.Note = "The model gateway did not answer; the rules chose."
	case r.Tier == "offline" || r.Text == "":
		t.Note = "The gateway is on its offline tier; the rules chose."
	default:
		id, ok := ParseChoice(r.Text)
		if !ok {
			t.Note = fmt.Sprintf("The model's reply %q did not name exactly one runbook action, so it was rejected and the rules chose.", r.Text)
			break
		}
		t.Action, t.Source = byID(id), "model:"+r.Tier
		t.Label = "Model choice, validated against the runbook list."
		if r.Label != "" {
			t.Label = r.Label + ". Validated against the runbook list."
		}
	}
	t.Agrees = t.Action.ID == rule
	return t
}
