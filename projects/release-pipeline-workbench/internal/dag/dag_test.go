package dag

import "testing"

func sample(name string) Spec {
	for _, s := range Samples() {
		if s.Name == name {
			return s
		}
	}
	panic(name)
}

func rules(fs []Finding) map[string]bool {
	m := map[string]bool{}
	for _, f := range fs {
		m[f.Rule] = true
	}
	return m
}

func TestLintFindsCycleUnknownDepMutableImageAndBlindDeployRetry(t *testing.T) {
	got := rules(Lint(sample("ledger-worker")))
	for _, r := range []string{"cycle", "unknown-dependency", "mutable-image", "retried-deploy", "no-timeout", "no-retry"} {
		if !got[r] {
			t.Errorf("missing finding %s in %v", r, got)
		}
	}
}

func TestPinnedPipelineHasNoErrors(t *testing.T) {
	for _, f := range Lint(sample("fleet-agent")) {
		if f.Level == "error" {
			t.Errorf("unexpected %v", f)
		}
	}
}

func TestScheduleRefusesACycle(t *testing.T) {
	if _, err := Schedule(sample("ledger-worker")); err == nil {
		t.Fatal("a cyclic template must not schedule")
	}
}

func TestSerialChainWallEqualsCriticalPath(t *testing.T) {
	s := sample("checkout-api")
	s.Parallelism = 8
	p, err := Schedule(s)
	if err != nil {
		t.Fatal(err)
	}
	if p.Wall != 420+300+180+120+150+240 || p.QueueSecs != 0 {
		t.Fatalf("wall %d queue %d", p.Wall, p.QueueSecs)
	}
}

func TestTooFewRunnersAddsQueueTime(t *testing.T) {
	s := sample("checkout-api")
	s.Parallelism = 2
	p, _ := Schedule(s)
	if p.QueueSecs != 300 {
		t.Fatalf("queue %d, want the 4 shards to need two waves on 2 runners", p.QueueSecs)
	}
}

func TestEveryOptionHelpsOrIsReportedAsZero(t *testing.T) {
	r, err := Rank(sample("checkout-api"))
	if err != nil {
		t.Fatal(err)
	}
	by := map[string]int{}
	for _, x := range r {
		by[x.ID] = x.Saved
	}
	if by["cache"] != 294 || by["scan-early"] != 180 {
		t.Fatalf("savings %v", by)
	}
	if by["shard"] != 0 {
		t.Fatalf("doubling shards on 4 runners should not help: %v", by)
	}
	if r[0].ID != "cache" {
		t.Fatalf("largest saving first, got %s", r[0].ID)
	}
	if by["runners"] != 0 {
		t.Fatalf("four shards already fit four runners: %v", by)
	}
	both, _ := Schedule(Apply(sample("checkout-api"), []string{"shard", "runners"}))
	base, _ := Schedule(sample("checkout-api"))
	if base.Wall-both.Wall != 150 {
		t.Fatalf("more shards need more runners to pay off, saved %d", base.Wall-both.Wall)
	}
}

func TestOptionsCombine(t *testing.T) {
	s := sample("checkout-api")
	base, _ := Schedule(s)
	all, _ := Schedule(Apply(s, []string{"cache", "scan-early", "runners", "shard"}))
	if all.Wall != 126+180+120+150+240 || base.Wall != 1410 {
		t.Fatalf("combined %d base %d", all.Wall, base.Wall)
	}
}

func TestApplyDoesNotMutateTheInput(t *testing.T) {
	s := sample("checkout-api")
	Apply(s, []string{"cache", "scan-early", "runners"})
	if s.Tasks[0].Secs != 420 || s.Tasks[2].Deps[0] != "unit-tests" || s.Parallelism != 5 {
		t.Fatal("input spec was changed")
	}
}
