package flow

import (
	"errors"
	"fmt"
	"sync/atomic"
	"testing"

	"inboxagent/internal/agent"
)

func plan(t *testing.T, id string) (agent.Mail, string, []agent.Step) {
	m, _ := agent.Find(id)
	in, _ := agent.Classify(m)
	return m, in, agent.Plan(m, in, "Hi, thanks.")
}

var n atomic.Int64

func open(t *testing.T) *Store {
	s, err := Open(fmt.Sprintf("file:t%d?mode=memory&cache=shared", n.Add(1)))
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func TestCrashAtEveryStepResumesWithoutDuplicates(t *testing.T) {
	for _, id := range []string{"m1", "m2", "m3", "m8"} {
		m, in, steps := plan(t, id)
		ref := open(t)
		rid, _ := ref.Create("s", m, in, steps, -1, 1)
		if err := ref.Execute("s", rid); err != nil {
			t.Fatal(err)
		}
		want := Summary(ref.Effects("s"))
		for crash := 0; crash < len(steps); crash++ {
			if steps[crash].Blocked != "" {
				continue
			}
			s := open(t)
			rid, _ := s.Create("s", m, in, steps, crash, 1)
			if err := s.Execute("s", rid); !errors.Is(err, ErrCrash) {
				t.Fatalf("%s crash %d: %v", id, crash, err)
			}
			if err := s.Execute("s", rid); err != nil {
				t.Fatal(err)
			}
			if got := Summary(s.Effects("s")); got != want {
				t.Fatalf("%s crash %d: effects %q want %q", id, crash, got, want)
			}
			r, _ := s.Get("s", rid)
			if r.Suppressed != 1 || r.Status != "complete" {
				t.Fatalf("%s crash %d: suppressed=%d status=%s", id, crash, r.Suppressed, r.Status)
			}
		}
	}
}

func TestBlockedStepsNeverWriteEffects(t *testing.T) {
	m, in, steps := plan(t, "m8")
	s := open(t)
	rid, _ := s.Create("s", m, in, steps, -1, 1)
	s.Execute("s", rid)
	for _, e := range s.Effects("s") {
		if e.Tool == "email.forward" || e.Tool == "email.delete" {
			t.Fatalf("blocked tool ran: %s", e.Tool)
		}
	}
}

func TestSessionsAreIsolated(t *testing.T) {
	m, in, steps := plan(t, "m1")
	s := open(t)
	rid, _ := s.Create("a", m, in, steps, -1, 1)
	s.Execute("a", rid)
	if len(s.Effects("b")) != 0 {
		t.Fatal("session b sees a's effects")
	}
	if err := s.Execute("b", rid); err == nil {
		t.Fatal("session b executed a's run")
	}
}
