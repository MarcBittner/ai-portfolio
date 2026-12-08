package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"durablefleet/internal/engine"
	"durablefleet/internal/llm"
)

type fakeChat struct{ text string }

func (f fakeChat) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return llm.Reply{Text: f.text, Tier: "fallback", Label: "test model"}, nil
}

func srv(c llm.Chatter) *httptest.Server {
	return httptest.NewServer(newServer(engine.Config{StepDelay: time.Millisecond, DetectDelay: 20 * time.Millisecond,
		SLOLatency: 5 * time.Second, SLOTarget: 0.95}, c).routes())
}

func post(t *testing.T, url, body string) (*http.Response, map[string]any) {
	t.Helper()
	r, err := http.Post(url, "application/json", strings.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	var m map[string]any
	_ = json.NewDecoder(r.Body).Decode(&m)
	return r, m
}

func waitDone(t *testing.T, base, id string) map[string]any {
	t.Helper()
	for i := 0; i < 400; i++ {
		r, _ := http.Get(base + "/api/runs/" + id)
		var m map[string]any
		_ = json.NewDecoder(r.Body).Decode(&m)
		r.Body.Close()
		if m["done"] == true {
			return m
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatal("run did not finish")
	return nil
}

func TestHealthAndStaticPage(t *testing.T) {
	s := srv(nil)
	defer s.Close()
	for _, p := range []string{"/health", "/", "/api/info", "/metrics"} {
		r, err := http.Get(s.URL + p)
		if err != nil || r.StatusCode != 200 {
			t.Fatalf("%s: %v %v", p, err, r)
		}
		r.Body.Close()
	}
}

func TestRunValidationAndFlow(t *testing.T) {
	s := srv(fakeChat{"A pod died; 6 of 6 workflows completed."})
	defer s.Close()
	if r, _ := post(t, s.URL+"/api/runs", `{"mode":"bogus"}`); r.StatusCode != 400 {
		t.Fatal(r.StatusCode)
	}
	r, m := post(t, s.URL+"/api/runs", `{"mode":"durable","preset":true}`)
	if r.StatusCode != 201 {
		t.Fatal(r.StatusCode)
	}
	id := m["id"].(string)
	if r, _ := post(t, s.URL+"/api/runs/"+id+"/kill", `{"pod":"nope"}`); r.StatusCode != 409 {
		t.Fatalf("kill unknown pod: %d", r.StatusCode)
	}
	snap := waitDone(t, s.URL, id)
	sum := snap["summary"].(map[string]any)
	if sum["completed"].(float64) != 6 || sum["duplicate_resources"].(float64) != 0 {
		t.Fatalf("%v", sum)
	}
	_, ex := post(t, s.URL+"/api/runs/"+id+"/explain", `{}`)
	if ex["source"] != "model:fallback" {
		t.Fatalf("%v", ex)
	}
	if r, _ := http.Get(s.URL + "/api/runs/zzz"); r.StatusCode != 404 {
		t.Fatal(r.StatusCode)
	}
}

func TestExplainWhileRunningIs409(t *testing.T) {
	s := httptest.NewServer(newServer(engine.Config{StepDelay: 40 * time.Millisecond, DetectDelay: 20 * time.Millisecond,
		SLOLatency: 5 * time.Second, SLOTarget: 0.95}, nil).routes())
	defer s.Close()
	_, m := post(t, s.URL+"/api/runs", `{"mode":"durable"}`)
	r, _ := post(t, s.URL+"/api/runs/"+m["id"].(string)+"/explain", `{}`)
	if r.StatusCode != 409 {
		t.Fatal(r.StatusCode)
	}
}

func TestTriageEndpoint(t *testing.T) {
	s := srv(fakeChat{"scale-control-plane"})
	defer s.Close()
	_, m := post(t, s.URL+"/api/triage", `{"alert":"Onboarding queue depth rose from 4 to 61 in ten minutes."}`)
	if m["source"] != "model:fallback" || m["agrees_with_rules"] != true {
		t.Fatalf("%v", m)
	}
	if r, _ := post(t, s.URL+"/api/triage", `{"alert":""}`); r.StatusCode != 400 {
		t.Fatal(r.StatusCode)
	}
}
