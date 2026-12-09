package main

import (
	"encoding/json"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"eventstep/internal/engine"
)

// The test binary doubles as the worker process, so kills here are real SIGKILLs.
func TestMain(m *testing.M) {
	if len(os.Args) > 1 && os.Args[1] == "worker" {
		if err := runWorker(); err != nil {
			os.Exit(1)
		}
		os.Exit(0)
	}
	os.Exit(m.Run())
}

func quick(t *testing.T, work time.Duration) engine.Spawner {
	s, err := spawner("", work)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func TestDeliveryGuarantees(t *testing.T) {
	res, err := evaluate(quick(t, time.Millisecond))
	if err != nil {
		t.Fatal(err)
	}
	for _, r := range res {
		if !r.Pass {
			t.Errorf("%s: %v", r.Scenario, r.Failures)
		}
	}
}

func TestFairSchedulingProtectsQuietTenant(t *testing.T) {
	fifo, err := burst(quick(t, 20*time.Millisecond), false)
	if err != nil {
		t.Fatal(err)
	}
	fair, err := burst(quick(t, 20*time.Millisecond), true)
	if err != nil {
		t.Fatal(err)
	}
	if fair.QuietMaxMs*2 > fifo.QuietMaxMs {
		t.Fatalf("quiet tenant waited %dms fair, %dms fifo", fair.QuietMaxMs, fifo.QuietMaxMs)
	}
}

func TestExternalKillResumes(t *testing.T) {
	e, err := engine.New(engine.DefaultConfig(), quick(t, 300*time.Millisecond), t.TempDir()+"/j")
	if err != nil {
		t.Fatal(err)
	}
	defer e.Close()
	srv := httptest.NewServer((&server{exec: e}).routes())
	defer srv.Close()
	res, err := srv.Client().Post(srv.URL+"/api/events", "application/json",
		strings.NewReader(`{"name":"ticket.created","text":"refund my invoice"}`))
	if err != nil {
		t.Fatal(err)
	}
	var sent struct{ Run string }
	_ = json.NewDecoder(res.Body).Decode(&sent)
	for range 500 {
		r, _, _ := e.Snapshot(sent.Run)
		if r.Executions["draft-reply"] == 1 {
			break
		}
		time.Sleep(5 * time.Millisecond)
	}
	before, _ := e.Worker()
	e.KillWorker()
	r, fx := wait(e, sent.Run)
	after, crashes := e.Worker()
	if r.Status != "completed" || len(fx) != 1 || r.Executions["classify"] != 1 || before == after || crashes != 1 {
		t.Fatalf("status=%s emails=%d executions=%v pid %d->%d crashes=%d", r.Status, len(fx), r.Executions, before, after, crashes)
	}
}

func TestModelAnswerIsChecked(t *testing.T) {
	r := engine.Run{Journal: []engine.Entry{{Seq: 4, Type: "worker_lost"}}}
	code := engine.Finding{Verdict: "worker-crash"}
	for reply, want := range map[string]string{
		"worker-crash\nThe worker died at #4.":  "agrees",
		"worker-crash\nThe worker died at #99.": "rejected",
		"healthy\nNothing went wrong (#4).":     "rejected",
	} {
		if got := CheckAnswer(r, code, reply).Check; got != want {
			t.Errorf("%q: %s, want %s", reply, got, want)
		}
	}
}
