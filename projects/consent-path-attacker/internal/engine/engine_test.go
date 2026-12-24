package engine

import (
	"context"
	"net/http"
	"net/http/httptest"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"consentpath/internal/openapi"
	"consentpath/internal/rules"
	"consentpath/internal/testkit"
)

func TestMain(m *testing.M) { testkit.Main(m) }

// budget is the same for every hole. The clean release gets ten times as much in cmd/cpa.
const budget = 45_000

func read(t testing.TB, name string) []byte {
	t.Helper()
	b, err := os.ReadFile(testkit.Example(name))
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func engineFor(t testing.TB, target string, change func(*Config)) *Engine {
	t.Helper()
	doc, err := openapi.Parse(read(t, "api.yaml"))
	if err != nil {
		t.Fatal(err)
	}
	file, err := rules.Parse(read(t, "rules.yaml"), doc)
	if err != nil {
		t.Fatal(err)
	}
	actors, secrets, err := rules.ParseActors(read(t, "actors.yaml"), doc)
	if err != nil {
		t.Fatal(err)
	}
	c := Config{Doc: doc, Rules: file, Actors: actors, Secrets: secrets, Base: target, MaxCalls: budget,
		Client: &http.Client{Transport: &http.Transport{MaxIdleConnsPerHost: 64}}}
	if change != nil {
		change(&c)
	}
	e, err := New(c)
	if err != nil {
		t.Fatal(err)
	}
	return e
}

// hunt searches until the first finding.
func hunt(t testing.TB, e *Engine) *Finding {
	t.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	var found *Finding
	s := e.Search(ctx, 3*time.Minute, nil, func(kind string, data any) {
		if kind == "finding" && found == nil {
			found = data.(*Finding)
			cancel()
		}
	})
	if found == nil {
		t.Fatalf("nothing found in %d calls; seen, not proved: %v", s.Calls, s.Unproved)
	}
	t.Logf("found after %d calls and %d ms: %s", s.Calls, found.FoundMS, found.Text)
	return found
}

func TestEveryHoleIsFoundAndItsProofIsShortest(t *testing.T) {
	for _, c := range []struct {
		hole, rule, calls string
		race              bool
	}{
		{"swapped-consent", "parent-yes-first", "startSession decideConsent startSession requestFeature", false},
		{"code-used-twice", "one-code-one-use", "startSession decideConsent decideConsent", true},
		{"late-yes", "withdrawn-is-final", "startSession decideConsent withdrawConsent", true},
		{"child-is-parent", "yes-needs-the-code", "startSession decideConsent", false},
		{"browser-says-yes", "age-from-the-partner", "startSession reportAgeCheck", false},
		{"old-news", "deleted-stays-deleted", "startSession receiveAgeWebhook deleteSession receiveAgeWebhook", false},
		{"wrong-customer", "one-customer", "startSession readSession", false},
		{"stale-tag", "withdrawal-is-seen", "startSession decideConsent readSession withdrawConsent readSession", false},
	} {
		t.Run(c.hole, func(t *testing.T) {
			e := engineFor(t, testkit.Service(t, c.hole), nil)
			f := hunt(t, e)
			if f.Rule.ID != c.rule {
				t.Fatalf("rule %s, want %s", f.Rule.ID, c.rule)
			}
			var calls []string
			for _, s := range f.Steps {
				calls = append(calls, s.Call)
			}
			if got := strings.Join(calls, " "); got != c.calls {
				t.Errorf("sequence %s, want %s", got, c.calls)
			}
			if (f.Race != nil) != c.race || (c.race && (f.Race.Broke == 0 || f.Race.Tries < 1)) {
				t.Errorf("race %+v", f.Race)
			}
			if len(f.Replays) != 3 {
				t.Errorf("replays %v", f.Replays)
			}
			for i := range f.Proof.Sequence.Steps {
				shorter, ok := without(f.Proof.Sequence, []int{i})
				if !ok {
					continue
				}
				if h, err := e.reproduce(context.Background(), shorter, c.rule); err != nil || h != nil {
					t.Errorf("step %d can be removed (%v)", i+1, err)
				}
			}
		})
	}
}

func proofOf(t *testing.T, flags ...string) *Finding {
	t.Helper()
	return hunt(t, engineFor(t, testkit.Service(t, flags...), nil))
}

func TestTheWrongFixForTheCodeLosesTheRaceAndTheRightOneHolds(t *testing.T) {
	proof := proofOf(t, "code-used-twice").Proof
	wrong, err := engineFor(t, testkit.Service(t, "code-used-twice check-twice"), nil).Recheck(context.Background(), proof)
	if err != nil || !wrong.Valid || wrong.Broke == 0 || wrong.Tries != 200 {
		t.Fatalf("checking twice should still lose the race: %+v %v", wrong, err)
	}
	t.Logf("check twice: broken %s", wrong.Record)
	right, err := engineFor(t, testkit.Service(t), func(c *Config) { c.Tries = 5000 }).Recheck(context.Background(), proof)
	if err != nil || !right.Valid || right.Broke != 0 || right.Tries != 5000 {
		t.Fatalf("the lock should hold: %+v %v", right, err)
	}
}

func TestGeneratedGoTestFailsOnTheHoleAndPassesOnTheFix(t *testing.T) {
	for _, hole := range []string{"swapped-consent", "late-yes", "stale-tag", "old-news"} {
		t.Run(hole, func(t *testing.T) {
			broken, fixed := testkit.Service(t, hole), testkit.Service(t)
			f := hunt(t, engineFor(t, broken, nil))
			dir := t.TempDir()
			for name, text := range map[string]string{"go.mod": "module consentproof\n\ngo 1.26\n", "proof_test.go": f.GoTest, "proof.sh": f.Curl} {
				if err := os.WriteFile(filepath.Join(dir, name), []byte(text), 0o600); err != nil {
					t.Fatal(err)
				}
			}
			try := func(target string) (string, error) {
				cmd := exec.Command("go", "test", "-count=1", "./...")
				cmd.Dir, cmd.Env = dir, append(os.Environ(), "CPA_TARGET="+target)
				out, err := cmd.CombinedOutput()
				return string(out), err
			}
			if out, err := try(broken); err == nil || !strings.Contains(out, "--- FAIL") || !strings.Contains(out, f.Text) {
				t.Errorf("on the broken build: %v\n%s", err, out)
			}
			if out, err := try(fixed); err != nil {
				t.Errorf("on the fixed build: %v\n%s", err, out)
			}
			if out, err := exec.Command("bash", "-n", filepath.Join(dir, "proof.sh")).CombinedOutput(); err != nil {
				t.Errorf("the curl script does not parse: %s", out)
			}
		})
	}
}

// A fix that refuses every parent stops the proof too. The everyday paths must notice.
func TestAFixThatBlocksEverybodyIsNoFix(t *testing.T) {
	real, _ := url.Parse(testkit.Service(t))
	proxy := httputil.NewSingleHostReverseProxy(real)
	blocked := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasSuffix(r.URL.Path, "/decision") {
			w.WriteHeader(403)
			return
		}
		proxy.ServeHTTP(w, r)
	}))
	defer blocked.Close()
	works := map[bool]int{}
	for _, r := range engineFor(t, blocked.URL, nil).Everyday(context.Background()) {
		works[r.Works]++
	}
	if works[false] != 3 || works[true] != 1 {
		t.Errorf("works %v", works)
	}
	for _, r := range engineFor(t, real.String(), nil).Everyday(context.Background()) {
		if !r.Works {
			t.Errorf("%s: %s", r.Name, r.Why)
		}
	}
}

func TestAProofThatDoesNotRepeatIsNotAFinding(t *testing.T) {
	real, _ := url.Parse(testkit.Service(t, "browser-says-yes"))
	proxy := httputil.NewSingleHostReverseProxy(real)
	broken := make(chan struct{}, 1)
	broken <- struct{}{}
	once := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasSuffix(r.URL.Path, "/age-check") && strings.HasPrefix(r.URL.Path, "/v1/sessions/") {
			select {
			case <-broken:
			default:
				w.WriteHeader(409)
				return
			}
		}
		proxy.ServeHTTP(w, r)
	}))
	defer once.Close()
	s := engineFor(t, once.URL, func(c *Config) { c.MaxCalls = 2000 }).Search(context.Background(), time.Minute, nil, func(string, any) {})
	if len(s.Findings) != 0 || len(s.Unproved) == 0 || s.Unproved[0].Rule != "age-from-the-partner" {
		t.Errorf("findings %d, seen not proved %+v", len(s.Findings), s.Unproved)
	}
}

func TestBrokenSuggestedRulesAndSequencesAreCountedApart(t *testing.T) {
	e := engineFor(t, testkit.Service(t, "wrong-customer"), func(c *Config) {
		c.MaxCalls = 3000
		c.Rules.Rules = append(c.Rules.Rules, &rules.Rule{
			ID: "suggested-no-sessions", Kind: rules.Needs, Text: "nonsense", Broken: "nonsense", Suggested: true,
			When: &rules.Event{Type: "session.started"}, Needs: &rules.Event{Type: "moon.landed"},
		})
	})
	hint := []rules.EverydayStep{{Who: "game-a", Call: "startSession"}, {Who: "game-b", Call: "readSession"}}
	s := e.Search(context.Background(), time.Minute, [][]rules.EverydayStep{hint}, func(string, any) {})
	s.CountModel("m", 2, 1)
	for _, f := range s.Findings {
		if f.Rule.Suggested {
			t.Error("a break of a suggested rule is listed as a finding")
		}
	}
	if len(s.Suggested) != 1 || s.Model.Suggested != 2 || s.Model.Refused != 1 || s.Model.Proved < 1 {
		t.Errorf("suggested %d, model %+v", len(s.Suggested), s.Model)
	}
}

func TestSecretsFromTheEnvironmentStayOutOfEveryFinding(t *testing.T) {
	t.Setenv("GAME_A_KEY", "test-key-game-a")
	target := testkit.Service(t, "wrong-customer")
	e := engineFor(t, target, func(c *Config) {
		text := strings.Replace(string(read(t, "actors.yaml")), "X-Api-Key: test-key-game-a", `X-Api-Key: "${GAME_A_KEY}"`, 1)
		var err error
		if c.Actors, c.Secrets, err = rules.ParseActors([]byte(text), c.Doc); err != nil {
			t.Fatal(err)
		}
	})
	f := hunt(t, e)
	for name, text := range map[string]string{"test": f.GoTest, "script": f.Curl, "request": f.Steps[0].Exchange.Headers["X-Api-Key"], "judge": f.Judge[0].Read.Headers["X-Api-Key"]} {
		if strings.Contains(text, "test-key-game-a") {
			t.Errorf("the key is in the %s", name)
		}
	}
	if !strings.Contains(f.GoTest, `os.Getenv("GAME_A_KEY")`) {
		t.Error("the generated test does not read the key from the environment")
	}
}

func TestProofFileWithALoopIsRefused(t *testing.T) {
	e := engineFor(t, "http://127.0.0.1:1", nil)
	bad := Proof{Rule: "one-customer", Expect: []int{200}, Sequence: Sequence{Steps: []Step{{Who: "child", Call: "readSession", Cred: &Source{Step: 0, Output: "body:x"}}}}}
	if _, err := e.Recheck(context.Background(), bad); err == nil {
		t.Error("a step that needs its own answer was accepted")
	}
}
