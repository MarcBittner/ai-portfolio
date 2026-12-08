package copilot

import (
	"context"
	"errors"
	"strings"
	"testing"

	"durablefleet/internal/engine"
	"durablefleet/internal/llm"
)

type fake struct {
	r   llm.Reply
	err error
}

func (f fake) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return f.r, f.err
}

var sum = engine.Summary{Completed: 6, Total: 6, Resumed: 2, PodsKilled: 1, ReplayedSteps: 3, DedupedCalls: 1,
	SLO: engine.SLO{BudgetUsedPct: 0}}

func TestExplainRejectsInventedNumber(t *testing.T) {
	n := Explain(context.Background(), fake{r: llm.Reply{Text: "17 workflows were lost.", Tier: "fallback"}}, sum, engine.Durable, "v")
	if n.Source != "template" || !strings.Contains(n.Note, "17") {
		t.Fatalf("%+v", n)
	}
}

func TestExplainAcceptsCheckedModelText(t *testing.T) {
	n := Explain(context.Background(), fake{r: llm.Reply{Text: "A pod died; 6 of 6 workflows completed.", Tier: "fallback", Label: "Qwen on CPU"}}, sum, engine.Durable, "v")
	if n.Source != "model:fallback" || !strings.Contains(n.Label, "Qwen on CPU") {
		t.Fatalf("%+v", n)
	}
}

func TestExplainFallsBackWhenBusyOrNil(t *testing.T) {
	if n := Explain(context.Background(), fake{err: llm.ErrBusy}, sum, engine.Durable, ""); n.Source != "template" || n.Note == "" {
		t.Fatalf("%+v", n)
	}
	if n := Explain(context.Background(), nil, sum, engine.Durable, ""); n.Source != "template" {
		t.Fatalf("%+v", n)
	}
	if n := Explain(context.Background(), fake{err: errors.New("x")}, sum, engine.Naive, ""); n.Source != "template" {
		t.Fatalf("%+v", n)
	}
}

func TestRulesGetEveryGuidedAlertRight(t *testing.T) {
	for _, a := range Alerts {
		if got := RuleChoice(a.Text); got != a.Expected {
			t.Errorf("%s: got %s want %s", a.ID, got, a.Expected)
		}
	}
}

func TestParseChoiceNeedsExactlyOne(t *testing.T) {
	if id, ok := ParseChoice("scale-control-plane"); !ok || id != "scale-control-plane" {
		t.Fatal(id)
	}
	if _, ok := ParseChoice("scale-control-plane or freeze-tenant-and-page"); ok {
		t.Fatal("two ids accepted")
	}
	if _, ok := ParseChoice("restart everything"); ok {
		t.Fatal("unknown accepted")
	}
}

func TestClassifyValidatesModelChoice(t *testing.T) {
	a := Alerts[1]
	got := Classify(context.Background(), fake{r: llm.Reply{Text: "rotate-customer-role", Tier: "fallback"}}, a.Text, "v")
	if got.Source != "model:fallback" || got.Action.ID != a.Expected || !got.Action.Approval || !got.Agrees {
		t.Fatalf("%+v", got)
	}
	bad := Classify(context.Background(), fake{r: llm.Reply{Text: "drop the database", Tier: "fallback"}}, a.Text, "v")
	if bad.Source != "rules" || bad.Action.ID != a.Expected || bad.Note == "" {
		t.Fatalf("%+v", bad)
	}
	dis := Classify(context.Background(), fake{r: llm.Reply{Text: "scale-control-plane", Tier: "fallback"}}, a.Text, "v")
	if dis.Agrees || dis.Source != "model:fallback" {
		t.Fatalf("%+v", dis)
	}
}
