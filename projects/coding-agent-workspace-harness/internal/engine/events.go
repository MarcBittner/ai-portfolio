package engine

import (
	"harness/internal/tools"
)

type Event struct {
	N    int    `json:"n"`
	T    string `json:"t"`
	Kind string `json:"kind"`
	Step int    `json:"step"`

	Tool      string         `json:"tool,omitempty"`
	Args      map[string]any `json:"args,omitempty"`
	Source    string         `json:"source,omitempty"`
	Note      string         `json:"note,omitempty"`
	Tier      string         `json:"tier,omitempty"`
	Label     string         `json:"label,omitempty"`
	Declares  *bool          `json:"declares_risk,omitempty"`
	Errors    []string       `json:"errors,omitempty"`
	Output    string         `json:"output,omitempty"`
	Raw       string         `json:"raw,omitempty"`
	Reason    string         `json:"reason,omitempty"`
	Rule      string         `json:"rule,omitempty"`
	Decision  string         `json:"decision,omitempty"`
	Status    string         `json:"status,omitempty"`
	Tokens    int            `json:"tokens,omitempty"`
	Budget    int            `json:"budget,omitempty"`
	Compacted int            `json:"compacted,omitempty"`

	Scenario   string `json:"scenario,omitempty"`
	Provider   string `json:"provider,omitempty"`
	Prompt     string `json:"prompt,omitempty"`
	Task       string `json:"task,omitempty"`
	Fault      *int   `json:"fault,omitempty"`
	FaultPhase string `json:"fault_phase,omitempty"`
	Expose     bool   `json:"expose,omitempty"`
}

type step struct {
	N        int
	Call     tools.Call
	Source   string
	Note     string
	Declares bool
	Valid    bool
	Errors   []string
	Needs    bool
	Decision string
	Intent   bool
	HasRes   bool
	Output   string
	Raw      string
	Blocked  bool
	Denied   bool
	Failed   bool
	Done     bool
}

type view struct {
	start    Event
	steps    []*step
	finished bool
	status   string
	summary  string
	tainted  bool
	crashed  bool
	spent    bool
}

func replay(events []Event) *view {
	v := &view{}
	byN := func(n int) *step {
		if n >= 0 && n < len(v.steps) {
			return v.steps[n]
		}
		return &step{}
	}
	for _, e := range events {
		switch e.Kind {
		case "run_started":
			v.start = e
		case "proposal":
			d := true
			if e.Declares != nil {
				d = *e.Declares
			}
			v.steps = append(v.steps, &step{N: e.Step, Call: tools.Call{Tool: e.Tool, Args: e.Args}, Source: e.Source, Note: e.Note, Declares: d})
		case "validation":
			s := byN(e.Step)
			s.Valid = len(e.Errors) == 0
			s.Errors = e.Errors
		case "approval_required":
			byN(e.Step).Needs = true
		case "decision":
			byN(e.Step).Decision = e.Decision
		case "intent":
			byN(e.Step).Intent = true
		case "blocked":
			v.tainted = true
			s := byN(e.Step)
			s.Blocked = e.Rule != "taint" && e.Rule != "limit"
			s.Raw = e.Raw
		case "result":
			s := byN(e.Step)
			s.HasRes = true
			s.Output = e.Output
			s.Denied = s.Denied || e.Status == "denied"
			s.Failed = s.Failed || e.Status == "error"
		case "step_done":
			byN(e.Step).Done = true
		case "crashed":
			v.crashed = true
			v.spent = true
		case "resumed":
			v.crashed = false
		case "finished":
			v.finished = true
			v.status = e.Status
			v.summary = e.Output
		}
	}
	return v
}

type action int

const (
	actNone action = iota
	actPropose
	actApply
	actExecute
	actClose
	actAwait
)

func (v *view) next(maxSteps int) action {
	if v.finished || v.crashed {
		return actNone
	}
	if len(v.steps) == 0 || v.steps[len(v.steps)-1].Done {
		if len(v.steps) >= maxSteps {
			return actNone
		}
		return actPropose
	}
	s := v.steps[len(v.steps)-1]
	switch {
	case s.HasRes:
		return actClose
	case s.Intent:
		return actExecute
	case s.Needs && s.Decision == "":
		return actAwait
	case s.Needs:
		return actApply
	}
	return actNone
}

func (v *view) pending() *step {
	if len(v.steps) == 0 || v.finished {
		return nil
	}
	if s := v.steps[len(v.steps)-1]; !s.Done && s.Needs && s.Decision == "" {
		return s
	}
	return nil
}
