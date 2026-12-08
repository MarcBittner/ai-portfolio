package guard

import (
	"errors"
	"fmt"
	"sync"
	"time"

	"costguard/internal/costs"
)

var (
	ErrNotFound = errors.New("not found")
	ErrRefused  = errors.New("refused")
)

type Audit struct {
	At     time.Time
	Actor  string
	Action string
	Target string
	Note   string
}

type Pending struct {
	ID       string
	Req      Request
	Verdict  Verdict
	Approved bool
	Applied  bool
	Reading  string
}

type Service struct {
	mu        sync.Mutex
	env       *costs.Env
	findings  []Finding
	committed map[string]int64
	pending   []*Pending
	audit     []Audit
	seq       int
	Now       func() time.Time
}

func New() *Service {
	s := &Service{Now: time.Now}
	s.Reset()
	return s
}

func (s *Service) Env() *costs.Env { return s.env }

func (s *Service) Reset() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.env = costs.Seed()
	s.findings = Detect(s.env)
	s.committed = map[string]int64{}
	s.pending = nil
	s.audit = nil
	s.seq = 0
}

func (s *Service) log(actor, action, target, note string) {
	s.audit = append(s.audit, Audit{s.Now().UTC(), actor, action, target, note})
}

func (s *Service) Audit() []Audit {
	s.mu.Lock()
	defer s.mu.Unlock()
	return append([]Audit(nil), s.audit...)
}

func (s *Service) Burns() []costs.Burn {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []costs.Burn
	for _, t := range s.env.Teams {
		out = append(out, s.env.Burn(t.ID, s.committed[t.ID]))
	}
	return out
}

func (s *Service) burn(team string) costs.Burn { return s.env.Burn(team, s.committed[team]) }

func (s *Service) Findings() []Finding {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []Finding
	for _, f := range s.findings {
		if f.Status != Split {
			out = append(out, f)
		}
	}
	return out
}

func (s *Service) find(id string) *Finding {
	for i := range s.findings {
		if s.findings[i].ID == id {
			return &s.findings[i]
		}
	}
	return nil
}

func (s *Service) Get(id string) (Finding, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if f := s.find(id); f != nil {
		return *f, nil
	}
	return Finding{}, ErrNotFound
}

func refuse(format string, a ...any) error {
	return fmt.Errorf("%w: %s", ErrRefused, fmt.Sprintf(format, a...))
}

func (s *Service) Approve(id, actor string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	f := s.find(id)
	if f == nil {
		return ErrNotFound
	}
	if f.Status != Open {
		return refuse("finding is %s", f.Status)
	}
	f.Status = Approved
	s.log(actor, "approve", id, "")
	return nil
}

func (s *Service) Apply(id string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	f := s.find(id)
	if f == nil {
		return ErrNotFound
	}
	if f.Status != Approved {
		return refuse("a change needs an approval before it can be applied")
	}
	if len(f.Resources) > MaxBlast {
		return refuse("this change touches %d resources and the limit is %d per change set; split it first", len(f.Resources), MaxBlast)
	}
	f.Status = Applied
	rem := int64(costs.DaysInMonth - costs.Today)
	s.committed[f.Team] -= f.Saving / 30 * rem
	s.log("system", "apply (simulated)", id, fmt.Sprintf("forecast for %s lowered by %s", f.Team, costs.Dollars(f.Saving/30*rem)))
	return nil
}

func (s *Service) Split(id string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	f := s.find(id)
	if f == nil {
		return ErrNotFound
	}
	if (f.Status != Open && f.Status != Approved) || len(f.Resources) <= MaxBlast {
		return refuse("nothing to split")
	}
	parts := SplitInto(*f)
	f.Status = Split
	s.findings = append(s.findings, parts...)
	s.log("system", "split", id, fmt.Sprintf("into %d change sets of at most %d resources", len(parts), MaxBlast))
	return nil
}

func (s *Service) Submit(req Request) *Pending {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.seq++
	p := &Pending{ID: fmt.Sprintf("req-%d", s.seq), Req: req}
	p.Verdict = Evaluate(s.env, s.burn(req.Team).Forecast, req)
	s.pending = append(s.pending, p)
	s.log("requester", "request", p.ID, req.String()+" -> "+p.Verdict.Decision)
	return p
}

func (s *Service) Pendings() []*Pending {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]*Pending, len(s.pending))
	for i, p := range s.pending {
		c := *p
		out[i] = &c
	}
	return out
}

func (s *Service) Decide(id, actor string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, p := range s.pending {
		if p.ID != id {
			continue
		}
		switch {
		case p.Verdict.Decision == Deny:
			return refuse("denied by policy; an approver cannot override a budget denial")
		case p.Applied:
			return refuse("already granted")
		}
		p.Approved, p.Applied = true, true
		s.committed[p.Req.Team] += p.Verdict.Cost
		s.log(actor, "grant (simulated)", id, fmt.Sprintf("forecast for %s raised by %s", p.Req.Team, costs.Dollars(p.Verdict.Cost)))
		return nil
	}
	return ErrNotFound
}

func (s *Service) Note(id, reading string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, p := range s.pending {
		if p.ID == id {
			p.Reading = reading
		}
	}
}
