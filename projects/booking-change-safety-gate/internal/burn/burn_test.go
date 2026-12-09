package burn

import "testing"

func flat(n int, ratio float64) Series {
	s := Series{Total: make([]int, n), Err: make([]int, n)}
	for i := range s.Total {
		s.Total[i] = 1000
		s.Err[i] = int(1000 * ratio)
	}
	return s
}

func TestRateAndRules(t *testing.T) {
	if got := Rate(0.001, 0.999); got < 0.99 || got > 1.01 {
		t.Fatalf("1x burn expected, got %v", got)
	}
	s := flat(4320, 0)
	for i := 4300; i < 4320; i++ {
		s.Err[i] = 150
	}
	r := Evaluate(s, 0.999, 4319)
	if r.Severity != "page" || r.Fired != "fast burn" {
		t.Fatalf("want fast-burn page, got %+v", r)
	}
}

func TestShortWindowAloneDoesNotPage(t *testing.T) {
	s := flat(4320, 0)
	for i := 4313; i < 4320; i++ {
		s.Err[i] = 50
	}
	r := Evaluate(s, 0.999, 4319)
	if r.Severity != "none" {
		t.Fatalf("a 7-minute blip must not page: %+v", r)
	}
	if !(r.Rules[0].ShortBurn >= 14.4 && r.Rules[0].LongBurn < 14.4) {
		t.Fatalf("expected short breach, long clear: %+v", r.Rules[0])
	}
}

func TestSlowBurnTickets(t *testing.T) {
	s := flat(4320, 0)
	for i := 2160; i < 4320; i++ {
		s.Err[i] = 4
	}
	r := Evaluate(s, 0.999, 4319)
	if r.Severity != "ticket" {
		t.Fatalf("want ticket, got %+v", r)
	}
	if on := Onset(s, 4319); on < 2150 || on > 2170 {
		t.Fatalf("onset %d", on)
	}
}

func TestHealthyHasNoOnset(t *testing.T) {
	if on := Onset(flat(4320, 0.0002), 4319); on != -1 {
		t.Fatalf("got %d", on)
	}
}
