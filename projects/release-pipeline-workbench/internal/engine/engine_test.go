package engine

import (
	"errors"
	"strings"
	"testing"
)

func okExec(name string, attempt int, in string) (int, string, error) { return 10, name + "-ok", nil }

func flow(c *Ctx) (string, error) {
	if _, err := c.Activity("build", "", Retry{}); err != nil {
		return "", err
	}
	if _, err := c.Activity("deploy", "", Retry{}); err != nil {
		return "", err
	}
	c.WaitSignal("approve")
	if _, err := c.Activity("promote", "", Retry{}); err != nil {
		return "", err
	}
	return "released", nil
}

func TestReplayNeverRerunsFinishedActivities(t *testing.T) {
	r := New("r1", okExec, func(name string, live int) bool { return name == "deploy" })
	r.Advance("v1", flow)
	if r.Status != WorkerDown {
		t.Fatalf("want worker-down, got %s", r.Status)
	}
	r.Signal("approve", "yes")
	r.Advance("v1", flow)
	if r.Status != Completed || r.Result != "released" {
		t.Fatalf("status %s result %q err %q", r.Status, r.Result, r.Error)
	}
	for _, n := range []string{"build", "deploy", "promote"} {
		if r.Executed[n] != 1 {
			t.Errorf("%s executed %d times", n, r.Executed[n])
		}
	}
	if got := r.Replays[1].Replayed; got != 2 {
		t.Errorf("second worker replayed %d, want 2", got)
	}
}

func TestSignalWaitsThenResumes(t *testing.T) {
	r := New("r2", okExec, nil)
	r.Advance("v1", flow)
	if r.Status != Waiting || r.Waiting != "approve" {
		t.Fatalf("want waiting on approve, got %s %q", r.Status, r.Waiting)
	}
	r.Signal("approve", "yes")
	r.Advance("v1", flow)
	if r.Status != Completed {
		t.Fatalf("got %s", r.Status)
	}
}

func TestSignalIsConsumedOnce(t *testing.T) {
	two := func(c *Ctx) (string, error) {
		c.WaitSignal("go")
		c.WaitSignal("go")
		return "done", nil
	}
	r := New("r3", okExec, nil)
	r.Signal("go", "1")
	r.Advance("v1", two)
	if r.Status != Waiting {
		t.Fatalf("second wait must block on a single signal, got %s", r.Status)
	}
}

func TestChangedCodeIsNonDeterministic(t *testing.T) {
	r := New("r4", okExec, nil)
	r.Advance("v1", flow)
	reordered := func(c *Ctx) (string, error) {
		c.Activity("scan", "", Retry{})
		c.Activity("build", "", Retry{})
		return "x", nil
	}
	r.Advance("v2", reordered)
	if r.Status != Failed || !strings.Contains(r.Error, `history has "build"`) {
		t.Fatalf("status %s err %q", r.Status, r.Error)
	}
	if r.Executed["scan"] != 0 {
		t.Fatal("a non-deterministic worker must not run new work")
	}
}

func TestRetryRecordsEachFailedAttempt(t *testing.T) {
	exec := func(name string, attempt int, in string) (int, string, error) {
		if attempt < 3 {
			return 5, "", errors.New("runner lost")
		}
		return 5, "ok", nil
	}
	r := New("r5", exec, nil)
	r.Advance("v1", func(c *Ctx) (string, error) { return c.Activity("test", "", Retry{Max: 3, BackoffSe: 10}) })
	fails := 0
	for _, e := range r.History {
		if e.Kind == EvAttemptFail {
			fails++
		}
	}
	if fails != 2 || r.Status != Completed {
		t.Fatalf("fails %d status %s", fails, r.Status)
	}
	if r.Clock != 5*3+10+20 {
		t.Fatalf("clock %d: backoff must grow per attempt", r.Clock)
	}
}

func TestExhaustedRetriesSurfaceTheError(t *testing.T) {
	exec := func(name string, attempt int, in string) (int, string, error) { return 1, "", errors.New("boom") }
	r := New("r6", exec, nil)
	r.Advance("v1", func(c *Ctx) (string, error) { return c.Activity("x", "", Retry{Max: 2}) })
	if r.Status != Failed || r.Error != "boom" {
		t.Fatalf("status %s err %q", r.Status, r.Error)
	}
}
