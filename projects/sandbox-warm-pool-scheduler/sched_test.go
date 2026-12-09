package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
)

func TestEvalGate(t *testing.T) {
	rep := RunEval()
	for _, c := range rep.Cases {
		if !c.Pass {
			t.Errorf("%s: %s", c.Name, c.Detail)
		}
	}
	if !rep.Gate {
		t.Fatal("gate failed")
	}
}

func TestParse(t *testing.T) {
	r, err := ParseLine("Start a browser for Acme allow pypi.org, github.com")
	if err != nil || r.Profile != "browser" || r.Tenant != "acme" || len(r.Allow) != 2 {
		t.Fatalf("got %+v %v", r, err)
	}
	r, err = ParseLine("a build runner for team-9")
	if err != nil || r.Profile != "build-runner" {
		t.Fatalf("got %+v %v", r, err)
	}
	for _, bad := range []string{"", "gpu for acme", "linux for", "linux for acme allow x", strings.Repeat("a ", 150)} {
		if _, err := ParseLine(bad); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestWarmThenCold(t *testing.T) {
	c := NewCluster()
	for i := 0; i < 3; i++ {
		if r := c.Start("linux for acme"); r.Source != "warm pool" || r.StartMs != 70 {
			t.Fatalf("start %d: %+v", i, r)
		}
	}
	r := c.Start("linux for acme")
	if r.Source != "cold boot" || r.StartMs <= 70 {
		t.Fatalf("expected cold boot, got %+v", r)
	}
	c.Advance(10000)
	if r := c.Start("linux for acme"); r.Source != "warm pool" {
		t.Fatalf("pool not refilled: %+v", r)
	}
}

func TestCapacityAccounting(t *testing.T) {
	c := NewCluster()
	r := c.Start("build for acme")
	c.Retire(r.Sandbox.ID)
	for _, h := range c.Snapshot().Hosts {
		if h.Used < 0 || h.Used > h.CPU {
			t.Fatalf("host %s used %d of %d", h.ID, h.Used, h.CPU)
		}
	}
}

func TestIsolationControlMatters(t *testing.T) {
	c := NewCluster()
	a := c.Start("linux for acme")
	b := c.Start("linux for globex")
	if p, _ := c.Probe(a.Sandbox.ID, b.Sandbox.ID); p.Allowed {
		t.Fatal("cross-tenant allowed with isolation on")
	}
	c.SetIsolation(false)
	if p, _ := c.Probe(a.Sandbox.ID, b.Sandbox.ID); !p.Allowed || !p.Leak {
		t.Fatal("removed control not visible as a leak")
	}
	if p, _ := c.Probe(a.Sandbox.ID, "169.254.169.254"); p.Allowed {
		t.Fatal("metadata reachable")
	}
	if _, e := c.Probe("nope", b.Sandbox.ID); e == "" {
		t.Fatal("unknown sandbox accepted")
	}
}

func TestFailedHostIsNeverUsedAgain(t *testing.T) {
	c := NewCluster()
	for i := 0; i < 5; i++ {
		c.Start("browser for t" + string(rune('a'+i)))
	}
	host := c.Snapshot().Running[0].Host
	rep, ok := c.FailHost(host)
	if !ok {
		t.Fatal("host not found")
	}
	if _, ok := c.FailHost(host); ok {
		t.Fatal("failed twice")
	}
	for i := 0; i < 8; i++ {
		c.Start("linux for acme")
	}
	for _, s := range c.Snapshot().Running {
		if s.Host == host {
			t.Fatalf("sandbox %s on failed host", s.ID)
		}
	}
	if len(rep.Recovered) == 0 {
		t.Fatal("nothing recovered")
	}
}

func TestConcurrentStarts(t *testing.T) {
	c := NewCluster()
	var wg sync.WaitGroup
	for i := 0; i < 40; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			c.Start("linux for t" + string(rune('a'+i%8)))
			c.Snapshot()
			if i%10 == 0 {
				c.Advance(500)
			}
		}(i)
	}
	wg.Wait()
	seen := map[string]bool{}
	for _, s := range c.Snapshot().Running {
		if seen[s.ID] {
			t.Fatalf("duplicate sandbox %s", s.ID)
		}
		seen[s.ID] = true
	}
	for _, h := range c.Snapshot().Hosts {
		if h.Used > h.CPU {
			t.Fatalf("host %s oversubscribed: %d of %d", h.ID, h.Used, h.CPU)
		}
	}
}

func TestNumbersChecker(t *testing.T) {
	if !numbersSubset("started in 70 ms on h2", "started in 70 ms on h2") {
		t.Fatal("rejected a faithful reply")
	}
	if numbersSubset("started in 12 ms", "started in 70 ms") {
		t.Fatal("accepted an invented number")
	}
}

func post(t *testing.T, h http.Handler, path string, body any) map[string]any {
	t.Helper()
	b, _ := json.Marshal(body)
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("POST", path, bytes.NewReader(b)))
	var out map[string]any
	json.Unmarshal(w.Body.Bytes(), &out)
	out["_code"] = float64(w.Code)
	return out
}

func TestHTTPFlow(t *testing.T) {
	s := newServer(&LLM{})
	h := s.routes()
	cl := post(t, h, "/api/cluster", map[string]any{})
	id, _ := cl["c"].(string)
	if id == "" {
		t.Fatalf("no cluster id: %v", cl)
	}
	st := post(t, h, "/api/start", map[string]any{"c": id, "line": "linux for acme"})
	if res, _ := st["result"].(map[string]any); res["ok"] != true || res["source"] != "warm pool" {
		t.Fatalf("start: %v", st)
	}
	if r := post(t, h, "/api/start", map[string]any{"c": "missing", "line": "linux for acme"}); r["_code"] != float64(404) {
		t.Fatalf("unknown cluster: %v", r)
	}
	if r := post(t, h, "/api/burst", map[string]any{"c": id, "n": 5, "profile": "nope"}); r["_code"] != float64(400) {
		t.Fatalf("bad profile: %v", r)
	}
	ex := post(t, h, "/api/explain", map[string]any{"c": id, "facts": "linux started in 70 ms"})
	note, _ := ex["note"].(map[string]any)
	if note["tier"] != "offline" || !strings.Contains(note["label"].(string), "no gateway") {
		t.Fatalf("explain without gateway: %v", ex)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("GET", "/health", nil))
	if w.Code != 200 {
		t.Fatalf("health %d", w.Code)
	}
}

func TestStubGateway(t *testing.T) {
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"choices":[{"message":{"content":"It started in 99 ms."}}],"x_tier":"cpu"}`))
	}))
	defer gw.Close()
	l := &LLM{Base: gw.URL, Client: gw.Client()}
	n := l.Explain("started in 70 ms", "t")
	if n.Tier != "offline" || !strings.Contains(n.Label, "rejected") {
		t.Fatalf("invented number not rejected: %+v", n)
	}
	n = l.Explain("started in 99 ms", "t")
	if n.Tier != "cpu" {
		t.Fatalf("faithful reply rejected: %+v", n)
	}
}
