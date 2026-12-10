// Package onboard turns a carrier's producer file into one clean model. The log keeps raw rows, so
// every view of the data is a replay of the log under whichever mapping is live.
package onboard

import (
	"crypto/sha256"
	"encoding/csv"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"regexp"
	"sort"
	"strings"
	"time"
)

var Fields = []string{"producer_id", "name", "npn", "states", "lines", "level", "upline", "effective"}

var Lines = []string{"life", "health", "property", "casualty"}

var Levels = []string{"agent", "senior_agent", "general_agency"}

// Commission rate by contract level, in percent.
var rates = map[string]int{"agent": 10, "senior_agent": 12, "general_agency": 15}

var dateLayouts = map[string]string{"MM/DD/YYYY": "01/02/2006", "DD/MM/YYYY": "02/01/2006", "YYYY-MM-DD": "2006-01-02"}

type Mapping struct {
	Columns    map[string]string `json:"columns"`
	LineCodes  map[string]string `json:"line_codes"`
	LevelCodes map[string]string `json:"level_codes"`
	DateFormat string            `json:"date_format"`
}

type Row = map[string]string

func Find(id string) (Carrier, bool) {
	for _, c := range Carriers {
		if c.ID == id {
			return c, true
		}
	}
	return Carrier{}, false
}

func (c Carrier) Parse() ([]string, []Row) {
	r := csv.NewReader(strings.NewReader(c.Text))
	r.Comma = rune(c.Delim[0])
	all, err := r.ReadAll()
	if err != nil || len(all) == 0 {
		return nil, nil
	}
	var rows []Row
	for _, line := range all[1:] {
		row := Row{}
		for i, h := range all[0] {
			row[h] = strings.TrimSpace(line[i])
		}
		rows = append(rows, row)
	}
	return all[0], rows
}

type Producer struct {
	ID        string   `json:"id"`
	Name      string   `json:"name"`
	NPN       string   `json:"npn"`
	States    []string `json:"states"`
	Lines     []string `json:"lines"`
	Level     string   `json:"level"`
	Upline    string   `json:"upline"`
	Effective string   `json:"effective"`
	Held      []string `json:"held,omitempty"`
}

type Payment struct {
	Sale
	Cents int    `json:"cents"`
	Held  string `json:"held,omitempty"`
}

type View struct {
	Producers  []Producer `json:"producers"`
	Payments   []Payment  `json:"payments"`
	Clean      int        `json:"clean"`
	HeldRows   int        `json:"held_rows"`
	HeldSales  int        `json:"held_sales"`
	TotalCents int        `json:"total_cents"`
}

var npnRe = regexp.MustCompile(`^\d{6,10}$`)

var states = func() map[string]bool {
	m := map[string]bool{}
	for _, s := range strings.Fields("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC") {
		m[s] = true
	}
	return m
}()

func Split(v string) []string {
	var out []string
	for _, p := range strings.FieldsFunc(v, func(r rune) bool { return r == ';' || r == ',' }) {
		if p = strings.TrimSpace(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}

func apply(row Row, m Mapping) Producer {
	get := func(f string) string { return row[m.Columns[f]] }
	p := Producer{ID: get("producer_id"), Name: get("name"), NPN: get("npn"), Upline: get("upline")}
	hold := func(format string, a ...any) { p.Held = append(p.Held, fmt.Sprintf(format, a...)) }
	if p.ID == "" {
		hold("no producer id")
	}
	if !npnRe.MatchString(p.NPN) {
		hold("NPN %q is not a number", p.NPN)
	}
	for _, s := range Split(get("states")) {
		if !states[s] {
			hold("%q is not a state", s)
			continue
		}
		p.States = append(p.States, s)
	}
	for _, c := range Split(get("lines")) {
		if l := m.LineCodes[c]; l != "" {
			p.Lines = append(p.Lines, l)
		} else {
			hold("line code %q is not mapped", c)
		}
	}
	if p.Level = m.LevelCodes[get("level")]; rates[p.Level] == 0 {
		hold("contract level %q is not mapped", get("level"))
	}
	if t, err := time.Parse(dateLayouts[m.DateFormat], get("effective")); err == nil {
		p.Effective = t.Format("2006-01-02")
	} else {
		hold("date %q does not read as %s", get("effective"), m.DateFormat)
	}
	return p
}

// Project is a pure function of the raw rows, the sales and the mapping.
func Project(carrier string, m Mapping) View {
	c, _ := Find(carrier)
	_, rows := c.Parse()
	v := View{Producers: []Producer{}, Payments: []Payment{}}
	byID := map[string]Producer{}
	for _, r := range rows {
		p := apply(r, m)
		if _, dup := byID[p.ID]; dup && p.ID != "" {
			p.Held = append(p.Held, fmt.Sprintf("producer id %q appears twice", p.ID))
		}
		byID[p.ID] = p
		v.Producers = append(v.Producers, p)
	}
	for i, p := range v.Producers {
		if p.Upline != "" {
			if _, ok := byID[p.Upline]; !ok || p.Upline == p.ID {
				v.Producers[i].Held = append(p.Held, fmt.Sprintf("upline %q is not another producer in the file", p.Upline))
				byID[p.ID] = v.Producers[i]
			}
		}
		if len(v.Producers[i].Held) == 0 {
			v.Clean++
		} else {
			v.HeldRows++
		}
	}
	for _, s := range Sales {
		if s.Carrier != carrier {
			continue
		}
		pay := Payment{Sale: s}
		p, ok := byID[s.Producer]
		switch {
		case !ok:
			pay.Held = "producer not found"
		case len(p.Held) > 0:
			pay.Held = "producer record is on hold"
		case !has(p.States, s.State):
			pay.Held = "not licensed in " + s.State
		case !has(p.Lines, s.Line):
			pay.Held = "not authorised for " + s.Line
		default:
			pay.Cents = s.Premium * rates[p.Level]
			v.TotalCents += pay.Cents
		}
		if pay.Held != "" {
			v.HeldSales++
		}
		v.Payments = append(v.Payments, pay)
	}
	return v
}

func has(list []string, x string) bool {
	for _, y := range list {
		if y == x {
			return true
		}
	}
	return false
}

func (v View) Checksum() string {
	b, _ := json.Marshal(v)
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:6])
}

type Change struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	What   string `json:"what"`
	Before string `json:"before"`
	After  string `json:"after"`
}

type Diff struct {
	Released    int      `json:"released"`
	NewlyHeld   []string `json:"newly_held"`
	Changes     []Change `json:"changes"`
	BeforeCents int      `json:"before_cents"`
	AfterCents  int      `json:"after_cents"`
}

// Compare lists what a replay under the new mapping would change.
func Compare(a, b View) Diff {
	d := Diff{NewlyHeld: []string{}, Changes: []Change{}, BeforeCents: a.TotalCents, AfterCents: b.TotalCents}
	for i, n := range b.Producers {
		var o Producer
		if i < len(a.Producers) {
			o = a.Producers[i]
		}
		wasClean := i < len(a.Producers) && len(o.Held) == 0
		switch {
		case wasClean && len(n.Held) > 0:
			d.NewlyHeld = append(d.NewlyHeld, fmt.Sprintf("%s: %s", o.Name, n.Held[0]))
		case !wasClean && len(n.Held) == 0:
			d.Released++
		}
		add := func(what, x, y string) {
			if i < len(a.Producers) && x != y {
				d.Changes = append(d.Changes, Change{n.ID, n.Name, what, x, y})
			}
		}
		add("level", o.Level, n.Level)
		add("lines", strings.Join(o.Lines, ", "), strings.Join(n.Lines, ", "))
		add("effective date", o.Effective, n.Effective)
		add("on hold", strings.Join(o.Held, "; "), strings.Join(n.Held, "; "))
	}
	paid := map[string]Payment{}
	for _, p := range a.Payments {
		paid[p.ID] = p
	}
	for _, p := range b.Payments {
		o, ok := paid[p.ID]
		if ok && o.Cents != p.Cents {
			d.Changes = append(d.Changes, Change{p.ID, p.Producer, "commission", money(o), money(p)})
		}
	}
	return d
}

func money(p Payment) string {
	if p.Held != "" {
		return "held"
	}
	return fmt.Sprintf("$%d.%02d", p.Cents/100, p.Cents%100)
}

type Check struct {
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

type Verdict struct {
	Checks []Check `json:"checks"`
	OK     bool    `json:"ok"`
}

// Verify decides whether a mapping may go live. live is nil for a carrier's first mapping.
func Verify(carrier string, m Mapping, live *Mapping) Verdict {
	c, _ := Find(carrier)
	headers, rows := c.Parse()
	var missing, shared []string
	used := map[string]string{}
	for _, f := range Fields {
		col := m.Columns[f]
		if !has(headers, col) {
			missing = append(missing, f)
		} else if other, ok := used[col]; ok {
			shared = append(shared, other+" and "+f+" both read "+col)
		}
		used[col] = f
	}
	v := Verdict{Checks: []Check{
		{"every field has a column", len(missing) == 0, orElse(strings.Join(missing, ", "), "all 8 fields")},
		{"no column used twice", len(shared) == 0, orElse(strings.Join(shared, "; "), "one column per field")},
	}}
	next := Project(carrier, m)
	if live == nil {
		// A file always has some bad rows. A wrong mapping breaks most of them.
		v.Checks = append(v.Checks, Check{"at least 3 in 4 rows read cleanly", next.Clean*4 >= len(rows)*3, fmt.Sprintf("%d of %d rows clean", next.Clean, len(rows))})
	} else {
		d := Compare(Project(carrier, *live), next)
		v.Checks = append(v.Checks, Check{"no clean record becomes held", len(d.NewlyHeld) == 0, orElse(strings.Join(d.NewlyHeld, "; "), "nothing that worked stops working")})
	}
	v.OK = true
	for _, k := range v.Checks {
		v.OK = v.OK && k.OK
	}
	return v
}

func orElse(s, alt string) string {
	if s == "" {
		return alt
	}
	return s
}

// Codes returns the distinct source values a mapping has to translate for a column.
func Codes(rows []Row, column string, list bool) []string {
	seen := map[string]bool{}
	for _, r := range rows {
		vals := []string{r[column]}
		if list {
			vals = Split(r[column])
		}
		for _, x := range vals {
			if x != "" {
				seen[x] = true
			}
		}
	}
	out := []string{}
	for k := range seen {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

type Event struct {
	Seq     int      `json:"seq"`
	Type    string   `json:"type"`
	Carrier string   `json:"carrier"`
	Note    string   `json:"note"`
	Mapping *Mapping `json:"mapping,omitempty"`
}

// Log is append only. Live mappings are whatever the last mapping.published event says.
type Log struct{ Events []Event }

func NewLog() *Log {
	l := &Log{}
	for _, c := range Carriers {
		_, rows := c.Parse()
		l.Append("file.received", c.ID, fmt.Sprintf("%s, %d raw rows", c.File, len(rows)), nil)
		n := 0
		for _, s := range Sales {
			if s.Carrier == c.ID {
				n++
			}
		}
		l.Append("sales.received", c.ID, fmt.Sprintf("%d policy sales", n), nil)
	}
	for id, m := range Initial() {
		m := m
		l.Append("mapping.published", id, "v1 by onboarding", &m)
	}
	return l
}

func (l *Log) Append(kind, carrier, note string, m *Mapping) {
	l.Events = append(l.Events, Event{len(l.Events) + 1, kind, carrier, note, m})
}

func (l *Log) Live(carrier string) (*Mapping, int) {
	var m *Mapping
	n := 0
	for _, e := range l.Events {
		if e.Carrier == carrier && e.Type == "mapping.published" {
			m, n = e.Mapping, n+1
		}
	}
	return m, n
}
