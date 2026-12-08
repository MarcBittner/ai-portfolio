package server

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func do(t *testing.T, s *Server, method, path, body string) (int, map[string]any) {
	t.Helper()
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	var m map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &m)
	return w.Code, m
}

func static() fstest.MapFS { return fstest.MapFS{"index.html": {Data: []byte("ok")}} }

func gateway(t *testing.T, reply string) string {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := json.Marshal(map[string]any{"choices": []map[string]any{{"message": map[string]string{"content": reply}}}, "x_tier": "fallback", "x_label": "small model"})
		_, _ = w.Write(b)
	}))
	t.Cleanup(srv.Close)
	return srv.URL
}

func TestHealthAndReplay(t *testing.T) {
	s := New("", static())
	if c, _ := do(t, s, "GET", "/health", ""); c != 200 {
		t.Fatal(c)
	}
	_, m := do(t, s, "GET", "/api/replay", "")
	if m["summary"].(map[string]any)["total"].(float64) != 13 {
		t.Errorf("%v", m["summary"])
	}
}

func TestPayRoutes(t *testing.T) {
	s := New("", static())
	_, m := do(t, s, "POST", "/api/pay", `{"mode":"legacy","sends":2}`)
	if len(m["charges"].([]any)) != 2 || len(m["findings"].([]any)) != 1 {
		t.Errorf("%v", m)
	}
	_, m = do(t, s, "POST", "/api/pay", `{"mode":"modern","sends":2}`)
	if len(m["charges"].([]any)) != 1 {
		t.Errorf("%v", m)
	}
}

func TestReviewTemplateWithoutGateway(t *testing.T) {
	s := New("", static())
	body, _ := json.Marshal(map[string]string{"code": "type B struct{ TotalAmount float64 }"})
	_, m := do(t, s, "POST", "/api/review", string(body))
	n := m["note"].(map[string]any)
	if m["result"].(map[string]any)["verdict"] != "discard" || n["source"] != "template" || !strings.Contains(n["text"].(string), "[MP-1]") {
		t.Errorf("%v", m)
	}
}

func TestReviewModelReplyGuarded(t *testing.T) {
	code := "type B struct{ TotalAmount float64 }"
	body, _ := json.Marshal(map[string]string{"code": code})
	good := New(gateway(t, "[MP-1] found, discard it."), static())
	partial := New(gateway(t, "[MP-1] found."), static())
	_, pm := do(t, partial, "POST", "/api/review", string(body))
	if pm["note"].(map[string]any)["source"] != "template" {
		t.Errorf("verdict word missing was accepted: %v", pm["note"])
	}
	_, m := do(t, good, "POST", "/api/review", string(body))
	if m["note"].(map[string]any)["source"] != "model" {
		t.Errorf("%v", m["note"])
	}
	bad := New(gateway(t, "[MP-9] found, discard it."), static())
	_, m = do(t, bad, "POST", "/api/review", string(body))
	if m["note"].(map[string]any)["source"] != "template" {
		t.Errorf("%v", m["note"])
	}
}

func TestReviewRejectsGarbageAndPlanNote(t *testing.T) {
	s := New("", static())
	if c, _ := do(t, s, "POST", "/api/review", `{"code":"func ((("}`); c != 400 {
		t.Error(c)
	}
	_, m := do(t, s, "POST", "/api/plan/note", "")
	if !bytes.Contains([]byte(m["text"].(string)), []byte("[S1]")) {
		t.Errorf("%v", m)
	}
}

func TestPlanNoteMustNameFirstAndLast(t *testing.T) {
	wrong := New(gateway(t, "[S1] goes first and [S7] goes last."), static())
	_, m := do(t, wrong, "POST", "/api/plan/note", "")
	if m["source"] != "template" {
		t.Errorf("%v", m)
	}
	right := New(gateway(t, "[S1] goes first and [S8] goes last."), static())
	_, m = do(t, right, "POST", "/api/plan/note", "")
	if m["source"] != "model" {
		t.Errorf("%v", m)
	}
}
