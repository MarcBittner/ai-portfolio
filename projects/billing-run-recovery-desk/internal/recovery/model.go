// Package recovery decides, invoice by invoice, how to finish a billing run that stopped half way
// without charging anyone twice.
package recovery

import (
	"fmt"
	"strings"
	"time"
)

type Invoice struct {
	ID       string `json:"invoice_id"`
	Merchant string `json:"merchant"`
	Currency string `json:"currency"`
	Status   string `json:"status"` // open, paid, past_due or void, as our own ledger has it
	Billed   int64  `json:"billed_minor"`

	Plan        string `json:"plan"`
	Orders      int64  `json:"orders"`
	ServiceDays int64  `json:"service_days"`
	PeriodDays  int64  `json:"period_days"`
	Credit      int64  `json:"credit_minor"`
	TaxBps      int64  `json:"tax_bps"`

	Carried int64 `json:"-"` // shortfall already moved to the next invoice by a recovery step
}

// Call is one request to the processor, as the worker logged it. The worker writes the request line
// before it sends, so a call that is not in the log was not made.
type Call struct {
	ID       string    `json:"call_id"`
	At       time.Time `json:"at"`
	Version  string    `json:"version"`
	Worker   string    `json:"worker"`
	Invoice  string    `json:"invoice_id"`
	Key      string    `json:"idempotency_key"`
	Amount   int64     `json:"amount_minor"`
	Currency string    `json:"currency"`
	Outcome  string    `json:"outcome"` // succeeded, declined, rejected or unknown
	ChargeID string    `json:"charge_id,omitempty"`
}

type Charge struct {
	ID       string    `json:"charge_id"`
	At       time.Time `json:"at"`
	Key      string    `json:"idempotency_key"`
	Invoice  string    `json:"invoice_id"`
	Amount   int64     `json:"amount_minor"`
	Currency string    `json:"currency"`
	Status   string    `json:"status"` // succeeded, declined, pending or disputed
	Refunded int64     `json:"refunded_minor"`
}

func (c Charge) Net() int64 {
	if c.Status == "succeeded" || c.Status == "disputed" {
		return c.Amount - c.Refunded
	}
	return 0
}

type Settings struct {
	Now             time.Time `json:"now"`
	KeyLifeHours    int       `json:"key_life_hours"`
	ExportLagMin    int       `json:"export_lag_minutes"`
	RefundLimitMain int64     `json:"refund_limit"` // whole units of the invoice's currency
}

func (s Settings) Validate() error {
	switch {
	case s.Now.IsZero():
		return fmt.Errorf("the time of the decision is missing")
	case s.KeyLifeHours < 1 || s.KeyLifeHours > 24*60:
		return fmt.Errorf("the key lifetime must be between 1 and 1440 hours")
	case s.ExportLagMin < 0 || s.ExportLagMin > 7*24*60:
		return fmt.Errorf("the export delay must be between 0 and 10080 minutes")
	case s.RefundLimitMain < 0 || s.RefundLimitMain > 1_000_000:
		return fmt.Errorf("the refund limit must be between 0 and 1000000")
	}
	return nil
}

// KeyMargin keeps a retry away from the last minutes of a key's life, because the run itself takes time.
const KeyMargin = 30 * time.Minute

func (s Settings) KeyLife() time.Duration { return time.Duration(s.KeyLifeHours) * time.Hour }
func (s Settings) Lag() time.Duration     { return time.Duration(s.ExportLagMin) * time.Minute }

type Rated struct {
	Due   int64  `json:"due_minor"`
	Lines []Line `json:"lines,omitempty"`
	Error string `json:"error,omitempty"`
}

type Line struct {
	Label string `json:"label"`
	Minor int64  `json:"minor"`
}

func exponent(currency string) int {
	switch currency {
	case "JPY", "KRW", "VND", "CLP", "ISK", "XAF", "XOF", "UGX":
		return 0
	case "KWD", "BHD", "OMR", "JOD", "TND":
		return 3
	}
	return 2
}

func pow10(n int) int64 {
	p := int64(1)
	for range n {
		p *= 10
	}
	return p
}

// Money prints an amount with its currency. Amounts in different currencies are never added together.
func Money(minor int64, currency string) string {
	sign := ""
	if minor < 0 {
		sign, minor = "-", -minor
	}
	exp := exponent(currency)
	unit := pow10(exp)
	whole := fmt.Sprint(minor / unit)
	for i := len(whole) - 3; i > 0; i -= 3 {
		whole = whole[:i] + "," + whole[i:]
	}
	if exp > 0 {
		whole += "." + fmt.Sprintf("%0*d", exp, minor%unit)
	}
	return strings.TrimSpace(currency + " " + sign + whole)
}

func clock(t time.Time) string { return t.UTC().Format("2 Jan 15:04") }
