package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

type client struct {
	t *testing.T
	h http.Handler
}

func (c client) call(method, path, body string, want int) deskView {
	c.t.Helper()
	w := httptest.NewRecorder()
	c.h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	if w.Code != want {
		c.t.Fatalf("%s %s: %d %s", method, path, w.Code, w.Body)
	}
	var v deskView
	_ = json.Unmarshal(w.Body.Bytes(), &v)
	return v
}

func (c client) addCase(id string) deskView {
	c.t.Helper()
	body, _ := json.Marshal(map[string]string{"note": runByID(c.t, id).Note})
	return c.call("POST", "/api/runs/"+id+"/case", string(body), 200)
}

func TestFailureToReleaseAndBack(t *testing.T) {
	c := client{t, newServer(NewDesk(nil))}
	run := "/api/runs/send-again"
	c.call("POST", run+"/diagnosis", "", 409)
	c.call("POST", run+"/fixes/timeout-retry/check", "", 409)
	c.call("POST", run+"/fixes/timeout-retry/release", "", 409)
	c.addCase("send-again")
	if v := c.call("POST", run+"/diagnosis", "", 200); v.Runs[0].Diagnosis.Cause != "Backend service" {
		t.Errorf("%+v", v.Runs[0].Diagnosis)
	}
	if v := c.call("POST", run+"/fixes/timeout-pending/check", "", 200); v.Runs[0].Fixes[0].Report.Pass {
		t.Error("the quick fix passed")
	}
	c.call("POST", run+"/fixes/timeout-pending/release", "", 409)
	c.call("POST", run+"/fixes/timeout-retry/check", "", 200)
	v := c.call("POST", run+"/fixes/timeout-retry/release", "", 200)
	if v.Version != 13 || !v.Runs[0].Right || v.Passing != v.Cases {
		t.Errorf("after release: %d %v %d/%d", v.Version, v.Runs[0].Right, v.Passing, v.Cases)
	}
	v = c.call("POST", "/api/rollback", "", 200)
	if v.Version != 12 || v.Runs[0].Right || v.Passing != v.Cases-1 {
		t.Errorf("after rollback: %d %v %d/%d", v.Version, v.Runs[0].Right, v.Passing, v.Cases)
	}
	c.call("POST", "/api/rollback", "", 409)
	if v = c.call("POST", "/api/reset", "", 200); v.Cases != len(baseCases()) || v.Runs[0].Case != nil {
		t.Error("reset kept state")
	}
}

func TestAPassGoesStaleWhenTheCasesOrTheVersionChange(t *testing.T) {
	c := client{t, newServer(NewDesk(nil))}
	c.addCase("send-again")
	c.call("POST", "/api/runs/send-again/fixes/timeout-retry/check", "", 200)
	if v := c.addCase("wrong-network"); !v.Runs[0].Fixes[1].Stale {
		t.Error("a new case did not make the check stale")
	}
	c.call("POST", "/api/runs/send-again/fixes/timeout-retry/release", "", 409)
	c.call("POST", "/api/runs/send-again/fixes/timeout-retry/check", "", 200)
	c.call("POST", "/api/runs/wrong-network/fixes/named-network/check", "", 200)
	c.call("POST", "/api/runs/send-again/fixes/timeout-retry/release", "", 200)
	c.call("POST", "/api/runs/wrong-network/fixes/named-network/release", "", 409)
}

func TestGatewayFailuresNeverReachTheVisitorAsAnError(t *testing.T) {
	for name, h := range map[string]http.HandlerFunc{
		"down": func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(502) },
		"offline": func(w http.ResponseWriter, _ *http.Request) {
			_, _ = w.Write([]byte(`{"x_tier":"offline","choices":[{}]}`))
		},
		"slow": func(http.ResponseWriter, *http.Request) { time.Sleep(200 * time.Millisecond) },
	} {
		s := httptest.NewServer(h)
		c := client{t, newServer(NewDesk(Gateway{s.URL, 50 * time.Millisecond}))}
		if v := c.addCase("send-again"); v.Runs[0].Case.Source != ruleSource || v.Runs[0].Case.Dropped == "" {
			t.Errorf("%s: %+v", name, v.Runs[0].Case)
		}
		s.Close()
	}
}

func TestGatewayAnswerIsUsed(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/chat/completions" {
			w.WriteHeader(404)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"model": "m1", "choices": []any{map[string]any{"message": map[string]string{"content": goodDraft}}}})
	}))
	defer s.Close()
	c := client{t, newServer(NewDesk(Gateway{s.URL + "/", time.Second}))}
	if v := c.addCase("send-again"); v.Runs[0].Case.Source != "Language model: m1" {
		t.Errorf("%+v", v.Runs[0].Case)
	}
}

func TestBadNotesAreRefused(t *testing.T) {
	c := client{t, newServer(NewDesk(nil))}
	for _, body := range []string{"", `{"note":" "}`, `{"note":"Bad."}`, `{"note":"` + strings.Repeat("a", 601) + `"}`} {
		c.call("POST", "/api/runs/send-again/case", body, 422)
	}
	c.call("POST", "/api/runs/none/case", `{"note":"x"}`, 404)
}

func TestRefusedReleaseIsLogged(t *testing.T) {
	c := client{t, newServer(NewDesk(nil))}
	c.addCase("send-again")
	c.call("POST", "/api/runs/send-again/fixes/timeout-pending/check", "", 200)
	c.call("POST", "/api/runs/send-again/fixes/timeout-pending/release", "", 409)
	if v := c.call("GET", "/api/desk", "", 200); !strings.HasPrefix(v.Log[0].Text, "Release refused") {
		t.Errorf("log %+v", v.Log)
	}
}

func TestPagesAreCheckedForChangesAndUnknownPathsLeadHome(t *testing.T) {
	h := newServer(NewDesk(nil))
	for path, want := range map[string]int{"/": 200, "/app.js": 200, "/style.css": 200, "/nowhere": 303, "/api/nowhere": 404} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", path, nil))
		if w.Code != want || w.Header().Get("cache-control") == "" {
			t.Errorf("%s: %d, cache-control %q", path, w.Code, w.Header().Get("cache-control"))
		}
	}
}

func TestAnotherOpenFailureIsListedButDoesNotBlock(t *testing.T) {
	c := client{t, newServer(NewDesk(nil))}
	c.addCase("wrong-network")
	c.addCase("send-again")
	g := c.call("POST", "/api/runs/send-again/fixes/timeout-retry/check", "", 200).Runs[0].Fixes[1].Report
	listed := false
	for _, x := range g.Changes {
		listed = listed || x.Title == "Wrong network" && x.Change == "still wrong"
	}
	if !g.Pass || !listed {
		t.Errorf("%+v", g)
	}
}
