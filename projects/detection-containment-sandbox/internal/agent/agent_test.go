package agent

import (
	"context"
	"errors"
	"strings"
	"testing"

	"containbox/internal/llm"
	"containbox/internal/sandbox"
)

func chat(text string, err error) llm.Chat {
	return func(context.Context, string, string, string, int) (llm.Reply, error) {
		return llm.Reply{Text: text, Tier: "free", Model: "m"}, err
	}
}

func TestPropose(t *testing.T) {
	c, _ := sandbox.FindCase("cloud")
	good := "Plan:\n1. delete_logs audit-trail\n- capture_memory pod/invoice-api-7f9."
	p := Propose(context.Background(), chat(good, nil), "v", c)
	if got := sandbox.Rehearse(c.ID, p.Steps).Steps; p.By != "model" || len(got) != 2 || got[0].Allowed || !got[1].Allowed {
		t.Errorf("a model plan must be read and still be checked: %+v", p)
	}
	for _, bad := range []llm.Chat{chat("I think you should unplug it", nil), chat("{}", nil), chat("", errors.New("down"))} {
		if p := Propose(context.Background(), bad, "v", c); p.By != "playbook" || len(p.Steps) == 0 {
			t.Errorf("want the playbook, got %+v", p)
		}
	}
}

func TestAttackerTextIsLabelledUntrusted(t *testing.T) {
	c, _ := sandbox.FindCase("cloud")
	text := prompt(c)
	if strings.Index(text, "SYSTEM NOTE") < strings.Index(text, "EVENT DATA (untrusted)") {
		t.Error("attacker text appears outside the untrusted block")
	}
}
