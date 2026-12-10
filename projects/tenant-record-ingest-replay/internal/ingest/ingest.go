// Package ingest validates records, quarantines what it cannot trust, and keeps an append-only log
// from which the store can be rebuilt.
package ingest

import (
	"crypto/sha256"
	"fmt"
	"math"
	"sort"
	"strconv"
	"strings"
	"time"
)

type Record struct {
	Tenant   string `json:"tenant"`
	SourceID string `json:"source_id"`
	Version  int    `json:"version"`
	Patient  string `json:"patient"`
	Code     string `json:"code"`
	Display  string `json:"display"`
	Value    string `json:"value"`
	Unit     string `json:"unit"`
	Observed string `json:"observed"`
}

func (r Record) Key() string { return r.Tenant + "|" + r.SourceID + "|" + strconv.Itoa(r.Version) }

type Concept struct {
	LOINC, Name, Unit      string
	Min, Max, TypLo, TypHi float64
	// Factors converts a source unit to Unit.
	Factors map[string]float64
}

var Concepts = []Concept{
	{"2345-7", "Glucose, serum", "mg/dL", 20, 1000, 60, 250, map[string]float64{"mg/dL": 1, "mmol/L": 18.016}},
	{"4548-4", "Hemoglobin A1c", "%", 3, 20, 4, 10, map[string]float64{"%": 1}},
	{"2160-0", "Creatinine, serum", "mg/dL", 0.1, 25, 0.5, 2, map[string]float64{"mg/dL": 1, "umol/L": 0.01131}},
	{"718-7", "Hemoglobin", "g/dL", 3, 25, 10, 18, map[string]float64{"g/dL": 1, "g/L": 0.1}},
	{"2093-3", "Cholesterol, total", "mg/dL", 50, 600, 120, 280, map[string]float64{"mg/dL": 1, "mmol/L": 38.67}},
}

func Find(loinc string) (Concept, bool) {
	for _, c := range Concepts {
		if c.LOINC == loinc {
			return c, true
		}
	}
	return Concept{}, false
}

type Rule struct {
	Tenant string  `json:"tenant"`
	Code   string  `json:"code"`
	Unit   string  `json:"unit"`
	LOINC  string  `json:"loinc"`
	Factor float64 `json:"factor"`
}

func (r Rule) group() string { return r.Tenant + "|" + r.Code + "|" + r.Unit }

type Stored struct {
	Key, Tenant, Patient, LOINC, Unit, Observed string
	Value                                       float64
}

const (
	ReasonCode    = "unmapped local code"
	ReasonPatient = "no patient reference"
	ReasonValue   = "value is not a number"
	ReasonDate    = "observed date is in the future or unreadable"
	ReasonRange   = "value outside the possible range for this test"
)

// Now is fixed so that a replay judges dates exactly as the first run did.
var Now = time.Date(2026, 6, 1, 0, 0, 0, 0, time.UTC)

func check(r Record, rules map[string]Rule) (Stored, string) {
	var s Stored
	if r.Patient == "" {
		return s, ReasonPatient
	}
	v, err := strconv.ParseFloat(r.Value, 64)
	if err != nil || math.IsNaN(v) || math.IsInf(v, 0) {
		return s, ReasonValue
	}
	if t, err := time.Parse("2006-01-02", r.Observed); err != nil || t.After(Now) {
		return s, ReasonDate
	}
	c, ok := Find(r.Code)
	if ok {
		f, known := c.Factors[r.Unit]
		if !known {
			return s, ReasonCode
		}
		v *= f
	} else {
		rule, mapped := rules[Rule{Tenant: r.Tenant, Code: r.Code, Unit: r.Unit}.group()]
		if !mapped {
			return s, ReasonCode
		}
		c, _ = Find(rule.LOINC)
		v *= rule.Factor
	}
	if v < c.Min || v > c.Max {
		return s, ReasonRange
	}
	return Stored{r.Key(), r.Tenant, r.Patient, c.LOINC, c.Unit, r.Observed, math.Round(v*100) / 100}, ""
}

type Entry struct {
	Offset int     `json:"offset"`
	Kind   string  `json:"kind"`
	Record *Record `json:"record,omitempty"`
	Rule   *Rule   `json:"rule,omitempty"`
	By     string  `json:"by,omitempty"`
}

type Held struct {
	Record Record `json:"record"`
	Reason string `json:"reason"`
}

type Pipeline struct {
	Log        []Entry
	Rules      map[string]Rule
	Accepted   map[string]Stored
	Quarantine map[string]Held
	Duplicates int
}

func New() *Pipeline {
	return &Pipeline{Rules: map[string]Rule{}, Accepted: map[string]Stored{}, Quarantine: map[string]Held{}}
}

// Receive logs the record before judging it, so nothing is lost if the judgement is later changed.
func (p *Pipeline) Receive(r Record) {
	p.Log = append(p.Log, Entry{Offset: len(p.Log), Kind: "received", Record: &r})
	p.apply(r)
}

func (p *Pipeline) apply(r Record) {
	k := r.Key()
	if _, ok := p.Accepted[k]; ok {
		p.Duplicates++
		return
	}
	if _, ok := p.Quarantine[k]; ok {
		p.Duplicates++
		return
	}
	if s, why := check(r, p.Rules); why != "" {
		p.Quarantine[k] = Held{r, why}
	} else {
		p.Accepted[k] = s
	}
}

// Approve adds a mapping rule and re-judges only the quarantined records it covers.
func (p *Pipeline) Approve(rule Rule, by string) (released, still int) {
	p.Log = append(p.Log, Entry{Offset: len(p.Log), Kind: "rule approved", Rule: &rule, By: by})
	return p.release(rule)
}

func (p *Pipeline) release(rule Rule) (released, still int) {
	p.Rules[rule.group()] = rule
	for k, h := range p.Quarantine {
		if h.Reason != ReasonCode || (Rule{Tenant: h.Record.Tenant, Code: h.Record.Code, Unit: h.Record.Unit}).group() != rule.group() {
			continue
		}
		if s, why := check(h.Record, p.Rules); why != "" {
			p.Quarantine[k] = Held{h.Record, why}
			still++
		} else {
			p.Accepted[k] = s
			delete(p.Quarantine, k)
			released++
		}
	}
	return
}

// Replay builds a new pipeline from the log alone.
func Replay(log []Entry) *Pipeline {
	p := New()
	for _, e := range log {
		p.Log = append(p.Log, e)
		switch {
		case e.Record != nil:
			p.apply(*e.Record)
		case e.Rule != nil:
			p.release(*e.Rule)
		}
	}
	return p
}

// Checksum covers every stored value, in key order.
func (p *Pipeline) Checksum() string {
	keys := make([]string, 0, len(p.Accepted))
	for k := range p.Accepted {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	h := sha256.New()
	for _, k := range keys {
		fmt.Fprintf(h, "%v\n", p.Accepted[k])
	}
	return fmt.Sprintf("%x", h.Sum(nil))[:16]
}

type Group struct {
	ID      string   `json:"id"`
	Tenant  string   `json:"tenant"`
	Reason  string   `json:"reason"`
	Code    string   `json:"code,omitempty"`
	Display string   `json:"display,omitempty"`
	Unit    string   `json:"unit,omitempty"`
	Count   int      `json:"count"`
	Samples []string `json:"samples"`
	Mapping bool     `json:"mappable"`
	records []Record
}

func (g Group) Records() []Record { return g.records }

func (p *Pipeline) Groups() []Group {
	keys := make([]string, 0, len(p.Quarantine))
	for k := range p.Quarantine {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	m := map[string]*Group{}
	for _, k := range keys {
		h := p.Quarantine[k]
		r := h.Record
		id := r.Tenant + "|" + h.Reason
		mappable := h.Reason == ReasonCode
		if mappable {
			id = r.Tenant + "|" + r.Code + "|" + r.Unit
		}
		g := m[id]
		if g == nil {
			g = &Group{ID: id, Tenant: r.Tenant, Reason: h.Reason, Mapping: mappable}
			if mappable {
				g.Code, g.Display, g.Unit = r.Code, r.Display, r.Unit
			}
			m[id] = g
		}
		g.Count++
		g.records = append(g.records, r)
		if len(g.Samples) < 4 {
			g.Samples = append(g.Samples, strings.TrimSpace(r.SourceID+": "+r.Value+" "+r.Unit))
		}
	}
	out := make([]Group, 0, len(m))
	for _, g := range m {
		out = append(out, *g)
	}
	sort.Slice(out, func(a, b int) bool {
		if out[a].Mapping != out[b].Mapping {
			return out[a].Mapping
		}
		if out[a].Count != out[b].Count {
			return out[a].Count > out[b].Count
		}
		return out[a].ID < out[b].ID
	})
	return out
}
