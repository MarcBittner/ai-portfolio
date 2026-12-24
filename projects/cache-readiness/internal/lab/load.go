package lab

import (
	"context"
	"fmt"
	"io"
	"math/rand/v2"
	"net/http"
	"net/url"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

const (
	Devices = 40000
	// newKept bounds the new devices held, so the lab does not fill over days.
	newKept = 4000
	// maxInFlight is above one second of full load, the longest a lookup waits on the store.
	maxInFlight = 1600
	// frozenInFlight is the limit while a node hangs: every lookup for it waits for
	// seconds and holds about 60 KiB, which the container does not have.
	frozenInFlight = 300
)

// DeviceID is the id of the nth seeded device.
func DeviceID(n int) string {
	return fmt.Sprintf("%016x", uint64(n+1)*0x9e3779b97f4a7c15)
}

type Sample struct {
	ok, shed bool
	ms       float64
}

// Load is open loop: requests start on a fixed schedule whether or not earlier
// ones finished, and latency is measured from the intended start.
type Load struct {
	url    string
	Rate   atomic.Int64
	BigPct atomic.Int64
	NewPct atomic.Int64
	// Retire forgets new devices that have aged out.
	Retire    func([]string)
	fresh     [newKept]string
	freshAt   int
	retired   []string
	inflight  atomic.Int64
	limit     atomic.Int64
	Dropped   atomic.Int64
	Sent      atomic.Int64
	mu        sync.Mutex
	window    []Sample
	listeners map[*listener]bool
	http      *http.Client
	ColdZipf  float64
	pickerMu  sync.Mutex
	rng       *rand.Rand
	zipf      *rand.Zipf
}

type listener struct {
	mu sync.Mutex
	s  []Stamped
}

// Stamped is one finished request.
type Stamped struct {
	Intended time.Time
	OK, Shed bool
	MS       float64
}

func NewLoad(base string) *Load {
	rng := rand.New(rand.NewPCG(uint64(time.Now().UnixNano()), 7))
	l := &Load{url: base, listeners: map[*listener]bool{}, rng: rng, zipf: rand.NewZipf(rng, 1.07, 30, Devices-1),
		http: &http.Client{Timeout: 8 * time.Second, Transport: &http.Transport{MaxIdleConns: 512, MaxIdleConnsPerHost: 512, IdleConnTimeout: 10 * time.Second}}}
	l.NewPct.Store(2)
	l.limit.Store(maxInFlight)
	return l
}

func (l *Load) pick() (fp, customer string) {
	l.pickerMu.Lock()
	defer l.pickerMu.Unlock()
	customer = "other"
	if l.rng.Int64N(100) < l.BigPct.Load() {
		return fmt.Sprintf("acme%012x", l.rng.IntN(BigRecords)), BigCustomer
	}
	if l.rng.Int64N(100) < l.NewPct.Load() {
		fp := fmt.Sprintf("n%015x", l.rng.Uint64()&0xfffffffffffffff)
		if old := l.fresh[l.freshAt]; old != "" && l.Retire != nil {
			l.retired = append(l.retired, old)
		}
		l.fresh[l.freshAt], l.freshAt = fp, (l.freshAt+1)%newKept
		return fp, customer
	}
	return DeviceID(int(l.zipf.Uint64())), customer
}

func (l *Load) Run(ctx context.Context) {
	tick := time.NewTicker(time.Millisecond)
	defer tick.Stop()
	next := time.Now()
	for {
		select {
		case <-ctx.Done():
			return
		case now := <-tick.C:
			l.pickerMu.Lock()
			var old []string
			if len(l.retired) >= 100 {
				old, l.retired = l.retired, nil
			}
			l.pickerMu.Unlock()
			if old != nil {
				go l.Retire(old)
			}
			rate := l.Rate.Load()
			if rate <= 0 {
				next = now
				continue
			}
			gap := time.Second / time.Duration(rate)
			// After a long pause, do not replay minutes of schedule.
			if now.Sub(next) > 2*time.Second {
				next = now
			}
			for ; next.Before(now); next = next.Add(gap) {
				if l.inflight.Load() >= l.limit.Load() {
					l.Dropped.Add(1)
					l.record(next, false, false)
					continue
				}
				l.inflight.Add(1)
				go l.one(ctx, next)
			}
		}
	}
}

func (l *Load) one(ctx context.Context, intended time.Time) {
	defer l.inflight.Add(-1)
	fp, cust := l.pick()
	req, err := http.NewRequestWithContext(ctx, "POST", l.url+"/v1/lookup?"+url.Values{"fp": {fp}, "customer": {cust}}.Encode(), nil)
	if err != nil {
		return
	}
	res, err := l.http.Do(req)
	ok, shed := false, false
	if err == nil {
		io.Copy(io.Discard, res.Body)
		res.Body.Close()
		ok, shed = res.StatusCode == 200, res.StatusCode == 429
	}
	l.Sent.Add(1)
	l.record(intended, ok, shed)
}

func (l *Load) record(intended time.Time, ok, shed bool) {
	s := Stamped{Intended: intended, OK: ok, Shed: shed, MS: float64(time.Since(intended).Microseconds()) / 1000}
	l.mu.Lock()
	l.window = append(l.window, Sample{ok, shed, s.MS})
	for ls := range l.listeners {
		ls.s = append(ls.s, s)
	}
	l.mu.Unlock()
}

// Listen collects every request finished until the returned function is called.
func (l *Load) Listen() func() []Stamped {
	ls := &listener{}
	l.mu.Lock()
	l.listeners[ls] = true
	l.mu.Unlock()
	return func() []Stamped {
		l.mu.Lock()
		defer l.mu.Unlock()
		delete(l.listeners, ls)
		return ls.s
	}
}

func (l *Load) drain() []Sample {
	l.mu.Lock()
	defer l.mu.Unlock()
	w := l.window
	l.window = nil
	return w
}

// Percentile of a sorted slice; 0 for none.
func Percentile(sorted []float64, p float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	i := int(p*float64(len(sorted))+0.999999) - 1
	return sorted[max(0, min(i, len(sorted)-1))]
}

type Stats struct {
	Requests int     `json:"requests"`
	Errors   int     `json:"errors"`
	Shed     int     `json:"shed"`
	P50      float64 `json:"p50_ms"`
	P99      float64 `json:"p99_ms"`
	Max      float64 `json:"max_ms"`
}

func Summarise(s []Stamped) Stats {
	var st Stats
	ms := make([]float64, 0, len(s))
	for _, x := range s {
		st.Requests++
		switch {
		case x.Shed:
			st.Shed++
		case !x.OK:
			st.Errors++
		}
		ms = append(ms, x.MS)
	}
	sort.Float64s(ms)
	st.P50, st.P99 = Percentile(ms, 0.5), Percentile(ms, 0.99)
	st.Max = Percentile(ms, 1)
	return st
}
