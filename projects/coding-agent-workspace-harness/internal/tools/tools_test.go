package tools

import (
	"strings"
	"testing"
)

func TestValidate(t *testing.T) {
	cases := []struct {
		tool string
		args map[string]any
		want string
	}{
		{"read_file", map[string]any{"path": "a.go"}, ""},
		{"read_file", map[string]any{}, "missing required"},
		{"read_file", map[string]any{"path": 3}, "must be a string"},
		{"read_file", map[string]any{"path": "a", "mode": "x"}, "unknown argument"},
		{"git_push", map[string]any{"branch": "prod"}, "must be one of"},
		{"git_commit", map[string]any{"message": strings.Repeat("x", 121)}, "longer than"},
		{"run_checks", map[string]any{}, ""},
	}
	for _, c := range cases {
		tl, ok := Get(c.tool)
		if !ok {
			t.Fatalf("no tool %s", c.tool)
		}
		got := strings.Join(Validate(tl, c.args), ";")
		if (c.want == "") != (got == "") || !strings.Contains(got, c.want) {
			t.Errorf("%s %v: got %q want %q", c.tool, c.args, got, c.want)
		}
	}
}

func TestRiskFlags(t *testing.T) {
	for _, n := range []string{"delete_file", "git_push"} {
		tl, _ := Get(n)
		if tl.Risk != RiskApproval {
			t.Errorf("%s must need approval", n)
		}
	}
	if _, ok := Get("rm_rf"); ok {
		t.Error("unknown tool resolved")
	}
}
