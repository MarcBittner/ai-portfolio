package recovery

import (
	"fmt"
	"slices"
	"strings"
	"time"
)

const (
	Refund       = "refund"
	MarkPaid     = "mark_paid"
	CarryForward = "carry_forward"
	RetrySameKey = "retry_same_key"
	ChargeNew    = "charge"
	Dunning      = "dunning"
	Wait         = "wait"
	Hold         = "hold"
	None         = "none"
)

type RefundPart struct {
	ChargeID string `json:"charge_id"`
	Amount   int64  `json:"amount_minor"`
	Before   int64  `json:"refunded_before_minor"`
}

type Decision struct {
	Action     string       `json:"action"`
	Amount     int64        `json:"amount_minor"`
	Key        string       `json:"idempotency_key,omitempty"`
	Refunds    []RefundPart `json:"refunds,omitempty"`
	Reason     string       `json:"reason"`
	Releasable bool         `json:"releasable,omitempty"`
	Until      time.Time    `json:"-"`
}

type Evidence struct {
	Invoice       Invoice
	Due           int64
	RateError     string
	Calls         []Call
	Charges       []Charge
	Conflict      string
	Released      bool
	RefusedAt     time.Time // when the processor last refused a recovery step for this invoice
	RefusedWhy    string
	ExportThrough time.Time
}

// keyState is what we know about one idempotency key after reading the log and the export together.
type keyState struct {
	key       string
	first     time.Time
	last      time.Time
	amount    int64
	mixed     bool // sent with more than one amount or currency
	answered  bool // the processor holds a final result for this key, or the log recorded one
	unknown   bool
	declined  bool
	succeeded *Call
}

func (k keyState) open() bool { return k.unknown && !k.answered }

func readKeys(e Evidence) []keyState {
	inExport := map[string]bool{}
	for _, c := range e.Charges {
		inExport[c.Key] = true
	}
	var states []keyState
	index := map[string]int{}
	for i := range e.Calls {
		c := &e.Calls[i]
		n, seen := index[c.Key]
		if !seen {
			n = len(states)
			index[c.Key] = n
			states = append(states, keyState{key: c.Key, first: c.At, last: c.At, amount: c.Amount, answered: inExport[c.Key]})
		}
		k := &states[n]
		if c.At.Before(k.first) {
			k.first = c.At
		}
		if c.At.After(k.last) {
			k.last = c.At
		}
		if c.Amount != k.amount || c.Currency != e.Invoice.Currency {
			k.mixed = true
		}
		switch c.Outcome {
		case "succeeded":
			k.answered, k.succeeded = true, c
		case "declined":
			k.answered, k.declined = true, true
		case "rejected":
			// A refused request says nothing about an earlier one that got no answer.
		default:
			k.unknown = true
		}
	}
	return states
}

func Classify(e Evidence, s Settings) Decision {
	inv, due := e.Invoice, e.Due
	if inv.Status == "void" {
		due = 0
	}
	money := func(minor int64) string { return Money(minor, inv.Currency) }
	hold := func(why string) Decision { return Decision{Action: Hold, Reason: why} }
	covered := func(t time.Time) bool { return !t.Add(s.Lag()).After(e.ExportThrough) }

	if e.RateError != "" && inv.Status != "void" {
		return hold("The amount due cannot be worked out: " + e.RateError + ".")
	}
	if e.Conflict != "" {
		return hold(e.Conflict)
	}

	charges := slices.Clone(e.Charges)
	keys := readKeys(e)
	for _, k := range keys {
		if k.succeeded == nil || slices.ContainsFunc(charges, func(c Charge) bool { return c.Key == k.key }) {
			continue
		}
		if covered(k.succeeded.At) {
			return hold(fmt.Sprintf("Our log says charge %s succeeded at %s, but the export that should show it does not. Ask the processor about this charge before moving money.",
				orDash(k.succeeded.ChargeID), clock(k.succeeded.At)))
		}
		charges = append(charges, Charge{ID: k.succeeded.ChargeID, At: k.succeeded.At, Key: k.key, Invoice: inv.ID,
			Amount: k.succeeded.Amount, Currency: k.succeeded.Currency, Status: "succeeded"})
	}
	slices.SortStableFunc(charges, func(a, b Charge) int { return a.At.Compare(b.At) })

	var net int64
	var good []Charge
	declined := slices.ContainsFunc(keys, func(k keyState) bool { return k.declined })
	for _, c := range charges {
		switch {
		case c.Status == "disputed":
			return hold(fmt.Sprintf("Charge %s is disputed at the bank. A refund now could return the same money twice, so the dispute has to end first.", c.ID))
		case c.Status == "declined":
			declined = true
			continue
		case c.Currency != inv.Currency:
			return hold(fmt.Sprintf("Charge %s was taken in %s, the invoice is in %s. A person has to decide the exchange rate.", c.ID, c.Currency, inv.Currency))
		case c.Status == "pending":
			return Decision{Action: Wait, Reason: fmt.Sprintf("Charge %s is still pending at the processor. A newer export will show how it ended.", c.ID)}
		}
		net += c.Net()
		if c.Net() > 0 {
			good = append(good, c)
		}
	}
	if !e.RefusedAt.IsZero() && !e.ExportThrough.After(e.RefusedAt) {
		return Decision{Action: Wait, Reason: "The processor refused the last step (" + e.RefusedWhy + "). The export is older than that, so it cannot say why. Take a newer one."}
	}

	if net > due {
		return refund(e, s, good, net, due)
	}

	var open []keyState
	var newest time.Time
	uncovered := false
	for _, k := range keys {
		if k.open() {
			open = append(open, k)
			if !covered(k.last) {
				uncovered = true
				if k.last.After(newest) {
					newest = k.last
				}
			}
		}
	}

	if len(open) == 1 && net == 0 && due > 0 && inv.Status == "open" {
		k := open[0]
		alive := s.Now.Add(KeyMargin).Before(k.first.Add(s.KeyLife()))
		if alive && !k.mixed && k.amount == due {
			return Decision{Action: RetrySameKey, Amount: due, Key: k.key,
				Reason: fmt.Sprintf("One call at %s got no answer. The processor remembers its key until %s, so sending the same key again is safe: if the first call went through, that charge comes back and no new one is made.",
					clock(k.first), clock(k.first.Add(s.KeyLife())))}
		}
	}
	if uncovered {
		until := newest.Add(s.Lag())
		why := ""
		switch {
		case net > 0 && net == due:
			why = fmt.Sprintf("Already paid %s, but another call at %s got no answer and may be a second charge.", money(net), clock(newest))
		case len(open) > 1:
			why = fmt.Sprintf("%d calls under %d different keys got no answer. Retrying one key says nothing about the others.", len(open), len(open))
		case open[0].mixed || (open[0].amount != due && due > 0):
			why = fmt.Sprintf("A call at %s got no answer, and it carried another amount or currency than the %s due. The processor refuses the same key with a new amount.", clock(newest), money(due))
		case inv.Status == "open" && net == 0 && due > 0:
			why = fmt.Sprintf("A call at %s got no answer, and the processor no longer safely remembers its key.", clock(newest))
		default:
			why = fmt.Sprintf("A call at %s got no answer.", clock(newest))
		}
		return Decision{Action: Wait, Until: until,
			Reason: why + fmt.Sprintf(" The export can prove what happened only once it runs to %s.", clock(until))}
	}

	switch {
	case net == due:
		if inv.Status == "open" || inv.Status == "past_due" {
			if due == 0 {
				return Decision{Action: MarkPaid, Reason: "Nothing is due after credit. The invoice only needs to be closed."}
			}
			return Decision{Action: MarkPaid, Amount: due, Reason: fmt.Sprintf("The processor took %s, but our ledger still says %s. Correct the ledger, move no money.", money(net), strings.ReplaceAll(inv.Status, "_", " "))}
		}
		return Decision{Action: None, Reason: "Processor and ledger agree."}
	case net > 0:
		short := due - net
		if inv.Carried >= short {
			return Decision{Action: None, Reason: fmt.Sprintf("Settled, with %s moved to the next invoice.", money(short))}
		}
		return Decision{Action: CarryForward, Amount: short,
			Reason: fmt.Sprintf("Charged %s, but %s was due. Add the missing %s to the next invoice. A second charge the same night would look like an error to the merchant.", money(net), money(due), money(short))}
	case inv.Status == "paid":
		return hold("Our ledger says paid, but neither the log nor the export shows any money. Find out who marked it before charging.")
	case inv.Status == "past_due":
		return Decision{Action: None, Reason: "Not paid, and already with dunning."}
	case declined:
		return Decision{Action: Dunning, Amount: due,
			Reason: "The card was declined. Sending the same key again only repeats that answer, so hand the invoice to the normal dunning schedule."}
	case len(open) > 0:
		last := open[len(open)-1].last
		return Decision{Action: ChargeNew, Amount: due, Key: "recover:" + inv.ID,
			Reason: fmt.Sprintf("The last call at %s got no answer, and the export runs far enough to prove nothing was taken. Charge once.", clock(last))}
	case len(keys) > 0:
		return Decision{Action: ChargeNew, Amount: due, Key: "recover:" + inv.ID,
			Reason: "The processor refused the earlier request outright, so nothing was taken. Charge once."}
	}
	return Decision{Action: ChargeNew, Amount: due, Key: "recover:" + inv.ID,
		Reason: "The run never reached this invoice: no call in the log, no charge in the export. Charge once."}
}

// refund gives back the difference between what was taken and what was due. It keeps the first charge
// for the right amount, so the merchant's statement ends with one normal line.
func refund(e Evidence, s Settings, good []Charge, net, due int64) Decision {
	inv := e.Invoice
	d := Decision{Action: Refund, Amount: net - due}
	keep := slices.IndexFunc(good, func(c Charge) bool { return c.Net() == due && due > 0 })
	left := d.Amount
	if keep >= 0 {
		for i, c := range good {
			if i != keep {
				d.Refunds = append(d.Refunds, RefundPart{ChargeID: c.ID, Amount: c.Net(), Before: c.Refunded})
			}
		}
	} else {
		for i := len(good) - 1; i >= 0 && left > 0; i-- {
			part := min(left, good[i].Net())
			d.Refunds = append(d.Refunds, RefundPart{ChargeID: good[i].ID, Amount: part, Before: good[i].Refunded})
			left -= part
		}
	}
	back := Money(d.Amount, inv.Currency)
	switch {
	case inv.Status == "void":
		d.Reason = fmt.Sprintf("The invoice is void, but %s was taken. Return all of it.", back)
	case keep >= 0:
		d.Reason = fmt.Sprintf("%d charges for one invoice. Keep %s for %s, return %s.", len(good), good[keep].ID, Money(due, inv.Currency), back)
	default:
		d.Reason = fmt.Sprintf("Charged %s, but %s was due. Return %s.", Money(net, inv.Currency), Money(due, inv.Currency), back)
	}
	if limit := s.RefundLimitMain * pow10(exponent(inv.Currency)); d.Amount > limit && !e.Released {
		d.Action, d.Releasable = Hold, true
		d.Reason += fmt.Sprintf(" That is above the refund limit of %s, so a person has to release it.", Money(limit, inv.Currency))
	}
	return d
}

func orDash(s string) string {
	if s == "" {
		return "(no id)"
	}
	return s
}
