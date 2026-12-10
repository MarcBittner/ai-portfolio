package onboard

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"
)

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

// Draft is a proposed mapping plus who decided each field.
type Draft struct {
	Mapping Mapping           `json:"mapping"`
	By      map[string]string `json:"by"`
	Model   string            `json:"model"`
	Note    string            `json:"note,omitempty"`
}

var headerWords = map[string][]string{
	"producer_id": {"agent_no", "writing no", "agent id", "producer id"},
	"name":        {"agent_name", "producer", "agent name"},
	"npn":         {"npn", "national producer number"},
	"states":      {"lic_states", "appointed in", "states"},
	"lines":       {"loa", "products", "lines"},
	"level":       {"contract_lvl", "tier", "level"},
	"upline":      {"upline_no", "reports to", "upline"},
	"effective":   {"eff_dt", "start", "effective date"},
}

var lineWords = map[string]string{"l": "life", "ah": "health", "p": "property", "c": "casualty", "term life": "life", "whole life": "life", "life": "life", "health": "health", "property": "property", "casualty": "casualty"}

var levelWords = map[string]string{"associate": "agent", "agent": "agent", "senior": "senior_agent", "agency": "general_agency"}

var idRe = regexp.MustCompile(`^[A-Z]+-?\d+$`)

// fits reports whether a column's values look like the field.
func fits(field, col string, headers []string, rows []Row) bool {
	if !has(headers, col) {
		return false
	}
	good, total := 0, 0
	for _, r := range rows {
		x := r[col]
		if x == "" {
			continue
		}
		total++
		ok := false
		switch field {
		case "producer_id", "upline":
			ok = idRe.MatchString(x)
		case "name":
			ok = strings.ContainsAny(x, " ,") && !strings.ContainsAny(x, "0123456789")
		case "npn":
			ok = npnRe.MatchString(x)
		case "states":
			ok = true
			for _, s := range Split(x) {
				ok = ok && states[s]
			}
		case "effective":
			ok = detectDate(x) != ""
		case "lines", "level":
			ok = len(x) < 40 && !states[x] && !idRe.MatchString(x) && detectDate(x) == ""
		}
		if ok {
			good++
		}
	}
	if total == 0 || good*4 < total*3 {
		return false
	}
	// An id is on every row and never repeats; an upline is neither.
	if field == "producer_id" {
		return total == len(rows) && len(Codes(rows, col, false)) == len(rows)
	}
	if field == "upline" {
		return len(Codes(rows, col, false)) < len(rows)
	}
	return true
}

func detectDate(x string) string {
	for _, f := range []string{"YYYY-MM-DD", "MM/DD/YYYY", "DD/MM/YYYY"} {
		if _, err := time.Parse(dateLayouts[f], x); err == nil {
			return f
		}
	}
	return ""
}

func dateFormat(rows []Row, col string) string {
	for _, f := range []string{"YYYY-MM-DD", "MM/DD/YYYY", "DD/MM/YYYY"} {
		all := len(rows) > 0
		for _, r := range rows {
			_, err := time.Parse(dateLayouts[f], r[col])
			all = all && err == nil
		}
		if all {
			return f
		}
	}
	return ""
}

// Combine keeps a model's choice only where the data agrees with it, and fills the rest from rules.
// The date format is always read from the data.
func Combine(carrier string, proposed *Mapping) Draft {
	c, _ := Find(carrier)
	headers, rows := c.Parse()
	d := Draft{Mapping: Mapping{Columns: map[string]string{}, LineCodes: map[string]string{}, LevelCodes: map[string]string{}}, By: map[string]string{}}
	taken := map[string]bool{}
	if proposed != nil {
		for _, f := range Fields {
			col := proposed.Columns[f]
			if !taken[col] && fits(f, col, headers, rows) {
				d.Mapping.Columns[f], d.By[f], taken[col] = col, "model", true
			}
		}
	}
	for _, f := range Fields {
		if d.By[f] != "" {
			continue
		}
		d.By[f] = "needs a person"
		for _, h := range headers {
			if !taken[h] && has(headerWords[f], strings.TrimSuffix(strings.ToLower(h), ".")) && fits(f, h, headers, rows) {
				d.Mapping.Columns[f], d.By[f], taken[h] = h, "rules", true
				break
			}
		}
	}
	translate := func(codes []string, from map[string]string, to map[string]string, allowed []string, words map[string]string, kind string) {
		for _, code := range codes {
			key := kind + " " + code
			// A word the table knows wins over the model: business terms are not for guessing.
			if w := words[strings.ToLower(code)]; w != "" {
				to[code], d.By[key] = w, "rules"
				if from[code] == w {
					d.By[key] = "model"
				}
			} else if has(allowed, from[code]) {
				to[code], d.By[key] = from[code], "model"
			} else {
				d.By[key] = "needs a person"
			}
		}
	}
	var pl, pv map[string]string
	if proposed != nil {
		pl, pv = proposed.LineCodes, proposed.LevelCodes
	}
	translate(Codes(rows, d.Mapping.Columns["lines"], true), pl, d.Mapping.LineCodes, Lines, lineWords, "line")
	translate(Codes(rows, d.Mapping.Columns["level"], false), pv, d.Mapping.LevelCodes, Levels, levelWords, "level")
	d.Mapping.DateFormat = dateFormat(rows, d.Mapping.Columns["effective"])
	return d
}

func prompt(c Carrier) (string, string) {
	headers, rows := c.Parse()
	system := "Match each field of an insurance producer model to one column header of a carrier file. Copy header names exactly. " +
		"upline is the id of the producer's manager, lines are the products they may sell, level is their contract level. " +
		`Reply with only compact JSON with all eight keys: {"columns":{"producer_id":"","name":"","npn":"","states":"","lines":"","level":"","upline":"","effective":""}}`
	var b strings.Builder
	if len(rows) > 0 {
		for _, h := range headers {
			fmt.Fprintf(&b, "header %q, example %q\n", h, rows[min(1, len(rows)-1)][h])
		}
	}
	return system, b.String()
}

func (m *Model) ask(ctx context.Context, c Carrier, visitor string) (*Mapping, string, error) {
	if m == nil {
		return nil, "", errors.New("no model gateway configured")
	}
	system, user := prompt(c)
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": user}}, "max_tokens": 160, "temperature": 0})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, m.URL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return nil, "", err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := m.HTTP.Do(req)
	if err != nil {
		return nil, "", errors.New("model gateway unreachable or timed out")
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, "", fmt.Errorf("model gateway returned status %d", resp.StatusCode)
	}
	var d struct {
		Choices []struct {
			Message struct{ Content string } `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&d) != nil || len(d.Choices) == 0 {
		return nil, "", errors.New("model gateway reply not understood")
	}
	if d.Tier == "offline" {
		return nil, "", errors.New("the gateway had no model to run")
	}
	if d.Label == "" {
		d.Label = d.Tier
	}
	p, err := ParseReply(d.Choices[0].Message.Content)
	return p, d.Label, err
}

// ParseReply takes the first JSON object in a model reply.
func ParseReply(reply string) (*Mapping, error) {
	i := strings.Index(reply, "{")
	if i < 0 {
		return nil, errors.New("model reply held no JSON object")
	}
	var p Mapping
	if json.NewDecoder(strings.NewReader(reply[i:])).Decode(&p) != nil || len(p.Columns) == 0 {
		return nil, errors.New("model reply was not a usable mapping")
	}
	return &p, nil
}

func (m *Model) Draft(ctx context.Context, carrier, visitor string) Draft {
	c, _ := Find(carrier)
	p, label, err := m.ask(ctx, c, visitor)
	d := Combine(carrier, p)
	d.Model = label
	if err != nil {
		d.Model, d.Note = "", "No model answer ("+err.Error()+"), so the rules drafted this."
	}
	return d
}
