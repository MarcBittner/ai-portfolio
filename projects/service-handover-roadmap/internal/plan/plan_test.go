package plan

import "testing"

func row(t *testing.T, r Result, id string) Row {
	t.Helper()
	for _, x := range r.Rows {
		if x.ID == id {
			return x
		}
	}
	t.Fatalf("no row %s", id)
	return Row{}
}

func TestAgreedPlanHasNoChanges(t *testing.T) {
	r := Build(Agreed())
	if len(r.Changes) != 0 {
		t.Fatalf("changes: %v", r.Changes)
	}
}

func TestNeedsAreOwnedFirst(t *testing.T) {
	for _, first := range []string{"", "ranked", "reports"} {
		s := Agreed()
		s.First = first
		r := Build(s)
		for _, x := range r.Rows {
			for _, n := range x.Needs {
				if x.Owned >= 0 && (row(t, r, n).Owned < 0 || row(t, r, n).Owned > x.Owned) {
					t.Errorf("first=%q: %s owned before %s", first, x.ID, n)
				}
			}
		}
	}
}

func TestNoPlayerFacingTakeoverBelowRotation(t *testing.T) {
	r := Build(Agreed())
	for _, x := range r.Rows {
		if x.Discipline == "infra" && x.PlayersBlocked && x.Work[0] > 0 {
			t.Errorf("%s worked with 3 infra engineers", x.ID)
		}
	}
}

func TestLaunchAndSlipNeverBringMatchmakingForward(t *testing.T) {
	base := row(t, Build(Agreed()), "matchmaking").Owned
	s := Agreed()
	s.HiringSlips, s.RegionLaunch = true, true
	r := Build(s)
	if rank(row(t, r, "matchmaking").Owned) <= rank(base) {
		t.Fatalf("matchmaking %d, agreed %d", row(t, r, "matchmaking").Owned, base)
	}
	if len(r.Changes) == 0 {
		t.Fatal("expected changes")
	}
}

func TestSpareNeverNegativeAndWorkNeverExceedsTeam(t *testing.T) {
	s := Agreed()
	s.FeatureShare = 90
	for _, c := range Build(s).Capacity {
		for q, v := range c.Spare {
			if v < 0 {
				t.Errorf("%s spare %v in %d", c.Discipline, v, q)
			}
		}
	}
}

func TestPassedChecksCutWork(t *testing.T) {
	s := Agreed()
	s.Passed = map[string][]string{"login": {"rollback", "oncall"}}
	sum := func(r Row) (n float64) {
		for _, w := range r.Work {
			n += w
		}
		return
	}
	if a, b := sum(row(t, Build(Agreed()), "login")), sum(row(t, Build(s), "login")); b >= a {
		t.Fatalf("work %v then %v", a, b)
	}
}

func TestOffPeakScalingKeepsCostInsideBudget(t *testing.T) {
	s := Agreed()
	s.OffPeak = true
	last := len(Quarters) - 1
	if before, after := Build(Agreed()).CostUSD[last], Build(s).CostUSD[last]; before <= BudgetUSD || after > BudgetUSD {
		t.Fatalf("cost %d then %d", before, after)
	}
}

func TestValidate(t *testing.T) {
	for _, s := range []Scenario{
		{FeatureShare: 95, MinRotation: 4},
		{MinRotation: 1},
		{MinRotation: 4, First: "nope"},
		{MinRotation: 4, Hires: map[string]int{"art": 1}},
		{MinRotation: 4, Passed: map[string][]string{"login": {"x"}}},
	} {
		if s.Validate() == nil {
			t.Errorf("accepted %+v", s)
		}
	}
	if err := Agreed().Validate(); err != nil {
		t.Fatal(err)
	}
}
