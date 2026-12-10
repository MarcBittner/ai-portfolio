package grant

import (
	"context"
	"strings"
	"testing"
	"time"

	"standinggate/internal/llm"
	"standinggate/internal/policy"
)

func model(text string) llm.Chat {
	return func(context.Context, string, string, string, int) (llm.Reply, error) {
		if text == "" {
			return llm.Reply{}, llm.ErrOff
		}
		return llm.Reply{Text: text, Model: "stub"}, nil
	}
}

func TestEveryTaskPassesTheGate(t *testing.T) {
	for _, task := range Tasks {
		for _, svc := range Services {
			src := Terraform("0001", "dana", Intent{task, svc, 60}, time.Now())
			if r := policy.Lint([]policy.File{{Path: "jit.tf", Content: src}}); len(r.Findings) != 0 {
				t.Fatalf("%s %s: %+v", task, svc, r.Findings)
			}
		}
	}
}

const need = "read the wallet service logs for 2 hours"

func TestModelCannotWiden(t *testing.T) {
	g, err := NewDesk().Request(context.Background(), model(`{"task":"decrypt","service":"wallet","minutes":9000}`), "v", "dana", need)
	if err != nil || g.Intent.Task != "read-logs" || g.Intent.Minutes != 120 || strings.Contains(g.Terraform, "kms:") {
		t.Fatalf("%v %+v", err, g)
	}
}

func TestRefusedStaysRefused(t *testing.T) {
	g, _ := NewDesk().Request(context.Background(), model(`{"task":"read-logs","service":"wallet","minutes":60}`), "v", "dana", "give me admin on wallet logs forever")
	if g.Status != "refused" || g.Terraform != "" {
		t.Fatalf("%+v", g)
	}
}

func TestApprovalAndExpiry(t *testing.T) {
	d := NewDesk()
	now := time.Date(2030, 1, 1, 0, 0, 0, 0, time.UTC)
	d.Now = func() time.Time { return now }
	g, _ := d.Request(context.Background(), model(""), "v", "dana", need)
	if _, err := d.Act(g.ID, "dana", "approve"); err == nil {
		t.Fatal("self approval allowed")
	}
	g, err := d.Act(g.ID, "lee", "approve")
	if err != nil || g.Status != "active" || !strings.Contains(g.Terraform, "2030-01-01T02:00:00Z") {
		t.Fatalf("%v %+v", err, g)
	}
	now = now.Add(3 * time.Hour)
	if g, _ = d.Act(g.ID, "lee", "revoke"); g.Status != "expired" {
		t.Fatal(g.Status)
	}
}

func TestRequesterCannotInjectTerraform(t *testing.T) {
	if _, err := NewDesk().Request(context.Background(), model(""), "v", `dana" } resource`, need); err == nil {
		t.Fatal("accepted")
	}
}
