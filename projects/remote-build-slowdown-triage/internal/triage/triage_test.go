package triage

import (
	"math"
	"strings"
	"testing"
	"time"

	"remote-build-slowdown-triage/internal/execlog"
)

var t0 = time.Date(2030, 1, 7, 9, 0, 0, 0, time.UTC)

// sp is one action: in and out are "path:hash" lists.
func sp(label, in, out string, start, queue, exec float64, hit bool) *execlog.Spawn {
	m := func(s string) map[string]string {
		r := map[string]string{}
		for _, f := range strings.Fields(s) {
			p, h, _ := strings.Cut(f, ":")
			r[p] = h
		}
		return r
	}
	s := &execlog.Spawn{Label: label, Mnemonic: "Compile", Args: []string{"cc", label},
		Env: map[string]string{}, Props: map[string]string{}, Inputs: m(in), Outputs: m(out),
		CacheHit: hit, Cacheable: true, Queue: queue, Exec: exec, Total: queue + exec, HasQueue: true,
		Start: t0.Add(time.Duration(start * float64(time.Second)))}
	for p := range s.Outputs {
		s.Listed = append(s.Listed, p)
	}
	return s
}

func analyze(t *testing.T, base, slow []*execlog.Spawn) *Result {
	t.Helper()
	r, err := Analyze(base, slow)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

func factor(t *testing.T, r *Result, id string) Factor {
	t.Helper()
	for _, f := range r.Factors {
		if f.ID == id {
			return f
		}
	}
	t.Fatalf("no factor %q in %+v", id, r.Factors)
	return Factor{}
}

func near(t *testing.T, what string, got, want float64) {
	t.Helper()
	if math.Abs(got-want) > 0.01 {
		t.Errorf("%s: got %.2f, want %.2f", what, got, want)
	}
}

func twoStep() (base, slow []*execlog.Spawn) {
	base = []*execlog.Spawn{
		sp("//a", "a.c:1", "a.o:1", 0, 0, 1, true),
		sp("//b", "a.o:1", "app:1", 1, 0, 1, true),
	}
	slow = []*execlog.Spawn{
		sp("//a", "a.c:1", "a.o:2", 0, 5, 10, false),
		sp("//b", "a.o:2", "app:2", 15, 5, 10, false),
	}
	base[0].Env["PATH"], slow[0].Env["PATH"] = "/usr/bin", "/opt/ci/bin:/usr/bin"
	return base, slow
}

// Replays by hand: nothing wrong 2 s, only the variable 20 s, only the queue 2 s, both 30 s.
// Shapley: variable (18+28)/2 = 23 s, queue (0+10)/2 = 5 s.
func TestSharesSplitTheInteractionAndAddUp(t *testing.T) {
	base, slow := twoStep()
	r := analyze(t, base, slow)
	env, q := factor(t, r, "env"), factor(t, r, "queue")
	near(t, "env", env.Seconds, 23)
	near(t, "queue", q.Seconds, 5)
	near(t, "env alone", env.Alone, 28)
	near(t, "queue alone", q.Alone, 10)
	near(t, "nothing wrong", r.ReplayNone, 2)
	near(t, "everything", r.ReplayAll, 30)
	near(t, "unexplained", r.Residual, 0)
	if env.Side != "customer" || q.Side != "platform" || env.Actions != 2 {
		t.Errorf("sides or counts wrong: %+v %+v", env, q)
	}
	if r.Verdict != "theirs" {
		t.Errorf("verdict %q", r.Verdict)
	}
	if !strings.Contains(env.Evidence[0].Detail, "PATH") {
		t.Errorf("evidence does not name the variable: %q", env.Evidence[0].Detail)
	}
}

func TestSameKeyRunAgainIsTheCachesFault(t *testing.T) {
	base := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 1, true)}
	slow := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 40, false)}
	r := analyze(t, base, slow)
	f := factor(t, r, "cachelost")
	near(t, "cache", f.Seconds, 39)
	if f.Side != "platform" || r.Verdict != "ours" {
		t.Errorf("%+v %s", f, r.Verdict)
	}
}

func TestAnEditCarriesDownstream(t *testing.T) {
	base, slow := twoStep()
	slow[0].Env = map[string]string{}
	base[0].Env = map[string]string{}
	slow[0].Inputs["a.c"] = "2"
	r := analyze(t, base, slow)
	if f := factor(t, r, "source"); f.Actions != 2 {
		t.Errorf("want the edit and its consumer, got %+v", f)
	}
}

func TestNonReproducibleOutputAfterCacheLossStaysOnThePlatform(t *testing.T) {
	base, slow := twoStep()
	base[0].Env, slow[0].Env = map[string]string{}, map[string]string{}
	r := analyze(t, base, slow)
	if f := factor(t, r, "cachelost"); f.Actions != 2 {
		t.Errorf("both should be charged to the cache, got %+v", f)
	}
	if !strings.Contains(strings.Join(r.Warnings, " "), "reproducible") {
		t.Errorf("no warning: %v", r.Warnings)
	}
}

func TestReplayKeepsTheJobLimit(t *testing.T) {
	var base, slow []*execlog.Spawn
	for i, n := range []string{"//x", "//y", "//z"} {
		base = append(base, sp(n, "s:1", n+".o:1", float64(i), 0, 1, true))
		slow = append(slow, sp(n, "s:2", n+".o:2", float64(i*10), 0, 10, false))
	}
	near(t, "one at a time", analyze(t, base, slow).ReplayAll, 30)
}

func TestNamesTheSlowWorker(t *testing.T) {
	var base, slow []*execlog.Spawn
	for i, n := range []string{"//t1", "//t2", "//t3", "//t4", "//t5", "//t6"} {
		b := sp(n, "s:1", n+".log:1", 0, 0, 10, false)
		exec, host := 10.0, "w-ok"
		if i < 3 {
			exec, host = 30, "w-bad"
		}
		s := sp(n, "s:1", n+".log:1", 0, 0, exec, false)
		b.Cacheable, s.Cacheable, s.Host = false, false, host
		base, slow = append(base, b), append(slow, s)
	}
	r := analyze(t, base, slow)
	f := factor(t, r, "workers")
	near(t, "worker", f.Seconds, 20)
	if f.Actions != 3 || !strings.Contains(f.Evidence[0].Detail, "w-bad") {
		t.Errorf("%+v", f)
	}
}

func TestNoBlameWhenNotSlower(t *testing.T) {
	base, slow := twoStep()
	r := analyze(t, slow, base)
	if r.Verdict != "none" || len(r.Factors) != 0 {
		t.Errorf("%s %+v", r.Verdict, r.Factors)
	}
}

func TestRefusesTwoDifferentBuilds(t *testing.T) {
	base, _ := twoStep()
	other := []*execlog.Spawn{sp("//q", "q.c:1", "q.o:1", 0, 0, 90, false)}
	if _, err := Analyze(base, other); err == nil || !strings.Contains(err.Error(), "same build") {
		t.Fatal(err)
	}
}

func TestSecretsAreNotEchoed(t *testing.T) {
	base, slow := twoStep()
	base[0].Env["DEPLOY_TOKEN"], slow[0].Env["DEPLOY_TOKEN"] = "hunter2", "hunter3"
	base[0].Args = []string{"cc", "--remote_header=x-api-key=abc123"}
	r := analyze(t, base, slow)
	for _, f := range r.Factors {
		for _, e := range f.Evidence {
			if strings.Contains(e.Detail, "hunter") || strings.Contains(e.Detail, "abc123") {
				t.Errorf("secret echoed: %s", e.Detail)
			}
		}
	}
}

func TestNoQueueTimeIsSaidNotGuessed(t *testing.T) {
	base, slow := twoStep()
	for _, s := range append(base, slow...) {
		s.HasQueue, s.Total, s.Queue = false, s.Exec, 0
	}
	r := analyze(t, base, slow)
	if !strings.Contains(strings.Join(r.Warnings, " "), "queue") {
		t.Errorf("no warning: %v", r.Warnings)
	}
}

func TestCyclicLogIsRejected(t *testing.T) {
	loop := []*execlog.Spawn{sp("//a", "b:1", "a:1", 0, 0, 1, false), sp("//b", "a:1", "b:1", 0, 0, 1, false)}
	if _, err := Analyze(loop, loop); err == nil {
		t.Fatal("want an error")
	}
}

// One action with a new PATH and an edited file: undoing either alone still leaves a miss.
// Replays by hand: neither 1 s, either or both 40 s. Each gets (39+0)/2 = 19.5 s and saves 0 alone.
func TestTwoReasonsForOneMissShareIt(t *testing.T) {
	base := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 1, true)}
	slow := []*execlog.Spawn{sp("//a", "a.c:2", "a.o:2", 0, 0, 40, false)}
	base[0].Env["PATH"], slow[0].Env["PATH"] = "/usr/bin", "/opt/ci/bin"
	r := analyze(t, base, slow)
	for _, id := range []string{"env", "source"} {
		f := factor(t, r, id)
		near(t, id, f.Seconds, 19.5)
		near(t, id+" alone", f.Alone, 0)
	}
	if d := factor(t, r, "source").Evidence[0].Detail; !strings.Contains(d, "a.c") {
		t.Errorf("source evidence does not name the file: %q", d)
	}
}

// The build itself sent more work to the pool, so the wait may be partly its own doing.
func TestQueueSaysWhenTheBuildSentMoreWork(t *testing.T) {
	base, slow := twoStep()
	if f := factor(t, analyze(t, base, slow), "queue"); !strings.Contains(f.Fix, "2 actions, against 0 before") {
		t.Errorf("%q", f.Fix)
	}
}

func TestSecretsInsideAddressesAreHidden(t *testing.T) {
	base, slow := twoStep()
	base[0].Env["PROXY"], slow[0].Env["PROXY"] = "http://u:pass1@proxy", "http://u:zebra@proxy"
	delete(base[0].Env, "PATH")
	delete(slow[0].Env, "PATH")
	if d := factor(t, analyze(t, base, slow), "env").Evidence[0].Detail; strings.Contains(d, "zebra") {
		t.Errorf("password echoed: %s", d)
	}
}

// Baseline: a 1 s, then t 100 s. The slow log stops after a, which took 40 s: 39 s slower, not faster.
func TestCutOffLogIsComparedOnSharedActionsOnly(t *testing.T) {
	short := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 40, false)}
	whole := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 1, true), sp("//t", "a.o:1", "t.log:1", 1, 0, 100, false)}
	near(t, "delta", analyze(t, Within(whole, short), short).Delta, 39)

	// The other way round: actions after the break in the baseline are not new work.
	if kept := Within([]*execlog.Spawn{short[0], whole[1]}, whole[:1]); len(kept) != 1 || kept[0].Label != "//a" {
		t.Errorf("kept %d actions", len(kept))
	}
}

func TestAnUnexplainedKeyChangeIsChargedToNoOne(t *testing.T) {
	base := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 1, true)}
	slow := []*execlog.Spawn{sp("//a", "a.c:1", "a.o:1", 0, 0, 40, false)}
	base[0].Digest, slow[0].Digest = "k1", "k2"
	r := analyze(t, base, slow)
	if r.Verdict != "unclear" || len(r.Factors) != 0 || !strings.Contains(strings.Join(r.Warnings, " "), "charged to no one") {
		t.Errorf("%s %+v %v", r.Verdict, r.Factors, r.Warnings)
	}
}
