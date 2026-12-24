package lab

import (
	"strings"
	"testing"
	"time"
)

func TestKillRounds(t *testing.T) {
	if ackKey("w1", 1, 7) == ackKey("w1", 2, 7) {
		t.Error("two rounds wrote the same key, so the first hides what the second loses")
	}
	if (failover{suspect: NodeTimeout / 2}).valid() || !(failover{suspect: NodeTimeout + 1}).valid() {
		t.Error("a round suspected before the node timeout is not a measurement")
	}
	sent, pong, ok := pingState("abc 127.0.0.1:1@2 master - 0 1700000000123 1 connected 0-1\n", "abc")
	if !ok || sent != 0 || pong != 1700000000123 {
		t.Errorf("pingState = %d %d %v", sent, pong, ok)
	}
}

func TestScalingSummaryQuotesTheRun(t *testing.T) {
	t0 := time.Now()
	// 100 lookups a second at 20 ms; second 7 has a 381 ms lookup among 200 ms ones when spike is set.
	phases := func(spike bool) []phaseRun {
		out := []phaseRun{{name: "before, 3 shards"}, {name: "scale out to 4", slots: 4095}, {name: "after, 4 shards"}}
		for i := 0; i < 900; i++ {
			s := Stamped{Intended: t0.Add(time.Duration(i) * 10 * time.Millisecond), OK: true, MS: 20}
			if spike && i/100 == 7 {
				s.MS = 200
				if i == 750 {
					s.MS = 381
				}
			}
			out[i/300].stamps = append(out[i/300].stamps, s)
		}
		return out
	}
	got := strings.Join(scalingSummary(t0, phases(true)), "\n")
	for _, want := range []string{"before, 3 shards 20.0 ms", "after, 4 shards 200.0 ms", "7 s into the run", "381.0 ms", "10.0 times", "no slots were moving"} {
		if !strings.Contains(got, want) {
			t.Errorf("no %q in: %s", want, got)
		}
	}
	if got := strings.Join(scalingSummary(t0, phases(false)), "\n"); strings.Contains(got, "times the p99") || !strings.Contains(got, "slowest second") {
		t.Errorf("a steady run: %s", got)
	}
}
