package recovery

import (
	"fmt"
	"maps"
	"slices"
	"time"
)

// Processor stands in for the card processor. It keeps the three rules of a real one that decide
// whether a retry is safe: a known key returns its first result, a known key with other details is
// refused, and a key is forgotten after its lifetime.
type Processor struct {
	charges   []Charge
	refunds   map[string]string
	declining map[string]bool
	keyLife   time.Duration
	made      int
}

type Result struct {
	Outcome  string
	ChargeID string
	Replayed bool
	Why      string
}

func NewProcessor(charges []Charge, declining []string) *Processor {
	p := &Processor{charges: slices.Clone(charges), refunds: map[string]string{}, declining: map[string]bool{}}
	for _, id := range declining {
		p.declining[id] = true
	}
	return p
}

func (p *Processor) Clone() *Processor {
	c := *p
	c.charges, c.refunds = slices.Clone(p.charges), maps.Clone(p.refunds)
	return &c
}

func (p *Processor) Charge(now time.Time, key, invoice string, amount int64, currency string) Result {
	for i := len(p.charges) - 1; i >= 0; i-- {
		c := p.charges[i]
		if key == "" || c.Key != key || now.Sub(c.At) >= p.keyLife {
			continue
		}
		if c.Amount != amount || c.Currency != currency {
			return Result{Outcome: "refused", ChargeID: c.ID, Why: "this key was used with another amount"}
		}
		return Result{Outcome: c.Status, ChargeID: c.ID, Replayed: true}
	}
	p.made++
	c := Charge{ID: fmt.Sprintf("ch_new_%04d", p.made), At: now, Key: key, Invoice: invoice, Amount: amount, Currency: currency, Status: "succeeded"}
	if p.declining[invoice] {
		c.Status = "declined"
	}
	p.charges = append(p.charges, c)
	return Result{Outcome: c.Status, ChargeID: c.ID}
}

func (p *Processor) Refund(key, chargeID string, amount int64) Result {
	if done, ok := p.refunds[key]; ok {
		return Result{Outcome: "refunded", ChargeID: done, Replayed: true}
	}
	for i := range p.charges {
		c := &p.charges[i]
		if c.ID != chargeID {
			continue
		}
		if c.Net() < amount {
			return Result{Outcome: "refused", ChargeID: chargeID, Why: "this charge was already refunded"}
		}
		c.Refunded += amount
		p.refunds[key] = chargeID
		return Result{Outcome: "refunded", ChargeID: chargeID}
	}
	return Result{Outcome: "refused", ChargeID: chargeID, Why: "the processor does not know this charge"}
}

func (p *Processor) Export() []Charge { return slices.Clone(p.charges) }
