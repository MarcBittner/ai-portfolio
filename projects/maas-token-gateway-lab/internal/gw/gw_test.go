package gw

import (
	"context"
	"encoding/json"
	"strings"
	"testing"
	"time"
)

func TestEvalPasses(t *testing.T) {
	r := Run()
	for _, f := range r.Failures {
		t.Error(f)
	}
	if len(r.Checks) < 14 {
		t.Fatalf("only %d checks passed", len(r.Checks))
	}
}

func TestCostIsExactInteger(t *testing.T) {
	if got := Cost("chat-s", 100, 50, 20, 0); got != 100*150+50*15+20*600 {
		t.Fatal(got)
	}
	if got := Cost("reasoner-m", 0, 0, 10, 12); got != 22*4000 {
		t.Fatal(got)
	}
}

func TestRankPrefersPrefixThenLoad(t *testing.T) {
	r := DefaultRouter()
	e := r.Find("chat-s@us-east")
	e.prefixes["k"] = true
	cs, _ := r.Rank("chat-s", "k", time.Now())
	if cs[0].Endpoint != "chat-s@us-east" {
		t.Fatalf("got %s", cs[0].Endpoint)
	}
	cs, _ = r.Rank("chat-s", "none", time.Now())
	r.Find(cs[0].Endpoint).inflight = 6
	cs2, _ := r.Rank("chat-s", "none", time.Now())
	if cs2[0].Endpoint == cs[0].Endpoint {
		t.Fatal("loaded endpoint still first")
	}
}

func TestBreakerHalfOpenProbe(t *testing.T) {
	e := NewEndpoint("x", "r", "chat-s", 2)
	now := time.Now()
	for i := 0; i < breakerThreshold; i++ {
		if err := e.reserve(now); err != nil {
			t.Fatal(err)
		}
		e.release(false, now, "", time.Minute)
	}
	if e.Snapshot(now).Breaker != "open" || e.reserve(now) == nil {
		t.Fatal("breaker should be open")
	}
	later := now.Add(2 * time.Minute)
	if e.Snapshot(later).Breaker != "half-open" || e.reserve(later) != nil || e.reserve(later) == nil {
		t.Fatal("half-open admits exactly one probe")
	}
	e.release(true, later, "", time.Minute)
	if e.Snapshot(later).Breaker != "closed" {
		t.Fatal("success closes the breaker")
	}
}

func TestNoPromptContentRetained(t *testing.T) {
	s := New(nil, Timing{}, 0)
	const secret = "my-secret-card-4111-1111"
	call(s, "POST", "/v1/chat/completions", "demo-key-acme", `{"model":"chat-s","messages":[{"role":"user","content":"`+secret+`"}]}`)
	s.M.Flush()
	b, _ := json.Marshal(s.traces)
	b2, _ := json.Marshal(s.M.records)
	if strings.Contains(string(b)+string(b2), secret) {
		t.Fatal("prompt text retained in traces or records")
	}
}

func TestClientCancelMetersPartialOutput(t *testing.T) {
	s := New(nil, Timing{}, 0)
	tn := s.T["demo-key-acme"]
	n := 0
	out, ae := s.run(context.Background(), Req{Tenant: tn, Model: "chat-s", Prompt: "hello", MaxTokens: 30}, &RouteInfo{}, func(string) error {
		n++
		if n == 4 {
			return errCancel
		}
		return nil
	})
	if ae != nil || out.Trace.Event == nil || out.Trace.Event.Output != 3 {
		t.Fatalf("partial output not metered: %+v %v", out.Trace, ae)
	}
}

var errCancel = context.Canceled
