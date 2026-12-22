package main

import (
	"context"
	"database/sql"
	"errors"
	"time"
)

const (
	approved = "approved"
	declined = "declined"
	pending  = "pending"
	unknown  = "not_found"
)

var errTimeout = errors.New("provider did not answer in time")

// Method is the whole contract for a new payment method: register one in newMethods.
type Method interface {
	Info() MethodInfo
	Charge(ctx context.Context, c Charge) (string, error)
	Inquire(ctx context.Context, paymentID string) (string, error)
}

type MethodInfo struct {
	ID       string `json:"id"`
	Label    string `json:"label"`
	Confirms string `json:"confirms"`
	MaxPaisa int64  `json:"max_paisa"`
}

type Charge struct {
	PaymentID, OrderRef, Scenario string
	Amount                        int64
}

// simProvider stands in for a card acquirer, wallet or bank. Its table is the provider's own book.
type simProvider struct {
	info  MethodInfo
	async bool
	db    *sql.DB
}

func (p simProvider) Info() MethodInfo { return p.info }

func (p simProvider) record(ctx context.Context, c Charge, outcome string) error {
	_, err := p.db.ExecContext(ctx, "INSERT INTO provider_charges (payment_id, order_ref, method, amount, outcome) VALUES (?,?,?,?,?)",
		c.PaymentID, c.OrderRef, p.info.ID, c.Amount, outcome)
	return err
}

func (p simProvider) Charge(ctx context.Context, c Charge) (string, error) {
	outcome := approved
	switch {
	case c.Scenario == "declined":
		outcome = declined
	case c.Scenario == "lost_before_charge":
		return "", errTimeout
	case p.async && c.Scenario != "timeout_after_charge":
		outcome = pending
	}
	if err := p.record(ctx, c, outcome); err != nil {
		return "", err
	}
	if c.Scenario == "timeout_after_charge" {
		return "", errTimeout
	}
	return outcome, nil
}

func (p simProvider) Inquire(ctx context.Context, paymentID string) (string, error) {
	var outcome string
	err := p.db.QueryRowContext(ctx, "SELECT outcome FROM provider_charges WHERE payment_id=? ORDER BY id DESC LIMIT 1", paymentID).Scan(&outcome)
	if errors.Is(err, sql.ErrNoRows) {
		return unknown, nil
	}
	return outcome, err
}

func newMethods(db *sql.DB) []Method {
	return []Method{
		simProvider{db: db, info: MethodInfo{"card", "Card", "in the same request", 50_000_000}},
		simProvider{db: db, info: MethodInfo{"wallet", "Mobile wallet", "in the same request", 5_000_000}},
		simProvider{db: db, async: true, info: MethodInfo{"bank_transfer", "Bank transfer", "later, by webhook", 100_000_000}},
	}
}

type Verdict struct {
	Score  int
	Reason string
}

// FraudVendor is the seam for a screening vendor.
type FraudVendor interface {
	Score(ctx context.Context, c Charge) (Verdict, error)
}

type simVendor struct{ slow time.Duration }

func (v simVendor) Score(ctx context.Context, c Charge) (Verdict, error) {
	switch c.Scenario {
	case "fraud_vendor_slow":
		select {
		case <-ctx.Done():
			return Verdict{}, ctx.Err()
		case <-time.After(v.slow):
		}
	case "fraud_high_risk":
		return Verdict{92, "many cards tried from one device"}, nil
	}
	return Verdict{12, "nothing unusual"}, nil
}
