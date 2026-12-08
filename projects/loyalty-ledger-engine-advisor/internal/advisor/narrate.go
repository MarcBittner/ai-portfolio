package advisor

import (
	"context"
	"errors"
	"regexp"
	"strings"

	"loyaltyledger/internal/llm"
)

const SystemFinding = "You audit a loyalty points ledger. In at most two short sentences, explain what went wrong and what the fix does. " +
	"Use only the numbers in the facts. Do not add any other number."

const SystemCapacity = "You advise on key-value storage layouts for a loyalty points ledger. In at most two short sentences, say which layout to pick and why. " +
	"Use only the numbers in the facts. Do not add any other number."

type Narration struct {
	Text   string
	Source string
	Label  string
	Note   string
}

var numRe = regexp.MustCompile(`\d[\d,]*`)

func numbers(s string) map[string]bool {
	out := map[string]bool{}
	for _, m := range numRe.FindAllString(s, -1) {
		out[strings.ReplaceAll(strings.TrimRight(m, ","), ",", "")] = true
	}
	return out
}

// UnknownNumbers lists numbers in text that do not appear in facts.
func UnknownNumbers(text, facts string) []string {
	allowed := numbers(facts)
	var bad []string
	for n := range numbers(text) {
		if !allowed[n] {
			bad = append(bad, n)
		}
	}
	return bad
}

// Narrate asks the model to explain facts. Code owns every number: a reply that
// states one that is not in the facts is dropped and the template text is used.
func Narrate(ctx context.Context, c llm.Chatter, system, facts, visitor string, maxTokens int) Narration {
	tpl := Narration{Text: facts, Source: "template", Label: "Written by rules from the computed numbers. No model was used."}
	if c == nil {
		tpl.Note = "No model gateway is configured."
		return tpl
	}
	r, err := c.Chat(ctx, system, facts, visitor, maxTokens)
	switch {
	case errors.Is(err, llm.ErrBusy):
		tpl.Note = "The shared model is busy right now; showing the rule-written text."
		return tpl
	case err != nil:
		tpl.Note = "The model gateway did not answer; showing the rule-written text."
		return tpl
	case r.Tier == "offline" || r.Text == "":
		tpl.Note = "The gateway answered on its offline tier, which cannot explain this ledger; showing the rule-written text."
		return tpl
	}
	if bad := UnknownNumbers(r.Text, facts); len(bad) > 0 {
		tpl.Note = "The model's answer stated a number that is not in the computed facts (" + strings.Join(bad, ", ") + "), so it was rejected."
		return tpl
	}
	label := "Model answer, numbers checked against the computed facts."
	if r.Label != "" {
		label = r.Label + ". Numbers checked against the computed facts."
	}
	return Narration{Text: r.Text, Source: "model:" + r.Tier, Label: label}
}
