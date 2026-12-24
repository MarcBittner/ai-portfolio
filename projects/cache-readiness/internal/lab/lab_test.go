package lab_test

// These tests run real redis-server processes. CI sets CACHECHECK_REQUIRE_REDIS
// so that a missing binary fails instead of skipping.

import (
	"context"
	"os"
	"os/exec"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/lab"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

func start(t *testing.T) (*lab.Lab, context.Context) {
	t.Helper()
	if _, err := exec.LookPath("redis-server"); err != nil {
		if os.Getenv("CACHECHECK_REQUIRE_REDIS") != "" {
			t.Fatal("redis-server is required")
		}
		t.Skip("redis-server not found")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Minute)
	// nodes.conf is fsynced on every slot move: keep it in memory, as the container does.
	dir, err := os.MkdirTemp("/dev/shm", "cachecheck-test-")
	if err != nil {
		dir = t.TempDir()
	}
	t.Cleanup(func() { os.RemoveAll(dir) })
	l := lab.New(lab.Config{Dir: dir, BasePort: 7301})
	l.FullRate.Store(600)
	if err := l.Start(ctx); err != nil {
		cancel()
		t.Fatal(err)
	}
	t.Cleanup(func() { cancel(); l.Cluster.Stop() })
	return l, ctx
}

func collect(t *testing.T, l *lab.Lab, ctx context.Context, user, pass string) *snapshot.Snapshot {
	t.Helper()
	s, err := snapshot.Collect(ctx, snapshot.Options{Addr: lab.Addr(7301), User: user, Password: pass, Window: time.Second})
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func verdicts(r checks.Report) map[string]checks.Finding {
	m := map[string]checks.Finding{}
	for _, f := range r.Findings {
		m[f.ID] = f
	}
	return m
}

func review(t *testing.T, l *lab.Lab, ctx context.Context) map[string]checks.Finding {
	l.Watch()
	time.Sleep(1500 * time.Millisecond)
	s := collect(t, l, ctx, "cachecheck", l.Cluster.ReadPass)
	return verdicts(checks.Review(checks.Input{Snap: s, Now: time.Now(), NodeTimeoutMS: 2000}))
}

func act(t *testing.T, l *lab.Lab, ctx context.Context, kind string) *lab.Run {
	t.Helper()
	if _, err := l.Do(kind, "test"); err != nil {
		t.Fatal(err)
	}
	for {
		r := l.State(1 << 62).Run
		if r.State != "running" {
			if r.State != "done" {
				t.Fatalf("%s: %s: %v", kind, r.State, r.Events)
			}
			return r
		}
		select {
		case <-ctx.Done():
			t.Fatalf("%s did not finish: %v", kind, r.Events)
		case <-time.After(200 * time.Millisecond):
		}
	}
}

func cell(t *testing.T, r *lab.Run, table, row, col string) string {
	t.Helper()
	for _, tb := range r.Tables {
		if !strings.HasPrefix(tb.Title, table) {
			continue
		}
		c := slices.Index(tb.Cols, col)
		for _, x := range tb.Rows {
			if strings.HasPrefix(x[0], row) && c >= 0 {
				return x[c]
			}
		}
	}
	t.Fatalf("no cell %s / %s / %s in %+v", table, row, col, r.Tables)
	return ""
}

func number(t *testing.T, s string) float64 {
	t.Helper()
	v, err := strconv.ParseFloat(strings.TrimSuffix(strings.Fields(s)[0], "%"), 64)
	if err != nil {
		t.Fatal(err)
	}
	return v
}

func TestReviewAgainstARealCluster(t *testing.T) {
	l, ctx := start(t)

	t.Run("a healthy cluster has no failing check", func(t *testing.T) {
		for id, f := range review(t, l, ctx) {
			if f.Verdict == checks.Fail || f.Verdict == checks.Warn || f.Incomplete {
				t.Errorf("false positive %s: %s %v %v", id, f.Summary, f.Evidence, f.Unchecked)
			}
		}
	})

	t.Run("the collector only reads", func(t *testing.T) {
		for _, p := range l.Cluster.Base() {
			if err := l.Cluster.Admin(p).ConfigResetStat(ctx).Err(); err != nil {
				t.Fatal(err)
			}
		}
		l.FullRate.Store(0)
		l.IdleRate.Store(0)
		time.Sleep(time.Second)
		s := collect(t, l, ctx, "cachecheck", l.Cluster.ReadPass)
		if len(s.Gaps) != 0 {
			t.Errorf("not collected: %v", s.Gaps)
		}
		for _, p := range l.Cluster.Base() {
			stats, err := l.Cluster.Admin(p).Info(ctx, "commandstats").Result()
			if err != nil {
				t.Fatal(err)
			}
			var usec int
			for _, m := range regexp.MustCompile(`cmdstat_(info|scan|ttl|type|memory\|usage|slowlog\|get|cluster\|info|cluster\|shards|ping|readonly|hello):calls=\d+,usec=(\d+)`).FindAllStringSubmatch(stats, -1) {
				n, _ := strconv.Atoi(m[2])
				usec += n
			}
			t.Logf("node %d: %.1f ms of command time for one review (%d keys sampled per shard)", p, float64(usec)/1000, s.Shards[0].Sample.Scanned)
			for _, bad := range []string{"cmdstat_keys:", "cmdstat_monitor:", "cmdstat_config|get:", "cmdstat_del:", "cmdstat_flushall:", "cmdstat_config|set:"} {
				if strings.Contains(stats, bad) {
					t.Errorf("node %d saw %s", p, bad)
				}
			}
		}
		ro := redis.NewClient(&redis.Options{Addr: lab.Addr(7301), Username: "cachecheck", Password: l.Cluster.ReadPass, DisableIdentity: true})
		defer ro.Close()
		for _, cmd := range [][]any{{"set", "x", 1}, {"keys", "*"}, {"config", "get", "*"}, {"monitor"}, {"get", "x"}, {"flushall"}, {"cluster", "failover"}} {
			if err := ro.Do(ctx, cmd...).Err(); err == nil || !strings.Contains(err.Error(), "NOPERM") {
				t.Errorf("%v: %v", cmd, err)
			}
		}
		for _, n := range s.Shards[0].Sample.Top {
			if strings.Contains(n.Pattern, "9e3779b9") {
				t.Errorf("key name not masked: %s", n.Pattern)
			}
		}
		l.FullRate.Store(600)
		l.IdleRate.Store(40)
	})

	t.Run("the Terraform module's review user is enough", func(t *testing.T) {
		tf, err := os.ReadFile("../../infra/terraform/modules/elasticache-cluster/main.tf")
		if err != nil {
			t.Fatal(err)
		}
		_, block, _ := strings.Cut(string(tf), "review_access_string = join(")
		block, _, _ = strings.Cut(block, "])")
		var rules []string
		for _, q := range regexp.MustCompile(`"([^" ]+)"`).FindAllStringSubmatch(block, -1) {
			rules = append(rules, q[1])
		}
		for _, p := range l.Cluster.All() {
			args := []any{"acl", "setuser", "module", "reset", "on", ">pw"}
			for _, r := range rules {
				args = append(args, r)
			}
			if err := l.Cluster.Admin(p).Do(ctx, args...).Err(); err != nil {
				t.Fatalf("%v: %v", rules, err)
			}
		}
		if s := collect(t, l, ctx, "module", "pw"); len(s.Gaps) != 0 || s.Shards[0].Sample == nil || s.Shards[0].Sample.Scanned == 0 {
			t.Fatalf("with %v: %v", rules, s.Gaps)
		}
	})

	t.Run("without SLOWLOG the check is not checked, not passed", func(t *testing.T) {
		for _, p := range l.Cluster.All() {
			rules := strings.Fields(strings.ReplaceAll(lab.ReadOnlyRules, " +slowlog|get", ""))
			args := []any{"acl", "setuser", "narrow", "on", ">pw"}
			for _, r := range rules {
				args = append(args, r)
			}
			if err := l.Cluster.Admin(p).Do(ctx, args...).Err(); err != nil {
				t.Fatal(err)
			}
		}
		s := collect(t, l, ctx, "narrow", "pw")
		f := verdicts(checks.Review(checks.Input{Snap: s}))["SL1"]
		if f.Verdict != checks.NotChecked {
			t.Fatalf("SL1 = %s %s", f.Verdict, f.Summary)
		}
	})

	t.Run("a frozen primary is not Ready", func(t *testing.T) {
		var got checks.Report
		l.OnFrozen = func(ctx context.Context, _ *lab.Run) (string, error) {
			got = checks.Review(checks.Input{Snap: collect(t, l, ctx, "cachecheck", l.Cluster.ReadPass), Now: time.Now()})
			return got.Overall, nil
		}
		act(t, l, ctx, "freeze")
		if f := verdicts(got)["FO1"]; got.Overall != checks.NotReady || !strings.Contains(f.Summary, "did not answer") {
			t.Fatalf("%s, FO1 = %s %s %v", got.Overall, f.Verdict, f.Summary, f.Evidence)
		}
		for _, id := range []string{"FO3", "MEM1", "MEM3", "MEM4", "CPU1", "SK1", "SK2", "SL1"} {
			if f := verdicts(got)[id]; f.Verdict == checks.Pass {
				t.Errorf("%s passed with a shard unread: %s", id, f.Summary)
			}
		}
		if ok, why := l.Cluster.Healthy(ctx); !ok {
			t.Fatalf("not healthy after the freeze: %v", why)
		}
	})

	t.Run("Redis time is reported apart from the wait on the store", func(t *testing.T) {
		l.Watch()
		time.Sleep(3 * time.Second)
		pts := l.State(0).Points
		p := pts[len(pts)-1]
		t.Logf("lookup p50 %.2f p99 %.2f ms, Redis p99 %.2f ms", p.P50, p.P99, p.RedisP99)
		if p.RedisP99 <= 0 || p.RedisP99 >= p.P99 {
			t.Errorf("Redis p99 %.2f ms beside a lookup p99 of %.2f ms", p.RedisP99, p.P99)
		}
	})

	t.Run("a dead replica fails FO1", func(t *testing.T) {
		l.Cluster.Kill(7304)
		if f := review(t, l, ctx)["FO1"]; f.Verdict != checks.Fail {
			t.Fatalf("FO1 = %s %v", f.Verdict, f.Evidence)
		}
		act(t, l, ctx, "reset")
	})

	t.Run("make it risky, fix it", func(t *testing.T) {
		act(t, l, ctx, "risky")
		got := review(t, l, ctx)
		for _, id := range []string{"FO1", "MEM3", "SK1"} {
			if got[id].Verdict != checks.Fail {
				t.Errorf("%s = %s %s", id, got[id].Verdict, got[id].Summary)
			}
		}
		if !strings.Contains(got["SK2"].Summary, "{cust:acme}") {
			t.Errorf("SK2 does not name the tag: %s", got["SK2"].Summary)
		}
		act(t, l, ctx, "fix")
		for id, f := range review(t, l, ctx) {
			if f.Verdict == checks.Fail {
				t.Errorf("after the fix %s: %s", id, f.Summary)
			}
		}
		act(t, l, ctx, "reset")
	})

	t.Run("proof: a primary dies", func(t *testing.T) {
		r := act(t, l, ctx, "failover")
		for _, round := range []string{"A", "B"} {
			// "1.0 s" style never appears under 10 s, so the figure is in ms.
			if after := number(t, cell(t, r, "Measured", round, "PFAIL")); after < 2000 {
				t.Errorf("round %s was suspected after %v ms, before the node timeout", round, after)
			}
		}
		for _, e := range r.Events {
			if strings.Contains(e.Text, "suspects") || strings.Contains(e.Text, "heard from") || strings.Contains(e.Text, "not valid") {
				t.Log(e.Text)
			}
		}
		if lost := number(t, cell(t, r, "Measured", "A", "of them lost")); lost == 0 {
			t.Error("the broken link must lose acknowledged writes without WAIT")
		}
		if lost := number(t, cell(t, r, "Measured", "B", "of them lost")); lost != 0 {
			t.Errorf("lost %v writes that WAIT had confirmed", lost)
		}
		if e := number(t, cell(t, r, "Measured", "C", "caller errors")); e != 0 {
			t.Errorf("planned failover: %v errors", e)
		}
	})

	t.Run("proof: eviction policies", func(t *testing.T) {
		r := act(t, l, ctx, "eviction")
		for _, tb := range r.Tables {
			t.Log(tb.Title, tb.Rows)
		}
		if number(t, cell(t, r, "Phase 2", "split", "session writes refused")) != 0 || number(t, cell(t, r, "Phase 2", "split", "identity records silently gone")) != 0 {
			t.Error("the split set-up should keep sessions and never drop an identity record")
		}
		if number(t, cell(t, r, "Phase 2", "volatile-lru", "session writes refused")) == 0 || number(t, cell(t, r, "Phase 2", "allkeys-lru", "identity records silently gone")) == 0 {
			t.Error("phase 2 should show volatile refusing writes and allkeys forgetting")
		}
		if number(t, cell(t, r, "Phase 1", "volatile-lru", "wrongly treated as new")) != 0 {
			t.Error("volatile-lru should lose no device while the records fit")
		}
		if number(t, cell(t, r, "Phase 1", "allkeys-lru", "wrongly treated as new")) == 0 {
			t.Error("allkeys-lru should forget devices")
		}
		if number(t, cell(t, r, "Phase 1", "split", "wrongly treated as new")) != 0 || number(t, cell(t, r, "Phase 1", "split", "failed writes")) != 0 {
			t.Error("the split set-up should keep devices and writes")
		}
	})

	t.Run("proof: one hot shard", func(t *testing.T) {
		// The finding that links here comes from the risky state, where a replica is dead.
		act(t, l, ctx, "risky")
		began := time.Now()
		r := act(t, l, ctx, "hotkey")
		if d := time.Since(began); d > 90*time.Second {
			t.Errorf("the proof took %s from the risky state", d)
		}
		four, split := number(t, cell(t, r, "Commands", "one tag, 4", "max / mean")), number(t, cell(t, r, "Commands", "32 tags", "max / mean"))
		if four < 1.8 || split > 1.5 {
			t.Errorf("adding a shard: %v, splitting the key: %v", four, split)
		}
	})

	t.Run("proof: add a shard under load", func(t *testing.T) {
		r := act(t, l, ctx, "scaling")
		for _, phase := range []string{"scale out", "scale back"} {
			e, n := number(t, cell(t, r, "Each", phase, "errors")), number(t, cell(t, r, "Each", phase, "requests"))
			t.Logf("%s: %v errors in %v requests", phase, e, n)
			// A few redirected requests can fail; a broken reshard fails far more than this.
			if e > n/100 {
				t.Errorf("%s: %v errors in %v requests", phase, e, n)
			}
		}
		if number(t, cell(t, r, "Each", "scale out", "MOVED")) == 0 {
			t.Error("no MOVED seen while slots moved")
		}
		said := strings.Join(r.Summary, "\n")
		for _, phase := range []string{"before, 3 shards", "scale out to 4", "after, 4 shards", "scale back in to 3"} {
			for _, col := range []string{"Redis p99 ms", "lookup p99 ms"} {
				if want := phase + " " + cell(t, r, "Each", phase, col) + " ms"; !strings.Contains(said, want) {
					t.Errorf("the summary does not say %q: %s", want, said)
				}
			}
		}
		t.Log(said)
	})

	t.Run("proof: cold cache", func(t *testing.T) {
		// The store answers 400 a second, so the full rate is needed to flood it.
		l.FullRate.Store(1200)
		defer l.FullRate.Store(600)
		r := act(t, l, ctx, "coldcache")
		if shed := number(t, cell(t, r, "Cold", "coalescing", "shed at once (429)")); shed == 0 {
			t.Error("protection refused nothing while the store was flooded")
		}
		bare, guarded := number(t, cell(t, r, "Cold", "no protection", "longest store queue")), number(t, cell(t, r, "Cold", "coalescing", "longest store queue"))
		if guarded >= bare/2 {
			t.Errorf("store queue %v with protection, %v without", guarded, bare)
		}
	})

	t.Run("a traced lookup includes its Redis calls", func(t *testing.T) {
		tr, err := l.TraceOne(ctx)
		if err != nil {
			t.Fatal(err)
		}
		if len(tr.Spans) < 3 {
			t.Fatalf("only %d span(s): %+v", len(tr.Spans), tr.Spans)
		}
	})

	t.Run("overhead of a review on the service", func(t *testing.T) {
		l.Watch()
		time.Sleep(2 * time.Second)
		measure := func(during func()) lab.Stats {
			stop := l.Load.Listen()
			end := time.Now().Add(4 * time.Second)
			for time.Now().Before(end) {
				l.Watch()
				during()
			}
			return lab.Summarise(stop())
		}
		without := measure(func() { time.Sleep(100 * time.Millisecond) })
		with := measure(func() { collect(t, l, ctx, "cachecheck", l.Cluster.ReadPass) })
		t.Logf("p99 without a review %.1f ms, with reviews back to back %.1f ms (%d and %d requests)", without.P99, with.P99, without.Requests, with.Requests)
	})

	ok, why := l.Cluster.Healthy(ctx)
	if !ok {
		t.Fatalf("not healthy at the end: %v", why)
	}
}
