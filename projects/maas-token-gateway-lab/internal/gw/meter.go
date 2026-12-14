package gw

import (
	"sort"
	"sync"
	"time"
)

type Event struct {
	ID        string `json:"id"`
	Tenant    string `json:"tenant"`
	Model     string `json:"model"`
	Region    string `json:"region"`
	Uncached  int    `json:"uncached_in"`
	Cached    int    `json:"cached_in"`
	Output    int    `json:"output"`
	Reasoning int    `json:"reasoning"`
	Cost      int64  `json:"cost_nano_usd"`
}

func Cost(model string, uncached, cached, output, reasoning int) int64 {
	p := Models[model].Price
	return int64(uncached)*p.Uncached + int64(cached)*p.Cached + int64(output+reasoning)*p.Output
}

type Ledger struct {
	mu      sync.Mutex
	dedupe  bool
	seen    map[string]bool
	spent   map[string]int64
	tokens  map[string]int
	applied int
	dropped int
}

func newLedger() *Ledger {
	return &Ledger{dedupe: true, seen: map[string]bool{}, spent: map[string]int64{}, tokens: map[string]int{}}
}

// Apply is idempotent on the event id while dedupe is on.
func (l *Ledger) Apply(ev Event) bool {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.dedupe && l.seen[ev.ID] {
		l.dropped++
		return false
	}
	l.seen[ev.ID] = true
	l.spent[ev.Tenant] += ev.Cost
	l.tokens[ev.Tenant] += ev.Uncached + ev.Cached + ev.Output + ev.Reasoning
	l.applied++
	return true
}

func (l *Ledger) Spent(tenant string) int64 {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.spent[tenant]
}

// Meter delivers events to the ledger at least once through an async queue, which is how the real path behaves.
type Meter struct {
	Ledger *Ledger
	q      chan Event
	wg     sync.WaitGroup
	lag    time.Duration

	mu        sync.Mutex
	redeliver bool
	records   map[string]Event
	order     []string
}

func NewMeter(lag time.Duration) *Meter {
	m := &Meter{Ledger: newLedger(), q: make(chan Event, 4096), lag: lag, records: map[string]Event{}}
	go func() {
		for ev := range m.q {
			time.Sleep(m.lag)
			m.Ledger.Apply(ev)
			m.wg.Done()
		}
	}()
	return m
}

func (m *Meter) deliver(ev Event) {
	m.wg.Add(1)
	m.q <- ev
}

// Record stores the request-side truth the invoice is computed from, then publishes to the ledger.
func (m *Meter) Record(ev Event) {
	m.mu.Lock()
	m.records[ev.ID] = ev
	m.order = append(m.order, ev.ID)
	dup := m.redeliver
	m.mu.Unlock()
	m.deliver(ev)
	if dup {
		m.deliver(ev)
	}
}

func (m *Meter) Flush() { m.wg.Wait() }

func (m *Meter) SetRedeliver(v bool) {
	m.mu.Lock()
	m.redeliver = v
	m.mu.Unlock()
}

func (m *Meter) SetDedupe(v bool) {
	m.Ledger.mu.Lock()
	m.Ledger.dedupe = v
	m.Ledger.mu.Unlock()
}

// Replay redelivers the last n events, as a consumer that crashed before committing its offset would see.
func (m *Meter) Replay(n int) int {
	m.mu.Lock()
	ids := m.order
	if n < len(ids) {
		ids = ids[len(ids)-n:]
	}
	evs := make([]Event, 0, len(ids))
	for _, id := range ids {
		evs = append(evs, m.records[id])
	}
	m.mu.Unlock()
	for _, ev := range evs {
		m.deliver(ev)
	}
	return len(evs)
}

type Flags struct {
	Dedupe    bool `json:"dedupe"`
	Redeliver bool `json:"redeliver"`
}

func (m *Meter) Flags() Flags {
	m.mu.Lock()
	r := m.redeliver
	m.mu.Unlock()
	m.Ledger.mu.Lock()
	d := m.Ledger.dedupe
	m.Ledger.mu.Unlock()
	return Flags{d, r}
}

type Recon struct {
	Tenant   string `json:"tenant"`
	Requests int    `json:"requests"`
	Invoice  int64  `json:"invoice_nano_usd"`
	Ledger   int64  `json:"ledger_nano_usd"`
	Diff     int64  `json:"diff_nano_usd"`
	OK       bool   `json:"ok"`
}

// Reconcile recomputes each tenant's invoice from the request records and compares it with the ledger once the queue is drained.
func (m *Meter) Reconcile() []Recon {
	m.Flush()
	m.mu.Lock()
	inv := map[string]int64{}
	cnt := map[string]int{}
	for _, ev := range m.records {
		inv[ev.Tenant] += ev.Cost
		cnt[ev.Tenant]++
	}
	m.mu.Unlock()
	m.Ledger.mu.Lock()
	defer m.Ledger.mu.Unlock()
	names := map[string]bool{}
	for t := range inv {
		names[t] = true
	}
	for t := range m.Ledger.spent {
		names[t] = true
	}
	out := []Recon{}
	for t := range names {
		d := m.Ledger.spent[t] - inv[t]
		out = append(out, Recon{t, cnt[t], inv[t], m.Ledger.spent[t], d, d == 0})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Tenant < out[j].Tenant })
	return out
}

func (m *Meter) Reset() {
	m.Flush()
	m.mu.Lock()
	m.records, m.order, m.redeliver = map[string]Event{}, nil, false
	m.mu.Unlock()
	m.Ledger.mu.Lock()
	m.Ledger.seen, m.Ledger.spent, m.Ledger.tokens = map[string]bool{}, map[string]int64{}, map[string]int{}
	m.Ledger.dedupe, m.Ledger.applied, m.Ledger.dropped = true, 0, 0
	m.Ledger.mu.Unlock()
}
