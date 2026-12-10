package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"forge/internal/forge"
)

func TestRunAndApproveOverHTTP(t *testing.T) {
	h := newServer("").routes()
	do := func(method, path, body string) (int, forge.Run) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		var r forge.Run
		_ = json.Unmarshal(w.Body.Bytes(), &r)
		return w.Code, r
	}
	code, run := do("POST", "/api/runs", `{"sample":"telemetry-relay","target":"connected"}`)
	if code != http.StatusAccepted {
		t.Fatal(code)
	}
	for i := 0; i < 100 && run.Status == "running"; i++ {
		time.Sleep(10 * time.Millisecond)
		_, run = do("GET", "/api/runs/"+run.ID, "")
	}
	if run.Status != "awaiting_approval" {
		t.Fatal(run.Status)
	}
	if _, run = do("POST", "/api/runs/"+run.ID+"/decision", `{"name":"Sam","approve":true}`); run.Bundle == nil {
		t.Fatal("no bundle after approval")
	}
	if code, _ = do("POST", "/api/runs", `{"sample":"../etc","target":"connected"}`); code != 400 {
		t.Fatal("unknown sample accepted", code)
	}
}
