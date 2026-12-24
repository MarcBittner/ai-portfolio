package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
)

func call(t *testing.T, method, path, body string) (*httptest.ResponseRecorder, map[string]any) {
	t.Helper()
	w := httptest.NewRecorder()
	routes().ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	var out map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &out)
	return w, out
}

func body(t *testing.T, log, policy string) string {
	t.Helper()
	b, err := json.Marshal(log)
	if err != nil {
		t.Fatal(err)
	}
	return `{"log":` + string(b) + `,"policy":` + policy + `,"targets":{"leaver_minutes":15,"joiner_minutes":60,"job_minutes":240}}`
}

func TestTheGuidedPath(t *testing.T) {
	w, _ := call(t, "GET", "/api/sample", "")
	log := w.Body.String()
	for policy, want := range map[string][2]float64{
		`{"workers":24}`:                                  {36, 16},
		`{"workers":24,"people_first":true}`:              {0, 26},
		`{"workers":24,"people_first":true,"guard":true}`: {0, 0},
	} {
		w, out := call(t, "POST", "/api/replay", body(t, log, policy))
		if w.Code != 200 {
			t.Fatalf("%s: %d %s", policy, w.Code, w.Body)
		}
		s := out["score"].(map[string]any)
		if s["late_leavers"] != want[0] || s["undone"] != want[1] {
			t.Errorf("%s: %v", policy, s)
		}
	}
	if _, out := call(t, "POST", "/api/advice", body(t, log, `{"workers":24}`)); out["workers_needed"] != 224.0 {
		t.Errorf("advice %v", out)
	}
	if _, out := call(t, "POST", "/api/rollout", body(t, log, `{"workers":24}`)); len(out["guard_first"].([]any)) != 5 {
		t.Errorf("rollout %v", out)
	}
}

func TestWrongInputGetsASentence(t *testing.T) {
	line := "09:00,A,leaver,1"
	for name, c := range map[string]struct {
		body string
		code int
	}{
		"not json":     {"{", 400},
		"fraction":     {body(t, line, `{"workers":1.5}`), 400},
		"no workers":   {body(t, line, `{"workers":0}`), 422},
		"all reserved": {body(t, line, `{"workers":2,"reserved":2}`), 422},
		"bad limit":    {body(t, line, `{"workers":2,"tenant_cap":3}`), 422},
		"bad line":     {body(t, "x", `{"workers":2}`), 422},
		"no targets":   {`{"log":"09:00,A,leaver,1","policy":{"workers":1}}`, 422},
		"too long":     {body(t, strings.Repeat("x", 400_000), `{"workers":2}`), 413},
	} {
		w, out := call(t, "POST", "/api/replay", c.body)
		if text, _ := out["error"].(string); w.Code != c.code || text == "" {
			t.Errorf("%s: %d %s", name, w.Code, w.Body)
		}
	}
}

func TestVisitorsAtOnceGetTheirOwnAnswer(t *testing.T) {
	h := routes()
	var wg sync.WaitGroup
	for i := range 20 {
		wg.Go(func() {
			accounts := "500"
			want := 90.0
			if i%2 == 1 {
				accounts, want = "1000", 180
			}
			w := httptest.NewRecorder()
			h.ServeHTTP(w, httptest.NewRequest("POST", "/api/replay", strings.NewReader(body(t, "00:00,A,aggregate,"+accounts, `{"workers":1}`))))
			var out struct{ Jobs []struct{ Done float64 } }
			if err := json.Unmarshal(w.Body.Bytes(), &out); err != nil || out.Jobs[0].Done != want {
				t.Errorf("visitor %d: %s", i, w.Body)
			}
		})
	}
	wg.Wait()
}

func TestPages(t *testing.T) {
	for path, code := range map[string]int{"/": 200, "/app.js": 200, "/style.css": 200, "/health": 200, "/sample.csv": http.StatusNotFound, "/web": 404} {
		if w, _ := call(t, "GET", path, ""); w.Code != code {
			t.Errorf("%s: %d", path, w.Code)
		}
	}
}
