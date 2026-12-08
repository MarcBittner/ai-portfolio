package agent

import (
	"sync"

	"triage/internal/dataset"
	"triage/internal/detect"
	"triage/internal/guard"
)

type Step struct {
	N    int    `json:"n"`
	Kind string `json:"kind"`
	Text string `json:"text"`
	Call *Call  `json:"call,omitempty"`
	Hash string `json:"hash,omitempty"`
}

type Evidence struct {
	Call Call   `json:"call"`
	Out  string `json:"out"`
	Hash string `json:"hash"`
	Note string `json:"note"`
}

type Fix struct {
	Kind string `json:"kind"`
	Text string `json:"text"`
	Step string `json:"step"`
}

type Finding struct {
	ID       string            `json:"id"`
	Class    string            `json:"class"`
	Subject  string            `json:"subject"`
	Title    string            `json:"title"`
	Severity string            `json:"severity"`
	Points   int               `json:"points"`
	Reasons  []string          `json:"reasons"`
	Evidence []Evidence        `json:"evidence"`
	Fix      Fix               `json:"fix"`
	Rule     *detect.Rule      `json:"rule,omitempty"`
	RuleTest *detect.Result    `json:"rule_test,omitempty"`
	Facts    map[string]string `json:"facts"`
	Verified bool              `json:"verified"`
}

type Dismissed struct {
	ID       string     `json:"id"`
	Title    string     `json:"title"`
	Why      string     `json:"why"`
	Evidence []Evidence `json:"evidence"`
}

type Options struct {
	SkipVerifier bool
	KillAfter    int
}

type Run struct {
	mu        sync.Mutex
	ID        string
	D         *dataset.Set
	G         *guard.Guard
	Opts      Options
	steps     []Step
	findings  []Finding
	dismissed []Dismissed
	state     string
	stopMsg   string
}

type View struct {
	State     string      `json:"state"`
	Steps     []Step      `json:"steps"`
	Next      int         `json:"next"`
	Findings  []Finding   `json:"findings"`
	Dismissed []Dismissed `json:"dismissed"`
	Calls     int         `json:"calls"`
	StopMsg   string      `json:"stop_msg,omitempty"`
}

func (r *Run) View(after int) View {
	r.mu.Lock()
	defer r.mu.Unlock()
	if after < 0 || after > len(r.steps) {
		after = 0
	}
	return View{State: r.state, Steps: append([]Step{}, r.steps[after:]...), Next: len(r.steps),
		Findings: append([]Finding{}, r.findings...), Dismissed: append([]Dismissed{}, r.dismissed...), Calls: r.G.Used(), StopMsg: r.stopMsg}
}

func (r *Run) Findings() []Finding {
	r.mu.Lock()
	defer r.mu.Unlock()
	return append([]Finding{}, r.findings...)
}

func (r *Run) Dismissed() []Dismissed {
	r.mu.Lock()
	defer r.mu.Unlock()
	return append([]Dismissed{}, r.dismissed...)
}

func (r *Run) State() string { r.mu.Lock(); defer r.mu.Unlock(); return r.state }

func (r *Run) Kill() { r.G.Kill() }
