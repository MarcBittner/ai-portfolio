package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"searchscale/internal/llm"
)

func TestAPI(t *testing.T) {
	h := handler(nil)
	call := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	for _, p := range []string{"/", "/health", "/api/scenarios", "/api/eval"} {
		if w := call(http.MethodGet, p, ""); w.Code != 200 {
			t.Errorf("%s: %d", p, w.Code)
		}
	}
	if w := call(http.MethodPost, "/api/run", `{"scenario":"flash-spike"}`); w.Code != 200 || !strings.Contains(w.Body.String(), `"action":"scale-up"`) || !strings.Contains(w.Body.String(), "kind: SearchCluster") {
		t.Errorf("run: %d %s", w.Code, w.Body)
	}
	if w := call(http.MethodPost, "/api/explain", `{"scenario":"flash-spike","minute":20}`); w.Code != 200 || !strings.Contains(w.Body.String(), `"source":"template"`) {
		t.Errorf("explain: %d %s", w.Code, w.Body)
	}
	if w := call(http.MethodPost, "/api/summary", `{"scenario":"disconnected-site"}`); w.Code != 200 || !strings.Contains(w.Body.String(), "raise the node cap from 4 to 11") {
		t.Errorf("summary: %d %s", w.Code, w.Body)
	}
	if w := call(http.MethodPost, "/api/run", `{"scenario":"nope"}`); w.Code != 404 {
		t.Errorf("unknown scenario: %d", w.Code)
	}
	if w := call(http.MethodPost, "/api/run", `{"scenario":"flash-spike","policy":{"min_nodes":9,"max_nodes":3}}`); w.Code != 400 {
		t.Errorf("bad policy: %d", w.Code)
	}
	if w := call(http.MethodPost, "/api/explain", `{"scenario":"flash-spike","minute":999}`); w.Code != 404 {
		t.Errorf("bad minute: %d", w.Code)
	}
}

func TestRequireSentence(t *testing.T) {
	m := llm.Answer{Text: "Latency was never over target.", Source: "model"}
	if a := requireSentence(m, "Over target in 2 of 60 minutes.", "tpl"); a.Source != "template" {
		t.Errorf("kept a reply that flipped the verdict: %+v", a)
	}
	m.Text = "Over target in 2 of 60 minutes. It saved money."
	if a := requireSentence(m, "Over target in 2 of 60 minutes.", "tpl"); a.Source != "model" {
		t.Errorf("rejected a faithful reply: %+v", a)
	}
}
