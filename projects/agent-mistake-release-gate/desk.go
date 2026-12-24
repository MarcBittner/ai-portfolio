package main

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"sync"
	"time"
)

type refusal struct {
	status int
	text   string
}

func (r refusal) Error() string { return r.text }

type version struct {
	number   int
	settings Settings
}

// checked remembers exactly what a release check compared, so an old pass cannot release something else.
type checked struct {
	live   version
	cases  int
	report GateReport
}

type runState struct {
	FailedRun
	draft     *Draft
	diagnosis *Diagnosis
	checks    map[string]checked
}

type logLine struct {
	At   string `json:"at"`
	Text string `json:"text"`
}

type Desk struct {
	mu       sync.Mutex
	model    Model
	recorded version
	versions []version
	next     int
	cases    []Case
	runs     []*runState
	log      []logLine
	epoch    int
}

func NewDesk(m Model) *Desk {
	d := &Desk{model: m}
	d.Reset()
	return d
}

func (d *Desk) Reset() {
	d.mu.Lock()
	defer d.mu.Unlock()
	d.recorded = version{12, firstRelease()}
	d.versions, d.next, d.cases, d.runs, d.log = []version{d.recorded}, 13, baseCases(), nil, nil
	d.epoch++
	for _, r := range failedRuns() {
		d.runs = append(d.runs, &runState{FailedRun: r, checks: map[string]checked{}})
	}
	d.note("Version 12 is live.")
}

func (d *Desk) note(format string, args ...any) {
	d.log = append([]logLine{{time.Now().UTC().Format("15:04 UTC"), fmt.Sprintf(format, args...)}}, d.log...)
	if len(d.log) > 20 {
		d.log = d.log[:20]
	}
}

func (d *Desk) live() version { return d.versions[len(d.versions)-1] }

func (d *Desk) find(id string) (*runState, error) {
	for _, r := range d.runs {
		if r.ID == id {
			return r, nil
		}
	}
	return nil, refusal{404, "There is no such run."}
}

func (r *runState) fix(id string) (Fix, error) {
	i := slices.IndexFunc(r.Fixes, func(f Fix) bool { return f.ID == id })
	if i < 0 {
		return Fix{}, refusal{404, "There is no such fix for this run."}
	}
	return r.Fixes[i], nil
}

func (d *Desk) AddCase(ctx context.Context, id, note, visitor string) error {
	d.mu.Lock()
	r, err := d.find(id)
	if err == nil && r.draft != nil {
		err = refusal{409, "This run already has a test case."}
	}
	if err != nil {
		d.mu.Unlock()
		return err
	}
	live, epoch, run := d.live(), d.epoch, r.FailedRun
	d.mu.Unlock()

	// The model can take seconds, so other visitors must not wait on the lock.
	draft, err := draftCase(ctx, d.model, live.settings, run, note, visitor)
	if errors.Is(err, errAlreadyRight) {
		return refusal{409, err.Error()}
	}
	if err != nil {
		return refusal{422, err.Error()}
	}

	d.mu.Lock()
	defer d.mu.Unlock()
	if d.epoch != epoch || r.draft != nil || d.live() != live {
		return refusal{409, "Somebody else changed the desk while the test case was being written. Try again."}
	}
	r.draft = &draft
	d.cases = append(d.cases, Case{r.ID, r.Tab, r.Ticket, draft.Expect})
	d.note("Test case added: %s.", r.Tab)
	return nil
}

func (d *Desk) Diagnose(id string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	r, err := d.find(id)
	if err != nil {
		return err
	}
	if r.draft == nil {
		return refusal{409, "Write the test case first. Without the right answer no step can be judged."}
	}
	g := diagnose(d.recorded.settings, Case{r.ID, r.Tab, r.Ticket, r.draft.Expect})
	r.diagnosis = &g
	return nil
}

func (d *Desk) Check(id, fixID string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	r, err := d.find(id)
	if err != nil {
		return err
	}
	f, err := r.fix(fixID)
	if err != nil {
		return err
	}
	if r.draft == nil {
		return refusal{409, "Write the test case first. Without it the check cannot see this failure."}
	}
	next := d.live().settings
	f.apply(&next)
	if next == d.live().settings {
		return refusal{409, "This fix is already live."}
	}
	g := gate(d.live().settings, next, d.cases, r.ID)
	r.checks[fixID] = checked{d.live(), len(d.cases), g}
	if !g.Pass {
		d.note("Blocked: %s.", f.Label)
	}
	return nil
}

func (d *Desk) current(c checked) bool { return c.live == d.live() && c.cases == len(d.cases) }

func (d *Desk) Release(id, fixID string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	r, err := d.find(id)
	if err != nil {
		return err
	}
	f, err := r.fix(fixID)
	if err != nil {
		return err
	}
	c, ok := r.checks[fixID]
	switch {
	case !ok:
		return refusal{409, "Run the release check first."}
	case !d.current(c):
		return refusal{409, "The live version or the test cases changed since this check. Run it again."}
	case !c.report.Pass:
		d.note("Release refused: %s.", f.Label)
		return refusal{409, "Release refused. " + c.report.Reasons[0]}
	}
	next := d.live().settings
	f.apply(&next)
	d.versions = append(d.versions, version{d.next, next})
	d.next++
	d.note("Version %d released: %s.", d.live().number, f.Label)
	return nil
}

func (d *Desk) RollBack() error {
	d.mu.Lock()
	defer d.mu.Unlock()
	if len(d.versions) == 1 {
		return refusal{409, "There is no earlier version to go back to."}
	}
	from := d.live().number
	d.versions = d.versions[:len(d.versions)-1]
	d.note("Rolled back from version %d to version %d.", from, d.live().number)
	return nil
}

type stepView struct {
	Step string `json:"step"`
	Did  string `json:"did"`
}

type caseView struct {
	Source  string    `json:"source"`
	Dropped string    `json:"dropped"`
	Rows    [4]string `json:"rows"`
}

type fixView struct {
	Fix
	Report *GateReport `json:"report"`
	Stale  bool        `json:"stale"`
	Live   bool        `json:"live"`
}

type runView struct {
	ID        string     `json:"id"`
	Tab       string     `json:"tab"`
	Headline  string     `json:"headline"`
	Ticket    Ticket     `json:"ticket"`
	Note      string     `json:"note"`
	Steps     []stepView `json:"steps"`
	Case      *caseView  `json:"case"`
	Diagnosis *Diagnosis `json:"diagnosis"`
	Fixes     []fixView  `json:"fixes"`
	Answer    string     `json:"answer"`
	Right     bool       `json:"right"`
}

type deskView struct {
	Version  int       `json:"version"`
	Previous int       `json:"previous"`
	Cases    int       `json:"cases"`
	Passing  int       `json:"passing"`
	Runs     []runView `json:"runs"`
	Log      []logLine `json:"log"`
}

func (d *Desk) View() deskView {
	d.mu.Lock()
	defer d.mu.Unlock()
	live := d.live()
	v := deskView{Version: live.number, Cases: len(d.cases), Log: slices.Clone(d.log)}
	if len(d.versions) > 1 {
		v.Previous = d.versions[len(d.versions)-2].number
	}
	for _, c := range d.cases {
		if runAgent(live.settings, c.Ticket).Outcome == c.Expect.Outcome {
			v.Passing++
		}
	}
	for _, r := range d.runs {
		now := runAgent(live.settings, r.Ticket).Outcome
		rv := runView{ID: r.ID, Tab: r.Tab, Headline: r.Headline, Ticket: r.Ticket, Note: r.Note, Diagnosis: r.diagnosis, Answer: now.String()}
		for i, did := range trace(runAgent(d.recorded.settings, r.Ticket)) {
			rv.Steps = append(rv.Steps, stepView{stepNames[i], did})
		}
		if r.draft != nil {
			e := r.draft.Expect
			network := e.Network
			if network == "" {
				network = "not needed"
			}
			rv.Case = &caseView{r.draft.Source, r.draft.Dropped, [4]string{network, runbookTitle(e.Runbook), e.Status, e.Outcome.String()}}
			rv.Right = now == e.Outcome
		}
		for _, f := range r.Fixes {
			next := live.settings
			f.apply(&next)
			fv := fixView{Fix: f, Live: next == live.settings}
			if c, ok := r.checks[f.ID]; ok {
				report := c.report
				fv.Report, fv.Stale = &report, !d.current(c)
			}
			rv.Fixes = append(rv.Fixes, fv)
		}
		v.Runs = append(v.Runs, rv)
	}
	return v
}
