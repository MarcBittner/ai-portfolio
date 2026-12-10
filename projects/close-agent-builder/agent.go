package main

import (
	"fmt"
	"math"
)

type Param struct {
	Name    string  `json:"name"`
	Label   string  `json:"label"`
	Default float64 `json:"default"`
	Min     float64 `json:"min"`
	Max     float64 `json:"max"`
}

type Block struct {
	Type   string   `json:"type"`
	Name   string   `json:"name"`
	Help   string   `json:"help"`
	Kind   string   `json:"kind"`
	Needs  []string `json:"needs"`
	Params []Param  `json:"params"`
}

var Blocks = []Block{
	{Type: "load_bank", Name: "Get bank statement", Help: "Read this month's bank lines", Kind: "data"},
	{Type: "load_ledger", Name: "Get cash ledger", Help: "Read cash entries from the books", Kind: "data"},
	{Type: "load_bills", Name: "Get recurring bills", Help: "Read the vendor schedule and bills received", Kind: "data"},
	{Type: "load_balances", Name: "Get account balances", Help: "Read this month and last month", Kind: "data"},
	{Type: "match", Name: "Reconcile bank to ledger", Help: "Flag lines that do not agree", Kind: "check",
		Needs:  []string{"load_bank", "load_ledger"},
		Params: []Param{{Name: "tolerance", Label: "Ignore differences up to $", Default: 0, Min: 0, Max: 500}}},
	{Type: "accruals", Name: "Find missing accruals", Help: "A recurring bill that has not arrived", Kind: "check",
		Needs: []string{"load_bills"}},
	{Type: "flux", Name: "Flag big swings", Help: "Flag accounts that moved a lot", Kind: "check",
		Needs:  []string{"load_balances"},
		Params: []Param{{Name: "threshold", Label: "Flag moves over %", Default: 20, Min: 1, Max: 100}}},
	{Type: "review", Name: "Controller review", Help: "Stop until a second person approves", Kind: "gate"},
	{Type: "post", Name: "Post journal entries", Help: "Write the approved entries to the books", Kind: "write"},
}

func blockByType(t string) (Block, bool) {
	for _, b := range Blocks {
		if b.Type == t {
			return b, true
		}
	}
	return Block{}, false
}

type Step struct {
	Type   string             `json:"type"`
	Params map[string]float64 `json:"params,omitempty"`
}

type Agent struct {
	Name  string `json:"name"`
	Steps []Step `json:"steps"`
}

func (a Agent) Has(t string) bool {
	for _, s := range a.Steps {
		if s.Type == t {
			return true
		}
	}
	return false
}

func (s Step) Param(name string) float64 {
	if v, ok := s.Params[name]; ok {
		return v
	}
	b, _ := blockByType(s.Type)
	for _, p := range b.Params {
		if p.Name == name {
			return p.Default
		}
	}
	return 0
}

type Problem struct {
	Step    int    `json:"step"`
	Message string `json:"message"`
}

const maxSteps = 12

// Validate holds the rules no builder user, and no model draft, can switch off.
func Validate(a Agent) []Problem {
	out := []Problem{}
	if len(a.Steps) == 0 {
		return []Problem{{-1, "Add at least one step."}}
	}
	if len(a.Steps) > maxSteps {
		return []Problem{{-1, fmt.Sprintf("An agent can have at most %d steps.", maxSteps)}}
	}
	seen := map[string]bool{}
	reviewed := false
	checks := 0
	for i, s := range a.Steps {
		b, ok := blockByType(s.Type)
		if !ok {
			out = append(out, Problem{i, "Unknown step type."})
			continue
		}
		if seen[s.Type] {
			out = append(out, Problem{i, fmt.Sprintf("%q appears twice.", b.Name)})
		}
		for _, n := range b.Needs {
			if !seen[n] {
				nb, _ := blockByType(n)
				out = append(out, Problem{i, fmt.Sprintf("%q needs %q earlier in the list.", b.Name, nb.Name)})
			}
		}
		for name, v := range s.Params {
			found := false
			for _, p := range b.Params {
				if p.Name == name {
					found = true
					if math.IsNaN(v) || v < p.Min || v > p.Max {
						out = append(out, Problem{i, fmt.Sprintf("%q must be between %g and %g.", p.Label, p.Min, p.Max)})
					}
				}
			}
			if !found {
				out = append(out, Problem{i, "Unknown setting."})
			}
		}
		switch b.Kind {
		case "check":
			checks++
			reviewed = false
		case "gate":
			reviewed = true
		case "write":
			if !reviewed {
				out = append(out, Problem{i, "Nothing can be posted without a controller review after the last check."})
			}
		}
		seen[s.Type] = true
	}
	if checks == 0 {
		out = append(out, Problem{-1, "Add at least one check, or the agent has nothing to do."})
	}
	return out
}
