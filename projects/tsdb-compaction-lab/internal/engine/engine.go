package engine

import (
	"container/list"
	"fmt"
	"math"
	"sort"
	"sync"
	"time"
)

type Options struct {
	FlushPoints   int
	Fanout        int
	RetentionSecs int64
}

type Modes struct {
	// LeakyCache reproduces an unbounded query-result cache.
	LeakyCache bool `json:"leaky_cache"`
	// CoarseLock reproduces compaction merging while holding the write lock.
	CoarseLock bool `json:"coarse_lock"`
}

type Engine struct {
	mu     sync.RWMutex
	opts   Options
	mem    map[string][]Point
	memN   int
	segs   []*Segment
	nextID int
	maxT   int64
	modes  Modes

	cacheMu  sync.Mutex
	cacheLRU *list.List
	cacheMap map[string]*list.Element
	cacheCap int

	stats Stats
}

type Stats struct {
	Written        int64 `json:"points_written"`
	FlushedBytes   int64 `json:"flushed_bytes"`
	CompactedBytes int64 `json:"compaction_bytes_written"`
	Compactions    int   `json:"compactions"`
	Dropped        int64 `json:"points_dropped_retention"`
	Deduped        int64 `json:"points_deduped"`
}

type cacheEntry struct {
	key     string
	buckets []Bucket
	scanned []Point
}

func New(o Options) *Engine {
	if o.FlushPoints == 0 {
		o.FlushPoints = 20000
	}
	if o.Fanout == 0 {
		o.Fanout = 4
	}
	return &Engine{opts: o, mem: map[string][]Point{}, cacheLRU: list.New(), cacheMap: map[string]*list.Element{}, cacheCap: 32, nextID: 1}
}

func (e *Engine) SetModes(m Modes) {
	e.mu.Lock()
	e.modes = m
	e.mu.Unlock()
}

func (e *Engine) Modes() Modes {
	e.mu.RLock()
	defer e.mu.RUnlock()
	return e.modes
}

func (e *Engine) Write(series string, pts []Point) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.mem[series] = append(e.mem[series], pts...)
	e.memN += len(pts)
	e.stats.Written += int64(len(pts))
	for _, p := range pts {
		if p.TS > e.maxT {
			e.maxT = p.TS
		}
	}
	if e.memN >= e.opts.FlushPoints {
		e.flushLocked()
	}
}

func (e *Engine) Flush() {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.flushLocked()
}

func (e *Engine) flushLocked() {
	if e.memN == 0 {
		return
	}
	data := map[string][]Point{}
	for name, pts := range e.mem {
		data[name] = mergeSorted(pts)
	}
	s := newSegment(e.nextID, 0, data)
	e.nextID++
	e.segs = append(e.segs, s)
	e.stats.FlushedBytes += int64(s.bytes)
	e.mem = map[string][]Point{}
	e.memN = 0
}

type QueryStats struct {
	SegmentsTouched int   `json:"segments_touched"`
	SegmentsPruned  int   `json:"segments_pruned"`
	PointsScanned   int   `json:"points_scanned"`
	Micros          int64 `json:"micros"`
	CacheHit        bool  `json:"cache_hit"`
}

type Bucket struct {
	Start int64   `json:"start"`
	Value float64 `json:"value"`
	N     int     `json:"n"`
}

func (e *Engine) Query(series string, from, to, window int64, agg string) ([]Bucket, QueryStats) {
	t0 := time.Now()
	key := fmt.Sprintf("%s|%d|%d|%d|%s", series, from, to, window, agg)
	if b, ok := e.cacheGet(key); ok {
		return b, QueryStats{CacheHit: true, Micros: time.Since(t0).Microseconds()}
	}
	e.mu.RLock()
	var st QueryStats
	var runs [][]Point
	for _, s := range e.segs {
		if !s.overlaps(from, to) {
			st.SegmentsPruned++
			continue
		}
		st.SegmentsTouched++
		r := s.read(series, from, to)
		st.PointsScanned += len(r)
		runs = append(runs, r)
	}
	if mem := e.mem[series]; len(mem) > 0 {
		var r []Point
		for _, p := range mem {
			if p.TS >= from && p.TS <= to {
				r = append(r, p)
			}
		}
		runs = append(runs, r)
	}
	leaky := e.modes.LeakyCache
	e.mu.RUnlock()

	merged := mergeSorted(runs...)
	out := downsample(merged, from, window, agg)
	e.cachePut(key, out, merged, leaky)
	st.Micros = time.Since(t0).Microseconds()
	return out, st
}

func downsample(pts []Point, from, window int64, agg string) []Bucket {
	if window <= 0 {
		window = 60
	}
	byStart := map[int64][]float64{}
	for _, p := range pts {
		start := from + (p.TS-from)/window*window
		byStart[start] = append(byStart[start], p.V)
	}
	out := make([]Bucket, 0, len(byStart))
	for start, vs := range byStart {
		var v float64
		switch agg {
		case "max":
			v = math.Inf(-1)
			for _, x := range vs {
				v = math.Max(v, x)
			}
		case "min":
			v = math.Inf(1)
			for _, x := range vs {
				v = math.Min(v, x)
			}
		case "count":
			v = float64(len(vs))
		default:
			var sum float64
			for _, x := range vs {
				sum += x
			}
			v = sum / float64(len(vs))
		}
		out = append(out, Bucket{Start: start, Value: math.Round(v*1000) / 1000, N: len(vs)})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Start < out[j].Start })
	return out
}

func (e *Engine) cacheGet(key string) ([]Bucket, bool) {
	e.cacheMu.Lock()
	defer e.cacheMu.Unlock()
	el, ok := e.cacheMap[key]
	if !ok {
		return nil, false
	}
	e.cacheLRU.MoveToFront(el)
	return el.Value.(*cacheEntry).buckets, true
}

// cachePut keeps the scanned points next to the buckets (the part that makes a leak visible in the heap).
// Without a bound the cache grows with every distinct query.
func (e *Engine) cachePut(key string, b []Bucket, scanned []Point, unbounded bool) {
	e.cacheMu.Lock()
	defer e.cacheMu.Unlock()
	if el, ok := e.cacheMap[key]; ok {
		e.cacheLRU.MoveToFront(el)
		return
	}
	e.cacheMap[key] = e.cacheLRU.PushFront(&cacheEntry{key: key, buckets: b, scanned: scanned})
	for !unbounded && e.cacheLRU.Len() > e.cacheCap {
		last := e.cacheLRU.Back()
		e.cacheLRU.Remove(last)
		delete(e.cacheMap, last.Value.(*cacheEntry).key)
	}
}

func (e *Engine) CacheEntries() int {
	e.cacheMu.Lock()
	defer e.cacheMu.Unlock()
	return e.cacheLRU.Len()
}

func (e *Engine) CacheReset() {
	e.cacheMu.Lock()
	e.cacheLRU.Init()
	e.cacheMap = map[string]*list.Element{}
	e.cacheMu.Unlock()
}

type SegmentInfo struct {
	ID     int   `json:"id"`
	Level  int   `json:"level"`
	MinT   int64 `json:"min_t"`
	MaxT   int64 `json:"max_t"`
	Points int   `json:"points"`
	Bytes  int   `json:"bytes"`
	Series int   `json:"series"`
}

type State struct {
	Segments      []SegmentInfo `json:"segments"`
	MemPoints     int           `json:"memtable_points"`
	StoredPoints  int           `json:"stored_points"`
	EncodedBytes  int           `json:"encoded_bytes"`
	RawBytes      int           `json:"raw_bytes_equivalent"`
	WriteAmp      float64       `json:"write_amplification"`
	Stats         Stats         `json:"stats"`
	Modes         Modes         `json:"modes"`
	CacheEntries  int           `json:"cache_entries"`
	SeriesNames   []string      `json:"series"`
	MaxT          int64         `json:"max_t"`
	RetentionSecs int64         `json:"retention_secs"`
}

func (e *Engine) State() State {
	e.mu.RLock()
	st := State{MemPoints: e.memN, Stats: e.stats, Modes: e.modes, MaxT: e.maxT, RetentionSecs: e.opts.RetentionSecs, Segments: []SegmentInfo{}}
	names := map[string]bool{}
	for _, s := range e.segs {
		st.Segments = append(st.Segments, SegmentInfo{s.ID, s.Level, s.MinT, s.MaxT, s.points, s.bytes, len(s.cols)})
		st.StoredPoints += s.points
		st.EncodedBytes += s.bytes
		for n := range s.cols {
			names[n] = true
		}
	}
	for n := range e.mem {
		names[n] = true
	}
	e.mu.RUnlock()
	st.RawBytes = st.StoredPoints * 16
	if st.Stats.FlushedBytes > 0 {
		st.WriteAmp = math.Round(float64(st.Stats.FlushedBytes+st.Stats.CompactedBytes)/float64(st.Stats.FlushedBytes)*100) / 100
	}
	for n := range names {
		st.SeriesNames = append(st.SeriesNames, n)
	}
	sort.Strings(st.SeriesNames)
	st.CacheEntries = e.CacheEntries()
	return st
}
