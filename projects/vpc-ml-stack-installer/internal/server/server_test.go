package server

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"

	"vpcstack/internal/stack"
)

func TestGuidedPath(t *testing.T) {
	s := New("", fstest.MapFS{})
	post := func(path, body string, want int) map[string]any {
		t.Helper()
		w := httptest.NewRecorder()
		s.ServeHTTP(w, httptest.NewRequest("POST", path, strings.NewReader(body)))
		if w.Code != want {
			t.Fatalf("%s: %d %s", path, w.Code, w.Body)
		}
		out := map[string]any{}
		_ = json.Unmarshal(w.Body.Bytes(), &out)
		return out
	}
	raw, _ := json.Marshal(stack.Samples[0].Account)
	first := post("/api/check", string(raw), 200)
	if first["failed"].(float64) != 7 || first["left_after_fixes"].(float64) != 0 {
		t.Fatalf("check: %v", first)
	}
	fixed, _ := json.Marshal(first["fixed"])
	hash := post("/api/check", string(fixed), 200)["hash"].(string)
	post("/api/install", `{"account":`+string(raw)+`,"approver":"sam","hash":"x"}`, 409)
	v := post("/api/install", `{"account":`+string(fixed)+`,"approver":"sam","hash":"`+hash+`"}`, 200)
	base := "/api/cluster/" + v["id"].(string)
	post(base+"/mesh-drift", "", 200)
	post(base+"/reconcile", "", 200)
	if note := post(base+"/note", "", 200); note["source"] != "template" {
		t.Fatalf("note: %v", note)
	}
	post(base+"/nonsense", "", 409)
	post("/api/check", "{}", 422)
}
