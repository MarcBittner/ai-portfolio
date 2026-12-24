package shaping

import (
	"math"
	"testing"
)

func near(a, b float64) bool { return math.Abs(a-b) < 1e-9 }

// Worked out by hand: a cap of 100 with nothing held back for retests goes to the 60 worth most,
// then 40 of the next 80 (half of them), then nothing.
func TestAllocateFillsTheCapByValue(t *testing.T) {
	p, cut := Allocate([]float64{2, 9, 5}, []float64{50, 60, 80}, make([]bool, 3), 100, 0)
	if !near(p[1], 1) || !near(p[2], .5) || !near(p[0], 0) || !near(cut, 5) {
		t.Fatalf("%v cut %v", p, cut)
	}
}

// 10 of the 100 are held back: 60 + 30 of 80 first, then 10 spread over the 50 + 50 requests still dropped.
func TestAllocateKeepsARetestShare(t *testing.T) {
	p, _ := Allocate([]float64{2, 9, 5}, []float64{50, 60, 80}, make([]bool, 3), 100, .1)
	if !near(p[1], 1) || !near(p[2], .375+.1*.625) || !near(p[0], .1) {
		t.Fatalf("%v", p)
	}
	if sent := 50*p[0] + 60*p[1] + 80*p[2]; !near(sent, 100) {
		t.Fatalf("sends %v of a cap of 100", sent)
	}
}

// 8 of the 10 go to the 50 that used to be worth sending, 2 are spread over all that is still dropped: 42 + 50.
func TestRetestsGoFirstToWhatUsedToSell(t *testing.T) {
	p, _ := Allocate([]float64{2, 9, 5}, []float64{50, 60, 80}, []bool{true, false, false}, 100, .1)
	if x := 2.0 / 92; !near(p[0], .16+x*.84) || !near(p[2], .375+x*.625) {
		t.Fatalf("%v", p)
	}
}

// 100 sends at 30% are known. Forty more at 28% are normal and are added. Fifty at 0% are
// 4.3 standard errors away: the old rate is dropped.
func TestAnEstimateLetsGoWhenBidsStop(t *testing.T) {
	var e estimate
	e.learn(Count{Sent: 100, Bids: 30, Revenue: 3})
	e.learn(Count{Sent: 40, Bids: 11, Revenue: 1})
	if e.sent < 120 {
		t.Fatalf("normal evidence was not added: %+v", e.evidence)
	}
	e.learn(Count{Sent: 39})
	if e.bids == 0 {
		t.Fatal("39 sends are not enough to decide")
	}
	e.learn(Count{Sent: 11})
	if e.bids != 0 || e.sent != 50 {
		t.Fatalf("the old rate is still in: %+v", e.evidence)
	}
}

func TestAllocateSendsAllWhenTheCapIsNotReached(t *testing.T) {
	p, cut := Allocate([]float64{2, 9}, []float64{50, 60}, make([]bool, 2), 500, .1)
	if p[0] != 1 || p[1] != 1 || cut != 0 {
		t.Fatalf("%v %v", p, cut)
	}
}

func TestAllocateUnseenSegmentAboveTheCutIsLetThrough(t *testing.T) {
	p, _ := Allocate([]float64{9, 5, 1}, []float64{0, 100, 0}, make([]bool, 3), 50, 0)
	if p[0] != 1 || p[2] != 0 {
		t.Fatalf("%v", p)
	}
}

func run(incident string, retest float64) Result {
	return Replay(Params{Caps: DefaultCaps, Retest: retest, Incident: incident, Now: 60})
}

func mean(r Result, policy, from, to int) float64 {
	s := 0.0
	for _, v := range r.Policies[policy].Revenue[from:to] {
		s += v
	}
	return s / float64(to-from)
}

func TestCapsHoldInEveryMinute(t *testing.T) {
	t.Parallel()
	r := run("sdk", .02)
	for _, p := range r.Policies {
		for b, perMinute := range p.Sent {
			for m, n := range perMinute {
				if n > DefaultCaps[b]*60 {
					t.Fatalf("%s sent buyer %d %d requests in minute %d, cap %d", p.Name, b, n, m, DefaultCaps[b]*60)
				}
			}
		}
	}
}

func TestWithoutRetestsTheLearnerNeverComesBack(t *testing.T) {
	t.Parallel()
	r := run("sdk", 0)
	learner, aware := mean(r, Learner, 50, 60)/mean(r, Learner, 5, 20), mean(r, Aware, 50, 60)/mean(r, Aware, 5, 20)
	t.Logf("after the rollback: learner %.2f, signal-aware %.2f", learner, aware)
	if learner > .92 {
		t.Fatalf("learner recovered to %.2f", learner)
	}
	if aware < .95 {
		t.Fatalf("signal-aware recovered only to %.2f", aware)
	}
}

func TestSignalAwareIsBackWithinFiveMinutes(t *testing.T) {
	t.Parallel()
	r := run("sdk", 0)
	if got := mean(r, Aware, 45, 50) / mean(r, Aware, 5, 20); got < .95 {
		t.Fatalf("%.2f", got)
	}
}

func TestAPausedBuyerIsOnlyFoundAgainByRetests(t *testing.T) {
	t.Parallel()
	none, some := run("pause", 0), run("pause", .05)
	a, b := mean(none, Aware, 50, 60)/mean(none, Aware, 5, 20), mean(some, Aware, 50, 60)/mean(some, Aware, 5, 20)
	t.Logf("signal-aware after the buyer resumes: no retests %.2f, 5%% %.2f", a, b)
	if a > .93 || b < .95 {
		t.Fatalf("no retests %.2f, 5%% %.2f", a, b)
	}
}

func TestSameSymptomTwoCauses(t *testing.T) {
	t.Parallel()
	at := func(incident string, retest float64) Cause {
		r := Replay(Params{Caps: DefaultCaps, Retest: retest, Incident: incident, Now: 40})
		for _, d := range r.Buyers[0].Diagnosis {
			if d.ID == IOSNoID && d.Format == Rewarded {
				return d.Cause
			}
		}
		return ""
	}
	for _, retest := range []float64{0, .02, .1} {
		if c := at("sdk", retest); c != CauseSignal {
			t.Errorf("sdk, retest %v: %q", retest, c)
		}
	}
	if c := at("pause", 0); c != CauseBlind {
		t.Errorf("pause without retests: %q", c)
	}
	for _, retest := range []float64{.01, .05, .1} {
		if c := at("pause", retest); c != CauseDemand {
			t.Errorf("pause, retest %v: %q", retest, c)
		}
	}
	if c := at("none", .02); c != "" {
		t.Errorf("quiet hour: %q", c)
	}
}

func TestBlindSegmentIsNamed(t *testing.T) {
	t.Parallel()
	r := Replay(Params{Caps: DefaultCaps, Retest: 0, Incident: "pause", Now: 60})
	for _, d := range r.Buyers[0].Diagnosis {
		if d.ID == IOSNoID && d.Format == Rewarded && d.Cause == CauseBlind {
			return
		}
	}
	t.Fatalf("%+v", r.Buyers[0].Diagnosis)
}

func TestQuietHourRaisesNoAlarm(t *testing.T) {
	t.Parallel()
	for _, retest := range []float64{0, .02, .1} {
		for _, b := range run("none", retest).Buyers {
			if len(b.Diagnosis) > 0 {
				t.Fatalf("retest %v, %s: %+v", retest, b.Name, b.Diagnosis)
			}
		}
	}
}

func TestReplayIsTheSameEveryTime(t *testing.T) {
	t.Parallel()
	a, b := run("sdk", .02), run("sdk", .02)
	for i := range a.Policies {
		for m := range a.Policies[i].Revenue {
			if a.Policies[i].Revenue[m] != b.Policies[i].Revenue[m] {
				t.Fatal("two runs differ")
			}
		}
	}
}

// The part of the hour before the incident must not depend on what comes later.
func TestAnEarlierViewIsAPrefix(t *testing.T) {
	t.Parallel()
	a, b := Replay(Params{Caps: DefaultCaps, Incident: "sdk", Now: 40}), run("sdk", 0)
	for m, v := range a.Policies[Aware].Revenue {
		if v != b.Policies[Aware].Revenue[m] {
			t.Fatalf("minute %d changed", m)
		}
	}
}

func TestOddParamsAreMadeSafe(t *testing.T) {
	t.Parallel()
	for _, p := range []Params{{}, {Caps: [3]int{-5, 1 << 30, 0}, Retest: 7, Now: 9999, Incident: "x"}, {Retest: math.NaN(), Now: -3}} {
		r := Replay(p)
		for _, pol := range r.Policies {
			for _, v := range pol.Revenue {
				if math.IsNaN(v) || math.IsInf(v, 0) {
					t.Fatalf("%+v gives %v", p, v)
				}
			}
		}
	}
}

func TestAdvicePicksTheSmallestWorstLoss(t *testing.T) {
	// Losses against the best of each column: row 0: 0, 30 -> 30; row 1: 5, 10 -> 10; row 2: 20, 0 -> 20.
	if got := smallestWorstLoss([][]float64{{100, 70}, {95, 90}, {80, 100}}); got != 1 {
		t.Fatalf("row %d", got)
	}
}

func TestCompareAveragesTheDraws(t *testing.T) {
	a, err := Compare([][][]float64{
		{{100, 0, 0, 0, 0, 0}, {80, 90, 0, 0, 0, 0}},
		{{50, 60, 0, 0, 0, 0}, {50, 60, 0, 0, 0, 0}},
		{{9, 9, 0, 0, 0, 0}, {9, 9, 0, 0, 0, 0}},
	})
	if err != nil || a.Revenue[0][0] != 90 || a.Revenue[1][0] != 45 || a.Best != 0 {
		t.Fatalf("%v %+v", err, a)
	}
	if _, err := Compare([][][]float64{{{1}}, {}, {}}); err == nil {
		t.Fatal("a short column was accepted")
	}
}

// The story must not hang on one lucky hour of traffic.
func TestTheFindingsHoldOnOtherTraffic(t *testing.T) {
	t.Parallel()
	level := func(incident string, seed uint64, p policy) float64 {
		s := simulate(Params{Caps: DefaultCaps, Incident: incident, Now: Hour}, seed, []policy{p})[0]
		sum := func(from, to int) (v float64) {
			for _, x := range s.revenue[from:to] {
				v += x
			}
			return v / float64(to-from)
		}
		return sum(50, 60) / sum(5, 20)
	}
	for seed := uint64(1); seed <= 6; seed++ {
		learner := level("sdk", seed, policy{learns: true})
		aware := level("sdk", seed, policy{learns: true, signal: true})
		paused := level("pause", seed, policy{learns: true, signal: true})
		retested := level("pause", seed, policy{learns: true, signal: true, retest: .05})
		t.Logf("traffic %d: learner %.2f, aware %.2f, paused without retests %.2f, with %.2f", seed, learner, aware, paused, retested)
		if learner > .93 || aware < .95 || paused > .93 || retested < .93 {
			t.Errorf("traffic %d breaks the story", seed)
		}
	}
}

func TestNoFalseAlarmsOnOtherTraffic(t *testing.T) {
	t.Parallel()
	for seed := uint64(2); seed <= 9; seed++ {
		s := simulate(Params{Caps: DefaultCaps, Now: Hour}, seed, []policy{{learns: true, signal: true, retest: .01}})[0]
		for b := range buyers {
			for i := range ids {
				for f := range formats {
					for _, now := range []int{40, 60} {
						s := *s
						s.log = s.log[:now]
						if d, found := diagnose(&s, b, i, f, now); found {
							t.Errorf("traffic %d, minute %d, %s: %+v", seed, now, Buyers[b].Name, d)
						}
					}
				}
			}
		}
	}
}

func BenchmarkMinute(b *testing.B) {
	for b.Loop() {
		Replay(Params{Caps: DefaultCaps, Retest: .02, Incident: "sdk", Now: 60})
	}
	b.ReportMetric(float64(b.Elapsed().Nanoseconds())/float64(b.N)/float64(PerMinute*(warmup+60)), "ns/request")
}
