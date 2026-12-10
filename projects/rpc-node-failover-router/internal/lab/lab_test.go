package lab

import (
	"context"
	"testing"

	"rpcrouter/internal/node"
)

func TestHealthAwareBeatsRoundRobin(t *testing.T) {
	for _, f := range []node.Fault{node.SlowTail, node.Stale, node.Erroring, node.Down} {
		r, err := Run(context.Background(), f, "us-east-a", 600)
		if err != nil {
			t.Fatal(err)
		}
		b, a := r.Baseline, r.Routed
		ok := map[node.Fault]bool{
			node.SlowTail: a.P99ms < b.P99ms,
			node.Stale:    b.Stale > 100 && a.Stale == 0,
			node.Erroring: a.Failed*5 < b.Failed,
			node.Down:     a.Failed*5 < b.Failed,
		}[f]
		if !ok {
			t.Errorf("%s: round robin %+v, health aware %+v", f, b, a)
		}
	}
}

func TestEvalPasses(t *testing.T) {
	if r := Eval(context.Background()); !r.Pass {
		t.Fatalf("%+v", r.Rows)
	}
}

func TestRunRejectsUnknownInput(t *testing.T) {
	if _, err := Run(context.Background(), "nope", "eu-west-a", 10); err == nil {
		t.Fatal("accepted unknown fault")
	}
}
