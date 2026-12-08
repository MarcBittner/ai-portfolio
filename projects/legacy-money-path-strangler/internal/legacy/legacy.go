// Package legacy reproduces the old booking path: float dollars, truncating totals, no idempotency.
package legacy

import (
	"math"
	"strconv"
	"sync"

	"strangler/internal/model"
)

type Charge struct {
	Ref    string
	Amount float64
}

type Service struct {
	mu      sync.Mutex
	Charges []Charge
}

func lineSums(o model.Order) (sub, tax float64) {
	for _, l := range o.Lines {
		p, _ := strconv.ParseFloat(l.Price, 64)
		line := p * float64(l.Qty)
		sub += line
		tax += line * float64(l.TaxBps) / 10000
	}
	return
}

// Quote truncates after summing floats, so a total can land one cent under the exact amount.
func (s *Service) Quote(o model.Order) float64 {
	sub, tax := lineSums(o)
	return math.Floor((sub+tax)*100) / 100
}

// Pay charges on every call: a client retry after a timeout charges the card again.
func (s *Service) Pay(o model.Order) float64 {
	amt := s.Quote(o)
	s.mu.Lock()
	s.Charges = append(s.Charges, Charge{o.Ref, amt})
	s.mu.Unlock()
	return amt
}

// Rebate truncates the member's share of the hotel commission.
func (s *Service) Rebate(commission string, bps int) float64 {
	c, _ := strconv.ParseFloat(commission, 64)
	return math.Floor(c*float64(bps)/10000*100) / 100
}
