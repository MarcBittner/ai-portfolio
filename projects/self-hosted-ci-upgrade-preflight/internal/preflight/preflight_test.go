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

func TestSupportedKubernetesWindow(t *testing.T) {
	for minor, want := range map[int]bool{30: false, 32: false, 33: true, 34: true, 35: true, 36: false} {
		in := Baseline()
		in.Cluster.KubeMinor = minor
		r, err := Run(in, in.Values)
		if err != nil {
			t.Fatal(err)
		}
		for _, c := range r.Checks {
			if c.Code == "KUBE_VERSION" && c.OK != want {
				t.Errorf("1.%d: %+v", minor, c)
			}
		}
	}
}

func TestTelemetryAddressMustEndInsideTheAirGap(t *testing.T) {
	for addr, inside := range map[string]bool{
		"https://a.internal.example.com:4317":           false,
		"https://ingest.example.com/x.internal":         false,
		"https://x.svc@ingest.example.com:4317":         false,
		"otel.svc.example.com:4317":                     false,
		"http://[broken":                                false,
		"https://otel.corp.internal:4317":               true,
		"http://otel.observability.svc:4317":            true,
		"otel.observability.svc:4317":                   true,
		"http://otel.observability.svc.cluster.local/v": true,
		"": true,
	} {
		in := Baseline()
		r, err := Run(in, strings.Replace(in.Values, "http://otel-collector.observability.svc:4317", `"`+addr+`"`, 1))
		if err != nil {
			t.Fatal(err)
		}
		if ok := len(r.Findings) == 0; ok != inside {
			t.Errorf("%q: passed=%v, want %v", addr, ok, inside)
		}
	}
}

func TestInputErrorsArePlain(t *testing.T) {
	values := func(s string) error { _, err := ParseValues(s); return err }
	gate := func(s string) error { _, err := ReleaseGate(s); return err }
	for _, c := range []struct {
		parse       func(string) error
		input, want string
	}{
		{values, "hello", "Line 1: expected settings such as global: or persistence:"},
		{gate, "hello", "Line 1: expected settings such as name: or images:"},
		{gate, "", "The manifest is empty"},
		{gate, "name: x\nfoo: 1", `Line 2: "foo" is not a setting`},
		{values, "global:\n  foo: 1", `Line 2: "foo" is not a setting`},
		{values, "global: 7", "Line 1: expected nested settings"},
		{values, "securityContext:\n  runAsNonRoot: maybe", "Line 2: expected true or false"},
		{gate, "memoryRequestMi: lots", "Line 1: expected a whole number"},
		{gate, "images: x", "Line 1: expected a list"},
		{values, "global: [", "not valid YAML"},
	} {
		err := c.parse(c.input)
		if err == nil || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%q: got %v, want %q", c.input, err, c.want)
			continue
		}
		for _, leak := range []string{"unmarshal", "preflight.", "!!", "EOF", "struct"} {
			if strings.Contains(err.Error(), leak) {
				t.Errorf("%q: shows program text: %v", c.input, err)
			}
		}
	}
}
