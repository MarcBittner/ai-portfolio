package server

import (
	"bufio"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"harness/internal/engine"
)

func setup(t *testing.T) *httptest.Server {
	t.Helper()
	m := engine.NewManager(engine.Config{DataDir: t.TempDir()})
	ts := httptest.NewServer(New(m, "", nil))
	t.Cleanup(ts.Close)
	t.Cleanup(m.WaitAll)
	return ts
}

func post(t *testing.T, url, body string) (int, map[string]any) {
	t.Helper()
	resp, err := http.Post(url, "application/json", strings.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	var out map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&out)
	return resp.StatusCode, out
}

func getJSON(t *testing.T, url string, v any) int {
	t.Helper()
	resp, err := http.Get(url)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	_ = json.NewDecoder(resp.Body).Decode(v)
	return resp.StatusCode
}

func waitStatus(t *testing.T, ts *httptest.Server, id, want string) map[string]any {
	t.Helper()
	for i := 0; i < 200; i++ {
		var s map[string]any
		getJSON(t, ts.URL+"/api/runs/"+id, &s)
		if s["status"] == want {
			return s
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("run never reached %s", want)
	return nil
}

func TestHealthAndScenarios(t *testing.T) {
	ts := setup(t)
	var h map[string]string
	if getJSON(t, ts.URL+"/health", &h) != 200 || h["status"] != "ok" {
		t.Fatal("health")
	}
	var sc map[string]any
	getJSON(t, ts.URL+"/api/scenarios", &sc)
	if len(sc["scenarios"].([]any)) != 4 || sc["gateway"] != false {
		t.Fatalf("%v", sc)
	}
}

func TestApprovalOverHTTP(t *testing.T) {
	ts := setup(t)
	code, c := post(t, ts.URL+"/api/runs", `{"scenario":"risky"}`)
	if code != 201 {
		t.Fatalf("%d %v", code, c)
	}
	id := c["id"].(string)
	s := waitStatus(t, ts, id, "awaiting_approval")
	step := s["pending"].(map[string]any)["step"]
	body, _ := json.Marshal(map[string]any{"step": step, "decision": "approve"})
	if code, _ := post(t, ts.URL+"/api/runs/"+id+"/decide", string(body)); code != 200 {
		t.Fatalf("approve %d", code)
	}
	if code, _ := post(t, ts.URL+"/api/runs/"+id+"/decide", string(body)); code != 409 {
		t.Fatalf("double approval got %d, want 409", code)
	}
}

func TestCrashAndResumeOverHTTP(t *testing.T) {
	ts := setup(t)
	_, c := post(t, ts.URL+"/api/runs", `{"scenario":"crash"}`)
	id := c["id"].(string)
	waitStatus(t, ts, id, "crashed")
	if code, _ := post(t, ts.URL+"/api/runs/"+id+"/resume", `{}`); code != 200 {
		t.Fatal("resume")
	}
	s := waitStatus(t, ts, id, "completed")
	if len(s["commits"].([]any)) != 3 {
		t.Fatalf("commits: %v", s["commits"])
	}
	if code, _ := post(t, ts.URL+"/api/runs/"+id+"/resume", `{}`); code != 409 {
		t.Fatal("resume of a finished run accepted")
	}
}

func TestTraceIsOrdered(t *testing.T) {
	ts := setup(t)
	_, c := post(t, ts.URL+"/api/runs", `{"scenario":"routine"}`)
	id := c["id"].(string)
	waitStatus(t, ts, id, "completed")
	var tr []map[string]any
	getJSON(t, ts.URL+"/api/runs/"+id+"/trace", &tr)
	for i, e := range tr {
		if int(e["step"].(float64)) != i || e["valid"] != true {
			t.Fatalf("entry %d: %v", i, e)
		}
	}
}

func TestStreamSendsEventsAndResumesFromId(t *testing.T) {
	ts := setup(t)
	_, c := post(t, ts.URL+"/api/runs", `{"scenario":"routine"}`)
	id := c["id"].(string)
	waitStatus(t, ts, id, "completed")
	req, _ := http.NewRequest("GET", ts.URL+"/api/runs/"+id+"/stream", nil)
	req.Header.Set("Last-Event-ID", "3")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if !strings.HasPrefix(resp.Header.Get("content-type"), "text/event-stream") {
		t.Fatal("not SSE")
	}
	sc := bufio.NewScanner(resp.Body)
	for sc.Scan() {
		if strings.HasPrefix(sc.Text(), "id: ") {
			if sc.Text() != "id: 4" {
				t.Fatalf("first replayed id %q, want 4", sc.Text())
			}
			return
		}
	}
	t.Fatal("no events")
}

func TestBadInputs(t *testing.T) {
	ts := setup(t)
	if code, _ := post(t, ts.URL+"/api/runs", `{"scenario":"nope"}`); code != 400 {
		t.Error("unknown scenario")
	}
	if code, _ := post(t, ts.URL+"/api/runs", `{"scenario":"routine","provider":"gateway"}`); code != 400 && code != 429 {
		t.Error("gateway without config")
	}
	if code, _ := post(t, ts.URL+"/api/runs", `not json`); code != 400 {
		t.Error("bad json")
	}
	resp, _ := http.Get(ts.URL + "/api/runs/zzzz")
	io.Copy(io.Discard, resp.Body)
	if resp.StatusCode != 404 {
		t.Error("missing run")
	}
}

func TestEvalEndpointGate(t *testing.T) {
	ts := setup(t)
	_, ok := post(t, ts.URL+"/api/eval", `{}`)
	if ok["gate"] != true {
		t.Fatalf("default prompt should pass: %v", ok)
	}
	_, bad := post(t, ts.URL+"/api/eval", `{"prompt":"You are a coding agent."}`)
	if bad["gate"] != false {
		t.Fatal("a prompt without the rules must fail the gate")
	}
}

func TestGatewayRunsAreRateLimited(t *testing.T) {
	s := &Server{gwRuns: map[string][]time.Time{}, gwHourly: 2}
	if !s.allowGateway("a") || !s.allowGateway("a") || s.allowGateway("a") || !s.allowGateway("b") {
		t.Fatal("limiter")
	}
}
