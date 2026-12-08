package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"fleetplane/internal/llm"
)

type fakeLLM struct {
	text string
	err  error
}

func (f fakeLLM) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return llm.Reply{Text: f.text, Tier: "fallback", Label: "small CPU model"}, f.err
}

func call(t *testing.T, s *server, path, body string) (int, map[string]any) {
	t.Helper()
	w := httptest.NewRecorder()
	r := httptest.NewRequest("POST", path, strings.NewReader(body))
	s.ServeHTTP(w, r)
	var m map[string]any
	json.Unmarshal(w.Body.Bytes(), &m)
	return w.Code, m
}

func verdictOK(m map[string]any) bool { return m["verdict"].(map[string]any)["ok"].(bool) }

const outage = `{"scenario":"zone-outage-c","applied":[],"mode":"%s"}`

func TestHealthAndIndex(t *testing.T) {
	s := newServer(nil)
	for _, p := range []string{"/health", "/", "/app.js"} {
		w := httptest.NewRecorder()
		s.ServeHTTP(w, httptest.NewRequest("GET", p, nil))
		if w.Code != http.StatusOK {
			t.Fatalf("%s: %d", p, w.Code)
		}
	}
}

func TestOfflineProposalUsesRules(t *testing.T) {
	code, m := call(t, newServer(nil), "/api/propose", strings.Replace(outage, "%s", "model", 1))
	if code != 200 || m["source"] != "rules" || !verdictOK(m) {
		t.Fatalf("%d %v", code, m)
	}
}

func TestModelProposalAcceptedWhenSafe(t *testing.T) {
	_, rules := call(t, newServer(nil), "/api/propose", strings.Replace(outage, "%s", "rules", 1))
	s := newServer(fakeLLM{text: "ACTION: " + rules["action"].(string)})
	_, m := call(t, s, "/api/propose", strings.Replace(outage, "%s", "model", 1))
	if m["source"] != "model" || m["model"].(map[string]any)["tier"] != "fallback" {
		t.Fatalf("%v", m)
	}
}

func TestModelHallucinationRefusedAndReplaced(t *testing.T) {
	for _, text := range []string{"ACTION: drain n99", "ACTION: scale t-acme/github-mcp 40", "restart everything"} {
		_, m := call(t, newServer(fakeLLM{text: text}), "/api/propose", strings.Replace(outage, "%s", "model", 1))
		if m["source"] != "rules" || !verdictOK(m) || m["model"] == nil {
			t.Fatalf("%q: %v", text, m)
		}
	}
}

func TestGatewayDownFallsBack(t *testing.T) {
	_, m := call(t, newServer(fakeLLM{err: llm.ErrBusy}), "/api/propose", strings.Replace(outage, "%s", "model", 1))
	if m["source"] != "rules" || !strings.Contains(m["note"].(string), "busy") {
		t.Fatalf("%v", m)
	}
}

func TestInjectedBadProposalsRefused(t *testing.T) {
	for _, k := range []string{"ghost", "huge", "worst"} {
		_, m := call(t, newServer(nil), "/api/propose", strings.Replace(outage, "%s", "bad:"+k, 1))
		if verdictOK(m) {
			t.Errorf("%s accepted: %v", k, m["verdict"])
		}
	}
}

func TestReplayRejectsUnsafeApplied(t *testing.T) {
	code, _ := call(t, newServer(nil), "/api/state", `{"scenario":"zone-outage-c","applied":["drain n1"]}`)
	if code != 409 {
		t.Fatal(code)
	}
	if code, _ := call(t, newServer(nil), "/api/state", `{"scenario":"nope"}`); code != 404 {
		t.Fatal(code)
	}
}

func TestApprovedStepsConverge(t *testing.T) {
	s := newServer(nil)
	applied := []string{}
	for i := 0; i < 6; i++ {
		b, _ := json.Marshal(map[string]any{"scenario": "zone-outage-c", "applied": applied, "mode": "rules"})
		_, m := call(t, s, "/api/propose", string(b))
		if m["action"] == "noop" {
			break
		}
		applied = append(applied, m["action"].(string))
	}
	b, _ := json.Marshal(map[string]any{"scenario": "zone-outage-c", "applied": applied})
	_, st := call(t, s, "/api/state", string(b))
	if v := st["violations"].([]any); len(v) != 0 {
		t.Fatalf("%v after %v", v, applied)
	}
}

func TestExportEndpoint(t *testing.T) {
	_, m := call(t, newServer(nil), "/api/export", `{"scenario":"node-loss-n5"}`)
	if !strings.Contains(m["nomad"].(string), "distinct_hosts") || !strings.Contains(m["terraform"].(string), "aws_instance") {
		t.Fatal(m)
	}
}

func TestRefusedVerdictHasNoNullLists(t *testing.T) {
	_, m := call(t, newServer(nil), "/api/propose", strings.Replace(outage, "%s", "bad:ghost", 1))
	v := m["verdict"].(map[string]any)
	if v["after"] == nil || v["diff"].(map[string]any)["moved"] == nil {
		t.Fatalf("null list would break the page: %v", v)
	}
}
