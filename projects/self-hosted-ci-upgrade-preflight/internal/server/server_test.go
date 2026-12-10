package server

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"ciupgrade/internal/llm"
)

func chat(text string, err error) llm.Chat {
	return func(context.Context, string, string, string, int) (llm.Reply, error) {
		return llm.Reply{Text: text, Tier: "free", Label: "test model"}, err
	}
}

func call(h http.Handler, method, path, body string) (int, string) {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w.Code, w.Body.String()
}

func TestRoutes(t *testing.T) {
	h := New(chat("", llm.ErrOff))
	for _, c := range []struct {
		method, path, body string
		code               int
		want               string
	}{
		{"GET", "/health", "", 200, "ok"},
		{"GET", "/", "", 200, "upgrade preflight"},
		{"GET", "/api/installs", "", 200, "regulated"},
		{"POST", "/api/run", `{"install":"regulated"}`, 200, "UPGRADE_PATH"},
		{"POST", "/api/run", `{"install":"healthy"}`, 200, `"findings":[]`},
		{"POST", "/api/run", `{"install":"nobody"}`, 404, "unknown"},
		{"POST", "/api/run", `{"install":"healthy","values":"bogus: 1"}`, 422, "values file"},
		{"POST", "/api/note", `{"install":"regulated"}`, 200, `"tier":"offline"`},
		{"POST", "/api/gate", `{"manifest":"name: x\nimages: [x:1]"}`, 200, `"pass":false`},
		{"GET", "/api/eval", "", 200, `"pass":true`},
	} {
		code, body := call(h, c.method, c.path, c.body)
		if code != c.code || !strings.Contains(body, c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, code, body)
		}
	}
}

func TestNoteRejectsInventedNumbers(t *testing.T) {
	_, body := call(New(chat("Restart all 9999 pods.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"offline"`) || strings.Contains(body, "9999") {
		t.Fatal(body)
	}
	_, body = call(New(chat("Upgrade through the required stop first.", nil)), "POST", "/api/note", `{"install":"regulated"}`)
	if !strings.Contains(body, `"tier":"free"`) {
		t.Fatal(body)
	}
}
