package advisor

import (
	"errors"
	"fmt"
	"strings"
	"sync"
)

type Review struct {
	Reviewer string `json:"reviewer"`
	Role     string `json:"role"`
	Verdict  string `json:"verdict"`
	Comment  string `json:"comment"`
}

type Decision struct {
	ID         string            `json:"id"`
	ScenarioID string            `json:"scenario"`
	Title      string            `json:"title"`
	Author     string            `json:"author"`
	Weights    map[string]int    `json:"weights"`
	Chosen     string            `json:"chosen"`
	Override   string            `json:"override"`
	Exceptions map[string]string `json:"exceptions"`
	Analysis   Analysis          `json:"analysis"`
	Reviews    []Review          `json:"reviews"`
	Status     string            `json:"status"`
	Reasons    []string          `json:"reasons"`
}

type Proposal struct {
	Scenario   string            `json:"scenario"`
	Author     string            `json:"author"`
	Weights    map[string]int    `json:"weights"`
	Chosen     string            `json:"chosen"`
	Override   string            `json:"override"`
	Exceptions map[string]string `json:"exceptions"`
}

type Store struct {
	mu  sync.Mutex
	seq int
	all []*Decision
}

func NewStore() *Store { return &Store{} }

var ErrInvalid = errors.New("invalid")

func invalid(f string, a ...any) error { return fmt.Errorf("%w: %s", ErrInvalid, fmt.Sprintf(f, a...)) }

func (s *Store) Propose(p Proposal) (*Decision, error) {
	sc, ok := FindScenario(p.Scenario)
	if !ok {
		return nil, invalid("unknown scenario %q", p.Scenario)
	}
	if strings.TrimSpace(p.Author) == "" {
		return nil, invalid("author is required")
	}
	if err := ValidateWeights(p.Weights); err != nil {
		return nil, invalid("%v", err)
	}
	an := Analyse(sc, p.Weights)
	var chosen *Ranked
	for i := range an.Ranking {
		if an.Ranking[i].Option.ID == p.Chosen {
			chosen = &an.Ranking[i]
		}
	}
	if chosen == nil {
		return nil, invalid("chosen option %q is not in this scenario", p.Chosen)
	}
	if chosen.Rank != 1 && strings.TrimSpace(p.Override) == "" {
		return nil, invalid("%q ranks #%d under these weights: record why it wins anyway (override)", chosen.Option.Name, chosen.Rank)
	}
	for _, d := range chosen.Drift {
		if d.Severity == "warn" && strings.TrimSpace(p.Exceptions[d.Field]) == "" {
			return nil, invalid("%s=%q departs from the standard: record an exception with a reason", d.Field, d.Value)
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.seq++
	d := &Decision{
		ID: fmt.Sprintf("ADR-%03d", s.seq), ScenarioID: sc.ID, Title: sc.Title, Author: p.Author,
		Weights: p.Weights, Chosen: p.Chosen, Override: p.Override, Exceptions: p.Exceptions, Analysis: an, Reviews: []Review{},
	}
	s.all = append(s.all, d)
	refresh(d)
	return d, nil
}

func (s *Store) Review(id string, r Review) (*Decision, error) {
	if strings.TrimSpace(r.Reviewer) == "" {
		return nil, invalid("reviewer is required")
	}
	if r.Verdict != "approve" && r.Verdict != "changes" {
		return nil, invalid("verdict must be approve or changes")
	}
	if r.Role != "architect" && r.Role != "engineer" {
		return nil, invalid("role must be architect or engineer")
	}
	if r.Verdict == "changes" && strings.TrimSpace(r.Comment) == "" {
		return nil, invalid("a change request needs a comment")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	d := s.find(id)
	if d == nil {
		return nil, ErrNotFound
	}
	if strings.EqualFold(d.Author, r.Reviewer) {
		return nil, invalid("the author cannot review their own decision")
	}
	d.Reviews = append(d.Reviews, r)
	refresh(d)
	return d, nil
}

var ErrNotFound = errors.New("not found")

func (s *Store) find(id string) *Decision {
	for _, d := range s.all {
		if d.ID == id {
			return d
		}
	}
	return nil
}

func (s *Store) Get(id string) (*Decision, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	d := s.find(id)
	if d == nil {
		return nil, false
	}
	c := *d
	return &c, true
}

func (s *Store) List() []Decision {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]Decision, 0, len(s.all))
	for _, d := range s.all {
		out = append(out, *d)
	}
	return out
}

func refresh(d *Decision) {
	latest := map[string]Review{}
	for _, r := range d.Reviews {
		latest[strings.ToLower(r.Reviewer)] = r
	}
	approvals, architect, changes := 0, false, 0
	for _, r := range latest {
		if r.Verdict == "approve" {
			approvals++
			if r.Role == "architect" {
				architect = true
			}
		} else {
			changes++
		}
	}
	d.Reasons = []string{}
	for _, rk := range d.Analysis.Ranking {
		if rk.Option.ID == d.Chosen && rk.Blocked {
			d.Status = "rejected"
			for _, x := range rk.Drift {
				if x.Severity == "block" {
					d.Reasons = append(d.Reasons, fmt.Sprintf("Blocked by standard %s: %s", x.Field, x.Why))
				}
			}
			return
		}
	}
	if changes > 0 {
		d.Status = "changes-requested"
		d.Reasons = append(d.Reasons, fmt.Sprintf("%d reviewer(s) asked for changes", changes))
		return
	}
	if approvals < 2 {
		d.Reasons = append(d.Reasons, fmt.Sprintf("needs 2 approvals, has %d", approvals))
	}
	if !architect {
		d.Reasons = append(d.Reasons, "needs one approval from an architect")
	}
	if len(d.Reasons) == 0 {
		d.Status = "accepted"
		return
	}
	d.Status = "proposed"
}
