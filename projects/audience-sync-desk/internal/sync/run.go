package sync

import (
	"errors"
	"fmt"
	"sort"
)

const BatchSize = 100

type Options struct {
	Audience    string `json:"audience"`
	Destination string `json:"destination"`
	Worker      string `json:"worker"`
	Timeout     bool   `json:"timeout"`
	Crash       bool   `json:"crash"`
	OptOut      bool   `json:"optOut"`
	RuleChange  bool   `json:"ruleChange"`
	Repair      bool   `json:"repair"`
}

type Check struct {
	ID     string   `json:"id"`
	Name   string   `json:"name"`
	Pass   bool     `json:"pass"`
	Count  int      `json:"count"`
	Says   string   `json:"says"`
	Sample []string `json:"sample"`
}

type Result struct {
	Funnel   []Step   `json:"funnel"`
	Desired  int      `json:"desired"`
	InSync   int      `json:"inSync"`
	Holds    int      `json:"holds"`
	Checks   []Check  `json:"checks"`
	Log      []string `json:"log"`
	Repaired *Repair  `json:"repaired,omitempty"`
}

type Repair struct {
	Added   int `json:"added"`
	Removed int `json:"removed"`
}

type run struct {
	contacts   []Contact
	aud        Audience
	dest       Destination
	opt        Options
	ch         *Channel
	conds      []Condition
	version    int
	suppressed map[string]bool
	checkpoint int
	crashed    bool
	timedOut   bool
	changed    bool
	optedOut   bool
	lines      []string
	pending    *lateBatch
	// acked is the reviewed worker's own record of what the channel confirmed.
	acked map[string]bool
}

func (r *run) log(f string, a ...any) { r.lines = append(r.lines, fmt.Sprintf(f, a...)) }

func (r *run) desired() []string {
	ids, _ := Evaluate(r.contacts, r.conds, r.dest)
	return r.withoutSuppressed(ids)
}

func (r *run) withoutSuppressed(ids []string) []string {
	var out []string
	for _, id := range ids {
		if !r.suppressed[id] {
			out = append(out, id)
		}
	}
	return out
}

// Faults fire at fixed batches so a run is repeatable.
const (
	timeoutBatch = 1
	optOutBatch  = 2
	crashBatch   = 3
	changeBatch  = 4
)

func (r *run) timesOut(i int) bool {
	if !r.opt.Timeout || r.timedOut || i != timeoutBatch {
		return false
	}
	r.timedOut = true
	r.log("Batch %d: channel applied it, but the reply timed out. Worker retries", i+1)
	return true
}

func (r *run) crashes(i int) bool {
	if !r.opt.Crash || r.crashed || i != crashBatch {
		return false
	}
	r.crashed = true
	r.log("Batch %d: worker process killed before the send. Restarting from the saved checkpoint (%d)", i+1, r.checkpoint)
	return true
}

func (r *run) between(i int) {
	if i <= changeBatch {
		r.log("Batch %d sent", i+1)
	}
	if r.opt.OptOut && !r.optedOut && i == optOutBatch-1 {
		r.optedOut = true
		ids := r.desired()
		// Three people already uploaded and five still waiting ask to be deleted.
		picked := append(append([]string{}, ids[:3]...), ids[(optOutBatch+3)*BatchSize:][:5]...)
		for _, id := range picked {
			r.suppressed[id] = true
		}
		r.log("Privacy request: %d people opt out while the sync is running (%s first)", len(picked), picked[0])
	}
	if r.opt.RuleChange && !r.changed && i == changeBatch {
		r.changed = true
		old := r.version
		stale := chunk(r.desired(), BatchSize)[0]
		r.conds = append(append([]Condition{}, r.conds...), r.aud.Narrow)
		r.version++
		r.log("Marketer narrows the rule (%s). Version %d replaces version %d", r.aud.Narrow.Label, r.version, old)
		r.pending = &lateBatch{ids: minus(stale, r.desired()), version: old}
	}
}

type lateBatch struct {
	ids     []string
	version int
}

// Start evaluates the audience, runs the chosen worker against the chosen faults and checks what the channel holds.
func Start(contacts []Contact, o Options) (Result, error) {
	r := &run{contacts: contacts, opt: o, ch: NewChannel(), version: 1, suppressed: map[string]bool{}, acked: map[string]bool{}}
	found := 0
	for _, a := range Audiences {
		if a.ID == o.Audience {
			r.aud, r.conds, found = a, a.Conditions, found+1
		}
	}
	for _, d := range Destinations {
		if d.ID == o.Destination {
			r.dest, found = d, found+1
		}
	}
	if found != 2 || (o.Worker != "draft" && o.Worker != "reviewed") {
		return Result{}, errors.New("unknown audience, destination or worker")
	}

	_, funnel := Evaluate(contacts, r.conds, r.dest)
	r.log("Audience evaluated: %d people to send in batches of %d", funnel[len(funnel)-1].Left, BatchSize)
	if o.Worker == "draft" {
		draftSync(r)
	} else {
		reviewedSync(r)
	}
	r.log("Main sync finished")
	if p := r.pending; p != nil && len(p.ids) > 0 {
		r.log("A batch queued under version %d arrives late (%d people)", p.version, len(p.ids))
		if o.Worker == "draft" {
			draftLateBatch(r, p.ids, p.version)
		} else {
			reviewedLateBatch(r, p.ids, p.version)
		}
	}

	_, funnel = Evaluate(contacts, r.conds, r.dest)
	res := Result{Funnel: funnel}
	want := r.desired()
	res.Checks = r.check(want)
	if o.Repair {
		add, remove := minus(want, r.ch.IDs()), minus(r.ch.IDs(), want)
		r.ch.Add("", add)
		r.ch.Remove(remove)
		res.Repaired = &Repair{len(add), len(remove)}
		r.log("Reconciliation: added %d, removed %d", len(add), len(remove))
		after := r.check(want)
		// Uploads already counted cannot be taken back, so only the membership checks are re-run.
		after[0] = res.Checks[0]
		res.Checks = after
	}
	res.Desired = len(want)
	res.Holds = len(r.ch.Members)
	res.InSync = res.Holds - len(minus(r.ch.IDs(), want))
	res.Log = r.lines
	return res, nil
}

func (r *run) check(want []string) []Check {
	var twice, optedIn []string
	for id, n := range r.ch.Uploads {
		if n > 1 {
			twice = append(twice, id)
		}
	}
	for _, id := range r.ch.IDs() {
		if r.suppressed[id] {
			optedIn = append(optedIn, id)
		}
	}
	missing := minus(want, r.ch.IDs())
	var stale []string
	for _, id := range minus(r.ch.IDs(), want) {
		if !r.suppressed[id] {
			stale = append(stale, id)
		}
	}
	sort.Strings(twice)
	mk := func(id, name string, bad []string, ok, fail string) Check {
		c := Check{ID: id, Name: name, Pass: len(bad) == 0, Count: len(bad), Says: ok, Sample: bad}
		if !c.Pass {
			c.Says = fmt.Sprintf(fail, len(bad))
		}
		if len(c.Sample) > 4 {
			c.Sample = c.Sample[:4]
		}
		return c
	}
	return []Check{
		mk("idempotency", "Idempotency", twice, "No one was uploaded twice", "%d people uploaded twice"),
		mk("correctness", "Data correctness", missing, "No one is missing from the channel", "%d people who should be there are missing"),
		mk("privacy", "Privacy", optedIn, "No opted-out person is in the channel", "%d opted-out people are still being targeted"),
		mk("concurrency", "Concurrency", stale, "Nothing from an old rule version remains", "%d people from the old rule are in the channel"),
	}
}

func (r *run) ackedIDs() []string {
	out := make([]string, 0, len(r.acked))
	for id := range r.acked {
		out = append(out, id)
	}
	sort.Strings(out)
	return out
}

func (r *run) suppressedIDs() []string {
	var out []string
	for id := range r.suppressed {
		out = append(out, id)
	}
	sort.Strings(out)
	return out
}

func chunk(ids []string, n int) [][]string {
	var out [][]string
	for len(ids) > n {
		out, ids = append(out, ids[:n]), ids[n:]
	}
	if len(ids) > 0 {
		out = append(out, ids)
	}
	return out
}

func minus(a, b []string) []string {
	in := make(map[string]bool, len(b))
	for _, x := range b {
		in[x] = true
	}
	var out []string
	for _, x := range a {
		if !in[x] {
			out = append(out, x)
		}
	}
	return out
}
