package suggest

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"testing"

	"consentpath/internal/openapi"
)

func TestOnlyWellFormedSuggestionsAreKept(t *testing.T) {
	raw, err := os.ReadFile("../../examples/gatekeep/api.yaml")
	if err != nil {
		t.Fatal(err)
	}
	d, err := openapi.Parse(raw)
	if err != nil {
		t.Fatal(err)
	}
	said := "Here you go:\n```json\n" + `{"rules": [
		{"id": "code-first", "kind": "needs", "rule": "r", "when": {"event": "a"}, "needs": {"event": "b"}, "broken": "x", "calls": ["decideConsent"]},
		{"id": "bad", "kind": "vibes", "rule": "r", "broken": "x"},
		"not a rule"],
		"sequences": [[{"who": "child", "call": "startSession"}], [{"who": "child", "call": "deleteEverything"}]]}` + "\n```"
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/chat/completions" {
			w.WriteHeader(404)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]any{"x_label": "small model", "choices": []any{map[string]any{"message": map[string]string{"content": said}}}})
	}))
	defer gw.Close()
	h, err := Ask(context.Background(), gw.URL, string(raw), "", "child", d)
	if err != nil {
		t.Fatal(err)
	}
	dumped, err := h.Dump()
	if err != nil {
		t.Fatal(err)
	}
	if h, err = Load(dumped); err != nil {
		t.Fatal(err)
	}
	rs, seqs, err := h.Parse(d)
	if err != nil || len(rs) != 1 || !rs[0].Suggested || len(seqs) != 1 || h.Refused != 3 || h.Model != "small model" {
		t.Errorf("rules %d, sequences %d, refused %d, model %q, %v", len(rs), len(seqs), h.Refused, h.Model, err)
	}
	said = "I cannot help with that."
	if _, err := Ask(context.Background(), gw.URL, "", "", "", d); err == nil {
		t.Error("an answer without JSON was taken")
	}
}
