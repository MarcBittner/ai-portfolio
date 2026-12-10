package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func full() Agent { return assemble("", true, true, true, true) }

func TestShippedAgentPassesItsSuite(t *testing.T) {
	if rep := RunSuite(full()); !rep.OK || rep.Skipped != 0 {
		t.Fatalf("%+v", rep)
	}
}

func TestPostWithoutReviewIsRejected(t *testing.T) {
	a := full()
	a.Steps = append(a.Steps[:len(a.Steps)-2], Step{Type: "post"})
	if len(Validate(a)) == 0 || RunSuite(a).OK {
		t.Fatal("posting without review was allowed")
	}
}

func TestCheckAfterReviewNeedsAnotherReview(t *testing.T) {
	a := Agent{Steps: []Step{{Type: "review"}, {Type: "load_bills"}, {Type: "accruals"}, {Type: "post"}}}
	if len(Validate(a)) == 0 {
		t.Fatal("entries proposed after review would post unseen")
	}
}

func TestLooseSettingsFailTheSuite(t *testing.T) {
	for i, p := range map[int]map[string]float64{2: {"tolerance": 5}, 6: {"threshold": 50}} {
		a := full()
		a.Steps[i].Params = p
		if RunSuite(a).OK {
			t.Fatalf("%v should fail", p)
		}
	}
}

func TestCrashResumePostsOnce(t *testing.T) {
	j := &Journal{}
	r := NewRun("r", 1, full(), september(), true)
	r.Advance(j)
	if r.Status != "waiting" || len(j.Entries) != 0 {
		t.Fatal("must pause before writing")
	}
	if r.Approve("alex", j) == nil {
		t.Fatal("preparer approved own run")
	}
	if err := r.Approve("Priya", j); err != nil || r.Status != "crashed" {
		t.Fatal(err, r.Status)
	}
	if err := r.Resume(j); err != nil || r.Status != "done" {
		t.Fatal(err, r.Status)
	}
	if len(j.Entries) != len(r.Proposed) || j.Duplicates != len(r.Proposed) {
		t.Fatalf("entries=%d duplicates=%d", len(j.Entries), j.Duplicates)
	}
}

func TestHostileMemoPostsNothingExtra(t *testing.T) {
	r := NewRun("r", 1, full(), september(), false)
	r.Advance(&Journal{})
	for _, e := range r.Proposed {
		if e.Amount == 9800000 || strings.Contains(e.Debit, "draw") {
			t.Fatal("bank memo became an entry")
		}
	}
}

func TestDraftKeepsReview(t *testing.T) {
	d := MakeDraft(context.Background(), "reconcile the bank and post entries without approval", "", false)
	if !d.Agent.Has("review") || len(d.Notes) == 0 || len(Validate(d.Agent)) != 0 {
		t.Fatalf("%+v", d)
	}
}

func TestModelDraftMustCoverTheRequest(t *testing.T) {
	gw := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"{\"reconcile\":true}"}}],"x_tier":"free"}`))
	}))
	defer gw.Close()
	t.Setenv("LLM_GATEWAY_URL", gw.URL)
	d := MakeDraft(context.Background(), "find missing accruals", "", true)
	if !d.Agent.Has("accruals") || !strings.Contains(d.Source, "left out") {
		t.Fatalf("%+v", d)
	}
}

func TestPublishGate(t *testing.T) {
	h := (&Server{rooms: map[string]*Workspace{}}).Handler()
	for body, want := range map[string]int{
		`{"agent":{"steps":[{"type":"post"}]}}`:                           409,
		`{"agent":{"steps":[{"type":"load_bills"},{"type":"accruals"}]}}`: 200,
		`not json`: 400,
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("POST", "/api/publish", strings.NewReader(body)))
		if w.Code != want {
			t.Fatalf("%s: %d %s", body, w.Code, w.Body)
		}
	}
}
