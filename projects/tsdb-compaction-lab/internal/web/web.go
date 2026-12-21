package web

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"math"
	"net/http"
	"runtime"
	"sort"
	"strconv"
	"sync"
	"time"

	"tsdblab/internal/engine"
)

//go:embed index.html
var indexHTML []byte

const baseTS = 1_700_000_000

type Server struct {
	mu  sync.Mutex
	eng *engine.Engine
}

func New() *Server { return &Server{eng: newEngine(0)} }

func newEngine(retention int64) *engine.Engine {
	return engine.New(engine.Options{FlushPoints: 20000, Fanout: 4, RetentionSecs: retention})
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	m.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(indexHTML)
	})
	m.HandleFunc("/api/state", s.state)
	m.HandleFunc("/api/load", s.load)
	m.HandleFunc("/api/compact", s.compact)
	m.HandleFunc("/api/query", s.query)
	m.HandleFunc("/api/modes", s.modes)
	m.HandleFunc("/api/probe/leak", s.probeLeak)
	m.HandleFunc("/api/probe/stall", s.probeStall)
	m.HandleFunc("/api/reset", s.reset)
	m.HandleFunc("/api/design", s.design)
	return m
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func (s *Server) state(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, s.e().State()) }

func (s *Server) e() *engine.Engine {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.eng
}

func (s *Server) reset(w http.ResponseWriter, r *http.Request) {
	secs := int64(intParam(r, "retention", 0, 0, 10000000))
	s.mu.Lock()
	s.eng = newEngine(secs)
	s.mu.Unlock()
	writeJSON(w, 200, s.e().State())
}

func intParam(r *http.Request, k string, def, lo, hi int) int {
	v, err := strconv.Atoi(r.URL.Query().Get(k))
	if err != nil {
		return def
	}
	return int(math.Max(float64(lo), math.Min(float64(hi), float64(v))))
}

// load appends points after the newest timestamp seen and then rewrites the
// last 5% of timestamps with corrected values (late data), so compaction has duplicates to resolve.
func (s *Server) load(w http.ResponseWriter, r *http.Request) {
	series := intParam(r, "series", 4, 1, 8)
	points := intParam(r, "points", 20000, 1000, 100000)
	st := s.e().State()
	if st.StoredPoints+st.MemPoints+series*points > 600000 {
		fail(w, 400, "demo cap is 600000 stored points; reset first")
		return
	}
	start := int64(baseTS)
	if st.MaxT > 0 {
		start = st.MaxT + 10
	}
	for k := 0; k < series; k++ {
		name := fmt.Sprintf("host-%02d.cpu", k+1)
		pts := make([]engine.Point, points)
		for i := range pts {
			v := math.Round(50 + 20*math.Sin(float64(i+k*37)/200))
			if i%97 == 0 {
				v += float64(i % 7)
			}
			pts[i] = engine.Point{TS: start + int64(i)*10, V: v}
		}
		s.e().Write(name, pts)
		tail := points / 20
		fix := make([]engine.Point, tail)
		for i := range fix {
			p := pts[points-tail+i]
			fix[i] = engine.Point{TS: p.TS, V: p.V + 1}
		}
		s.e().Write(name, fix)
	}
	s.e().Flush()
	writeJSON(w, 200, s.e().State())
}

func (s *Server) compact(w http.ResponseWriter, r *http.Request) {
	res := s.e().Compact(r.URL.Query().Get("force") == "1")
	writeJSON(w, 200, map[string]any{"result": res, "state": s.e().State()})
}

func (s *Server) query(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	series := q.Get("series")
	st := s.e().State()
	if series == "" && len(st.SeriesNames) > 0 {
		series = st.SeriesNames[0]
	}
	from, err1 := strconv.ParseInt(q.Get("from"), 10, 64)
	to, err2 := strconv.ParseInt(q.Get("to"), 10, 64)
	if err1 != nil || err2 != nil || to < from {
		fail(w, 400, "from and to are required unix seconds with to >= from")
		return
	}
	window := int64(intParam(r, "window", 300, 1, 86400))
	agg := q.Get("agg")
	if agg == "" {
		agg = "mean"
	}
	b, qs := s.e().Query(series, from, to, window, agg)
	if len(b) > 400 {
		b = b[:400]
	}
	writeJSON(w, 200, map[string]any{"series": series, "buckets": b, "stats": qs})
}

func (s *Server) modes(w http.ResponseWriter, r *http.Request) {
	m := s.e().Modes()
	if v := r.URL.Query().Get("leaky_cache"); v != "" {
		m.LeakyCache = v == "1"
	}
	if v := r.URL.Query().Get("coarse_lock"); v != "" {
		m.CoarseLock = v == "1"
	}
	s.e().SetModes(m)
	writeJSON(w, 200, m)
}

func heapMB() float64 {
	runtime.GC()
	var ms runtime.MemStats
	runtime.ReadMemStats(&ms)
	return math.Round(float64(ms.HeapAlloc)/1048576*10) / 10
}

func (s *Server) firstSeries(w http.ResponseWriter) (string, int64, int64, bool) {
	st := s.e().State()
	if len(st.SeriesNames) == 0 || len(st.Segments) == 0 {
		fail(w, 400, "load data first (step 1)")
		return "", 0, 0, false
	}
	lo := st.Segments[0].MinT
	return st.SeriesNames[0], lo, st.MaxT, true
}

func (s *Server) probeLeak(w http.ResponseWriter, r *http.Request) {
	series, _, hi, ok := s.firstSeries(w)
	if !ok {
		return
	}
	s.e().CacheReset()
	before := heapMB()
	const n = 300
	for i := 0; i < n; i++ {
		s.e().Query(series, hi-30000-int64(i), hi, 60+int64(i%50), "mean")
	}
	after := heapMB()
	writeJSON(w, 200, map[string]any{
		"queries": n, "heap_mb_before": before, "heap_mb_after": after,
		"heap_growth_mb": math.Round((after-before)*10) / 10,
		"cache_entries":  s.e().CacheEntries(), "mode": s.e().Modes(),
	})
}

func (s *Server) probeStall(w http.ResponseWriter, r *http.Request) {
	series, _, hi, ok := s.firstSeries(w)
	if !ok {
		return
	}
	if len(s.e().State().Segments) < 2 {
		fail(w, 400, "need at least 2 segments; load more data")
		return
	}
	var worst int64
	var lat []int64
	done := make(chan engine.CompactResult)
	go func() { done <- s.e().Compact(true) }()
	var res engine.CompactResult
	i := 0
loop:
	for {
		select {
		case res = <-done:
			break loop
		default:
		}
		t0 := time.Now()
		s.e().Query(series, hi-600-int64(i), hi, 60+int64(i%500), "mean")
		d := time.Since(t0).Microseconds()
		lat = append(lat, d)
		if d > worst {
			worst = d
		}
		i++
		time.Sleep(50 * time.Microsecond)
	}
	sort.Slice(lat, func(a, b int) bool { return lat[a] < lat[b] })
	var p50 int64
	if len(lat) > 0 {
		p50 = lat[len(lat)/2]
	}
	writeJSON(w, 200, map[string]any{
		"queries_during_compaction": len(lat), "query_p50_micros": p50, "query_worst_micros": worst,
		"compaction": res, "mode": s.e().Modes(),
	})
}

type designRow struct {
	Requirement string `json:"requirement"`
	Decision    string `json:"decision"`
	Tradeoff    string `json:"tradeoff"`
	Try         string `json:"try"`
}

func (s *Server) design(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 200, []designRow{
		{"Dashboards read the last hour and must stay fast as history grows", "Every segment carries min/max time; a query skips segments outside its range before decoding anything", "Needs a time index per segment (a few bytes) and makes out-of-order writes widen a segment's range", "Step 2: query a narrow range and read segments pruned"},
		{"Late corrections for a metric must replace the first value", "On equal timestamps the newest write wins, in queries immediately and physically at compaction", "Duplicates stay on disk until compaction, so reads pay a small merge cost meanwhile", "Step 3: compact and read points deduped"},
		{"Storage cost must stay low for steady metrics", "Columns store timestamp deltas and XOR of consecutive values as varints", "Decoding is sequential: a range read decodes the whole column of a segment, so segments stay small", "Step 1: compare encoded bytes with the raw equivalent"},
		{"Read cost must not grow with every flush", "Segments of one level merge into the next level once four have accumulated", "More merging means more bytes rewritten: the write amplification figure is the price", "Step 3: write amplification before and after"},
		{"Memory must stay flat under a stream of distinct queries", "The result cache is a bounded LRU of 32 entries", "Fewer hits for workloads with many distinct windows", "Step 4: reproduce the leak, then apply the fix"},
		{"Queries must keep answering while compaction runs", "Compaction merges on a snapshot and takes the write lock only to swap the segment list", "A second compaction must not start on the same segments; the demo runs one at a time", "Step 4: reproduce the stall, then apply the fix"},
	})
}
