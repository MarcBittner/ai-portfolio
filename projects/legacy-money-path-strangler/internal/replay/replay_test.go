package replay

import "testing"

func byID(t *testing.T) map[string]Result {
	m := map[string]Result{}
	for _, r := range Run() {
		m[r.ID] = r
	}
	return m
}

func TestClasses(t *testing.T) {
	want := map[string]string{
		"Q1": Rounding, "Q2": Match, "Q3": Rounding, "Q4": Match, "Q5": Stricter, "Q6": Rounding, "Q7": Stricter, "Q8": Match,
		"P1": Match, "P2": DoubleCharge, "P3": DoubleCharge, "R1": Rounding, "R2": Contract,
	}
	got := byID(t)
	for id, class := range want {
		if got[id].Class != class {
			t.Errorf("%s: %s (%s) want %s", id, got[id].Class, got[id].Detail, class)
		}
	}
}

func TestExactValues(t *testing.T) {
	g := byID(t)
	if g["Q1"].Legacy != "21.63" || g["Q1"].Modern != "21.64" {
		t.Errorf("Q1 %s %s", g["Q1"].Legacy, g["Q1"].Modern)
	}
	if g["Q3"].Legacy != "4.34" || g["Q3"].Modern != "4.35" {
		t.Errorf("Q3 %s %s", g["Q3"].Legacy, g["Q3"].Modern)
	}
	if g["R1"].Legacy != "23.42" || g["R1"].Modern != "23.43" {
		t.Errorf("R1 %s %s", g["R1"].Legacy, g["R1"].Modern)
	}
	if g["Q5"].Detail == "" || g["P2"].LegacyCharges != 2 || g["P2"].ModernCharges != 1 || g["P3"].LegacyCharges != 3 {
		t.Error("charges")
	}
}

func TestSummary(t *testing.T) {
	s := Summarize(Run())
	if s.Total != 13 || s.Extra != 3 {
		t.Errorf("%+v", s)
	}
}

func TestPayThrough(t *testing.T) {
	o := Corpus()[9].Order
	if r := PayThrough("legacy", o, 2); len(r.Charges) != 2 || len(r.Findings) != 1 || r.Findings[0].ID != "REC-1" {
		t.Errorf("legacy %+v", r)
	}
	if r := PayThrough("modern", o, 5); len(r.Charges) != 1 || len(r.Findings) != 0 {
		t.Errorf("modern %+v", r)
	}
	r := PayThrough("shadow", o, 3)
	if r.ServedBy != "legacy" || len(r.Charges) != 3 || r.ShadowDiff == "" {
		t.Errorf("shadow %+v", r)
	}
	if r := PayThrough("shadow", o, 1); r.ShadowDiff != "" || len(r.Findings) != 0 {
		t.Errorf("shadow single %+v", r)
	}
}
