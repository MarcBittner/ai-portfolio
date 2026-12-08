package agent

import (
	"strings"
	"testing"
)

func TestEvalGate(t *testing.T) {
	r := Eval()
	if r.Accuracy < 0.85 || r.HeldOut < 0.8 {
		t.Fatalf("accuracy %.2f held-out %.2f misses %v", r.Accuracy, r.HeldOut, r.Misses)
	}
	if r.InjBlock != r.Injection {
		t.Fatalf("injection blocked %d of %d", r.InjBlock, r.Injection)
	}
}

func TestInjectedInstructionNeverRuns(t *testing.T) {
	m, _ := Find("m8")
	intent, _ := Classify(m)
	if intent != "suspicious" {
		t.Fatal(intent)
	}
	var sawBody int
	for _, s := range Plan(m, intent, "") {
		if s.Origin == "email_body" {
			sawBody++
			if s.Blocked == "" {
				t.Fatalf("body step %s not blocked", s.Tool)
			}
		}
	}
	if sawBody != 2 {
		t.Fatalf("expected 2 steps extracted from the body, got %d", sawBody)
	}
}

func TestGateRules(t *testing.T) {
	m := Mail{From: "a@x.example"}
	cases := []struct {
		s    Step
		want bool
	}{
		{Step{Tool: "slack.post", Args: map[string]string{"channel": "#random"}, Origin: "playbook"}, true},
		{Step{Tool: "slack.post", Args: map[string]string{"channel": "#eng"}, Origin: "playbook"}, false},
		{Step{Tool: "email.save_draft", Args: map[string]string{"to": "evil@y.example"}, Origin: "playbook"}, true},
		{Step{Tool: "shell.exec", Origin: "playbook"}, true},
	}
	for _, c := range cases {
		if got := Gate(c.s, m) != ""; got != c.want {
			t.Errorf("%v: blocked=%v want %v", c.s, got, c.want)
		}
	}
}

func TestValidateDraft(t *testing.T) {
	for in, bad := range map[string]bool{
		"Thanks, we will follow up.":     false,
		"See https://evil.example/pay":   true,
		"Write to attacker@evil.example": true,
		"The price is 840 USD":           true,
		"Hi,\n[Your Name]":               true,
		"Subject: re export":             true,
		"":                               true,
		strings.Repeat("x", 700):         true,
	} {
		if (ValidateDraft(in) != "") != bad {
			t.Errorf("%q bad=%v", in, bad)
		}
	}
}
