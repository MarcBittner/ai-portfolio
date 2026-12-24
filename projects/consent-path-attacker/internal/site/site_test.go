package site

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"consentpath/internal/engine"
	"consentpath/internal/testkit"
)

func TestMain(m *testing.M) { testkit.Main(m) }

type visitor struct {
	t    *testing.T
	base string
}

func open(t *testing.T, change func(*Config)) (visitor, *Site) {
	t.Helper()
	c := Config{
		Gatekeep: filepath.Join(testkit.Bin, "gatekeep"), CPA: filepath.Join(testkit.Bin, "cpa"),
		Files: filepath.Dir(testkit.Example("api.yaml")), Web: t.TempDir(), DatabaseURL: testkit.DatabaseURL,
		Budget: 2 * time.Second, Limit: 90 * time.Second, Pause: time.Millisecond,
	}
	if change != nil {
		change(&c)
	}
	ctx, cancel := context.WithCancel(context.Background())
	s, err := New(ctx, c)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(s.Handler())
	t.Cleanup(func() {
		srv.Close()
		cancel()
		eventually(t, "every run to end", func() bool { return len(processes(t)) == 0 && len(schemasLeft(t, s)) == 0 })
	})
	return visitor{t, srv.URL}, s
}

func (v visitor) do(method, path string, body any) (int, map[string]any) {
	v.t.Helper()
	raw, isText := body.(string)
	if !isText {
		b, _ := json.Marshal(body)
		raw = string(b)
	}
	req, _ := http.NewRequest(method, v.base+path, bytes.NewReader([]byte(raw)))
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		v.t.Fatal(err)
	}
	defer resp.Body.Close()
	out := map[string]any{}
	b, _ := io.ReadAll(resp.Body)
	_ = json.Unmarshal(b, &out)
	return resp.StatusCode, out
}

func (v visitor) start(body map[string]any) string {
	v.t.Helper()
	status, out := v.do("POST", "/api/runs", body)
	if status != 201 {
		v.t.Fatalf("%d %v", status, out)
	}
	return out["id"].(string)
}

type view struct {
	State  string `json:"state"`
	Why    string `json:"why"`
	Place  int    `json:"place"`
	Events []struct {
		Type string          `json:"type"`
		Data json.RawMessage `json:"data"`
	} `json:"events"`
}

func (v visitor) read(id string) (out view) {
	v.t.Helper()
	resp, err := http.Get(v.base + "/api/runs/" + id)
	if err != nil {
		v.t.Fatal(err)
	}
	defer resp.Body.Close()
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		v.t.Fatal(err)
	}
	return out
}

func (v visitor) wait(id string) (out view) {
	v.t.Helper()
	eventually(v.t, "run "+id, func() bool {
		out = v.read(id)
		return out.State == "done" || out.State == "failed"
	})
	return out
}

func last[T any](t *testing.T, v view, kind string) (out T) {
	t.Helper()
	for i := len(v.Events) - 1; i >= 0; i-- {
		if v.Events[i].Type == kind {
			if err := json.Unmarshal(v.Events[i].Data, &out); err != nil {
				t.Fatal(err)
			}
			return out
		}
	}
	t.Fatalf("no %q in the run (%s %s)", kind, v.State, v.Why)
	return out
}

func eventually(t *testing.T, what string, ok func() bool) {
	t.Helper()
	for end := time.Now().Add(100 * time.Second); time.Now().Before(end); time.Sleep(50 * time.Millisecond) {
		if ok() {
			return
		}
	}
	t.Fatalf("waited too long for %s", what)
}

// processes lists the running copies of the two programs of this test, by process id.
func processes(t *testing.T) map[string][]string {
	t.Helper()
	out := map[string][]string{}
	dirs, _ := filepath.Glob("/proc/[0-9]*")
	for _, d := range dirs {
		raw, err := os.ReadFile(filepath.Join(d, "cmdline"))
		if err != nil || !strings.HasPrefix(string(raw), testkit.Bin+"/") {
			continue
		}
		out[d] = strings.Split(strings.TrimSuffix(string(raw), "\x00"), "\x00")
	}
	return out
}

func schemasLeft(t *testing.T, s *Site) (names []string) {
	t.Helper()
	ctx := context.Background()
	c, err := s.db(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close(ctx)
	rows, err := c.Query(ctx, `SELECT nspname FROM pg_namespace WHERE nspname LIKE 'cpa\_run\_%'`)
	if err != nil {
		t.Fatal(err)
	}
	defer rows.Close()
	for rows.Next() {
		var n string
		if err := rows.Scan(&n); err != nil {
			t.Fatal(err)
		}
		names = append(names, n)
	}
	return names
}

func TestTwoVisitorsRunSideBySideAndTheThirdWaitsInLine(t *testing.T) {
	v, s := open(t, nil)
	attack := map[string]any{"kind": "attack", "release": "2.6"}
	one, two, three, four := v.start(attack), v.start(attack), v.start(attack), v.start(attack)
	if a, b := v.read(three), v.read(four); a.State != "waiting" || a.Place != 1 || b.State != "waiting" || b.Place != 2 {
		t.Errorf("third %+v, fourth %+v", a, b)
	}
	eventually(t, "both services", func() bool { return len(processes(t)) == 4 })
	targets, schemas := map[string]bool{}, map[string]bool{}
	for _, args := range processes(t) {
		for i, a := range args[:len(args)-1] {
			switch a {
			case "--target":
				targets[args[i+1]] = true
			case "-schema":
				schemas[args[i+1]] = true
			}
		}
	}
	if len(targets) != 2 || len(schemas) != 2 || len(schemasLeft(t, s)) != 2 {
		t.Errorf("targets %v, schemas %v", targets, schemas)
	}
	v.do("POST", "/api/reset", map[string]any{"runs": []string{four}})
	for _, id := range []string{one, two, three} {
		if r := v.wait(id); r.State != "done" {
			t.Errorf("%s: %s", r.State, r.Why)
		}
		if n := len(processes(t)); n > 4 {
			t.Errorf("%d programs at once", n)
		}
	}
	if status, _ := v.do("GET", "/api/runs/"+four, nil); status != 404 {
		t.Errorf("a forgotten run answers %d", status)
	}
	_, catalog := v.do("GET", "/api/catalog", nil)
	if clean, ok := catalog["clean"].(map[string]any); !ok || clean["false_alarms"] != 0.0 || clean["calls"].(float64) < 500 {
		t.Errorf("measured false alarms: %v", catalog["clean"])
	}
}

// On one processor two searches side by side find less, so the server runs one. A replay is a few
// calls and the reader is waiting for it, so it does not stand behind a search.
func TestWithOneSearchAtATimeAReplayDoesNotWaitForIt(t *testing.T) {
	v, _ := open(t, func(c *Config) { c.Slots, c.Budget = 1, 4*time.Second })
	found := v.start(map[string]any{"kind": "attack", "release": "planted", "plant": []string{"wrong-customer"}})
	v.wait(found)
	search := map[string]any{"kind": "attack", "release": "2.6"}
	first, second := v.start(search), v.start(search)
	replay := v.start(map[string]any{"kind": "steps", "from": found, "rule": "one-customer"})
	if a, b := v.read(first), v.read(second); a.State != "running" || b.State != "waiting" || b.Place != 1 {
		t.Errorf("searches: %+v, %+v", a, b)
	}
	if r := v.read(replay); r.State == "waiting" {
		t.Errorf("the replay waits in place %d", r.Place)
	}
	for _, id := range []string{replay, first, second} {
		if r := v.wait(id); r.State != "done" {
			t.Errorf("%s: %s", r.State, r.Why)
		}
	}
}

func TestARunIsStoppedAtItsTimeLimit(t *testing.T) {
	v, s := open(t, func(c *Config) { c.Budget, c.Limit = time.Minute, 2*time.Second })
	r := v.wait(v.start(map[string]any{"kind": "attack", "release": "2.6"}))
	if r.State != "failed" || !strings.Contains(r.Why, "stopped after 2s") {
		t.Errorf("%s %q", r.State, r.Why)
	}
	if p, left := processes(t), schemasLeft(t, s); len(p) != 0 || len(left) != 0 {
		t.Errorf("left behind: %v %v", p, left)
	}
}

// The attacker's process gets the address, the API and the rules. While it runs, nothing it is given names a hole.
func TestTheAttackerIsNotToldWhatWasPlanted(t *testing.T) {
	v, _ := open(t, nil)
	id := v.start(map[string]any{"kind": "attack", "release": "planted", "plant": []string{"wrong-customer", "browser-says-yes"}})
	checked := false
	eventually(t, "the attacker", func() bool {
		v.read(id)
		for pid, args := range processes(t) {
			if filepath.Base(args[0]) != "cpa" {
				continue
			}
			env, err := os.ReadFile(filepath.Join(pid, "environ"))
			if err != nil {
				continue
			}
			told := strings.Join(args, " ") + " " + string(env)
			if strings.Contains(told, "DATABASE_URL") {
				t.Error("the attacker can reach the database")
			}
			dirs, _ := filepath.Glob(filepath.Join(os.TempDir(), "cpa-*", "*"))
			for _, f := range dirs {
				if strings.HasPrefix(filepath.Base(filepath.Dir(f)), "cpa-test-") { // the compiled programs of a test
					continue
				}
				raw, _ := os.ReadFile(f)
				told += f + string(raw)
			}
			for _, hole := range []string{"wrong-customer", "browser-says-yes"} {
				if strings.Contains(told, hole) {
					t.Errorf("the attacker can see %s", hole)
				}
			}
			checked = true
		}
		return checked
	})
	r := v.wait(id)
	planted := last[[]Planted](t, r, "planted")
	if len(planted) != 2 || !planted[0].Found || !planted[1].Found {
		t.Errorf("planted %+v", planted)
	}
}

func TestStepsAndFixesOfAFinding(t *testing.T) {
	// Other packages load the machine at the same time, so the search gets more than the usual test budget.
	v, _ := open(t, func(c *Config) { c.Budget = 8 * time.Second })
	attack := v.start(map[string]any{"kind": "attack", "release": "planted", "plant": []string{"code-used-twice", "wrong-customer"}})
	r := v.wait(attack)
	var rules []string
	for _, e := range r.Events {
		if e.Type == "finding" {
			var f engine.Finding
			if err := json.Unmarshal(e.Data, &f); err != nil {
				t.Fatal(err)
			}
			rules = append(rules, f.Rule.ID)
		}
	}
	if !slices.Contains(rules, "one-code-one-use") || !slices.Contains(rules, "one-customer") {
		t.Fatalf("found %v", rules)
	}
	steps := v.wait(v.start(map[string]any{"kind": "steps", "from": attack, "rule": "one-customer"}))
	if got := last[map[string]any](t, steps, "verdict"); got["broke"] != true {
		t.Errorf("step by step: %v", got)
	}
	fix := func(id string) FixResult {
		return last[FixResult](t, v.wait(v.start(map[string]any{"kind": "fix", "from": attack, "rule": "one-code-one-use", "fix": id})), "fix")
	}
	if f := fix("code-used-twice.check-twice"); f.Holds || f.ProofGone || !f.EverydayOK {
		t.Errorf("the wrong fix: %+v", f)
	}
	if f := fix("code-used-twice.closed"); !f.Holds || !f.ProofGone || !f.RuleClean || !f.NothingNew || !slices.Equal(f.StillOpen, []string{"one-customer"}) {
		t.Errorf("the right fix: %+v", f)
	}
	both := last[FixResult](t, v.wait(v.start(map[string]any{"kind": "fix", "from": attack, "rule": "one-customer", "fix": "wrong-customer.closed", "fixed": []string{"code-used-twice.closed"}})), "fix")
	if !both.Holds || len(both.StillOpen) != 0 {
		t.Errorf("both fixes: %+v", both)
	}
}

func TestAVisitorCannotNameAnAddress(t *testing.T) {
	v, _ := open(t, nil)
	for _, body := range []map[string]any{
		{"kind": "attack", "release": "2.7", "target": "http://192.0.2.10"},
		{"kind": "attack", "release": "http://192.0.2.10"},
		{"kind": "attack", "release": "planted", "plant": []string{"http://192.0.2.10"}},
		{"kind": "attack", "release": "planted"},
		{"kind": "steps", "from": "http://192.0.2.10", "rule": "one-customer"},
		{"kind": "other"},
	} {
		if status, out := v.do("POST", "/api/runs", body); status != 422 {
			t.Errorf("%v: %d %v", body, status, out)
		}
	}
	asked := false
	trap := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { asked = true }))
	defer trap.Close()
	raw, err := os.ReadFile(testkit.Example("api.yaml"))
	if err != nil {
		t.Fatal(err)
	}
	status, out := v.do("POST", "/api/plan", strings.Replace(string(raw), "http://localhost:9000", trap.URL, 1))
	if status != 200 || asked || len(out["ops"].([]any)) != 14 {
		t.Errorf("plan: %d, server in the file was called: %v", status, asked)
	}
	if status, _ := v.do("POST", "/api/plan", "openapi: 3.0.0\nx: "+strings.Repeat("a", 5<<20)); status != 413 {
		t.Errorf("5 MB: %d", status)
	}
	if status, out := v.do("POST", "/api/plan", "a: ["); status != 422 {
		t.Errorf("not YAML: %d %v", status, out)
	}
	if status, _ := v.do("GET", "/health", nil); status != 200 {
		t.Errorf("health: %d", status)
	}
}
