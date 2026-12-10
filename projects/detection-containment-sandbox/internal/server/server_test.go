package server

import (
	"context"
	"encoding/json"
	"errors"
	"net/http/httptest"
	"strings"
	"testing"

	"containbox/internal/llm"
)

func do(t *testing.T, method, path, body string) (int, map[string]any) {
	t.Helper()
	off := func(context.Context, string, string, string, int) (llm.Reply, error) {
		return llm.Reply{}, errors.New("off")
	}
	w := httptest.NewRecorder()
	New(off).ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	var out map[string]any
	_ = json.Unmarshal(w.Body.Bytes(), &out)
	return w.Code, out
}

func TestApprovalIsTiedToTheReviewedPlan(t *testing.T) {
	code, plan := do(t, "POST", "/api/plan/cloud/model", "")
	if code != 200 || plan["by"] != "playbook" || plan["contained"] != true {
		t.Fatal(code, plan)
	}
	var raw []map[string]any
	for _, s := range plan["steps"].([]any) {
		m := s.(map[string]any)
		raw = append(raw, map[string]any{"tool": m["tool"], "target": m["target"], "why": m["why"]})
	}
	body, _ := json.Marshal(map[string]any{"steps": raw, "digest": plan["digest"]})
	if code, out := do(t, "POST", "/api/approve/cloud", string(body)); code != 200 || out["contained"] != true {
		t.Fatal(code, out)
	}
	raw[0]["target"] = "node-7"
	body, _ = json.Marshal(map[string]any{"steps": raw, "digest": plan["digest"]})
	if code, _ := do(t, "POST", "/api/approve/cloud", string(body)); code != 409 {
		t.Fatal("an edited plan was approved", code)
	}
}

func TestPagesAnswer(t *testing.T) {
	for _, p := range []string{"/", "/health", "/api/cases", "/api/rules", "/api/eval", "/api/source/regular_beacon.go"} {
		if code, _ := do(t, "GET", p, ""); code != 200 {
			t.Error(p, code)
		}
	}
	if code, _ := do(t, "GET", "/api/source/detect.go", ""); code != 404 {
		t.Error("served a non-rule file")
	}
}
