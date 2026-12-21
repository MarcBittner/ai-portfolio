package cp

import (
	"fmt"
	"sort"
)

const (
	MetricCompute = "compute_node_hours"
	MetricStorage = "storage_gb_hours"
)

// Rates are micro-dollars per unit, so totals stay integer and auditable.
var rates = map[string]int64{MetricCompute: 400000, MetricStorage: 200}

const storageGBPerNode = 100

type Meter struct {
	EventID   string `json:"event_id"`
	ClusterID string `json:"cluster_id"`
	Metric    string `json:"metric"`
	Qty       int64  `json:"qty"`
	Hour      int    `json:"hour"`
}

type Counts struct {
	Received   int `json:"received"`
	Accepted   int `json:"accepted"`
	Duplicates int `json:"duplicates"`
	Rejected   int `json:"rejected"`
}

type Reject struct {
	EventID string `json:"event_id"`
	Reason  string `json:"reason"`
}

type Billing struct {
	p        *Plane
	seen     map[string]bool
	accepted []Meter
	last     []Meter
	Counts   Counts
	Rejects  []Reject
}

func newBilling(p *Plane) *Billing { return &Billing{p: p, seen: map[string]bool{}} }

func (b *Billing) emitHour(hour int) {
	var batch []Meter
	for _, c := range b.p.running() {
		batch = append(batch,
			Meter{fmt.Sprintf("%s-%s-h%d", c.ID, "cpu", hour), c.ID, MetricCompute, int64(c.Nodes), hour},
			Meter{fmt.Sprintf("%s-%s-h%d", c.ID, "sto", hour), c.ID, MetricStorage, int64(c.Nodes * storageGBPerNode), hour})
	}
	b.last = batch
	b.Ingest(batch)
}

// Replay resends the last emitted batch, as a data plane does after a timeout.
func (b *Billing) Replay() Counts {
	before := b.Counts
	b.Ingest(b.last)
	return diff(before, b.Counts)
}

func diff(a, z Counts) Counts {
	return Counts{z.Received - a.Received, z.Accepted - a.Accepted, z.Duplicates - a.Duplicates, z.Rejected - a.Rejected}
}

// Ingest is the billing relay: it drops replays by event id, dead-letters events
// it cannot attribute to a cluster, and keeps the rest for invoicing.
func (b *Billing) Ingest(batch []Meter) Counts {
	before := b.Counts
	for _, e := range batch {
		b.Counts.Received++
		switch {
		case e.EventID == "" || rates[e.Metric] == 0 || e.Qty <= 0:
			b.reject(e, "malformed event")
		case b.p.find(e.ClusterID) == nil:
			b.reject(e, "unknown cluster "+e.ClusterID)
		case b.seen[e.EventID]:
			b.Counts.Duplicates++
		default:
			b.seen[e.EventID] = true
			b.accepted = append(b.accepted, e)
			b.Counts.Accepted++
		}
	}
	d := diff(before, b.Counts)
	if d.Received > 0 {
		b.p.log("billing", "relay got %d events: %d accepted, %d duplicate, %d rejected", d.Received, d.Accepted, d.Duplicates, d.Rejected)
	}
	return d
}

func (b *Billing) reject(e Meter, why string) {
	b.Counts.Rejected++
	if len(b.Rejects) < 20 {
		b.Rejects = append(b.Rejects, Reject{e.EventID, why})
	}
}

// InjectOrphan sends an event for a cluster that does not exist.
func (b *Billing) InjectOrphan() Counts {
	return b.Ingest([]Meter{{EventID: fmt.Sprintf("c-99-cpu-h%d", b.p.Tick), ClusterID: "c-99", Metric: MetricCompute, Qty: 5, Hour: b.p.Tick}})
}

type Line struct {
	ClusterID string `json:"cluster_id"`
	Cluster   string `json:"cluster"`
	Metric    string `json:"metric"`
	Qty       int64  `json:"qty"`
	Rate      int64  `json:"rate_micros"`
	Micros    int64  `json:"amount_micros"`
}

type Invoice struct {
	Lines       []Line   `json:"lines"`
	TotalMicros int64    `json:"total_micros"`
	Counts      Counts   `json:"counts"`
	Rejects     []Reject `json:"rejects"`
	Reconciled  bool     `json:"reconciled"`
	Audit       string   `json:"audit"`
}

func (b *Billing) Invoice() Invoice {
	type k struct{ c, m string }
	sum := map[k]int64{}
	var raw int64
	for _, e := range b.accepted {
		sum[k{e.ClusterID, e.Metric}] += e.Qty
		raw += e.Qty * rates[e.Metric]
	}
	inv := Invoice{Lines: []Line{}, Counts: b.Counts, Rejects: append([]Reject{}, b.Rejects...)}
	for key, q := range sum {
		name := key.c
		if c := b.p.find(key.c); c != nil {
			name = c.Name
		}
		l := Line{key.c, name, key.m, q, rates[key.m], q * rates[key.m]}
		inv.Lines = append(inv.Lines, l)
		inv.TotalMicros += l.Micros
	}
	sort.Slice(inv.Lines, func(i, j int) bool {
		if inv.Lines[i].ClusterID != inv.Lines[j].ClusterID {
			return inv.Lines[i].ClusterID < inv.Lines[j].ClusterID
		}
		return inv.Lines[i].Metric < inv.Lines[j].Metric
	})
	inv.Reconciled = inv.TotalMicros == raw && b.Counts.Received == b.Counts.Accepted+b.Counts.Duplicates+b.Counts.Rejected
	inv.Audit = fmt.Sprintf("%d events received = %d accepted + %d duplicate + %d rejected; invoice total equals the sum of accepted events",
		b.Counts.Received, b.Counts.Accepted, b.Counts.Duplicates, b.Counts.Rejected)
	if !inv.Reconciled {
		inv.Audit = "MISMATCH between received events and invoice"
	}
	return inv
}
