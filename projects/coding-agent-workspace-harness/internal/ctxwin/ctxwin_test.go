package ctxwin

import (
	"strings"
	"testing"
)

func items(n int) []Item {
	out := make([]Item, n)
	for i := range out {
		out[i] = Item{Step: i, Call: "read_file", Output: strings.Repeat("x", 400)}
	}
	return out
}

func TestUnderBudgetKeepsEverything(t *testing.T) {
	w := Build("sys", "task", items(3), 2000)
	if w.Compacted != 0 || strings.Contains(w.Text, "[compacted]") {
		t.Fatalf("unexpected compaction: %+v", w)
	}
}

func TestCompactsOldestFirstAndKeepsNewestTwo(t *testing.T) {
	w := Build("sys", "task", items(6), 300)
	if w.Compacted == 0 || w.Tokens > 300 {
		t.Fatalf("budget not met: %+v", w)
	}
	lines := strings.Split(w.Text, "\n")
	if !strings.Contains(lines[2], "[compacted]") {
		t.Errorf("oldest should be compacted: %q", lines[2])
	}
	last := lines[len(lines)-1]
	if strings.Contains(last, "[compacted]") || strings.Contains(lines[len(lines)-2], "[compacted]") {
		t.Error("newest two results must stay verbatim")
	}
}

func TestBlockedOutputNeverEntersContext(t *testing.T) {
	w := Build("sys", "task", []Item{{Step: 0, Call: "read_file", Output: "SECRET-PAYLOAD", Blocked: true}}, 500)
	if strings.Contains(w.Text, "SECRET-PAYLOAD") {
		t.Fatal("blocked output leaked into context")
	}
}
