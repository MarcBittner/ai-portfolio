package server

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"

	"tuningdesk/internal/tune"
)

func TestAnalyzeAnswersForTheInstanceSent(t *testing.T) {
	h := New(fstest.MapFS{})
	post := func(body string) (int, map[string]any) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("POST", "/api/analyze", strings.NewReader(body)))
		var out map[string]any
		_ = json.Unmarshal(w.Body.Bytes(), &out)
		return w.Code, out
	}
	for _, in := range []tune.Instance{tune.Fleet()[0], tune.Fleet()[3]} {
		b, _ := json.Marshal(in)
		code, out := post(string(b))
		if code != 200 || out["memory_limit_mb"] != float64(in.MemoryMB) {
			t.Fatal(code, out)
		}
	}
	if code, out := post(`{"memory_mb":1}`); code != 400 || out["field"] != "memory_mb" {
		t.Fatal(code, out)
	}
	if code, out := post(`nonsense`); code != 400 || out["field"] != "body" {
		t.Fatal(code, out)
	}
}
