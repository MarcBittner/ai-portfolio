package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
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

// largest is a log at two limits at once: 12,000 pages and almost 2,000 accounts that somebody changes.
func largest() string {
	var b strings.Builder
	b.WriteString("00:00,A,aggregate,6000000\n")
	for i := range 1990 {
		fmt.Fprintf(&b, "00:%02d,A,leaver,%d\n", i%60, i*3000+1)
	}
	return b.String()
}

func TestALongSearchStopsWithASentenceAndBlocksNobody(t *testing.T) {
	defer func(d time.Duration) { searchTime = d }(searchTime)
	searchTime = 100 * time.Millisecond
	heavy := body(t, largest(), `{"workers":24}`)
	var wg sync.WaitGroup
	for range 3 {
		wg.Go(func() {
			w, out := call(t, "POST", "/api/advice", heavy)
			if text, _ := out["error"].(string); w.Code != 503 || !strings.Contains(text, "shorter log") {
				t.Errorf("%d %.200s", w.Code, w.Body)
			}
		})
	}
	start := time.Now()
	if w, _ := call(t, "POST", "/api/replay", body(t, "09:00,A,leaver,1", `{"workers":1}`)); w.Code != 200 || time.Since(start) > 2*time.Second {
		t.Errorf("a small replay during three long searches: %d after %s", w.Code, time.Since(start))
	}
	wg.Wait()
	if d := time.Since(start); d > 10*time.Second {
		t.Errorf("the searches went on for %s", d)
	}
}

func TestALogOfOneKindAnswersWithListsNotNull(t *testing.T) {
	for _, line := range []string{"09:00,A,leaver,1", "09:00,A,aggregate,500"} {
		w, _ := call(t, "POST", "/api/replay", body(t, line, `{"workers":1}`))
		if w.Code != 200 || strings.Contains(w.Body.String(), "null") {
			t.Errorf("%s: %d %s", line, w.Code, w.Body)
		}
	}
}
