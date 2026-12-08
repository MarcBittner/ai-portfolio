// Package modern is the replacement booking service: integer minor units, half-up rounding, idempotent charges.
package modern

import (
	"fmt"
	"sync"

	"strangler/internal/model"
)

type Charge struct {
	Ref    string
	Amount int64
}

type Service struct {
	mu      sync.Mutex
	Charges []Charge
	seen    map[string]PayResult
}

func New() *Service { return &Service{seen: map[string]PayResult{}} }

type PayResult struct {
	Ref        string `json:"ref"`
	Status     string `json:"status"`
	Currency   string `json:"currency"`
	TotalMinor int64  `json:"total_minor"`
	Replayed   bool   `json:"replayed"`
}

func Total(o model.Order) (int64, int, error) {
	exp, ok := model.Exponent[o.Currency]
	if !ok {
		return 0, 0, fmt.Errorf("unsupported currency %q", o.Currency)
	}
	var total int64
	for _, l := range o.Lines {
		p, err := model.ParseMinor(l.Price, exp)
		if err != nil {
			return 0, 0, err
		}
		cents := p * int64(l.Qty)
		total += cents + (cents*int64(l.TaxBps)+5000)/10000
	}
	return total, exp, nil
}

// Pay charges once per idempotency key; a retry returns the first result and writes nothing.
func (s *Service) Pay(o model.Order) (PayResult, error) {
	if o.Key == "" {
		return PayResult{}, fmt.Errorf("idempotency key required")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if r, ok := s.seen[o.Key]; ok {
		r.Replayed = true
		return r, nil
	}
	t, _, err := Total(o)
	if err != nil {
		return PayResult{}, err
	}
	s.Charges = append(s.Charges, Charge{o.Ref, t})
	r := PayResult{Ref: o.Ref, Status: "paid", Currency: o.Currency, TotalMinor: t}
	s.seen[o.Key] = r
	return r, nil
}

// Rebate rounds half-up in minor units.
func Rebate(commission string, bps int) (int64, error) {
	c, err := model.ParseMinor(commission, 2)
	if err != nil {
		return 0, err
	}
	return (c*int64(bps) + 5000) / 10000, nil
}

// V1 is the body the old API returned; native clients still decode these exact fields.
type V1 struct {
	Ref      string `json:"ref"`
	Status   string `json:"status"`
	Currency string `json:"currency"`
	Total    string `json:"total"`
}

func ToV1(r PayResult) V1 {
	exp := model.Exponent[r.Currency]
	return V1{r.Ref, r.Status, r.Currency, model.FormatMinor(r.TotalMinor, exp)}
}
