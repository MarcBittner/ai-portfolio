package preflight

import (
	"strings"
	"testing"
)

func run(t *testing.T, id string) Report {
	t.Helper()
	in, ok := Find(id)
	if !ok {
		t.Fatal("no sample " + id)
	}
	r, err := Run(in, in.Values)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

func TestEval(t *testing.T) {
	for _, row := range Evaluate(Cases()).Rows {
		if !row.OK {
			t.Errorf("%s: want %v got %v (%s)", row.Case, row.Want, row.Got, row.Status)
		}
	}
}

func TestEvalCanFail(t *testing.T) {
	c := Cases()[1]
	c.Want = []string{"web/UPGRADE_PATH"}
	if Evaluate([]Case{c}).Pass {
		t.Fatal("a wrong answer key passed")
	}
}

func TestFailedUpgradeNamesRootsNotSymptoms(t *testing.T) {
	r := run(t, "regulated")
	got := map[string]int{}
	for _, c := range r.Causes {
		got[c.Component+"/"+c.Code] = len(c.Symptoms)
	}
	want := map[string]int{"migrator/UPGRADE_PATH": 4, "artifacts/PRIVATE_CA": 1, "otel-collector/OTLP_ENDPOINT": 0}
	for k, n := range want {
		if v, ok := got[k]; !ok || v != n {
			t.Errorf("%s: want %d symptoms, got %v", k, n, got)
		}
	}
	if len(got) != len(want) || r.Status != "blocked" {
		t.Errorf("got %v, %s", got, r.Status)
	}
}

func TestValuesFixClearsItsFindings(t *testing.T) {
	r := run(t, "regulated")
	for _, f := range r.Remain {
		if f.Set != nil {
			t.Errorf("%s still fails after its own fix", f.Code)
		}
	}
	if len(r.Applied) != 2 || len(r.Remain) != 2 {
		t.Errorf("applied %v, remaining %d", r.Applied, len(r.Remain))
	}
}

func TestUnexplainedIsNotGuessed(t *testing.T) {
	r := run(t, "unexplained")
	if len(r.Causes) != 1 || r.Causes[0].Code != "" || r.Status != "blocked" {
		t.Fatalf("%+v", r.Causes)
	}
}

func TestEditedValuesAreNotDiagnosed(t *testing.T) {
	in, _ := Find("regulated")
	r, err := Run(in, in.Values+"\n")
	if err != nil || len(r.Causes) != 0 {
		t.Fatal(err, r.Causes)
	}
}

func TestBadValues(t *testing.T) {
	for _, v := range []string{"nope: 1", "global: [", strings.Repeat("#", MaxValues+1)} {
		if _, err := Run(Baseline(), v); err == nil {
			t.Errorf("accepted %.20q", v)
		}
	}
}

func TestBundleRedactsSecrets(t *testing.T) {
	out := Redact("password: hunter2\nurl: postgres://ci:s3cret@db/ci\napiToken=abc123")
	for _, s := range []string{"hunter2", "s3cret", "abc123"} {
		if strings.Contains(out, s) {
			t.Errorf("%s leaked: %s", s, out)
		}
	}
}

func TestReleaseGate(t *testing.T) {
	bad, err := ReleaseGate(SampleService)
	if err != nil || bad.Pass {
		t.Fatal(err, bad)
	}
	failed := 0
	for _, c := range bad.Checks {
		if !c.OK {
			failed++
		}
	}
	good, err := ReleaseGate(FixedService)
	if failed != 4 || err != nil || !good.Pass {
		t.Fatal(failed, err, good)
	}
}
