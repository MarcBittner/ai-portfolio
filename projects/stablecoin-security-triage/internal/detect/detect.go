// Package detect is a small detection-as-code engine: a rule is a list of conditions over one event.
package detect

import (
	"strconv"
	"strings"

	"triage/internal/dataset"
)

type Cond struct {
	Field string `json:"field"`
	Op    string `json:"op"`
	Value string `json:"value"`
}

type Rule struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Conds []Cond `json:"conds"`
}

type Result struct {
	Hits       []string `json:"hits"`
	KeyHit     bool     `json:"key_hit"`
	FalseHits  []string `json:"false_hits"`
	Pass       bool     `json:"pass"`
	EventsSeen int      `json:"events_seen"`
}

func field(e dataset.Event, f string) string {
	switch f {
	case "account":
		return e.Account
	case "source":
		return e.Source
	case "principal":
		return e.Principal
	case "action":
		return e.Action
	case "resource":
		return e.Resource
	case "src_ip":
		return e.SrcIP
	}
	return e.Attrs[strings.TrimPrefix(f, "attrs.")]
}

func (c Cond) match(e dataset.Event) bool {
	v := field(e, c.Field)
	switch c.Op {
	case "eq":
		return v == c.Value
	case "ne":
		return v != c.Value
	case "contains":
		return strings.Contains(v, c.Value)
	case "not_contains":
		return !strings.Contains(v, c.Value)
	case "in":
		for _, x := range strings.Split(c.Value, ",") {
			if v == x {
				return true
			}
		}
		return false
	case "not_in":
		return !Cond{c.Field, "in", c.Value}.match(e)
	case "gt":
		a, err1 := strconv.ParseFloat(v, 64)
		b, err2 := strconv.ParseFloat(c.Value, 64)
		return err1 == nil && err2 == nil && a > b
	}
	return false
}

func (r Rule) Matches(e dataset.Event) bool {
	for _, c := range r.Conds {
		if !c.match(e) {
			return false
		}
	}
	return len(r.Conds) > 0
}

// Test replays the rule over every event. It must fire on keyIDs and on nothing else.
func (r Rule) Test(events []dataset.Event, keyIDs []string) Result {
	want := map[string]bool{}
	for _, k := range keyIDs {
		want[k] = true
	}
	res := Result{EventsSeen: len(events), Hits: []string{}, FalseHits: []string{}}
	for _, e := range events {
		if !r.Matches(e) {
			continue
		}
		res.Hits = append(res.Hits, e.ID)
		if want[e.ID] {
			res.KeyHit = true
		} else {
			res.FalseHits = append(res.FalseHits, e.ID)
		}
	}
	res.Pass = res.KeyHit && len(res.FalseHits) == 0
	return res
}

func C(field, op, value string) Cond { return Cond{Field: field, Op: op, Value: value} }
