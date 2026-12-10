// Package toll decides what an incoming request is, what it costs, and records it once.
package toll

import (
	"net/netip"
	"sort"
	"strings"
	"sync"
)

type Crawler struct {
	Token     string       `json:"token"`
	Purpose   string       `json:"purpose"`
	Range     netip.Prefix `json:"range"`
	Agreement bool         `json:"agreement"`
}

// Registry uses invented crawlers on documentation address ranges (RFC 5737).
func Registry() []Crawler {
	return []Crawler{
		{"ExampleTrainBot", "training", netip.MustParsePrefix("192.0.2.0/24"), true},
		{"SampleAnswerBot", "answer", netip.MustParsePrefix("198.51.100.0/24"), true},
		{"DemoShopAgent", "agent", netip.MustParsePrefix("203.0.113.0/25"), false},
	}
}

var Purposes = []string{"training", "answer", "agent"}

type Request struct {
	ID        string `json:"id"`
	Path      string `json:"path"`
	UserAgent string `json:"user_agent"`
	IP        string `json:"ip"`
}

// Prices are in micro-dollars so totals are exact integers.
type Rate struct {
	Prefix string           `json:"prefix"`
	Micros map[string]int64 `json:"micros"`
}

var Rates = []Rate{
	{"/premium/", map[string]int64{"training": 60000, "answer": 20000, "agent": 10000}},
	{"/news/", map[string]int64{"training": 12000, "answer": 4000, "agent": 2000}},
	{"/archive/", map[string]int64{"training": 3000, "answer": 1000, "agent": 500}},
}

func Price(path, purpose string) int64 {
	for _, r := range Rates {
		if strings.HasPrefix(path, r.Prefix) {
			return r.Micros[purpose]
		}
	}
	return 0
}

const (
	Human    = "human"
	Verified = "verified_crawler"
	Spoofed  = "spoofed_crawler"
	Unknown  = "unknown_bot"
)

var botMarks = []string{"bot", "crawl", "spider", "fetch", "agent/", "scrape", "python-", "curl/", "wget/", "go-http-client", "headless"}

func Identify(reg []Crawler, r Request) (string, *Crawler) {
	ua := strings.ToLower(r.UserAgent)
	for i := range reg {
		if !strings.Contains(ua, strings.ToLower(reg[i].Token)) {
			continue
		}
		ip, err := netip.ParseAddr(r.IP)
		if err == nil && reg[i].Range.Contains(ip) {
			return Verified, &reg[i]
		}
		return Spoofed, &reg[i]
	}
	if ua == "" {
		return Unknown, nil
	}
	for _, m := range botMarks {
		if strings.Contains(ua, m) {
			return Unknown, nil
		}
	}
	return Human, nil
}

type Decision struct {
	Status    int    `json:"status"`
	Class     string `json:"class"`
	Crawler   string `json:"crawler,omitempty"`
	Price     int64  `json:"price_micros"`
	Charged   int64  `json:"charged_micros"`
	Duplicate bool   `json:"duplicate"`
	Reason    string `json:"reason"`
}

type Record struct {
	Key      string `json:"key"`
	Crawler  string `json:"crawler"`
	Path     string `json:"path"`
	Micros   int64  `json:"micros"`
	Attempts int    `json:"attempts"`
}

// Ledger holds one record per (crawler, request id).
type Ledger struct {
	mu      sync.Mutex
	records map[string]*Record
	order   []string
	Max     int
}

func NewLedger(max int) *Ledger { return &Ledger{records: map[string]*Record{}, Max: max} }

type writeResult int

const (
	written writeResult = iota
	duplicate
	conflict
	full
)

// Write checks and inserts under one lock, so concurrent retries cannot both insert.
func (l *Ledger) write(crawler, id, path string, micros int64) writeResult {
	key := crawler + ":" + id
	l.mu.Lock()
	defer l.mu.Unlock()
	if old, ok := l.records[key]; ok {
		if old.Path != path {
			return conflict
		}
		old.Attempts++
		return duplicate
	}
	if len(l.order) >= l.Max {
		return full
	}
	l.records[key] = &Record{key, crawler, path, micros, 1}
	l.order = append(l.order, key)
	return written
}

type Total struct {
	Crawler string `json:"crawler"`
	Records int    `json:"records"`
	Micros  int64  `json:"micros"`
}

type Statement struct {
	Records []Record `json:"records"`
	Totals  []Total  `json:"totals"`
	Micros  int64    `json:"micros"`
	Retries int      `json:"retries"`
}

// Statement returns totals over every record and the newest `show` records.
func (l *Ledger) Statement(show int) Statement {
	l.mu.Lock()
	defer l.mu.Unlock()
	s := Statement{Records: []Record{}, Totals: []Total{}}
	by := map[string]*Total{}
	for i, k := range l.order {
		r := l.records[k]
		t := by[r.Crawler]
		if t == nil {
			t = &Total{Crawler: r.Crawler}
			by[r.Crawler] = t
		}
		t.Records++
		t.Micros += r.Micros
		s.Micros += r.Micros
		s.Retries += r.Attempts - 1
		if i >= len(l.order)-show {
			s.Records = append(s.Records, *r)
		}
	}
	for _, t := range by {
		s.Totals = append(s.Totals, *t)
	}
	sort.Slice(s.Totals, func(i, j int) bool { return s.Totals[i].Crawler < s.Totals[j].Crawler })
	return s
}

// Handle is the whole edge path: identify, price, then record before saying yes.
func Handle(reg []Crawler, l *Ledger, r Request) Decision {
	class, c := Identify(reg, r)
	d := Decision{Class: class, Status: 200}
	if c != nil {
		d.Crawler = c.Token
	}
	switch class {
	case Human:
		d.Reason = "A person's browser. Served free, nothing metered."
		return d
	case Spoofed:
		d.Status = 403
		d.Reason = "Claims to be " + c.Token + " but the address is outside its published range. Blocked, and the real operator is not billed."
		return d
	case Unknown:
		if Price(r.Path, "answer") == 0 {
			d.Reason = "Free path."
			return d
		}
		d.Status = 402
		d.Price = Price(r.Path, "answer")
		d.Reason = "Automated, but not in the registry. Payment required; send it to classification."
		return d
	}
	d.Price = Price(r.Path, c.Purpose)
	if d.Price == 0 {
		d.Reason = "Free path."
		return d
	}
	if !c.Agreement {
		d.Status = 402
		d.Reason = "Verified, but no payment agreement. Payment required."
		return d
	}
	if r.ID == "" {
		d.Status = 400
		d.Reason = "A paid request needs a request id, or a retry cannot be told apart from a new read."
		return d
	}
	switch l.write(c.Token, r.ID, r.Path, d.Price) {
	case written:
		d.Charged = d.Price
		d.Reason = "Verified and under agreement. One usage record written."
	case duplicate:
		d.Duplicate = true
		d.Reason = "Retry of a request already recorded. Served again, charged nothing."
	case conflict:
		d.Status = 409
		d.Reason = "This request id was already used for a different page. Rejected so it cannot overwrite or hide a charge."
	case full:
		d.Status = 503
		d.Reason = "Demo ledger is full. Press Start over."
	}
	return d
}
