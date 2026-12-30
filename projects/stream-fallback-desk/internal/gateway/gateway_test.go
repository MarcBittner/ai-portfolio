package gateway

import (
	"context"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func setup(t *testing.T) *Gateway {
	s := httptest.NewServer(Upstream())
	t.Cleanup(s.Close)
	g := New(s.URL)
	g.Idle = 300 * time.Millisecond
	return g
}

func run(g *Gateway, p string, f Fault, s Strategy) (Result, string) {
	seen := ""
	r := g.Do(context.Background(), Request{Primary: p, Fault: f, Strategy: s}, nil, func(o Out) {
		switch o.Type {
		case "delta":
			seen += o.Text
		case "reset":
			seen = ""
		}
	})
	return r, seen
}

func TestEveryProviderAndFaultRecovers(t *testing.T) {
	g := setup(t)
	for _, p := range Providers {
		for _, f := range Faults {
			for _, s := range []Strategy{Restart, Continue} {
				r, seen := run(g, p.ID, f.ID, s)
				if !r.Complete || seen != Answer || r.Text != Answer {
					t.Errorf("%s %s %s: complete=%v, caller saw %q", p.ID, f.ID, s, r.Complete, seen)
				}
				if f.ID == None && (len(r.Attempts) != 1 || r.Attempts[0].Estimated) {
					t.Errorf("%s clean run: %+v", p.ID, r.Attempts)
				}
			}
		}
	}
}

func TestBrokenStreamIsNeverCalledComplete(t *testing.T) {
	g := setup(t)
	for _, p := range Providers {
		for _, f := range []Fault{Cut, InStream, Stall} {
			r, seen := run(g, p.ID, f, FailFast)
			if r.Complete || seen == "" || !strings.HasPrefix(Answer, seen) || seen == Answer {
				t.Errorf("%s %s: complete=%v seen=%q", p.ID, f, r.Complete, seen)
			}
			if r.CostUSD <= 0 || r.WastedUSD != r.CostUSD {
				t.Errorf("%s %s: billed partial not counted as wasted: %+v", p.ID, f, r)
			}
		}
	}
}

func TestOnlyRestartWastesTheDiscardedHalf(t *testing.T) {
	g := setup(t)
	restart, _ := run(g, "north", Cut, Restart)
	cont, _ := run(g, "north", Cut, Continue)
	if restart.WastedUSD <= 0 || cont.WastedUSD != 0 || cont.CostUSD >= restart.CostUSD {
		t.Fatalf("restart %+v continue %+v", restart, cont)
	}
}

func TestBreakerStopsCallingADeadProvider(t *testing.T) {
	g := setup(t)
	q := Request{Primary: "harbor", Fault: Down, Strategy: Restart}
	off := g.Run(context.Background(), q, nil)
	on := g.Run(context.Background(), q, NewBreaker(5, time.Minute))
	if off.Calls != BurstSize || off.Answered != BurstSize {
		t.Fatalf("off %+v", off)
	}
	if on.Answered != BurstSize || on.Calls > 16 || on.Calls+on.Skipped != BurstSize {
		t.Fatalf("on %+v", on)
	}
}

func TestBreakerLetsOneProbeThroughAfterCooldown(t *testing.T) {
	now := time.Unix(0, 0)
	b := NewBreaker(2, time.Second)
	b.Now = func() time.Time { return now }
	b.Record("a", false)
	b.Record("a", false)
	if b.Allow("a") {
		t.Fatal("open circuit allowed a call")
	}
	now = now.Add(2 * time.Second)
	if !b.Allow("a") || b.Allow("a") {
		t.Fatal("want exactly one probe")
	}
}

func TestRequestValidation(t *testing.T) {
	if (Request{Primary: "north", Fault: None, Strategy: Restart}).Validate() != nil {
		t.Fatal("valid request refused")
	}
	if (Request{Primary: "x", Fault: None, Strategy: Restart}).Validate() == nil {
		t.Fatal("unknown provider accepted")
	}
}
