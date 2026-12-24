package plan

import (
	"math/rand"
	"slices"
	"strings"
	"testing"
)

// The sample plan, worked by hand on paper:
//
//	agreements by Sep 15, 2027, needs 30 days  -> start on or after Oct 15, 2027
//	alignment list Nov 15, 2027, needs 30 days -> start on or after Dec 15, 2027
//	applications close May 14, 2027, needs 120 -> start on or after Sep 11, 2027
//	42,000 people x $95 x 60 months = $239,400,000 against $260,000,000
func sample() Answers {
	return Answers{
		"announce": "2027-02-15", "apps_open": "2027-03-01", "apps_close": "2027-05-14",
		"perf_start": "2028-01-01", "perf_end": "2032-12-31",
		"participation": "voluntary", "agreement": "participation", "agreements_due": "2027-09-15", "expected": "180", "risk": "two_sided",
		"alignment": "prospective", "alignment_list": "2027-11-15", "aligned": "42000", "cost_sharing": "no",
		"payment_route": "outside", "first_payment": "2028-02-15", "pbpm": "95.00", "ceiling": "260.00", "guarantee": "yes",
		"help_desk": "2027-03-01", "first_data": "2027-12-10",
		"comparison": "matched", "baseline": "2027-06-30",
	}
}

func signAll(a Answers) map[string]Basis {
	m := map[string]Basis{}
	for _, s := range Sections {
		m[s.ID] = BasisOf(a, s.ID)
	}
	return m
}

func with(a Answers, kv ...string) Answers {
	b := a.Clone()
	for i := 0; i < len(kv); i += 2 {
		b[kv[i]] = kv[i+1]
	}
	return b
}

func check(t *testing.T, a Answers, id string) Result {
	t.Helper()
	for _, r := range Evaluate(a) {
		if r.Check.ID == id {
			return r
		}
	}
	t.Fatalf("no check %s", id)
	return Result{}
}

func TestSampleHolds(t *testing.T) {
	for _, r := range Evaluate(sample()) {
		if r.Outcome != Pass && r.Outcome != NotNeeded {
			t.Errorf("%s: %s %s", r.Check.ID, r.Outcome, r.Detail)
		}
	}
	for _, s := range Sections {
		if got := Assess(sample(), s.ID, BasisOf(sample(), s.ID)).Status; got != Holds {
			t.Errorf("%s: %s", s.ID, got)
		}
	}
}

func TestCheckBoundaries(t *testing.T) {
	cases := []struct {
		id   string
		set  []string
		want Outcome
	}{
		{"agreements_before_start", []string{"perf_start", "2027-10-15"}, Pass},
		{"agreements_before_start", []string{"perf_start", "2027-10-14"}, Fail},
		{"agreements_before_start", []string{"agreements_due", "2027-05-13"}, Fail}, // before applications close
		{"list_before_start", []string{"perf_start", "2027-12-15"}, Pass},
		{"list_before_start", []string{"perf_start", "2027-12-14"}, Fail},
		{"list_before_start", []string{"alignment", "retrospective", "perf_start", "2027-10-01"}, NotNeeded},
		{"selection_time", []string{"perf_start", "2027-09-11"}, Pass},
		{"selection_time", []string{"perf_start", "2027-09-10"}, Fail},
		{"spend_ceiling", []string{"ceiling", "239.40"}, Pass},
		{"spend_ceiling", []string{"ceiling", "239.39"}, Fail},
		{"spend_ceiling", []string{"perf_start", "2027-12-31", "ceiling", "239.40"}, Fail}, // December 2027 adds a 61st month
		{"application_window", []string{"apps_close", "2027-04-30"}, Pass},                 // exactly 60 days
		{"application_window", []string{"apps_close", "2027-04-29"}, Fail},
		{"claims_change_lead", nil, NotNeeded},
		{"claims_change_lead", []string{"payment_route", "claims"}, Waiting},
		{"claims_change_lead", []string{"payment_route", "claims", "change_request", "2027-05-21"}, Pass}, // 270 days before Feb 15, 2028
		{"claims_change_lead", []string{"payment_route", "claims", "change_request", "2027-05-22"}, Fail},
		{"risk_guarantee", []string{"guarantee", "no"}, Fail},
		{"risk_guarantee", []string{"guarantee", "no", "risk", "upside"}, NotNeeded},
		{"first_payment_after_start", []string{"first_payment", "2027-12-31"}, Fail},
		{"data_after_list", []string{"first_data", "2027-11-14"}, Fail},
		{"baseline_before_start", []string{"baseline", "2028-01-01"}, Fail},
		{"long_enough", []string{"perf_end", "2030-11-30"}, Fail}, // 35 months
		{"long_enough", []string{"perf_end", "2030-12-31"}, Pass}, // 36 months
		{"agreement_fits", []string{"participation", "mandatory"}, Fail},
		{"agreement_fits", []string{"participation", "mandatory", "agreement", "regulation"}, Pass},
		{"notice_before_start", []string{"cost_sharing", "yes", "notice", "2027-11-02"}, Pass}, // 60 days
		{"notice_before_start", []string{"cost_sharing", "yes", "notice", "2027-11-03"}, Fail},
		{"announced_first", []string{"announce", "2027-03-02"}, Fail},
		{"announced_first", []string{"participation", "mandatory", "announce", "2027-07-05"}, Pass}, // 180 days
		{"announced_first", []string{"participation", "mandatory", "announce", "2027-07-06"}, Fail},
		{"end_after_start", []string{"perf_end", "2028-01-01"}, Fail},
		{"help_desk_ready", []string{"help_desk", "2027-03-02"}, Fail},
	}
	for _, c := range cases {
		if r := check(t, with(sample(), c.set...), c.id); r.Outcome != c.want {
			t.Errorf("%s %v: got %s (%s), want %s", c.id, c.set, r.Outcome, r.Detail, c.want)
		}
	}
}

func impactRow(i Impact, section string) SectionImpact {
	for _, s := range i.Sections {
		if s.Section.ID == section {
			return s
		}
	}
	return SectionImpact{}
}

// Moving the start to October 1, 2027 breaks two checks, withdraws two more sign-offs whose checks
// still pass, and leaves Operations alone because none of its checks read the start date.
func TestMovingTheStartDate(t *testing.T) {
	a := sample()
	i := ImpactOf(a, signAll(a), "perf_start", "2027-10-01")
	want := map[string]Status{"timeline": Confirm, "participants": Fix, "beneficiaries": Fix, "payment": Confirm, "operations": Holds, "evaluation": Confirm}
	for id, st := range want {
		if got := impactRow(i, id).After; got != st {
			t.Errorf("%s: %s, want %s", id, got, st)
		}
	}
	if impactRow(i, "operations").Reads {
		t.Error("operations does not read the start date")
	}
	if i.Closest == nil || i.Closest.Value != "2027-12-15" {
		t.Fatalf("closest safe date: %+v", i.Closest)
	}
	if len(i.Closest.Limits) != 1 || i.Closest.Limits[0].Check.ID != "list_before_start" {
		t.Errorf("limit: %+v", i.Closest.Limits)
	}
	if ok := ImpactOf(a, signAll(a), "perf_start", "2027-12-15"); len(ok.Broken) != 0 || ok.Closest != nil {
		t.Errorf("December 15 should break nothing: %+v", ok.Broken)
	}
}

func TestChangingBackRestoresTheSignOff(t *testing.T) {
	a := sample()
	signed := signAll(a)
	moved := with(a, "perf_start", "2027-12-15")
	st := Assess(moved, "payment", signed["payment"])
	if st.Status != Confirm || len(st.Moved) != 1 || st.Moved[0].Was != "2028-01-01" || st.Moved[0].Now != "2027-12-15" {
		t.Fatalf("%+v", st)
	}
	if got := Assess(with(moved, "perf_start", "2028-01-01"), "payment", signed["payment"]).Status; got != Holds {
		t.Errorf("moved back: %s", got)
	}
}

// The notice date matters only when cost sharing changes, so a sign-off made without it
// must not rest on it.
func TestBasisFollowsWhatWasRead(t *testing.T) {
	a := sample()
	if _, ok := BasisOf(a, "beneficiaries")["notice"]; ok {
		t.Error("notice was never read")
	}
	if got := Assess(with(a, "notice", "2027-01-05"), "beneficiaries", BasisOf(a, "beneficiaries")).Status; got != Holds {
		t.Errorf("unread answer withdrew the sign-off: %s", got)
	}
	if _, ok := BasisOf(with(a, "cost_sharing", "yes", "notice", "2027-10-01"), "beneficiaries")["notice"]; !ok {
		t.Error("notice is read once cost sharing changes")
	}
}

func TestBlankAnswerStopsSigning(t *testing.T) {
	st := Assess(with(sample(), "baseline", ""), "evaluation", nil)
	if st.Status != Open || st.CanSign || !strings.Contains(strings.Join(st.Blockers, " "), "Baseline data ready") {
		t.Errorf("%+v", st)
	}
	if st := Assess(Answers{}, "timeline", nil); st.CanSign || st.Status != Open {
		t.Errorf("empty plan: %+v", st)
	}
}

// For any change to any plan: a section whose basis did not move has exactly the same check results.
func TestHoldingSignOffNeverHidesADifferentResult(t *testing.T) {
	r := rand.New(rand.NewSource(178))
	pick := func(q Question) string {
		switch q.Kind {
		case Date:
			return []string{"", "2027-01-01", "2027-05-14", "2027-10-01", "2028-01-01", "2031-06-30"}[r.Intn(6)]
		case Choice:
			return q.Options[r.Intn(len(q.Options))].Value
		default:
			return []string{"", "1", "95", "40000"}[r.Intn(4)]
		}
	}
	held := 0
	for n := 0; n < 4000; n++ {
		a := Answers{}
		for _, q := range Questions {
			a[q.ID] = pick(q)
		}
		b := a.Clone()
		for k := 0; k <= r.Intn(2); k++ {
			q := Questions[r.Intn(len(Questions))]
			b[q.ID] = pick(q)
		}
		for _, s := range Sections {
			if len(MovedSince(b, BasisOf(a, s.ID))) > 0 {
				continue
			}
			held++
			before, after := Assess(a, s.ID, nil), Assess(b, s.ID, nil)
			same := slices.EqualFunc(before.Checks, after.Checks, func(x, y Result) bool { return x.Outcome == y.Outcome && x.Detail == y.Detail })
			if !same || !slices.Equal(before.Blockers, after.Blockers) {
				t.Fatalf("%s differs although its basis is unchanged\n%v\n%v", s.ID, a, b)
			}
		}
	}
	if held < 1000 {
		t.Fatalf("only %d unchanged sections, the test proves little", held)
	}
}

func TestNormalize(t *testing.T) {
	q := func(id string) Question { x, _ := FindQuestion(id); return x }
	good := [][3]string{
		{"perf_start", " 2027-10-01 ", "2027-10-01"}, {"aligned", "42,000", "42000"}, {"aligned", "007", "7"},
		{"pbpm", "$95", "95.00"}, {"ceiling", "1,000,000", "1000000.00"}, {"pbpm", "0.5", "0.50"}, {"risk", "", ""},
	}
	for _, c := range good {
		if v, err := Normalize(q(c[0]), c[1]); err != nil || v != c[2] {
			t.Errorf("%v: %q %v", c, v, err)
		}
	}
	bad := [][2]string{
		{"perf_start", "2027-02-29"}, {"perf_start", "soon"}, {"perf_start", "0001-01-01"}, {"perf_start", "2099-01-01"},
		{"aligned", "0"}, {"aligned", "-5"}, {"aligned", "1e9"}, {"aligned", "100000001"}, {"aligned", "+5"},
		{"pbpm", "1.234"}, {"pbpm", "0"}, {"pbpm", "100000.01"}, {"risk", "none"}, {"aligned", strings.Repeat("9", 5000)},
	}
	for _, c := range bad {
		if v, err := Normalize(q(c[0]), c[1]); err == nil {
			t.Errorf("%.40v accepted as %q", c, v)
		}
	}
}
