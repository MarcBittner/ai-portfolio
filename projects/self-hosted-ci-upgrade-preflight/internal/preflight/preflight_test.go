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

func TestUpgradePathReadsEveryPartOfTheRelease(t *testing.T) {
	for from, want := range map[string]string{
		"4.7": "", "4.7.12": "", "v4.7.3": "", "4.8.1": "", "4.6.9": "skips the required stop", "4.1": "skips the required stop",
		"3.9.2": "skips the required stop", "4.10": "newer than", "4.9.10": "newer than", "4.10.5": "newer than", "5.0": "newer than", "latest": "cannot be read", "4": "cannot be read",
	} {
		in := Baseline()
		in.From = from
		checks, _ := Preflight(in, Values{})
		if c := checks[0]; c.Code != "UPGRADE_PATH" || c.OK != (want == "") || !strings.Contains(c.Detail, want) {
			t.Errorf("from %s: want %q, got %+v", from, want, c)
		}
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

func codes(t *testing.T, values string) []string {
	t.Helper()
	r, err := Run(Baseline(), values)
	if err != nil {
		t.Fatal(err)
	}
	var out []string
	for _, f := range r.Findings {
		out = append(out, f.Code)
	}
	return out
}

func TestAirGappedImagesMustComeFromTheMirror(t *testing.T) {
	v := strings.Replace(Baseline().Values, "registry.internal/ci", "registry.public.example/ci", 1)
	if got := codes(t, v); len(got) != 1 || got[0] != "IMAGE_MIRROR" {
		t.Fatal(got)
	}
}

func TestShortNamesAndPrivateAddressesAreInsideTheAirGap(t *testing.T) {
	for _, addr := range []string{"otel-collector:4317", "http://10.20.0.5:4317", "http://[fd00::5]:4317"} {
		v := strings.Replace(Baseline().Values, "http://otel-collector.observability.svc:4317", `"`+addr+`"`, 1)
		if got := codes(t, v); len(got) != 0 {
			t.Errorf("%s: %v", addr, got)
		}
	}
}

func TestBundleCarriesWhatTheVendorCannotSee(t *testing.T) {
	b := run(t, "unexplained").Bundle
	for _, want := range []string{"Kubernetes: 1.34", "Storage classes: fast-ssd", "Free memory: 40 GiB", "Database backup age: 3 hours",
		"Images in the mirror: api:4.8", "- scheduler: CrashLoopBackOff", "- api: Running"} {
		if !strings.Contains(b, want) {
			t.Errorf("bundle lacks %q:\n%s", want, b)
		}
	}
}

func TestBundleRedactsWholeCredentialLines(t *testing.T) {
	out := Redact("# password: \"correct horse\"\n# Authorization: Bearer abc.def\n# api-key: k-123\n# \"token\": \"t-456\"\nstorageClass: fast-ssd")
	for _, s := range []string{"correct", "horse", "abc.def", "k-123", "t-456"} {
		if strings.Contains(out, s) {
			t.Errorf("%s leaked: %s", s, out)
		}
	}
	if !strings.Contains(out, "fast-ssd") {
		t.Error(out)
	}
}

func TestFailedMigrationSaysRollBackFirst(t *testing.T) {
	for _, c := range run(t, "regulated").Causes {
		if c.Code == "UPGRADE_PATH" && !strings.HasPrefix(c.Action, "Roll back to 4.5") {
			t.Fatal(c.Action)
		}
	}
}

// A volume's storage class cannot be changed by an upgrade, so the wrong-class sample has to be a first install.
func TestStorageClassSampleIsAFirstInstall(t *testing.T) {
	r := run(t, "unfamiliar")
	in, _ := Find("unfamiliar")
	if in.From != "" || r.Checks[0].Detail != "first install, so there is no upgrade path to check" {
		t.Fatalf("%q %q", in.From, r.Checks[0].Detail)
	}
}

func TestSizeLimitMessageIsASentence(t *testing.T) {
	_, err := ParseValues(strings.Repeat("#", MaxValues+1))
	if err == nil || err.Error() != "The values file is too long. The limit is 8000 bytes." {
		t.Fatal(err)
	}
}
