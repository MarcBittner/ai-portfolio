package main

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"

	"gateway/internal/gw"
)


func assist(t *testing.T, s *server, ws string) (int, gw.Result) {
	w := httptest.NewRecorder()
	body := `{"workspace":"` + ws + `","dataset":"clinic_visits","language":"r","ask":"mean charge by region"}`
	s.routes().ServeHTTP(w, httptest.NewRequest("POST", "/api/assist", strings.NewReader(body)))
	var r gw.Result
	if err := json.Unmarshal(w.Body.Bytes(), &r); err != nil {
		t.Fatal(err)
	}
	return w.Code, r
}

func TestOffWorkspaceRefusedAndAudited(t *testing.T) {
	s := newServer("")
	code, r := assist(t, s, "clinical-research")
	if code != 403 || r.Allowed || r.Sent != "" {
		t.Fatalf("got %d %+v", code, r)
	}
	if len(s.g.Audit()) != 1 || s.g.Audit()[0].SentBytes != 0 {
		t.Fatal("refusal must be audited with zero bytes sent")
	}
}

func TestSchemaOnlySendsNoValues(t *testing.T) {
	code, r := assist(t, newServer(""), "ops-analytics")
	if code != 200 || strings.Contains(r.Sent, "north") || strings.Contains(r.Sent, "P-10442") {
		t.Fatalf("got %d, sent %q", code, r.Sent)
	}
}

func TestRedactedMasksPII(t *testing.T) {
	_, r := assist(t, newServer(""), "growth-experiments")
	if !strings.Contains(r.Sent, "<masked>") || strings.Contains(r.Sent, "Imogen Falk") || strings.Contains(r.Sent, "P-1") {
		t.Fatalf("sent %q", r.Sent)
	}
	if !strings.Contains(r.Sent, "north") {
		t.Fatal("non-sensitive values should still be sent in redacted mode")
	}
}

func TestPolicyChangeTakesEffect(t *testing.T) {
	s := newServer("")
	if err := s.g.SetMode("clinical-research", gw.ModeSchemaOnly); err != nil {
		t.Fatal(err)
	}
	code, _ := assist(t, s, "clinical-research")
	if code != 200 {
		t.Fatal(code)
	}
	if err := s.g.SetMode("clinical-research", "everything"); err == nil {
		t.Fatal("invalid mode accepted")
	}
}

func TestGatewayBlocksLeakingPrompt(t *testing.T) {
	g := gw.New("")
	d := gw.Datasets()["clinic_visits"]
	if len(g.Leaks(d, "please look at Tomas Wren")) != 1 {
		t.Fatal("leak detector missed a name")
	}
}

func TestEvalPasses(t *testing.T) {
	if runEval() != 0 {
		t.Fatal("eval failed")
	}
}
