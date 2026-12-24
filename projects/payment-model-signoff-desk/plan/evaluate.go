package plan

import (
	"fmt"
	"maps"
	"slices"
	"strconv"
	"time"
)

// Answers maps a question to its stored value. A missing key and "" both mean blank.
type Answers map[string]string

func (a Answers) Clone() Answers {
	if a == nil {
		return Answers{}
	}
	return maps.Clone(a)
}

// Basis is what a sign-off rests on: each answer that was read, with the value it had.
type Basis map[string]string

type Outcome string

const (
	Pass      Outcome = "PASS"
	Fail      Outcome = "FAIL"
	Waiting   Outcome = "WAITING"
	NotNeeded Outcome = "NOT_NEEDED"
)

type Status string

const (
	Holds   Status = "HOLDS"
	Confirm Status = "CONFIRM"
	Fix     Status = "FIX"
	Open    Status = "OPEN"
)

// reader hands answers to a check and keeps a note of each one it was asked for.
type reader struct {
	a    Answers
	read map[string]bool
	gaps []string
}

func newReader(a Answers) *reader { return &reader{a: a, read: map[string]bool{}} }

func (r *reader) choice(id string) string {
	r.read[id] = true
	if r.a[id] == "" && !slices.Contains(r.gaps, id) {
		r.gaps = append(r.gaps, id)
	}
	return r.a[id]
}

func (r *reader) date(id string) time.Time {
	t, _ := time.Parse(iso, r.choice(id))
	return t
}

func (r *reader) whole(id string) int64 {
	n, _ := strconv.ParseInt(r.choice(id), 10, 64)
	return n
}

func (r *reader) cents(id string) int64 {
	if v := r.choice(id); v != "" {
		return cents(v)
	}
	return 0
}

type Result struct {
	Check   Check
	Outcome Outcome
	Detail  string
	Reads   []string
}

func run(c Check, a Answers) Result {
	r := newReader(a)
	out, detail := c.run(r)
	if out != NotNeeded && len(r.gaps) > 0 {
		out, detail = Waiting, "Waiting for: "+labels(r.gaps)+"."
	}
	return Result{c, out, detail, slices.Sorted(maps.Keys(r.read))}
}

func labels(ids []string) string {
	s := ""
	for i, id := range ids {
		if i > 0 {
			s += ", "
		}
		s += byID[id].Label
	}
	return s
}

func Evaluate(a Answers) []Result {
	out := make([]Result, 0, len(Checks))
	for _, c := range Checks {
		out = append(out, run(c, a))
	}
	return out
}

// Needed says whether this plan has to answer the question, and which answers decided that.
func Needed(a Answers, q Question) (bool, []string) {
	if q.neededWhen == nil {
		return true, nil
	}
	r := newReader(a)
	return q.neededWhen(r), slices.Sorted(maps.Keys(r.read))
}

// BasisOf lists what a sign-off of this section rests on: the section's own needed answers,
// the answers that decided which were needed, and whatever its checks read.
func BasisOf(a Answers, section string) Basis {
	b := Basis{}
	for _, q := range Questions {
		if q.Section != section {
			continue
		}
		needed, deciders := Needed(a, q)
		if needed {
			b[q.ID] = a[q.ID]
		}
		for _, d := range deciders {
			b[d] = a[d]
		}
	}
	for _, c := range Checks {
		if c.Section == section {
			for _, id := range run(c, a).Reads {
				b[id] = a[id]
			}
		}
	}
	return b
}

type Moved struct {
	Question Question
	Was, Now string
}

func MovedSince(a Answers, b Basis) []Moved {
	var out []Moved
	for _, q := range Questions {
		if was, ok := b[q.ID]; ok && was != a[q.ID] {
			out = append(out, Moved{q, was, a[q.ID]})
		}
	}
	return out
}

type State struct {
	Status   Status
	CanSign  bool
	Blockers []string
	Moved    []Moved
	Checks   []Result
}

// Assess says where a section stands. signed is nil when nobody has signed it off.
func Assess(a Answers, section string, signed Basis) State {
	var st State
	failed := false
	for _, q := range Questions {
		if needed, _ := Needed(a, q); q.Section == section && needed && a[q.ID] == "" {
			st.Blockers = append(st.Blockers, q.Label+" is blank.")
		}
	}
	for _, c := range Checks {
		if c.Section != section {
			continue
		}
		r := run(c, a)
		st.Checks = append(st.Checks, r)
		switch r.Outcome {
		case Fail:
			failed = true
			st.Blockers = append(st.Blockers, r.Detail)
		case Waiting:
			st.Blockers = append(st.Blockers, fmt.Sprintf("%q cannot be checked yet. %s", c.Title, r.Detail))
		}
	}
	st.CanSign = len(st.Blockers) == 0
	if signed != nil {
		st.Moved = MovedSince(a, signed)
	}
	switch {
	case failed || (signed != nil && !st.CanSign):
		st.Status = Fix
	case signed == nil:
		st.Status = Open
	case len(st.Moved) > 0:
		st.Status = Confirm
	default:
		st.Status = Holds
	}
	return st
}

type SectionImpact struct {
	Section       Section
	Before, After Status
	// Reads is true when the section's sign-off rests, or would rest, on the changed answer.
	Reads  bool
	Broken []Result
	Passes []Result
}

type ClosestDate struct {
	Value string
	// Limits are the checks that break one day nearer to the date that was asked for.
	Limits []Result
}

type Impact struct {
	Question Question
	Was, Now string
	Sections []SectionImpact
	Broken   []Result
	Closest  *ClosestDate
}

// newlyBroken returns the checks that pass, wait or are not needed now but would fail in b.
func newlyBroken(before map[string]Outcome, b Answers) []Result {
	var out []Result
	for _, r := range Evaluate(b) {
		if r.Outcome == Fail && before[r.Check.ID] != Fail {
			out = append(out, r)
		}
	}
	return out
}

// ImpactOf works out what saving one new value would do, without saving it.
// value must already be normalized.
func ImpactOf(a Answers, signed map[string]Basis, question, value string) Impact {
	q := byID[question]
	b := a.Clone()
	b[question] = value
	before := map[string]Outcome{}
	for _, r := range Evaluate(a) {
		before[r.Check.ID] = r.Outcome
	}
	im := Impact{Question: q, Was: a[question], Now: value, Broken: newlyBroken(before, b)}
	for _, s := range Sections {
		x, y := Assess(a, s.ID, signed[s.ID]), Assess(b, s.ID, signed[s.ID])
		_, was := BasisOf(a, s.ID)[question]
		_, is := BasisOf(b, s.ID)[question]
		_, rested := signed[s.ID][question]
		row := SectionImpact{Section: s, Before: x.Status, After: y.Status, Reads: was || is || rested}
		for _, r := range y.Checks {
			if !slices.Contains(r.Reads, question) {
				continue
			}
			switch {
			case r.Outcome == Fail && before[r.Check.ID] != Fail:
				row.Broken = append(row.Broken, r)
			case r.Outcome == Pass:
				row.Passes = append(row.Passes, r)
			}
		}
		im.Sections = append(im.Sections, row)
	}
	if q.Kind == Date && len(im.Broken) > 0 && a[question] != "" && value != "" {
		im.Closest = closest(a, before, question, value, im.Broken)
	}
	return im
}

// closest walks one day at a time from the date asked for back to the date in the plan,
// and stops at the first day that breaks no check that is not failing already.
func closest(a Answers, before map[string]Outcome, question, asked string, limits []Result) *ClosestDate {
	day, _ := time.Parse(iso, asked)
	now, _ := time.Parse(iso, a[question])
	step := 1
	if day.After(now) {
		step = -1
	}
	b := a.Clone()
	for day = day.AddDate(0, 0, step); !day.Equal(now); day = day.AddDate(0, 0, step) {
		b[question] = day.Format(iso)
		broken := newlyBroken(before, b)
		if len(broken) == 0 {
			return &ClosestDate{b[question], limits}
		}
		limits = broken
	}
	return nil
}
