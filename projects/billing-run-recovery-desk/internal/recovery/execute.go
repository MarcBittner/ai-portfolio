package recovery

import (
	"bytes"
	"encoding/json"
	"fmt"
	"time"
)

// Step is one thing the recovery does. Its ID doubles as the processor's idempotency key where the
// step has no earlier key to repeat, so sending a step again can never move money again.
type Step struct {
	ID       string `json:"id"`
	Action   string `json:"action"`
	Invoice  string `json:"invoice_id"`
	Currency string `json:"currency"`
	Amount   int64  `json:"amount_minor"`
	Key      string `json:"idempotency_key,omitempty"`
	ChargeID string `json:"charge_id,omitempty"`
	Before   int64  `json:"refunded_before_minor,omitempty"`
}

func StepsFor(inv Invoice, d Decision) []Step {
	base := Step{Action: d.Action, Invoice: inv.ID, Currency: inv.Currency, Amount: d.Amount}
	switch d.Action {
	case Refund:
		var steps []Step
		for _, r := range d.Refunds {
			s := base
			s.ID = fmt.Sprintf("refund:%s:%d:%d", r.ChargeID, r.Before, r.Amount)
			s.Key, s.ChargeID, s.Amount, s.Before = s.ID, r.ChargeID, r.Amount, r.Before
			steps = append(steps, s)
		}
		return steps
	case ChargeNew, RetrySameKey:
		base.Key = d.Key
		base.ID = "charge:" + d.Key
		return []Step{base}
	case MarkPaid, CarryForward, Dunning:
		base.ID = d.Action + ":" + inv.ID
		return []Step{base}
	}
	return nil
}

type journalLine struct {
	Line     string `json:"line"` // plan, sending or done
	Plan     string `json:"plan,omitempty"`
	Steps    int    `json:"steps,omitempty"`
	N        int    `json:"n,omitempty"`
	ID       string `json:"id,omitempty"`
	Result   string `json:"result,omitempty"`
	ChargeID string `json:"charge_id,omitempty"`
	Replayed bool   `json:"replayed,omitempty"`
}

// Books is where finished steps are written: our ledger, and what we now know about the processor.
type Books interface {
	Record(s Step, r Result, at time.Time)
}

// Tally counts this worker's steps in Done, Skipped and Resent, and the results of the whole plan in
// the other three.
type Tally struct {
	Done     int `json:"done"`
	Skipped  int `json:"skipped"`  // already finished before the worker died
	Resent   int `json:"resent"`   // sent before the crash, no result on file, sent again
	Returned int `json:"returned"` // the processor answered with the first result
	Refused  int `json:"refused"`
	Declined int `json:"declined"`
}

func (t *Tally) count(r Result) {
	switch {
	case r.Outcome == "refused":
		t.Refused++
	case r.Outcome == "declined":
		t.Declined++
	case r.Replayed:
		t.Returned++
	}
}

// Execute runs a plan. Each step is written to the journal before it is sent and again when its result
// is known. A new worker needs only the journal: finished steps are skipped, a step without a result
// is sent again under the same key. dieAt > 0 kills the worker at the worst moment of that step, after
// the processor acted and before the result was written. The ledger is written before the journal says
// "done", because a step that is done is never looked at again.
func Execute(plan string, steps []Step, journal *[]byte, p *Processor, books Books, now time.Time, dieAt int) (Tally, bool) {
	started, finished, sent := false, map[string]Result{}, map[string]bool{}
	for _, raw := range bytes.Split(*journal, []byte("\n")) {
		var l journalLine
		if json.Unmarshal(raw, &l) != nil {
			continue
		}
		if l.Line == "plan" {
			started = l.Plan == plan
			clear(finished)
			clear(sent)
		}
		switch l.Line {
		case "sending":
			sent[l.ID] = true
		case "done":
			finished[l.ID] = Result{Outcome: l.Result, Replayed: l.Replayed}
		}
	}
	write := func(l journalLine) {
		raw, err := json.Marshal(l)
		if err != nil {
			panic(err)
		}
		*journal = append(append(*journal, raw...), '\n')
	}
	if !started {
		clear(finished)
		clear(sent)
		write(journalLine{Line: "plan", Plan: plan, Steps: len(steps)})
	}
	var t Tally
	for i, s := range steps {
		if r, ok := finished[s.ID]; ok {
			t.Skipped++
			t.count(r)
			continue
		}
		if sent[s.ID] {
			t.Resent++
		} else {
			write(journalLine{Line: "sending", N: i + 1, ID: s.ID})
		}
		r := send(s, p, now)
		if dieAt > 0 && i+1 == dieAt {
			return t, true
		}
		books.Record(s, r, now)
		write(journalLine{Line: "done", N: i + 1, ID: s.ID, Result: r.Outcome, ChargeID: r.ChargeID, Replayed: r.Replayed})
		t.Done++
		t.count(r)
	}
	return t, false
}

func send(s Step, p *Processor, now time.Time) Result {
	switch s.Action {
	case Refund:
		return p.Refund(s.Key, s.ChargeID, s.Amount)
	case ChargeNew, RetrySameKey:
		return p.Charge(now, s.Key, s.Invoice, s.Amount, s.Currency)
	}
	return Result{Outcome: "written"}
}
