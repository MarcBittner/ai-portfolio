package lab

import (
	"fmt"
	"sync"
	"time"
)

type Event struct {
	MS   int64  `json:"ms"`
	Text string `json:"text"`
	Kind string `json:"kind,omitempty"`
}

type Table struct {
	Title string     `json:"title"`
	Cols  []string   `json:"cols"`
	Rows  [][]string `json:"rows"`
}

// Series is a proof's own chart, when the shared one does not fit.
type Series struct {
	Title string               `json:"title"`
	Unit  string               `json:"unit"`
	X     string               `json:"x"`
	Xs    []float64            `json:"xs"`
	Lines map[string][]float64 `json:"lines"`
}

// Run is one action on the lab, watched by everyone.
type Run struct {
	ID      int       `json:"id"`
	Kind    string    `json:"kind"`
	Title   string    `json:"title"`
	By      string    `json:"by"`
	Started time.Time `json:"started"`
	Ended   time.Time `json:"ended,omitzero"`
	ETASec  int       `json:"eta_sec"`
	State   string    `json:"state"`
	Events  []Event   `json:"events"`
	Tables  []Table   `json:"tables"`
	Charts  []Series  `json:"charts,omitempty"`
	Summary []string  `json:"summary,omitempty"`
	Points  []Point   `json:"points,omitempty"`

	lab *Lab
}

var runMu sync.Mutex

func (r *Run) copy() *Run {
	if r == nil {
		return nil
	}
	runMu.Lock()
	defer runMu.Unlock()
	c := *r
	c.Events = append([]Event{}, r.Events...)
	c.Tables = append([]Table{}, r.Tables...)
	c.Charts = append([]Series{}, r.Charts...)
	c.Summary = append([]string{}, r.Summary...)
	return &c
}

func (r *Run) Log(kind, format string, a ...any) {
	runMu.Lock()
	defer runMu.Unlock()
	r.Events = append(r.Events, Event{MS: time.Since(r.Started).Milliseconds(), Kind: kind, Text: fmt.Sprintf(format, a...)})
}

func (r *Run) AddTable(t Table) {
	runMu.Lock()
	defer runMu.Unlock()
	r.Tables = append(r.Tables, t)
}

// Row appends to the table with that title, creating it with cols.
func (r *Run) Row(title string, cols []string, row ...string) {
	runMu.Lock()
	defer runMu.Unlock()
	for i := range r.Tables {
		if r.Tables[i].Title == title {
			r.Tables[i].Rows = append(append([][]string{}, r.Tables[i].Rows...), row)
			return
		}
	}
	r.Tables = append(r.Tables, Table{Title: title, Cols: cols, Rows: [][]string{row}})
}

func (r *Run) SetCharts(c []Series) {
	runMu.Lock()
	defer runMu.Unlock()
	r.Charts = c
}

func (r *Run) Say(format string, a ...any) {
	runMu.Lock()
	defer runMu.Unlock()
	r.Summary = append(r.Summary, fmt.Sprintf(format, a...))
}
