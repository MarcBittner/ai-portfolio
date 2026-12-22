package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"
	"time"
)

func testStore(t *testing.T) *Store {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	s, err := OpenStore(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Reset(context.Background()); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.db.Close)
	return s
}

func submit(t *testing.T, s *Store, key string, minutes int) Job {
	t.Helper()
	j, _, err := s.Submit(context.Background(), key, "County court", key+".wav", minutes, "")
	if err != nil {
		t.Fatal(err)
	}
	return j
}

func TestRepeatedUploadQueuesOnce(t *testing.T) {
	s := testStore(t)
	a := submit(t, s, "k", 3)
	b, created, err := s.Submit(context.Background(), "k", "County court", "k.wav", 3, "")
	if err != nil || created || b.ID != a.ID {
		t.Fatalf("repeat: created=%v id=%d want %d err=%v", created, b.ID, a.ID, err)
	}
}

func TestConcurrentClaimsNeverShareAJob(t *testing.T) {
	s := testStore(t)
	for i := range 20 {
		submit(t, s, "k"+itoa(i), 1)
	}
	var mu sync.Mutex
	seen := map[int64]int{}
	var wg sync.WaitGroup
	for w := range 8 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for {
				j, ok, err := s.Claim(context.Background(), w, time.Minute)
				if err != nil || !ok {
					return
				}
				mu.Lock()
				seen[j.ID]++
				mu.Unlock()
			}
		}()
	}
	wg.Wait()
	if len(seen) != 20 {
		t.Fatalf("claimed %d of 20", len(seen))
	}
	for id, n := range seen {
		if n != 1 {
			t.Fatalf("job %d claimed %d times", id, n)
		}
	}
}

func TestExpiredLeaseMovesTheJobAndFencesTheOldWorker(t *testing.T) {
	s, ctx := testStore(t), context.Background()
	submit(t, s, "k", 2)
	old, _, err := s.Claim(ctx, 1, 10*time.Millisecond)
	if err != nil {
		t.Fatal(err)
	}
	time.Sleep(30 * time.Millisecond)
	fresh, ok, err := s.Claim(ctx, 2, time.Minute)
	if err != nil || !ok || fresh.ID != old.ID || fresh.Attempts != 2 {
		t.Fatalf("reclaim: %+v ok=%v err=%v", fresh, ok, err)
	}
	segs := []Segment{{Seq: 0, Text: "a"}, {Seq: 1, Start: 60, Text: "b"}}
	if err := s.Complete(ctx, old, segs); !errors.Is(err, errStale) {
		t.Fatalf("old worker wrote: %v", err)
	}
	if err := s.Complete(ctx, fresh, segs); err != nil {
		t.Fatal(err)
	}
	if err := s.Complete(ctx, fresh, segs); !errors.Is(err, errStale) {
		t.Fatalf("second write accepted: %v", err)
	}
	_, _, got, err := s.Detail(ctx, fresh.ID)
	if err != nil || len(got) != 2 {
		t.Fatalf("segments %d err=%v", len(got), err)
	}
}

func TestParkedAfterThreeFailuresThenRequeued(t *testing.T) {
	s, ctx := testStore(t), context.Background()
	submit(t, s, "k", 1)
	var j Job
	for range maxAttempts {
		var ok bool
		var err error
		j, ok, err = s.Claim(ctx, 1, time.Minute)
		if err != nil || !ok {
			t.Fatalf("claim: ok=%v err=%v", ok, err)
		}
		if err := s.Fail(ctx, j, errors.New("boom"), 0); err != nil {
			t.Fatal(err)
		}
	}
	got, _, _, _ := s.Detail(ctx, j.ID)
	if got.State != "dead" {
		t.Fatalf("state %s", got.State)
	}
	if err := s.Requeue(ctx, j.ID); err != nil {
		t.Fatal(err)
	}
	if err := s.Requeue(ctx, j.ID); err == nil {
		t.Fatal("requeued a job that was not parked")
	}
}

func TestAutoscalerFollowsBacklogWithinBounds(t *testing.T) {
	c := DefaultConfig()
	auto := policies[0]
	for _, x := range []struct{ minutes, open, want int }{{0, 0, 1}, {10, 1, 1}, {400, 10, 3}, {1620, 40, 8}, {1000, 2, 2}} {
		if got := desiredWorkers(auto, x.minutes, x.open, c); got != x.want {
			t.Errorf("backlog %d open %d: %d workers, want %d", x.minutes, x.open, got, x.want)
		}
	}
	if desiredWorkers(policies[2], 0, 0, c) != 8 {
		t.Error("fixed fleet must not shrink")
	}
}

func TestBatchSurvivesACrashAndEndsWithOneBrokenFile(t *testing.T) {
	s := testStore(t)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	cfg := Config{PerMinute: 2 * time.Millisecond, Lease: 300 * time.Millisecond, Backoff: 20 * time.Millisecond,
		Tick: 10 * time.Millisecond, TargetClear: 300 * time.Millisecond, IdleBeforeShrink: 50 * time.Millisecond}
	p := NewPool(s, SimEngine{PerMinute: cfg.PerMinute}, cfg)
	p.Start(ctx)
	if err := p.SendBatch(ctx); err != nil {
		t.Fatal(err)
	}
	deadline := time.Now().Add(20 * time.Second)
	crashed := false
	for time.Now().Before(deadline) {
		if !crashed {
			_, err := p.Crash(ctx)
			crashed = err == nil
		}
		jobs, err := s.Jobs(ctx)
		if err != nil {
			t.Fatal(err)
		}
		st := p.State(jobs)
		if len(st.Runs) == 1 && st.Runs[0].Done {
			if !crashed || st.Done != 39 || st.Dead != 1 || st.Duplicates != 1 || st.Runs[0].PeakWorkers < 2 || st.Runs[0].Cost <= 0 {
				t.Fatalf("crashed=%v %+v run=%+v", crashed, st.Runs, st.Runs[0])
			}
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatal("batch did not finish")
}

func TestBatchedWriteUsesOneStatement(t *testing.T) {
	s := testStore(t)
	res, err := s.MeasureWrites(context.Background(), 200)
	if err != nil || len(res) != 2 || res[0].Statements != 200 || res[1].Statements != 1 {
		t.Fatalf("%+v %v", res, err)
	}
}

func TestSubmitAPIRejectsBadInputAndRepeatsSafely(t *testing.T) {
	s := testStore(t)
	h := Handler(s, NewPool(s, SimEngine{}, DefaultConfig()), "web/dist")
	post := func(key, body string) int {
		r := httptest.NewRequest(http.MethodPost, "/api/jobs", strings.NewReader(body))
		r.Header.Set("Idempotency-Key", key)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w.Code
	}
	good := `{"customer":"Podcast studio","file":"e.mp3","minutes":30}`
	for _, x := range []struct {
		key, body string
		want      int
	}{{"", good, 400}, {"a", `{"minutes":0}`, 400}, {"a", good, 201}, {"a", good, 200}} {
		if got := post(x.key, x.body); got != x.want {
			t.Errorf("key %q body %s: %d want %d", x.key, x.body, got, x.want)
		}
	}
}
