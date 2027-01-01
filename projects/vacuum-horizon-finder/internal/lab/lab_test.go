package lab

import (
	"context"
	"errors"
	"os"
	"strings"
	"testing"
	"time"

	"vacuumhorizon/internal/horizon"
)

var ctx = context.Background()

func open(t *testing.T) *Lab {
	t.Helper()
	if _, err := binDir(); err != nil || os.Getuid() == 0 {
		t.Skip("needs a PostgreSQL server and a user other than root: docker build --target check . runs this")
	}
	l := New("/tmp") // a socket path has to stay short
	t.Cleanup(l.Close)
	if err := l.Reset(ctx, 0); err != nil {
		t.Fatal(err)
	}
	return l
}

func state(t *testing.T, l *Lab, g horizon.Goal) State {
	t.Helper()
	st, err := l.State(ctx, g)
	if err != nil {
		t.Fatal(err)
	}
	return st
}

func list(fs []horizon.Finding) string {
	var out []string
	for _, f := range fs {
		out = append(out, f.Name)
	}
	return strings.Join(out, ",")
}

func id(t *testing.T, st State, name string) string {
	t.Helper()
	for _, f := range append(append([]horizon.Finding{}, st.Report.Holders...), st.Report.Cleared...) {
		if f.Name == name {
			return f.ID
		}
	}
	t.Fatalf("no %s in %s / %s", name, list(st.Report.Holders), list(st.Report.Cleared))
	return ""
}

func release(t *testing.T, l *Lab, g horizon.Goal, name, choice string) string {
	t.Helper()
	text, err := l.Release(ctx, id(t, state(t, l, g), name), choice, g)
	if err != nil {
		t.Fatalf("%s: %v", name, err)
	}
	state(t, l, g) // the page reads the state after each step, and that must not clean anything up
	return text
}

// vacuum runs it and checks the prediction against what Postgres itself printed.
func vacuum(t *testing.T, l *Lab, g horizon.Goal) Run {
	t.Helper()
	if err := l.Vacuum(ctx, g); err != nil {
		t.Fatal(err)
	}
	ev := state(t, l, g).Events
	r := *ev[len(ev)-1].Run
	if r.PredictedCutoff != r.ActualCutoff {
		t.Errorf("predicted cutoff %d, Postgres used %d\n%s", r.PredictedCutoff, r.ActualCutoff, r.Output)
	}
	if g == horizon.Space && r.PredictedRows != r.ActualRows {
		t.Errorf("predicted %d rows, Postgres removed %d", r.PredictedRows, r.ActualRows)
	}
	if g == horizon.Freeze && r.PredictedOldest != r.ActualOldest {
		t.Errorf("predicted oldest ID %d, Postgres reports %d", r.PredictedOldest, r.ActualOldest)
	}
	return r
}

func TestRepairInOrderFreesWhatWasPredicted(t *testing.T) {
	t.Parallel()
	l := open(t)
	st := state(t, l, horizon.Space)
	if got := list(st.Report.Holders); got != "weekly-report,payout-7731,checkout-worker" {
		t.Fatalf("holders: %s", got)
	}
	for _, name := range []string{"admin-console", "nightly-export", "search_sync"} {
		if !strings.Contains(list(st.Report.Cleared), name) {
			t.Errorf("%s should be cleared: %s", name, list(st.Report.Cleared))
		}
	}
	if first := st.Events[0].Run; first.ActualRows != 0 || first.StuckRows != 27000 {
		t.Fatalf("the first VACUUM should remove nothing: %+v", first)
	}
	for i, want := range []int64{12000, 9000, 6000} {
		if h := st.Report.Holders[i]; h.Step != want {
			t.Errorf("rung %d frees %d, want %d", i+1, h.Step, want)
		}
	}

	// The popular move: end what has been open longest. It frees nothing.
	if text := release(t, l, horizon.Space, "admin-console", ""); !strings.Contains(text, "did not move") {
		t.Error(text)
	}
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 0 {
		t.Errorf("removed %d", r.ActualRows)
	}

	release(t, l, horizon.Space, "weekly-report", "")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 12000 {
		t.Errorf("removed %d", r.ActualRows)
	}

	payout := id(t, state(t, l, horizon.Space), "payout-7731")
	var no Refusal
	if _, err := l.Release(ctx, payout, "rollback", horizon.Space); !errors.As(err, &no) || !strings.Contains(no.Text, "COMMIT") {
		t.Errorf("rollback against the coordinator: %v", err)
	}
	if got := list(state(t, l, horizon.Space).Report.Holders); got != "payout-7731,checkout-worker" {
		t.Errorf("after the refusal: %s", got)
	}
	release(t, l, horizon.Space, "payout-7731", "commit")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 9000 {
		t.Errorf("removed %d", r.ActualRows)
	}
	if _, err := l.Release(ctx, payout, "commit", horizon.Space); !errors.As(err, &no) {
		t.Errorf("a second press on something gone: %v", err)
	}

	release(t, l, horizon.Space, "checkout-worker", "")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 6000 || r.StuckRows != 0 {
		t.Errorf("%+v", r)
	}
	if err := l.Traffic(ctx); err != nil {
		t.Fatal(err)
	}
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 2000 || r.StuckRows != 0 {
		t.Errorf("after the repair new dead rows should go at once: %+v", r)
	}
	if st = state(t, l, horizon.Space); !st.Report.Clear || st.Table.Free == 0 {
		t.Errorf("%+v %+v", st.Report, st.Table)
	}
}

func TestWrongOrderFreesNothing(t *testing.T) {
	t.Parallel()
	l := open(t)
	release(t, l, horizon.Space, "checkout-worker", "")
	release(t, l, horizon.Space, "payout-7731", "commit")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 0 {
		t.Errorf("removed %d", r.ActualRows)
	}
	release(t, l, horizon.Space, "weekly-report", "")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 27000 {
		t.Errorf("removed %d", r.ActualRows)
	}
}

// For the age of transaction IDs the slot and the other database do count, and Postgres agrees.
func TestFreezeQuestionBlamesOthers(t *testing.T) {
	t.Parallel()
	l := open(t)
	st := state(t, l, horizon.Freeze)
	if got := list(st.Report.Holders); got != "search_sync,nightly-export,weekly-report,payout-7731,checkout-worker" {
		t.Fatalf("holders: %s", got)
	}
	vacuum(t, l, horizon.Freeze)
	last := int64(1 << 40)
	for _, name := range []string{"search_sync", "nightly-export", "weekly-report", "payout-7731", "checkout-worker"} {
		release(t, l, horizon.Freeze, name, "commit")
		r := vacuum(t, l, horizon.Freeze)
		if r.AgeAfter >= last {
			t.Errorf("after %s the age went from %d to %d", name, last, r.AgeAfter)
		}
		last = r.AgeAfter
	}
	if last > 5 {
		t.Errorf("age left: %d", last)
	}
}

func TestResetOnceForTwoVisitorsAndAfterACrash(t *testing.T) {
	t.Parallel()
	l := open(t)
	_, gen := l.Phase()
	errs := make(chan error, 2)
	for range 2 {
		go func() { errs <- l.Reset(ctx, gen) }()
	}
	for range 2 {
		if err := <-errs; err != nil {
			t.Error(err)
		}
	}
	if _, now := l.Phase(); now != gen+1 {
		t.Errorf("generation %d, want %d", now, gen+1)
	}

	_ = l.srv.procs[0].Process.Kill()
	for end := time.Now().Add(10 * time.Second); time.Now().Before(end); time.Sleep(50 * time.Millisecond) {
		if p, _ := l.Phase(); p == "failed" {
			break
		}
	}
	var no Refusal
	if err := l.Vacuum(ctx, horizon.Space); !errors.As(err, &no) {
		t.Errorf("with the primary gone: %v", err)
	}
	if err := l.Reset(ctx, gen); err != nil {
		t.Fatal(err)
	}
	if got := list(state(t, l, horizon.Space).Report.Holders); got != "weekly-report,payout-7731,checkout-worker" {
		t.Errorf("after the rebuild: %s", got)
	}
}

func TestTrafficHasALimit(t *testing.T) {
	t.Parallel()
	l := open(t)
	before := state(t, l, horizon.Space).Report.Stuck
	for range trafficLimit {
		if err := l.Traffic(ctx); err != nil {
			t.Fatal(err)
		}
	}
	var no Refusal
	if err := l.Traffic(ctx); !errors.As(err, &no) {
		t.Errorf("round %d: %v", trafficLimit+1, err)
	}
	r := vacuum(t, l, horizon.Space)
	if r.StuckRows != before+trafficLimit*trafficRows {
		t.Errorf("stuck %d, before %d", r.StuckRows, before)
	}
}

// A writer in another database reaches this table through the replica's feedback. Postgres is the judge.
func TestAWriterInAnotherDatabaseIsPredicted(t *testing.T) {
	t.Parallel()
	l := open(t)
	c, err := l.srv.connect(ctx, primaryPort, "reporting", "other-writer")
	if err != nil {
		t.Fatal(err)
	}
	defer closeConn(c)
	if _, err = c.Exec(ctx, "BEGIN; SELECT pg_current_xact_id()"); err != nil {
		t.Fatal(err)
	}
	if err = l.Traffic(ctx); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"weekly-report", "payout-7731", "checkout-worker"} {
		release(t, l, horizon.Space, name, "commit")
	}
	if got := list(state(t, l, horizon.Space).Report.Holders); got != "other-writer" {
		t.Fatalf("holders: %s", got)
	}
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 27000 || r.StuckRows != 2000 {
		t.Errorf("removed %d, stuck %d", r.ActualRows, r.StuckRows)
	}
	release(t, l, horizon.Space, "other-writer", "")
	if r := vacuum(t, l, horizon.Space); r.ActualRows != 2000 {
		t.Errorf("removed %d", r.ActualRows)
	}
}

func TestTheSnapshotIsOneLine(t *testing.T) {
	t.Parallel()
	l := open(t)
	c, err := l.srv.connect(ctx, primaryPort, "shop", "lab")
	if err != nil {
		t.Fatal(err)
	}
	// Two tables with dead rows: an aggregate of whole rows would put a line break between them.
	if _, err = c.Exec(ctx, "CREATE TABLE spare (i int); INSERT INTO spare VALUES (1); DELETE FROM spare"); err != nil {
		t.Fatal(err)
	}
	closeConn(c)
	for _, port := range []string{primaryPort, replicaPort} {
		c, err := l.srv.connect(ctx, port, "shop", "lab")
		if err != nil {
			t.Fatal(err)
		}
		defer closeConn(c)
		var raw string
		if err = c.QueryRow(ctx, horizon.SnapshotSQL).Scan(&raw); err != nil || strings.Contains(raw, "\n") {
			t.Errorf("%v %s", err, raw)
		}
	}
}
