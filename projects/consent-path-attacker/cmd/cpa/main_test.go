package main_test

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"consentpath/internal/testkit"
)

func TestMain(m *testing.M) { testkit.Main(m) }

func cpa(t *testing.T, args ...string) (string, int) {
	t.Helper()
	cmd := exec.Command(filepath.Join(testkit.Bin, "cpa"), args...)
	cmd.Env = []string{}
	out, err := cmd.CombinedOutput()
	if err != nil && cmd.ProcessState == nil {
		t.Fatal(err)
	}
	return string(out), cmd.ProcessState.ExitCode()
}

func files(command string, more ...string) []string {
	return append([]string{command, "--openapi", testkit.Example("api.yaml"), "--rules", testkit.Example("rules.yaml"), "--actors", testkit.Example("actors.yaml")}, more...)
}

// Every hole is found within 45,000 calls; see internal/engine.
func TestCleanReleaseHasNoFindingsWithTenTimesTheBudget(t *testing.T) {
	const calls = 450_000
	file := filepath.Join(t.TempDir(), "evidence.json")
	out, code := cpa(t, files("run", "--target", testkit.Service(t), "--budget", "6m", "--max-calls", "450000", "--evidence", file)...)
	if code != 0 || !strings.Contains(out, "Result: nothing found in this budget") {
		t.Fatalf("exit %d\n%s", code, out)
	}
	raw, err := os.ReadFile(file)
	if err != nil {
		t.Fatal(err)
	}
	var ev struct {
		Note      string `json:"note"`
		Verdict   string `json:"verdict"`
		RulesHash string `json:"rules_hash"`
		Search    struct {
			Calls    int64 `json:"calls"`
			Findings []any `json:"findings"`
			Unproved []any `json:"seen_not_proved"`
			NoAnswer int64 `json:"calls_without_an_answer"`
			Coverage struct {
				Pairs    int      `json:"pairs"`
				Tried    int      `json:"pairs_tried"`
				Waiting  int      `json:"pairs_at_once_not_sent"`
				Complete bool     `json:"every_state_up_to_max_length_seen"`
				NoRule   []string `json:"calls_without_a_rule"`
			} `json:"coverage"`
		} `json:"search"`
	}
	if err := json.Unmarshal(raw, &ev); err != nil {
		t.Fatal(err)
	}
	c := ev.Search.Coverage
	if (ev.Search.Calls < calls && !c.Complete) || len(ev.Search.Findings) != 0 || len(ev.Search.Unproved) != 0 || ev.Search.NoAnswer != 0 {
		t.Errorf("%+v", ev.Search)
	}
	if c.Tried != c.Pairs || c.Pairs != 14*6 || c.Waiting != 0 || len(c.NoRule) != 3 {
		t.Errorf("coverage %+v", c)
	}
	if !strings.HasPrefix(ev.RulesHash, "sha256:") || strings.Contains(strings.ToLower(string(raw)), "soc 2") || !strings.Contains(ev.Note, "does not say that the release is secure") {
		t.Errorf("evidence file: %s %s", ev.Note, ev.RulesHash)
	}
}

func TestFindingsGiveExitCodeOneAndProofsThatReplay(t *testing.T) {
	dir := t.TempDir()
	target := testkit.Service(t, "wrong-customer")
	out, code := cpa(t, files("run", "--target", target, "--budget", "1m", "--max-calls", "4000", "--proofs", dir)...)
	if code != 1 || !strings.Contains(out, "Game B's server used the session of Child A") {
		t.Fatalf("exit %d\n%s", code, out)
	}
	proof := filepath.Join(dir, "one-customer", "proof.json")
	if out, code := cpa(t, files("replay", "--target", target, "--proof", proof)...); code != 1 {
		t.Errorf("replay on the broken build: exit %d\n%s", code, out)
	}
	fixed := testkit.Service(t)
	if out, code := cpa(t, files("replay", "--target", fixed, "--proof", proof)...); code != 0 {
		t.Errorf("replay on the fixed build: exit %d\n%s", code, out)
	}
	if out, code := cpa(t, files("run", "--target", fixed, "--budget", "1m", "--max-calls", "2000", "--proof", proof)...); code != 0 || !strings.Contains(out, "no longer breaks the rule: 0 of 3") {
		t.Errorf("run with the old proof on the fixed build: exit %d\n%s", code, out)
	}
}

func TestATargetThatDoesNotWorkIsNotACleanResult(t *testing.T) {
	broken := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(503) }))
	defer broken.Close()
	for _, target := range []string{broken.URL, "http://127.0.0.1:1"} {
		if out, code := cpa(t, files("run", "--target", target, "--budget", "2s")...); code != 4 && !(code == 1 && strings.Contains(out, "everyday")) || strings.Contains(out, "Result: nothing found") {
			t.Errorf("%s: exit %d\n%s", target, code, out)
		}
	}
}

func TestPublicTargetIsRefusedWithATokenToServe(t *testing.T) {
	out, code := cpa(t, files("run", "--target", "http://192.0.2.10")...)
	if code != 3 || !strings.Contains(out, "/.well-known/cpa-allow") || !strings.Contains(out, "cpa-allow-") {
		t.Errorf("exit %d\n%s", code, out)
	}
}

func TestMistakeInTheRulesFileStopsTheRunWithItsLine(t *testing.T) {
	raw, err := os.ReadFile(testkit.Example("rules.yaml"))
	if err != nil {
		t.Fatal(err)
	}
	text := strings.Replace(string(raw), "    per: code_id", "    par: code_id", 1)
	line := 1 + strings.Count(text[:strings.Index(text, "par: code_id")], "\n")
	file := filepath.Join(t.TempDir(), "rules.yaml")
	if err := os.WriteFile(file, []byte(text), 0o600); err != nil {
		t.Fatal(err)
	}
	args := files("run", "--target", "http://127.0.0.1:1")
	args[4] = file
	out, code := cpa(t, args...)
	if want := "line " + itoa(line) + ":"; code != 2 || !strings.Contains(out, want) || !strings.Contains(out, `"par"`) {
		t.Errorf("exit %d, want %q\n%s", code, want, out)
	}
}

func itoa(n int) string { b, _ := json.Marshal(n); return string(b) }

// The attacker is told the API and the rules. It must not even contain the names of the holes.
func TestTheAttackerDoesNotContainTheServiceOrItsFlags(t *testing.T) {
	list := exec.Command("go", "list", "-deps", "./cmd/cpa")
	list.Dir = testkit.Root()
	deps, err := list.Output()
	if err != nil {
		t.Fatal(err)
	}
	for _, p := range []string{"consentpath/internal/gatekeep", "consentpath/internal/releases"} {
		if strings.Contains(string(deps), p+"\n") {
			t.Errorf("cpa is built with %s", p)
		}
	}
	bin, err := os.ReadFile(filepath.Join(testkit.Bin, "cpa"))
	if err != nil {
		t.Fatal(err)
	}
	inputs := string(bin)
	for _, f := range []string{"api.yaml", "rules.yaml", "actors.yaml"} {
		raw, err := os.ReadFile(testkit.Example(f))
		if err != nil {
			t.Fatal(err)
		}
		inputs += string(raw)
	}
	for _, hole := range []string{"swapped-consent", "code-used-twice", "late-yes", "child-is-parent", "browser-says-yes", "old-news", "wrong-customer", "stale-tag"} {
		if strings.Contains(inputs, hole) {
			t.Errorf("the attacker or one of its files names the hole %s", hole)
		}
	}
}
