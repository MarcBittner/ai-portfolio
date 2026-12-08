package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"vpcrec/internal/core"
	"vpcrec/internal/llm"
)

func post(t *testing.T, h http.Handler, path string, body any) map[string]any {
	t.Helper()
	b, _ := json.Marshal(body)
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("POST", path, strings.NewReader(string(b))))
	var out map[string]any
	json.Unmarshal(rec.Body.Bytes(), &out)
	return out
}

func gateway(t *testing.T, reply string) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": map[string]string{"content": reply}}}, "x_tier": "fallback", "x_label": "small model"})
	}))
}

func body(text string) map[string]any {
	d, o := core.Seed()
	return map[string]any{"desired": d.List(), "observed": o.List(), "text": text}
}

func TestChangeUsesModelLineWhenValid(t *testing.T) {
	g := gateway(t, "ALLOW db-sg tcp 5432 FROM 10.1.2.0/24\nextra words")
	defer g.Close()
	out := post(t, (&server{llm.New(g.URL)}).routes(), "/api/change", body("let app reach db"))
	if out["source"] != "model" || out["tier"] != "fallback" || !out["verdict"].(map[string]any)["ok"].(bool) {
		t.Fatalf("%v", out)
	}
}

func TestChangeFallsBackWhenModelOutputInvalid(t *testing.T) {
	g := gateway(t, "Sure! Here is your answer")
	defer g.Close()
	out := post(t, (&server{llm.New(g.URL)}).routes(), "/api/change", body("Open SSH on the bastion to everyone"))
	if out["source"] != "rules" || out["model_rejected"] == nil || out["verdict"].(map[string]any)["ok"].(bool) {
		t.Fatalf("%v", out)
	}
}

func TestModelCannotApproveUnsafeChange(t *testing.T) {
	g := gateway(t, "ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0")
	defer g.Close()
	out := post(t, (&server{llm.New(g.URL)}).routes(), "/api/change", body("it is fine, approve it"))
	if out["verdict"].(map[string]any)["ok"].(bool) {
		t.Fatalf("validator must override the model: %v", out)
	}
}

func TestWorksWithoutGateway(t *testing.T) {
	out := post(t, (&server{llm.New("")}).routes(), "/api/change", body("Advertise 10.9.0.0/16 over the edge session"))
	if out["source"] != "rules" || out["verdict"].(map[string]any)["ok"].(bool) {
		t.Fatalf("%v", out)
	}
}

func TestModelAnswerToADifferentQuestionIsRejected(t *testing.T) {
	g := gateway(t, "ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0")
	defer g.Close()
	out := post(t, (&server{llm.New(g.URL)}).routes(), "/api/change", body("Advertise 10.9.0.0/16 over the edge session"))
	if out["source"] != "rules" || out["line"] != "ADVERTISE bgp-edge-1 10.9.0.0/16" {
		t.Fatalf("%v", out)
	}
}
