package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"

	"rateexplorer/internal/llm"
	"rateexplorer/internal/rates"
)

var set = rates.Generate(60_000, 7)

func do(t *testing.T, s *Server, method, path, body string) (int, map[string]any) {
	t.Helper()
	w := httptest.NewRecorder()
	s.Handler().ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	var out map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &out)
	return w.Code, out
}

func gateway(t *testing.T, content string) *llm.Client {
	t.Helper()
	g := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_ = json.NewEncoder(w).Encode(map[string]any{"x_tier": "fallback", "x_label": "small test model", "choices": []any{map[string]any{"message": map[string]any{"content": content}}}})
	}))
	t.Cleanup(g.Close)
	return llm.New(g.URL)
}

func newServer(c *llm.Client) *Server { return &Server{Set: set, LLM: c, Web: fstest.MapFS{}} }

func TestHealthAndCompare(t *testing.T) {
	s := newServer(nil)
	if code, out := do(t, s, "GET", "/health", ""); code != 200 || out["status"] != "ok" {
		t.Fatal(code, out)
	}
	if code, out := do(t, s, "GET", "/api/compare?code=73721&region=West", ""); code != 200 || len(out["payers"].([]any)) != len(rates.Payers) {
		t.Fatal(code, out)
	}
	if code, _ := do(t, s, "GET", "/api/compare?code=nope", ""); code != 400 {
		t.Fatal(code)
	}
	if code, _ := do(t, s, "GET", "/api/providers?code=73721", ""); code != 400 {
		t.Fatal(code)
	}
}

func TestAskFallsBackAndLabels(t *testing.T) {
	code, out := do(t, newServer(nil), "POST", "/api/ask", `{"question":"knee MRI in the West"}`)
	if code != 200 || out["reader"] != "keywords" {
		t.Fatal(code, out)
	}
	code, out = do(t, newServer(gateway(t, `{"code":"70450","region":"South"}`)), "POST", "/api/ask", `{"question":"knee MRI in the West"}`)
	if code != 200 || out["reader"] != "keywords" || !strings.Contains(out["label"].(string), "rejected") {
		t.Fatal(code, out)
	}
	if code, _ := do(t, newServer(nil), "POST", "/api/ask", `{"question":"weather today"}`); code != 422 {
		t.Fatal(code)
	}
}

func TestAskAcceptsValidModelReply(t *testing.T) {
	code, out := do(t, newServer(gateway(t, `{"code":"73721","region":"West","plan":"","payer":""}`)), "POST", "/api/ask", `{"question":"knee MRI in the West"}`)
	if code != 200 || out["reader"] != "model" {
		t.Fatal(code, out)
	}
}

func TestExplainRejectsInventedNumbers(t *testing.T) {
	code, out := do(t, newServer(gateway(t, "The median is $123456.")), "POST", "/api/explain", `{"code":"73721"}`)
	if code != 200 || out["source"] != "template" || strings.Contains(out["text"].(string), "123456") {
		t.Fatal(code, out)
	}
}

func TestProcedureKeepsAcronyms(t *testing.T) {
	if procedure("CT head") != "CT head" || procedure("Office visit") != "office visit" {
		t.Fatal(procedure("CT head"), procedure("Office visit"))
	}
}
