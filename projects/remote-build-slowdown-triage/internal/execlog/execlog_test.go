package execlog

import (
	"errors"
	"os"
	"strings"
	"testing"
)

func load(t *testing.T, name string) []byte {
	t.Helper()
	b, err := os.ReadFile("../../testdata/" + name)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func TestReadsALogWrittenByBazel(t *testing.T) {
	s, err := Parse(strings.NewReader(string(load(t, "real-env-change-bazel7.json"))))
	if err != nil {
		t.Fatal(err)
	}
	if len(s) != 6 {
		t.Fatalf("want 6 spawns, got %d", len(s))
	}
	var gen *Spawn
	for _, x := range s {
		if x.Label == "//:schema" {
			gen = x
		}
	}
	if gen == nil || gen.Mnemonic != "Genrule" || gen.CacheHit || gen.Exec < 1 || gen.Start.IsZero() {
		t.Fatalf("unexpected first spawn: %+v", gen)
	}
	if gen.Env["PATH"] != "/usr/bin:/bin:/opt/ci/bin" || gen.Inputs["schema.txt"] == "" || gen.HasQueue {
		t.Fatalf("env, inputs or queue wrong: %+v", gen)
	}
}

func TestCutOffLogReportsTheCompleteEntries(t *testing.T) {
	b := load(t, "real-env-change-bazel7.json")
	_, err := Parse(strings.NewReader(string(b[:len(b)-200])))
	var te *TruncatedError
	if !errors.As(err, &te) || len(te.Spawns) != 5 {
		t.Fatalf("want truncation after 5 entries, got %v", err)
	}
}

func TestAcceptsAnArrayAndRejectsOtherFiles(t *testing.T) {
	ok := `[{"mnemonic":"A","listedOutputs":["x"]},{"mnemonic":"B","listedOutputs":["y"]}]`
	if s, err := Parse(strings.NewReader(ok)); err != nil || len(s) != 2 {
		t.Fatal(s, err)
	}
	for in, want := range map[string]string{
		"":                                   "empty",
		"hello":                              "not JSON",
		`{"id":{"started":{}},"started":{}}`: "build event file",
		`{"foo":1}`:                          "not a Bazel execution log",
		"\x28\xb5\x2f\xfd....":               "compact",
		`{"mnemonic":"A","metrics":{"totalTime":"soon"}}`: "duration",
	} {
		_, err := Parse(strings.NewReader(in))
		if err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%q: want error with %q, got %v", in, want, err)
		}
	}
}

func TestACacheHitCostsOnlyItsLookup(t *testing.T) {
	in := `{"mnemonic":"A","listedOutputs":["x"],"cacheHit":true,"metrics":{"totalTime":"0.2s","queueTime":"30s","executionWallTime":"90s"}}`
	s, err := Parse(strings.NewReader(in))
	if err != nil {
		t.Fatal(err)
	}
	if s[0].Total != 0.2 || s[0].Queue != 0 || s[0].Exec != 0 {
		t.Fatalf("%+v", s[0])
	}
}

func TestDamageIsDescribedWithoutParserJargon(t *testing.T) {
	for in, want := range map[string]string{
		`{"mnemonic":5}`:                     "wrong type",
		`{"mnemonic":"A"} {"mnemonic":"B",}`: "not valid JSON",
	} {
		_, err := Parse(strings.NewReader(in))
		if err == nil || !strings.Contains(err.Error(), want) || strings.Contains(err.Error(), "Go ") || strings.Contains(err.Error(), "wire") {
			t.Errorf("%q: want %q, got %v", in, want, err)
		}
	}
}
