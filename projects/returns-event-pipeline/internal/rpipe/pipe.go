package rpipe

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"sort"
	"strings"
	"sync"
	"time"
)

type Event struct {
	ID       string    `json:"id"`
	Source   string    `json:"source"`
	ReturnID string    `json:"return_id"`
	Type     string    `json:"type"`
	At       time.Time `json:"at"`
	Location string    `json:"location,omitempty"`
}

// Stage order is the return's lifecycle; a return's status is its highest stamped stage.
var Stages = []string{"return_initiated", "drop_off_scanned", "carrier_pickup", "warehouse_received", "refund_issued"}

// A source may only emit its own event type: the trust boundary of the pipeline.
var typeSource = map[string]string{
	"return_initiated":   "portal",
	"drop_off_scanned":   "kiosk",
	"carrier_pickup":     "carrier",
	"warehouse_received": "warehouse",
	"refund_issued":      "refunds",
}

var statusName = []string{"initiated", "dropped_off", "in_transit", "received", "refunded"}

const (
	Applied   = "applied"
	Duplicate = "duplicate"
	Conflict  = "conflict"
	Rejected  = "rejected"
)

const maxFuture = 5 * time.Minute

type Return struct {
	ID       string               `json:"id"`
	Location string               `json:"location,omitempty"`
	Status   string               `json:"status"`
	Orphan   bool                 `json:"orphan"`
	Stamps   map[string]time.Time `json:"stamps"`
}

type DeadLetter struct {
	Event   Event  `json:"event"`
	Outcome string `json:"outcome"`
	Reason  string `json:"reason"`
}

type Result struct {
	Total     int            `json:"total"`
	Outcomes  map[string]int `json:"outcomes"`
	Reasons   map[string]int `json:"reasons"`
	Late      int            `json:"late"`
	Repeats   int            `json:"repeats"`
	NewReturn int            `json:"new_returns"`
}

type Pipeline struct {
	mu     sync.Mutex
	now    time.Time
	seen   map[string]string
	rets   map[string]*Return
	log    []Event
	dead   []DeadLetter
	counts map[string]int
	late   int
}

const deadCap = 500

func New(now time.Time) *Pipeline {
	return &Pipeline{now: now, seen: map[string]string{}, rets: map[string]*Return{}, counts: map[string]int{}}
}

func (p *Pipeline) Now() time.Time { return p.now }

func fingerprint(e Event) string {
	return fmt.Sprintf("%s|%s|%s|%s", e.Type, e.ReturnID, e.At.UTC().Format(time.RFC3339), e.Location)
}

func validate(e Event, now time.Time) string {
	switch {
	case e.ID == "" || e.Source == "" || e.ReturnID == "":
		return "missing-field"
	case len(e.ID) > 64 || len(e.ReturnID) > 64 || len(e.Source) > 32 || len(e.Location) > 32:
		return "field-too-long"
	}
	want, ok := typeSource[e.Type]
	switch {
	case !ok:
		return "unknown-type"
	case want != e.Source:
		return "source-not-allowed"
	case e.At.IsZero():
		return "missing-timestamp"
	case e.At.After(now.Add(maxFuture)):
		return "timestamp-in-future"
	case e.Type == "drop_off_scanned" && e.Location == "":
		return "missing-location"
	}
	return ""
}

func stageRank(t string) int {
	for i, s := range Stages {
		if s == t {
			return i
		}
	}
	return -1
}

func (r *Return) rank() int {
	top := -1
	for t := range r.Stamps {
		if k := stageRank(t); k > top {
			top = k
		}
	}
	return top
}

func (p *Pipeline) Ingest(batch []Event) Result {
	p.mu.Lock()
	defer p.mu.Unlock()
	res := Result{Total: len(batch), Outcomes: map[string]int{}, Reasons: map[string]int{}}
	for _, e := range batch {
		out, reason := p.apply(e, &res)
		res.Outcomes[out]++
		p.counts[out]++
		if reason != "" {
			res.Reasons[reason]++
		}
	}
	return res
}

func (p *Pipeline) deadLetter(e Event, out, reason string) {
	if len(p.dead) >= deadCap {
		copy(p.dead, p.dead[1:])
		p.dead = p.dead[:deadCap-1]
	}
	p.dead = append(p.dead, DeadLetter{e, out, reason})
}

func (p *Pipeline) apply(e Event, res *Result) (string, string) {
	if reason := validate(e, p.now); reason != "" {
		p.deadLetter(e, Rejected, reason)
		return Rejected, reason
	}
	key := e.Source + "/" + e.ID
	fp := fingerprint(e)
	if prev, ok := p.seen[key]; ok {
		if prev == fp {
			return Duplicate, ""
		}
		p.deadLetter(e, Conflict, "same-id-different-payload")
		return Conflict, "same-id-different-payload"
	}
	p.seen[key] = fp
	p.log = append(p.log, e)
	r := p.rets[e.ReturnID]
	if r == nil {
		r = &Return{ID: e.ReturnID, Stamps: map[string]time.Time{}}
		p.rets[e.ReturnID] = r
		res.NewReturn++
	}
	if r.rank() > stageRank(e.Type) {
		p.late++
		res.Late++
	}
	at := e.At.UTC()
	t, had := r.Stamps[e.Type]
	earlier := !had || at.Before(t)
	tie := had && at.Equal(t) && e.Type == "drop_off_scanned" && e.Location < r.Location
	if had {
		res.Repeats++
	}
	if earlier || tie {
		r.Stamps[e.Type] = at
		if e.Type == "drop_off_scanned" {
			r.Location = e.Location
		}
	}
	r.refresh()
	return Applied, ""
}

func (r *Return) refresh() {
	r.Status = statusName[r.rank()]
	_, hasInit := r.Stamps["return_initiated"]
	r.Orphan = !hasInit
}

func (p *Pipeline) Returns() []Return {
	p.mu.Lock()
	defer p.mu.Unlock()
	out := make([]Return, 0, len(p.rets))
	for _, r := range p.rets {
		out = append(out, *r)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}

func (p *Pipeline) Return(id string) (Return, bool) {
	p.mu.Lock()
	defer p.mu.Unlock()
	r, ok := p.rets[id]
	if !ok {
		return Return{}, false
	}
	return *r, true
}

func (p *Pipeline) Dead() []DeadLetter {
	p.mu.Lock()
	defer p.mu.Unlock()
	return append([]DeadLetter(nil), p.dead...)
}

type Stats struct {
	Now       time.Time      `json:"now"`
	Events    int            `json:"events_accepted"`
	Returns   int            `json:"returns"`
	Orphans   int            `json:"orphans"`
	Late      int            `json:"late_arrivals"`
	Outcomes  map[string]int `json:"outcomes"`
	ByStatus  map[string]int `json:"by_status"`
	DeadLeft  int            `json:"dead_letters"`
	Digest    string         `json:"digest"`
	DigestLen int            `json:"digest_len"`
}

func (p *Pipeline) Stats() Stats {
	p.mu.Lock()
	defer p.mu.Unlock()
	s := Stats{Now: p.now, Events: len(p.log), Returns: len(p.rets), Late: p.late, DeadLeft: len(p.dead),
		Outcomes: map[string]int{}, ByStatus: map[string]int{}}
	for k, v := range p.counts {
		s.Outcomes[k] = v
	}
	for _, r := range p.rets {
		s.ByStatus[r.Status]++
		if r.Orphan {
			s.Orphans++
		}
	}
	s.Digest = p.digestLocked()
	s.DigestLen = len(s.Digest)
	return s
}

func (p *Pipeline) digestLocked() string {
	ids := make([]string, 0, len(p.rets))
	for id := range p.rets {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	h := sha256.New()
	for _, id := range ids {
		r := p.rets[id]
		var b strings.Builder
		b.WriteString(id + "|" + r.Location + "|" + r.Status)
		for _, st := range Stages {
			if t, ok := r.Stamps[st]; ok {
				b.WriteString("|" + st + "=" + t.Format(time.RFC3339))
			}
		}
		b.WriteString("\n")
		h.Write([]byte(b.String()))
	}
	return hex.EncodeToString(h.Sum(nil))[:16]
}

type ReplayReport struct {
	Events    int    `json:"events"`
	Live      string `json:"live_digest"`
	Rebuilt   string `json:"rebuilt_digest"`
	Identical bool   `json:"identical"`
	Order     string `json:"order"`
}

// Replay rebuilds all state from the accepted-event log in reverse order; equal digests prove state does not depend on arrival order.
func (p *Pipeline) Replay() ReplayReport {
	p.mu.Lock()
	logCopy := append([]Event(nil), p.log...)
	live := p.digestLocked()
	now := p.now
	p.mu.Unlock()
	for i, j := 0, len(logCopy)-1; i < j; i, j = i+1, j-1 {
		logCopy[i], logCopy[j] = logCopy[j], logCopy[i]
	}
	q := New(now)
	q.Ingest(logCopy)
	q.mu.Lock()
	rebuilt := q.digestLocked()
	q.mu.Unlock()
	return ReplayReport{Events: len(logCopy), Live: live, Rebuilt: rebuilt, Identical: live == rebuilt, Order: "reversed"}
}
