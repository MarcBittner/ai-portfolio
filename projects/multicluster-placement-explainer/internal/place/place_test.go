package place

import (
	"strings"
	"testing"
)

func TestEval(t *testing.T) {
	for _, c := range Eval() {
		if !c.Pass {
			t.Errorf("%s: want %q got %q", c.Name, c.Want, c.Got)
		}
	}
}

func TestEveryClusterHasAReason(t *testing.T) {
	for _, s := range Samples() {
		if err := Check(s); err != nil {
			t.Fatal(err)
		}
		d := Decide(s, Fleet())
		if len(d.Verdicts) != len(Fleet()) {
			t.Fatalf("%s: %d verdicts", s.Name, len(d.Verdicts))
		}
		for _, v := range d.Verdicts {
			if v.Why == "" {
				t.Errorf("%s/%s: no reason", s.Name, v.Cluster)
			}
		}
	}
}

func TestSurvivesLosingOneCluster(t *testing.T) {
	for _, s := range Samples() {
		if got := PerCluster(s) * (s.Clusters - 1); got < s.Replicas {
			t.Errorf("%s: %d replicas left", s.Name, got)
		}
	}
}

func TestNoChosenClusterExceedsCeiling(t *testing.T) {
	for _, s := range Samples() {
		d := Decide(s, Fleet())
		for _, c := range Fleet() {
			for _, id := range d.Chosen {
				if c.ID == id && c.CPUUsed+s.CPU*float64(d.PerCluster) > c.CPU*Ceiling {
					t.Errorf("%s overfills %s", s.Name, id)
				}
			}
		}
	}
}

func TestFixesReallyPlace(t *testing.T) {
	s := Samples()[3]
	s.Replicas = 80
	d := Decide(s, Fleet())
	if d.Placed || len(d.Fixes) == 0 {
		t.Fatalf("placed=%v fixes=%v", d.Placed, d.Fixes)
	}
	for _, f := range d.Fixes {
		if !strings.Contains(f, "then it runs on ") {
			t.Errorf("unchecked fix: %s", f)
		}
	}
}

func TestDrainReportsMoves(t *testing.T) {
	moved := 0
	for _, m := range Drain(Samples(), "eks-use1-a") {
		for _, c := range m.After {
			if c == "eks-use1-a" {
				t.Errorf("%s still on drained cluster", m.Service)
			}
		}
		if m.Moved {
			moved++
		}
	}
	if moved == 0 {
		t.Error("draining a busy cluster moved nothing")
	}
}

func TestCheckRejectsBadInput(t *testing.T) {
	s := Samples()[0]
	s.Replicas = 0
	if Check(s) == nil {
		t.Error("zero replicas accepted")
	}
	s = Samples()[0]
	s.Users = "mars"
	if Check(s) == nil {
		t.Error("unknown region accepted")
	}
}
