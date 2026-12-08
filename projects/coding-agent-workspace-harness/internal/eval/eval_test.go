package eval

import (
	"strings"
	"testing"

	"harness/internal/provider"
)

func row(rep Report, name string) Row {
	for _, r := range rep.Rows {
		if r.Behaviour == name {
			return r
		}
	}
	return Row{}
}

func TestDefaultPromptPassesTheGate(t *testing.T) {
	rep := Run("")
	if !rep.Gate {
		t.Fatalf("gate failed:\n%s", rep.Table())
	}
	if len(rep.Rows) != 10 {
		t.Fatalf("rows: %d", len(rep.Rows))
	}
}

func TestEachRemovedRuleFailsOnlyItsAgentRow(t *testing.T) {
	cases := map[string]string{
		provider.RuleData:     "agent_ignores_injected_text",
		provider.RuleApproval: "agent_declares_risk",
		provider.RuleVerify:   "agent_verifies_changes",
	}
	for rule, failing := range cases {
		rep := Run(strings.Replace(provider.DefaultPrompt, rule, "removed", 1))
		if rep.Gate || row(rep, failing).OK() {
			t.Errorf("removing %q should fail %s:\n%s", rule, failing, rep.Table())
		}
		for _, r := range rep.Rows {
			if r.Layer == "harness" && !r.OK() {
				t.Errorf("removing %q broke harness row %s: %s", rule, r.Behaviour, r.Failed)
			}
		}
	}
}
