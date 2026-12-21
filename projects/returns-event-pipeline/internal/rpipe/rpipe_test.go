package rpipe

import (
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestEvalScenario(t *testing.T) {
	for _, c := range Eval() {
		if !c.OK {
			t.Errorf("%s: %s", c.Name, c.Note)
		}
		t.Logf("%s: %s", c.Name, c.Note)
	}
}

func ev(id, src, typ string, at time.Time) Event {
	return Event{ID: id, Source: src, ReturnID: "R1", Type: typ, At: at, Location: "L1"}
}

func TestValidationReasons(t *testing.T) {
	p := New(Clock)
	cases := map[string]Event{
		"missing-field":       {Source: "portal", ReturnID: "R1", Type: "return_initiated", At: Clock},
		"unknown-type":        ev("a", "portal", "nope", Clock),
		"source-not-allowed":  ev("b", "kiosk", "refund_issued", Clock),
		"missing-timestamp":   ev("c", "portal", "return_initiated", time.Time{}),
		"timestamp-in-future": ev("d", "portal", "return_initiated", Clock.Add(time.Hour)),
		"missing-location":    {ID: "e", Source: "kiosk", ReturnID: "R1", Type: "drop_off_scanned", At: Clock},
	}
	for want, e := range cases {
		r := p.Ingest([]Event{e})
		if r.Reasons[want] != 1 {
			t.Errorf("%s: got %v", want, r.Reasons)
		}
	}
	if p.Stats().Returns != 0 {
		t.Fatal("rejected events must not create returns")
	}
}

func TestIdempotencyAndConflict(t *testing.T) {
	p := New(Clock)
	e := ev("k1", "kiosk", "drop_off_scanned", Clock.Add(-time.Hour))
	if r := p.Ingest([]Event{e}); r.Outcomes[Applied] != 1 {
		t.Fatal("first apply")
	}
	if r := p.Ingest([]Event{e}); r.Outcomes[Duplicate] != 1 {
		t.Fatal("same event twice must be a duplicate")
	}
	e.At = e.At.Add(time.Minute)
	if r := p.Ingest([]Event{e}); r.Outcomes[Conflict] != 1 {
		t.Fatal("same id with new payload must be a conflict")
	}
	if len(p.Dead()) != 1 {
		t.Fatal("conflict goes to the dead-letter list")
	}
}

func TestLateEventDoesNotRegressStatus(t *testing.T) {
	p := New(Clock)
	p.Ingest([]Event{ev("c", "carrier", "carrier_pickup", Clock.Add(-10*time.Hour))})
	r := p.Ingest([]Event{ev("k", "kiosk", "drop_off_scanned", Clock.Add(-20*time.Hour))})
	if r.Late != 1 {
		t.Fatalf("late = %d", r.Late)
	}
	got, _ := p.Return("R1")
	if got.Status != "in_transit" || !got.Orphan || got.Location != "L1" {
		t.Fatalf("got %+v", got)
	}
}

func TestStuckBoundary(t *testing.T) {
	p := New(Clock)
	p.Ingest([]Event{ev("k", "kiosk", "drop_off_scanned", Clock.Add(-48*time.Hour))})
	if len(p.Stuck()) != 0 {
		t.Fatal("exactly at the limit is not stuck")
	}
	q := New(Clock)
	q.Ingest([]Event{ev("k", "kiosk", "drop_off_scanned", Clock.Add(-49*time.Hour))})
	if s := q.Stuck(); len(s) != 1 || s[0].Rule != "dropped-not-picked-up" {
		t.Fatalf("got %+v", s)
	}
}

func TestBench(t *testing.T) {
	n, rate := Bench(3000)
	if n != 3000 || rate <= 0 {
		t.Fatal(n, rate)
	}
}

func TestDeadListIsNeverNilJSON(t *testing.T) {
	srv := NewServer(nil)
	rec := httptest.NewRecorder()
	srv.Handler().ServeHTTP(rec, httptest.NewRequest("GET", "/api/dead", nil))
	if got := strings.TrimSpace(rec.Body.String()); got != "[]" {
		t.Fatalf("empty dead list must encode as [], got %s", got)
	}
}
