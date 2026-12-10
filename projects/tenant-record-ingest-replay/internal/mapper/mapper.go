// Package mapper proposes a rule for an unmapped code (a model first, a synonym table if no model
// answers) and checks every proposal against the quarantined values before a person sees an approve button.
package mapper

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"

	"recordingest/internal/ingest"
)

type Proposal struct {
	Rule   ingest.Rule `json:"rule"`
	By     string      `json:"by"`
	Reason string      `json:"reason"`
	Note   string      `json:"note,omitempty"`
}

type Check struct {
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

type Verdict struct {
	Test   string  `json:"test"`
	Checks []Check `json:"checks"`
	OK     bool    `json:"ok"`
}

// Verify dry-runs the rule over the quarantined values. It never trusts who proposed it.
func Verify(rule ingest.Rule, g ingest.Group) Verdict {
	c, ok := ingest.Find(rule.LOINC)
	if !ok {
		return Verdict{Checks: []Check{{"known test code", false, fmt.Sprintf("%q is not in the allowed list", rule.LOINC)}}}
	}
	v := Verdict{Test: c.Name + " (LOINC " + c.LOINC + ", " + c.Unit + ")"}
	v.Checks = append(v.Checks, Check{"known test code", true, c.Name})
	want, known := c.Factors[g.Unit]
	unit := Check{"unit conversion", known && math.Abs(rule.Factor-want) <= want*0.01, ""}
	switch {
	case !known:
		unit.Detail = fmt.Sprintf("%s is never reported in %s", c.Name, g.Unit)
	case unit.OK:
		unit.Detail = fmt.Sprintf("%s to %s is x%g", g.Unit, c.Unit, want)
	default:
		unit.Detail = fmt.Sprintf("%s to %s is x%g, proposal says x%g", g.Unit, c.Unit, want, rule.Factor)
	}
	var vals []float64
	outside := 0
	for _, r := range g.Records() {
		x, err := strconv.ParseFloat(r.Value, 64)
		if err != nil {
			continue
		}
		x *= rule.Factor
		vals = append(vals, x)
		if x < c.Min || x > c.Max {
			outside++
		}
	}
	sort.Float64s(vals)
	med := 0.0
	if len(vals) > 0 {
		med = vals[len(vals)/2]
	}
	name := Check{"name agrees", true, "the name is not in the synonym table, so this rests on the values"}
	if t, err := Table(g); err == nil {
		named, _ := ingest.Find(t.Rule.LOINC)
		name.OK = t.Rule.LOINC == c.LOINC
		name.Detail = fmt.Sprintf("%q reads as %s", g.Display, named.Name)
	}
	v.Checks = append(v.Checks, name, unit,
		Check{"every value possible", len(vals) > 0 && outside == 0, fmt.Sprintf("%d of %d converted values fall outside %g to %g %s", outside, len(vals), c.Min, c.Max, c.Unit)},
		Check{"values look like this test", len(vals) > 0 && med >= c.TypLo && med <= c.TypHi, fmt.Sprintf("middle value %.1f, usual range %g to %g", med, c.TypLo, c.TypHi)})
	v.OK = true
	for _, k := range v.Checks {
		v.OK = v.OK && k.OK
	}
	return v
}

var synonyms = []struct{ word, loinc string }{
	{"glucose", "2345-7"}, {"glu", "2345-7"}, {"a1c", "4548-4"}, {"creatinine", "2160-0"}, {"crea", "2160-0"},
	{"haemoglobin", "718-7"}, {"hemoglobin", "718-7"}, {"hgb", "718-7"}, {"cholesterol", "2093-3"}, {"chol", "2093-3"},
}

// Table is the fallback: whole-word synonym match, no guessing.
func Table(g ingest.Group) (Proposal, error) {
	words := strings.FieldsFunc(strings.ToLower(g.Code+" "+g.Display), func(r rune) bool { return !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9') })
	for _, s := range synonyms {
		for _, w := range words {
			if w != s.word {
				continue
			}
			c, _ := ingest.Find(s.loinc)
			f, ok := c.Factors[g.Unit]
			if !ok {
				continue
			}
			return Proposal{Rule: ingest.Rule{Tenant: g.Tenant, Code: g.Code, Unit: g.Unit, LOINC: c.LOINC, Factor: f}, By: "synonym table", Reason: fmt.Sprintf("%q is a listed synonym for %s", w, c.Name)}, nil
		}
	}
	return Proposal{}, errors.New("the synonym table does not know this code; a person has to map it")
}

type Model struct {
	URL  string
	HTTP *http.Client
}

func NewModel(url string, timeout time.Duration) *Model {
	if url == "" {
		return nil
	}
	return &Model{strings.TrimRight(url, "/"), &http.Client{Timeout: timeout}}
}

func prompt(g ingest.Group) (string, string) {
	var b strings.Builder
	for _, c := range ingest.Concepts {
		fmt.Fprintf(&b, "%s = %s, stored in %s\n", c.LOINC, c.Name, c.Unit)
	}
	system := "You map one clinic's local lab code to a LOINC code from a fixed list and give the multiplier that converts the source unit to the stored unit. " +
		`Reply with only JSON: {"loinc":"...","factor":number,"reason":"one short sentence"}. Allowed codes:` + "\n" + b.String()
	user := fmt.Sprintf("local code: %s\ndescription: %s\nsource unit: %s\nsample values: %s", g.Code, g.Display, g.Unit, strings.Join(g.Samples, "; "))
	return system, user
}

func (m *Model) Propose(ctx context.Context, g ingest.Group, visitor string) (Proposal, error) {
	if m == nil {
		return Proposal{}, errors.New("no model gateway configured")
	}
	system, user := prompt(g)
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}}, "max_tokens": 160, "temperature": 0})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, m.URL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return Proposal{}, err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := m.HTTP.Do(req)
	if err != nil {
		return Proposal{}, errors.New("model gateway unreachable or timed out")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return Proposal{}, fmt.Errorf("model gateway returned status %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&d) != nil || len(d.Choices) == 0 {
		return Proposal{}, errors.New("model gateway reply not understood")
	}
	if d.Tier == "offline" {
		return Proposal{}, errors.New("the gateway had no model to run")
	}
	p, err := Parse(d.Choices[0].Message.Content, g)
	if d.Label == "" {
		d.Label = d.Tier
	}
	p.By = "model: " + d.Label
	return p, err
}

// Parse takes the first JSON object in a reply. The tenant, code and unit always come from the data.
func Parse(reply string, g ingest.Group) (Proposal, error) {
	i := strings.Index(reply, "{")
	if i < 0 {
		return Proposal{}, errors.New("model reply held no JSON object")
	}
	var v struct {
		LOINC  string  `json:"loinc"`
		Factor float64 `json:"factor"`
		Reason string  `json:"reason"`
	}
	if json.NewDecoder(strings.NewReader(reply[i:])).Decode(&v) != nil || v.LOINC == "" || v.Factor <= 0 {
		return Proposal{}, errors.New("model reply was not a usable rule")
	}
	return Proposal{Rule: ingest.Rule{Tenant: g.Tenant, Code: g.Code, Unit: g.Unit, LOINC: v.LOINC, Factor: v.Factor}, Reason: v.Reason}, nil
}

type Case struct {
	Name string `json:"name"`
	Kind string `json:"kind"`
	Want bool   `json:"want_pass"`
	Got  bool   `json:"got_pass"`
}

type KindScore struct {
	Kind  string `json:"kind"`
	Right int    `json:"right"`
	Total int    `json:"total"`
}

type Report struct {
	Cases []Case      `json:"cases"`
	Kinds []KindScore `json:"by_kind"`
	Pass  bool        `json:"pass"`
}

// Eval feeds the checker labelled rules, correct and deliberately wrong, over the sample quarantine.
func Eval() Report {
	p := ingest.New()
	for _, r := range ingest.Sample() {
		p.Receive(r)
	}
	groups := map[string]ingest.Group{}
	for _, g := range p.Groups() {
		if g.Mapping {
			groups[g.Code] = g
		}
	}
	labelled := []struct {
		kind, code, loinc string
		factor            float64
		want              bool
	}{
		{"correct rule", "GLU-SER", "2345-7", 18.016, true},
		{"correct rule", "CHOL-T", "2093-3", 38.67, true},
		{"correct rule", "HGB", "718-7", 0.1, true},
		{"correct rule", "KREA", "2160-0", 0.01131, true},
		{"correct rule", "SUGAR-3MO", "4548-4", 1, true},
		{"conversion forgotten", "GLU-SER", "2345-7", 1, false},
		{"conversion forgotten", "CHOL-T", "2093-3", 1, false},
		{"conversion forgotten", "HGB", "718-7", 1, false},
		{"conversion forgotten", "KREA", "2160-0", 1, false},
		{"wrong test", "GLU-SER", "2093-3", 38.67, false},
		{"wrong test", "SUGAR-3MO", "2345-7", 1, false},
		{"wrong test", "HGB", "4548-4", 1, false},
		{"invented code", "KREA", "9999-9", 1, false},
	}
	rep := Report{Pass: true}
	idx := map[string]int{}
	for _, l := range labelled {
		got := Verify(ingest.Rule{Code: l.code, LOINC: l.loinc, Factor: l.factor}, groups[l.code]).OK
		rep.Cases = append(rep.Cases, Case{fmt.Sprintf("%s -> %s x%g", l.code, l.loinc, l.factor), l.kind, l.want, got})
		i, ok := idx[l.kind]
		if !ok {
			i = len(rep.Kinds)
			idx[l.kind] = i
			rep.Kinds = append(rep.Kinds, KindScore{Kind: l.kind})
		}
		rep.Kinds[i].Total++
		if got == l.want {
			rep.Kinds[i].Right++
		} else {
			rep.Pass = false
		}
	}
	return rep
}
