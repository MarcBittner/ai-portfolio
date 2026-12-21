package engine

import (
	"sync"
	"testing"
	"time"
)

func fill(e *Engine, series string, from, n int, v float64) {
	pts := make([]Point, n)
	for i := range pts {
		pts[i] = Point{TS: int64(from + i*10), V: v}
	}
	e.Write(series, pts)
	e.Flush()
}

func TestNewestWriteWinsAfterCompaction(t *testing.T) {
	e := New(Options{Fanout: 2})
	fill(e, "cpu", 1000, 50, 1)
	fill(e, "cpu", 1000, 50, 9)
	before, _ := e.Query("cpu", 1000, 1500, 600, "mean")
	r := e.Compact(false)
	e.CacheReset()
	after, st := e.Query("cpu", 1000, 1500, 600, "mean")
	if r.Deduped != 50 || r.Merged != 2 {
		t.Fatalf("expected 50 deduped from 2 segments, got %+v", r)
	}
	if before[0].Value != 9 || after[0].Value != 9 || st.SegmentsTouched != 1 {
		t.Fatalf("newest value must win: before=%v after=%v touched=%d", before, after, st.SegmentsTouched)
	}
}

func TestTimeRangePrunesSegments(t *testing.T) {
	e := New(Options{})
	fill(e, "cpu", 0, 10, 1)
	fill(e, "cpu", 10000, 10, 1)
	fill(e, "cpu", 20000, 10, 1)
	_, st := e.Query("cpu", 10000, 10090, 60, "mean")
	if st.SegmentsTouched != 1 || st.SegmentsPruned != 2 {
		t.Fatalf("got %+v", st)
	}
}

func TestRetentionDropsOldPoints(t *testing.T) {
	e := New(Options{Fanout: 2, RetentionSecs: 500})
	fill(e, "cpu", 0, 100, 1)
	fill(e, "cpu", 1000, 100, 1)
	r := e.Compact(false)
	if r.Dropped != 149 || r.PointsOut != 51 {
		t.Fatalf("expected the old segment to be dropped, got %+v", r)
	}
}

func TestEncodingShrinksSteadySeries(t *testing.T) {
	e := New(Options{})
	fill(e, "cpu", 0, 1000, 42)
	st := e.State()
	if st.EncodedBytes*4 > st.RawBytes {
		t.Fatalf("expected at least 4x compression, got %d of %d", st.EncodedBytes, st.RawBytes)
	}
}

func TestCacheBoundedOnlyWhenFixed(t *testing.T) {
	run := func(leaky bool) int {
		e := New(Options{})
		fill(e, "cpu", 0, 100, 1)
		e.SetModes(Modes{LeakyCache: leaky})
		for i := 0; i < 200; i++ {
			e.Query("cpu", 0, int64(500+i), 60, "mean")
		}
		return e.CacheEntries()
	}
	if got := run(true); got != 200 {
		t.Fatalf("leaky cache should keep all 200, got %d", got)
	}
	if got := run(false); got != 32 {
		t.Fatalf("fixed cache should hold 32, got %d", got)
	}
}

func TestCompactionDoesNotBlockQueriesWhenFixed(t *testing.T) {
	for _, coarse := range []bool{true, false} {
		e := New(Options{Fanout: 2})
		for i := 0; i < 4; i++ {
			fill(e, "cpu", i*100000, 20000, float64(i))
		}
		e.SetModes(Modes{CoarseLock: coarse})
		var wg sync.WaitGroup
		var res CompactResult
		wg.Add(1)
		go func() { defer wg.Done(); res = e.Compact(true) }()
		wg.Wait()
		held := time.Duration(res.LockMicros) * time.Microsecond
		total := time.Duration(res.Micros) * time.Microsecond
		if coarse && held < total/2 {
			t.Fatalf("coarse mode must hold the lock for most of the merge: held %v of %v", held, total)
		}
		if !coarse && held > total/2 {
			t.Fatalf("fixed mode must hold the lock only for the swap: held %v of %v", held, total)
		}
	}
}
