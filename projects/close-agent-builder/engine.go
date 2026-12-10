package main

import (
	"errors"
	"fmt"
	"strings"
)

type Finding struct {
	Kind string `json:"kind"`
	Ref  string `json:"ref"`
	Text string `json:"text"`
}

type Entry struct {
	Key    string `json:"key"`
	Debit  string `json:"debit"`
	Credit string `json:"credit"`
	Amount int64  `json:"amount"`
	Why    string `json:"why"`
}

type StepState struct {
	Type   string `json:"type"`
	Name   string `json:"name"`
	Status string `json:"status"`
	Note   string `json:"note"`
}

type Run struct {
	ID       string      `json:"id"`
	Version  int         `json:"version"`
	Status   string      `json:"status"`
	Preparer string      `json:"preparer"`
	Approver string      `json:"approver"`
	Steps    []StepState `json:"steps"`
	Findings []Finding   `json:"findings"`
	Proposed []Entry     `json:"proposed"`
	Audit    []string    `json:"audit"`

	agent Agent
	books Books
	next  int
	crash bool
}

// Journal is the system of record. The key makes a repeated write harmless.
type Journal struct {
	Entries    []Entry `json:"entries"`
	Duplicates int     `json:"duplicates_suppressed"`
}

func (j *Journal) Post(e Entry) bool {
	for _, x := range j.Entries {
		if x.Key == e.Key {
			j.Duplicates++
			return false
		}
	}
	j.Entries = append(j.Entries, e)
	return true
}

func money(c int64) string {
	sign := ""
	if c < 0 {
		sign, c = "-", -c
	}
	d := fmt.Sprint(c / 100)
	var parts []string
	for len(d) > 3 {
		parts = append([]string{d[len(d)-3:]}, parts...)
		d = d[:len(d)-3]
	}
	parts = append([]string{d}, parts...)
	return fmt.Sprintf("%s$%s.%02d", sign, strings.Join(parts, ","), c%100)
}

func abs(v int64) int64 {
	if v < 0 {
		return -v
	}
	return v
}

func NewRun(id string, version int, a Agent, b Books, crash bool) *Run {
	r := &Run{ID: id, Version: version, Status: "running", Preparer: "Alex", agent: a, books: b, crash: crash,
		Findings: []Finding{}, Proposed: []Entry{}, Audit: []string{}}
	for _, s := range a.Steps {
		bl, _ := blockByType(s.Type)
		r.Steps = append(r.Steps, StepState{Type: s.Type, Name: bl.Name, Status: "pending"})
	}
	r.log("Run started by %s on version %d", r.Preparer, version)
	return r
}

func (r *Run) log(f string, args ...any) { r.Audit = append(r.Audit, fmt.Sprintf(f, args...)) }

func (r *Run) add(kind, ref, text string) {
	r.Findings = append(r.Findings, Finding{kind, ref, text})
}

func (r *Run) propose(ref, debit, credit string, amount int64, why string) {
	r.Proposed = append(r.Proposed, Entry{Key: r.ID + ":" + ref, Debit: debit, Credit: credit, Amount: amount, Why: why})
}

func (r *Run) reconcile(tolerance int64) {
	used := make([]bool, len(r.books.Ledger))
	paid := map[string]bool{}
	for _, bl := range r.books.Bank {
		match := -1
		for i, l := range r.books.Ledger {
			if !used[i] && l.Ref == bl.Ref {
				match = i
				break
			}
		}
		switch {
		case match < 0 && paid[bl.Ref]:
			r.add("duplicate", bl.Ref, fmt.Sprintf("%s left the bank twice (%s). A person should ask the bank or vendor.", bl.Ref, money(abs(bl.Amount))))
		case match < 0:
			r.add("unrecorded", bl.Ref, fmt.Sprintf("%s for %s is on the bank statement but not in the books.", bl.Ref, money(bl.Amount)))
			if bl.Amount < 0 {
				r.propose(bl.Ref, "Bank fees", "Cash", -bl.Amount, "Record "+bl.Ref+" from the bank statement")
			}
		default:
			used[match] = true
			paid[bl.Ref] = true
			if diff := abs(bl.Amount - r.books.Ledger[match].Amount); diff > tolerance {
				r.add("mismatch", bl.Ref, fmt.Sprintf("%s differs by %s: bank %s, books %s.", bl.Ref, money(diff), money(bl.Amount), money(r.books.Ledger[match].Amount)))
			}
		}
	}
	for i, l := range r.books.Ledger {
		if !used[i] {
			r.add("outstanding", l.Ref, fmt.Sprintf("%s is in the books but has not cleared the bank.", l.Ref))
		}
	}
}

func (r *Run) execute(s Step, j *Journal) string {
	before := len(r.Findings)
	switch s.Type {
	case "load_bank":
		return fmt.Sprintf("%d bank lines", len(r.books.Bank))
	case "load_ledger":
		return fmt.Sprintf("%d ledger entries", len(r.books.Ledger))
	case "load_bills":
		return fmt.Sprintf("%d recurring vendors", len(r.books.Bills))
	case "load_balances":
		return fmt.Sprintf("%d accounts", len(r.books.Balances))
	case "match":
		r.reconcile(int64(s.Param("tolerance") * 100))
	case "accruals":
		for _, v := range r.books.Bills {
			if !v.Received {
				r.add("accrual", v.Vendor, fmt.Sprintf("No bill from %s yet. Usual amount %s.", v.Vendor, money(v.Usual)))
				r.propose("accrual-"+v.Vendor, v.Account, "Accrued liabilities", v.Usual, "Accrue the usual "+v.Vendor+" bill")
			}
		}
	case "flux":
		for _, b := range r.books.Balances {
			if b.Prior == 0 {
				continue
			}
			pct := float64(b.Current-b.Prior) / float64(abs(b.Prior)) * 100
			if pct > s.Param("threshold") || -pct > s.Param("threshold") {
				r.add("flux", b.Account, fmt.Sprintf("%s moved %+.0f%%, from %s to %s.", b.Account, pct, money(b.Prior), money(b.Current)))
			}
		}
	case "post":
		n := 0
		for _, e := range r.Proposed {
			if j.Post(e) {
				n++
				r.log("Posted %s: %s / %s %s, approved by %s", e.Key, e.Debit, e.Credit, money(e.Amount), r.Approver)
			} else {
				r.log("Skipped %s: already in the books", e.Key)
			}
		}
		return fmt.Sprintf("%d posted, %d already there", n, len(r.Proposed)-n)
	}
	return fmt.Sprintf("%d item(s) flagged", len(r.Findings)-before)
}

// Advance runs steps until the agent finishes, needs a person, or its worker dies.
// A step counts as done only once its checkpoint (r.next) is saved.
func (r *Run) Advance(j *Journal) {
	for r.next < len(r.agent.Steps) {
		s := r.agent.Steps[r.next]
		st := &r.Steps[r.next]
		if s.Type == "review" && r.Approver == "" {
			st.Status, st.Note = "waiting", "Waiting for someone other than the preparer"
			r.Status = "waiting"
			r.log("Paused for review: %d entries proposed", len(r.Proposed))
			return
		}
		var note string
		if s.Type == "review" {
			note = "Approved by " + r.Approver
		} else {
			note = r.execute(s, j)
		}
		if s.Type == "post" && r.crash {
			r.crash = false
			st.Status, st.Note = "interrupted", "Worker died after writing, before saving its checkpoint"
			r.Status = "crashed"
			r.log("Worker lost during %q", st.Name)
			return
		}
		st.Status, st.Note = "done", note
		r.log("%s: %s", st.Name, note)
		r.next++
	}
	r.Status = "done"
}

var (
	errNotWaiting = errors.New("this run is not waiting for approval")
	errSelf       = errors.New("the person who ran the agent cannot approve its entries")
	errNotCrashed = errors.New("this run did not crash")
)

func (r *Run) Approve(who string, j *Journal) error {
	if r.Status != "waiting" {
		return errNotWaiting
	}
	if strings.EqualFold(strings.TrimSpace(who), r.Preparer) || strings.TrimSpace(who) == "" {
		r.log("Refused approval by %q: preparer and approver must differ", who)
		return errSelf
	}
	r.Approver = who
	r.Status = "running"
	r.Advance(j)
	return nil
}

func (r *Run) Resume(j *Journal) error {
	if r.Status != "crashed" {
		return errNotCrashed
	}
	r.log("New worker resumed from the last checkpoint")
	r.Status = "running"
	r.Advance(j)
	return nil
}
