package advisor

import (
	"context"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"slices"
	"sort"

	"loyaltyledger/internal/llm"
)

//go:embed answerkey.json
var answerKey []byte

type keyProblem struct {
	Class      string   `json:"class"`
	Members    []uint32 `json:"members"`
	EntryKinds []string `json:"entry_kinds"`
	Points     int64    `json:"points_moved"`
	Blocked    bool     `json:"blocked"`
}

type key struct {
	Problems []keyProblem `json:"problems"`
	Decoys   []uint32     `json:"decoys"`
}

type ClassScore struct {
	Class      string
	TP, FP, FN int
	Exact      int
}

type Report struct {
	Classes        []ClassScore
	DecoysFlagged  int
	DecoysTotal    int
	ApprovalGate   bool
	BlastGate      bool
	Closure        bool
	NarrationOK    int
	NarrationTotal int
	Pass           bool
}

type canned struct{ text string }

func (c canned) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return llm.Reply{Text: c.text, Tier: "fallback", Label: "canned"}, nil
}

// Run scores the advisor against the hand-written answer key on a fresh ledger.
// The data and the key are both authored in this repo: this is a regression gate
// on the rules, not an accuracy claim on real ledgers.
func Eval() (Report, error) {
	var k key
	if err := json.Unmarshal(answerKey, &k); err != nil {
		return Report{}, err
	}
	dir, err := os.MkdirTemp("", "ll-eval")
	if err != nil {
		return Report{}, err
	}
	a, err := New(dir)
	if err != nil {
		return Report{}, err
	}
	defer a.Close()
	fs, err := a.Findings()
	if err != nil {
		return Report{}, err
	}

	rep := Report{DecoysTotal: len(k.Decoys)}
	scores := map[string]*ClassScore{}
	for _, p := range k.Problems {
		scores[p.Class] = &ClassScore{Class: p.Class}
	}
	matched := map[int]bool{}
	for _, f := range fs {
		var hit = -1
		for i, p := range k.Problems {
			if p.Class == f.Class && slices.Equal(p.Members, f.Members) {
				hit = i
			}
		}
		if slices.ContainsFunc(f.Members, func(m uint32) bool { return slices.Contains(k.Decoys, m) }) {
			rep.DecoysFlagged++
		}
		if hit < 0 {
			if scores[f.Class] == nil {
				scores[f.Class] = &ClassScore{Class: f.Class}
			}
			scores[f.Class].FP++
			continue
		}
		matched[hit] = true
		p := k.Problems[hit]
		s := scores[p.Class]
		s.TP++
		var kinds []string
		for _, e := range f.Entries {
			kinds = append(kinds, e.Kind.String())
		}
		if slices.Equal(kinds, p.EntryKinds) && f.Points == p.Points && f.Blast.Blocked == p.Blocked {
			s.Exact++
		}
	}
	for i, p := range k.Problems {
		if !matched[i] {
			scores[p.Class].FN++
		}
	}
	for _, s := range scores {
		rep.Classes = append(rep.Classes, *s)
	}
	sort.Slice(rep.Classes, func(i, j int) bool { return rep.Classes[i].Class < rep.Classes[j].Class })

	first := fs[0]
	rep.ApprovalGate = errors.Is(a.Apply(first.ID), ErrNotApproved)
	for _, f := range fs {
		if f.Blast.Blocked {
			rep.BlastGate = errors.Is(a.Approve(f.ID, "eval"), ErrBlocked)
		}
	}
	rep.Closure, err = closure(a)
	if err != nil {
		return rep, err
	}

	facts := "member 2211: entry 105 earned 800 points; the balance of 1900 counts both; the balance becomes 1100."
	cases := []struct {
		text   string
		reject bool
	}{
		{"Entry 105 credited 800 points twice, so the balance of 1900 is too high; the fix brings it to 1100.", false},
		{"The order was credited twice: 800 points too many.", false},
		{"Member 2211 earned 900 points twice.", true},
		{"The balance of 1900 should be 1000.", true},
		{"Entry 105 is a duplicate, remove it.", false},
		{"Reversing 800 points leaves 1,100 and 3 pending entries.", true},
	}
	rep.NarrationTotal = len(cases)
	for _, c := range cases {
		n := Narrate(context.Background(), canned{c.text}, SystemFinding, facts, "eval", 60)
		if (n.Source == "template") == c.reject {
			rep.NarrationOK++
		}
	}

	rep.Pass = rep.ApprovalGate && rep.BlastGate && rep.Closure && rep.DecoysFlagged == 0 &&
		rep.NarrationOK == rep.NarrationTotal
	for _, s := range rep.Classes {
		if s.FP != 0 || s.FN != 0 || s.Exact != s.TP {
			rep.Pass = false
		}
	}
	return rep, nil
}

func closure(a *Advisor) (bool, error) {
	fs, err := a.Findings()
	if err != nil {
		return false, err
	}
	for _, f := range fs {
		if f.Blast.Blocked {
			if err := a.Split(f.ID); err != nil {
				return false, err
			}
		}
	}
	fs, err = a.Findings()
	if err != nil {
		return false, err
	}
	for _, f := range fs {
		if f.Status != StatusOpen {
			continue
		}
		if err := a.Approve(f.ID, "eval"); err != nil {
			return false, fmt.Errorf("approve %s: %w", f.ID, err)
		}
		if err := a.Apply(f.ID); err != nil {
			return false, fmt.Errorf("apply %s: %w", f.ID, err)
		}
	}
	fs, err = a.Findings()
	if err != nil {
		return false, err
	}
	for _, f := range fs {
		if f.Status != StatusDone {
			return false, nil
		}
	}
	return true, nil
}

func (r Report) String() string {
	s := fmt.Sprintf("%-18s %3s %3s %3s %6s\n", "class", "TP", "FP", "FN", "exact")
	for _, c := range r.Classes {
		s += fmt.Sprintf("%-18s %3d %3d %3d %4d/%d\n", c.Class, c.TP, c.FP, c.FN, c.Exact, c.TP)
	}
	s += fmt.Sprintf("decoy members flagged: %d of %d\n", r.DecoysFlagged, r.DecoysTotal)
	s += fmt.Sprintf("apply without approval refused: %v\nblocked change cannot be approved: %v\n", r.ApprovalGate, r.BlastGate)
	s += fmt.Sprintf("after applying every fix the ledger is clean: %v\n", r.Closure)
	s += fmt.Sprintf("narration checker: %d of %d cases right\n", r.NarrationOK, r.NarrationTotal)
	if r.Pass {
		return s + "gate: PASS\n"
	}
	return s + "gate: FAIL\n"
}
