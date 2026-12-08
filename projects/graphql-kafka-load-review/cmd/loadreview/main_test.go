package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"loadreview/internal/llm"
)

func post(h http.Handler, path, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("POST", path, strings.NewReader(body)))
	return w
}

func gateway(t *testing.T, reply string) *llm.Client {
	g := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { _, _ = w.Write([]byte(reply)) }))
	t.Cleanup(g.Close)
	return llm.New(g.URL, time.Second)
}

func TestProposeLabelsWhoAnswered(t *testing.T) {
	const ask = `{"scenario":"rate-drop-spike","source":"model"}`
	good := &server{llm: gateway(t, `{"choices":[{"message":{"content":"{\"changes\":{\"dataloader\":true},\"reason\":\"saves 9999 ms\"}"}}],"x_tier":"fallback","x_label":"small CPU model"}`)}
	body := post(good.routes(), "/api/propose", ask).Body.String()
	if !strings.Contains(body, "small CPU model") || !strings.Contains(body, "reason withheld") {
		t.Fatal(body)
	}
	for _, reply := range []string{
		`{"choices":[{"message":{"content":"{\"changes\":{\"rm\":true}}"}}],"x_tier":"fallback"}`,
		`{"choices":[{"message":{"content":"echo"}}],"x_tier":"offline"}`,
	} {
		s := &server{llm: gateway(t, reply)}
		if b := post(s.routes(), "/api/propose", ask).Body.String(); !strings.Contains(b, "deterministic rules, not a model") {
			t.Fatal(b)
		}
	}
}

func TestApproveRoute(t *testing.T) {
	h := (&server{}).routes()
	if w := post(h, "/api/approve", `{"scenario":"deploy-at-peak","changes":{"consumers":12},"approver":"b"}`); w.Code != 409 {
		t.Fatal(w.Code)
	}
	if w := post(h, "/api/approve", `{"scenario":"deploy-at-peak","changes":{"rebalance":"cooperative-sticky"},"proposer":"a","approver":"b"}`); w.Code != 200 {
		t.Fatal(w.Body.String())
	}
}
