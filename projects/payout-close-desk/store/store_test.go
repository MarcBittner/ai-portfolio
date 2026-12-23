package store

import (
	"context"
	"errors"
	"os"
	"sync"
	"testing"
)

func open(t *testing.T) (*Store, context.Context) {
	dsn := os.Getenv("MYSQL_DSN")
	if dsn == "" {
		t.Skip("MYSQL_DSN not set")
	}
	s, err := Open(dsn)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { s.Close() })
	ctx := context.Background()
	if err := s.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	return s, ctx
}

func TestCloseNeedsEveryAdjustmentThenLocksThePeriod(t *testing.T) {
	s, ctx := open(t)
	if err := s.ClosePeriod(ctx); !errors.Is(err, ErrNotReady) {
		t.Fatalf("close with open breaks: %v", err)
	}
	st, err := s.State(ctx)
	if err != nil {
		t.Fatal(err)
	}
	for _, b := range st.Breaks {
		if err := s.Post(ctx, b.ID); err != nil {
			t.Fatalf("post %s: %v", b.ID, err)
		}
	}
	if err := s.ClosePeriod(ctx); err != nil {
		t.Fatal(err)
	}
	st, _ = s.State(ctx)
	if !st.Closed || st.Open != 0 || st.Clearing != st.InTransit {
		t.Fatalf("closed=%v open=%d clearing=%d transit=%d", st.Closed, st.Open, st.Clearing, st.InTransit)
	}
	if err := s.Post(ctx, st.Breaks[0].ID); !errors.Is(err, ErrClosed) {
		t.Fatalf("post after close: %v", err)
	}
}

func TestTwoClicksPostOnce(t *testing.T) {
	s, ctx := open(t)
	st, err := s.State(ctx)
	if err != nil {
		t.Fatal(err)
	}
	id := st.Breaks[0].ID
	errs := make([]error, 6)
	var wg sync.WaitGroup
	for i := range errs {
		wg.Add(1)
		go func() {
			defer wg.Done()
			errs[i] = s.Post(ctx, id)
		}()
	}
	wg.Wait()
	ok := 0
	for _, err := range errs {
		switch {
		case err == nil:
			ok++
		case !errors.Is(err, ErrPosted):
			t.Errorf("unexpected: %v", err)
		}
	}
	if ok != 1 {
		t.Fatalf("posted %d times", ok)
	}
}
