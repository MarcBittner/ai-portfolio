package cp

import (
	"fmt"
	"sort"
	"sync"
)

// Prices are integer millionths of a dollar so invoice totals are exact.
var Rates = map[string]int64{"storage_gb_hours": 40, "queries_1k": 1500, "ingest_gb": 20000}

var MetricOrder = []string{"storage_gb_hours", "queries_1k", "ingest_gb"}

const OpenPeriod = "2026-12"

type Event struct {
	ID      string `json:"id"`
	Cluster string `json:"cluster"`
	Tenant  string `json:"tenant"`
	Metric  string `json:"metric"`
	Qty     int64  `json:"qty"`
	Period  string `json:"period"`
}

type Verdict struct {
	Status string `json:"status"`
	Reason string `json:"reason,omitempty"`
}

type Meter struct {
	mu       sync.Mutex
	ledger   map[string]Event
	order    []string
	pending  []string
	sent     map[string]bool
	Closed   map[string]bool
	Provider *Provider
	Received int
	Dupes    int
	Rejected int
}

// Provider stands in for the external billing service: it dedupes on event id like the real one's ingest API.
type Provider struct {
	Down   bool
	Events map[string]Event
}

func newMeter() *Meter {
	return &Meter{ledger: map[string]Event{}, sent: map[string]bool{}, Closed: map[string]bool{"2026-11": true}, Provider: &Provider{Events: map[string]Event{}}}
}

// Ingest takes one data-plane event. The ledger key is the event id, so a retry changes nothing,
// while the same id carrying different numbers is refused instead of silently kept.
func (w *World) Ingest(e Event) Verdict {
	w.mu.Lock()
	defer w.mu.Unlock()
	m := w.meter
	m.mu.Lock()
	defer m.mu.Unlock()
	m.Received++
	reject := func(r string) Verdict { m.Rejected++; return Verdict{"rejected", r} }
	if e.ID == "" || e.Qty <= 0 {
		return reject("an event needs an id and a positive quantity")
	}
	if _, ok := Rates[e.Metric]; !ok {
		return reject("unknown metric " + e.Metric)
	}
	var cl *Cluster
	for _, c := range w.Clusters {
		if c.ID == e.Cluster {
			cl = c
		}
	}
	if cl == nil || cl.Tenant != e.Tenant {
		return reject("cluster does not belong to this tenant")
	}
	if prev, ok := m.ledger[e.ID]; ok {
		if prev != e {
			return reject("id already recorded with different values")
		}
		m.Dupes++
		return Verdict{"duplicate", "already recorded; nothing added"}
	}
	st := "recorded"
	if m.Closed[e.Period] {
		st = "late"
	}
	m.ledger[e.ID] = e
	m.order = append(m.order, e.ID)
	m.pending = append(m.pending, e.ID)
	return Verdict{Status: st}
}

// Flush relays pending events to the provider. A provider outage leaves them pending; the retry is safe.
func (w *World) Flush() (sent int, err error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	m := w.meter
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.Provider.Down {
		return 0, fmt.Errorf("billing provider unavailable; %d events stay queued", len(m.pending))
	}
	for _, id := range m.pending {
		if _, dup := m.Provider.Events[id]; !dup {
			m.Provider.Events[id] = m.ledger[id]
			sent++
		}
		m.sent[id] = true
	}
	m.pending = nil
	w.log("billing-relay", "flush", fmt.Sprintf("%d events delivered", sent))
	return sent, nil
}

func (w *World) SetProviderDown(down bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	w.meter.Provider.Down = down
	w.log("billing-relay", "provider", map[bool]string{true: "marked unavailable", false: "marked available"}[down])
}

type Line struct {
	Tenant string `json:"tenant"`
	Metric string `json:"metric"`
	Qty    int64  `json:"qty"`
	Late   int64  `json:"lateQty"`
	Micros int64  `json:"micros"`
}

type Recon struct {
	Metric   string `json:"metric"`
	Ledger   int64  `json:"ledger"`
	Provider int64  `json:"provider"`
	Match    bool   `json:"match"`
}

type Invoice struct {
	Period string           `json:"period"`
	Lines  []Line           `json:"lines"`
	Totals map[string]int64 `json:"totals"`
	Recon  []Recon          `json:"recon"`
	Ok     bool             `json:"reconciled"`
}

func tally(evs map[string]Event, ids []string) map[[2]string][2]int64 {
	t := map[[2]string][2]int64{}
	for _, id := range ids {
		e := evs[id]
		k := [2]string{e.Tenant, e.Metric}
		v := t[k]
		v[0] += e.Qty
		t[k] = v
	}
	return t
}

// Invoice prices the ledger for the open period. Events dated in an already-closed period are billed
// here as adjustments (the Late column) because the earlier invoice cannot change.
func (w *World) Invoice() Invoice {
	w.mu.Lock()
	defer w.mu.Unlock()
	m := w.meter
	m.mu.Lock()
	defer m.mu.Unlock()
	type key struct{ t, m string }
	qty, late := map[key]int64{}, map[key]int64{}
	for _, id := range m.order {
		e := m.ledger[id]
		k := key{e.Tenant, e.Metric}
		if m.Closed[e.Period] {
			late[k] += e.Qty
		} else {
			qty[k] += e.Qty
		}
	}
	inv := Invoice{Period: OpenPeriod, Lines: []Line{}, Totals: map[string]int64{}}
	keys := map[key]bool{}
	for k := range qty {
		keys[k] = true
	}
	for k := range late {
		keys[k] = true
	}
	var ks []key
	for k := range keys {
		ks = append(ks, k)
	}
	sort.Slice(ks, func(i, j int) bool {
		if ks[i].t != ks[j].t {
			return ks[i].t < ks[j].t
		}
		return ks[i].m < ks[j].m
	})
	for _, k := range ks {
		l := Line{Tenant: k.t, Metric: k.m, Qty: qty[k], Late: late[k], Micros: (qty[k] + late[k]) * Rates[k.m]}
		inv.Lines = append(inv.Lines, l)
		inv.Totals[k.t] += l.Micros
	}
	ledgerQ, provQ := map[string]int64{}, map[string]int64{}
	for _, id := range m.order {
		ledgerQ[m.ledger[id].Metric] += m.ledger[id].Qty
	}
	for _, e := range m.Provider.Events {
		provQ[e.Metric] += e.Qty
	}
	inv.Ok = len(m.pending) == 0
	for _, mt := range MetricOrder {
		r := Recon{mt, ledgerQ[mt], provQ[mt], ledgerQ[mt] == provQ[mt]}
		inv.Recon = append(inv.Recon, r)
		inv.Ok = inv.Ok && r.Match
	}
	return inv
}

type MeterStats struct {
	Received  int  `json:"received"`
	Recorded  int  `json:"recorded"`
	Dupes     int  `json:"duplicates"`
	Rejected  int  `json:"rejected"`
	Pending   int  `json:"pending"`
	Delivered int  `json:"delivered"`
	Down      bool `json:"providerDown"`
}

func (w *World) Stats() MeterStats {
	w.mu.Lock()
	defer w.mu.Unlock()
	m := w.meter
	m.mu.Lock()
	defer m.mu.Unlock()
	return MeterStats{m.Received, len(m.order), m.Dupes, m.Rejected, len(m.pending), len(m.Provider.Events), m.Provider.Down}
}
