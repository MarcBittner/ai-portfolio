package main

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"fmt"
	"slices"
	"strings"
	"time"

	"github.com/go-sql-driver/mysql"
	"github.com/redis/go-redis/v9"
)

const (
	stAwaitingProvider = "awaiting_provider"
	stAwaitingCustomer = "awaiting_customer"
	stReview           = "in_review"
	stSucceeded        = "succeeded"
	stDeclined         = "declined"
	stFailed           = "failed"
	stBlocked          = "blocked"
)

// When the fraud vendor does not answer, payments up to this amount go through and larger ones wait for a person.
const failOpenPaisa = 500_000

var schema = []string{
	`CREATE TABLE IF NOT EXISTS payments (
		id VARCHAR(32) PRIMARY KEY, idem_key VARCHAR(128) NOT NULL UNIQUE, body_hash CHAR(64) NOT NULL,
		order_ref VARCHAR(64) NOT NULL, method VARCHAR(32) NOT NULL, amount BIGINT NOT NULL, scenario VARCHAR(32) NOT NULL,
		status VARCHAR(24) NOT NULL, created TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), KEY (status))`,
	`CREATE TABLE IF NOT EXISTS events (id BIGINT AUTO_INCREMENT PRIMARY KEY, payment_id VARCHAR(32) NOT NULL,
		at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), request_id VARCHAR(32) NOT NULL, detail VARCHAR(255) NOT NULL, KEY (payment_id))`,
	`CREATE TABLE IF NOT EXISTS ledger (id BIGINT AUTO_INCREMENT PRIMARY KEY, payment_id VARCHAR(32) NOT NULL,
		account VARCHAR(48) NOT NULL, debit BIGINT NOT NULL, credit BIGINT NOT NULL, UNIQUE KEY (payment_id, account))`,
	`CREATE TABLE IF NOT EXISTS provider_charges (id BIGINT AUTO_INCREMENT PRIMARY KEY, payment_id VARCHAR(32) NOT NULL,
		order_ref VARCHAR(64) NOT NULL, method VARCHAR(32) NOT NULL, amount BIGINT NOT NULL, outcome VARCHAR(16) NOT NULL, KEY (payment_id))`,
	`CREATE TABLE IF NOT EXISTS webhook_events (event_id VARCHAR(64) PRIMARY KEY, payment_id VARCHAR(32) NOT NULL)`,
}

var tables = []string{"payments", "events", "ledger", "provider_charges", "webhook_events"}

type APIError struct {
	Status  int    `json:"-"`
	Code    string `json:"code"`
	Message string `json:"message"`
	Hint    string `json:"hint"`
}

func (e *APIError) Error() string { return e.Message }

func apiErr(status int, code, msg, hint string) *APIError { return &APIError{status, code, msg, hint} }

type Payment struct {
	ID       string    `json:"id"`
	OrderRef string    `json:"order_ref"`
	Method   string    `json:"method"`
	Amount   int64     `json:"amount_paisa"`
	Status   string    `json:"status"`
	Created  time.Time `json:"created"`
	scenario string
	bodyHash string
}

type Request struct {
	OrderRef string `json:"order_ref"`
	Method   string `json:"method"`
	Amount   int64  `json:"amount_paisa"`
	Scenario string `json:"test_scenario"`
}

var scenarios = []string{"approved", "declined", "timeout_after_charge", "lost_before_charge", "fraud_vendor_slow", "fraud_high_risk"}

type Service struct {
	db      *sql.DB
	rdb     *redis.Client
	methods []Method
	fraud   FraudVendor
	budget  time.Duration
}

func newID(prefix string) string {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	return prefix + hex.EncodeToString(b)
}

func rupees(p int64) string { return fmt.Sprintf("PKR %d.%02d", p/100, p%100) }

func (s *Service) method(id string) (Method, bool) {
	for _, m := range s.methods {
		if m.Info().ID == id {
			return m, true
		}
	}
	return nil, false
}

func (s *Service) note(ctx context.Context, paymentID, reqID, format string, a ...any) {
	_, _ = s.db.ExecContext(ctx, "INSERT INTO events (payment_id, request_id, detail) VALUES (?,?,?)", paymentID, reqID, fmt.Sprintf(format, a...))
}

const selectPayment = "SELECT id, order_ref, method, amount, status, created, scenario, body_hash FROM payments "

func scanPayment(r interface{ Scan(...any) error }) (Payment, error) {
	var p Payment
	err := r.Scan(&p.ID, &p.OrderRef, &p.Method, &p.Amount, &p.Status, &p.Created, &p.scenario, &p.bodyHash)
	return p, err
}

func (s *Service) Get(ctx context.Context, id string) (Payment, error) {
	p, err := scanPayment(s.db.QueryRowContext(ctx, selectPayment+"WHERE id=?", id))
	if errors.Is(err, sql.ErrNoRows) {
		return p, apiErr(404, "payment_not_found", "No payment with id "+id, "Use the id returned by POST /v1/payments.")
	}
	return p, err
}

func (s *Service) byKey(ctx context.Context, key, hash string) (Payment, bool, error) {
	p, err := scanPayment(s.db.QueryRowContext(ctx, selectPayment+"WHERE idem_key=?", key))
	switch {
	case errors.Is(err, sql.ErrNoRows):
		return p, false, nil
	case err != nil:
		return p, false, err
	case p.bodyHash != hash:
		return p, false, apiErr(422, "idempotency_key_reused", "This Idempotency-Key was already used with different details.",
			"Send a new key for a new payment. Repeat a key only to retry the exact same request.")
	}
	return p, true, nil
}

// Create charges at most once per idempotency key; replayed reports that nothing new was charged.
func (s *Service) Create(ctx context.Context, key, reqID string, in Request) (p Payment, replayed bool, err error) {
	if in.Scenario == "" {
		in.Scenario = approved
	}
	m, ok := s.method(in.Method)
	switch {
	case key == "" || len(key) > 128:
		return p, false, apiErr(400, "idempotency_key_required", "The Idempotency-Key header is missing or longer than 128 characters.", "Generate one per order attempt and resend it unchanged on retry.")
	case !ok:
		return p, false, apiErr(400, "unknown_method", "Unknown payment method "+strings.ToValidUTF8(in.Method, ""), "GET /v1/methods lists the methods you can use.")
	case in.OrderRef == "" || len(in.OrderRef) > 64:
		return p, false, apiErr(400, "order_ref_invalid", "order_ref must be 1 to 64 characters.", "Send your own order number.")
	case in.Amount < 100:
		return p, false, apiErr(400, "amount_too_small", "amount_paisa must be at least 100 (PKR 1).", "Amounts are in paisa: PKR 250 is 25000.")
	case in.Amount > m.Info().MaxPaisa:
		return p, false, apiErr(400, "amount_over_method_limit", m.Info().Label+" takes at most "+rupees(m.Info().MaxPaisa)+" per payment.", "Offer bank transfer for larger orders.")
	case !slices.Contains(scenarios, in.Scenario):
		return p, false, apiErr(400, "unknown_test_scenario", "Unknown test_scenario.", "Use one of: "+strings.Join(scenarios, ", "))
	}
	sum := sha256.Sum256([]byte(fmt.Sprintf("%q %q %d %q", in.OrderRef, in.Method, in.Amount, in.Scenario)))
	hash := hex.EncodeToString(sum[:])

	if p, found, err := s.byKey(ctx, key, hash); err != nil || found {
		if found {
			s.note(ctx, p.ID, reqID, "Same request received again. Returned this payment, charged nothing")
		}
		return p, found, err
	}
	// Redis turns a concurrent retry away early; the unique key in MySQL is what guarantees one payment.
	lock := "lock:idem:" + key
	got, lockErr := s.rdb.SetNX(ctx, lock, reqID, 15*time.Second).Result()
	if lockErr == nil && !got {
		return p, false, apiErr(409, "request_in_progress", "The first request with this key is still running.", "Retry in one second with the same key.")
	}
	if got {
		defer s.rdb.Del(context.WithoutCancel(ctx), lock)
	}

	id := newID("pay_")
	_, err = s.db.ExecContext(ctx, "INSERT INTO payments (id, idem_key, body_hash, order_ref, method, amount, scenario, status) VALUES (?,?,?,?,?,?,?,?)",
		id, key, hash, in.OrderRef, in.Method, in.Amount, in.Scenario, stAwaitingProvider)
	var dup *mysql.MySQLError
	if errors.As(err, &dup) && dup.Number == 1062 {
		p, _, err = s.byKey(ctx, key, hash)
		return p, err == nil, err
	}
	if err != nil {
		return p, false, err
	}
	// Once the row exists the charge must finish even if the caller hangs up.
	ctx = context.WithoutCancel(ctx)
	s.note(ctx, id, reqID, "Payment created for %s by %s", rupees(in.Amount), m.Info().Label)
	charge := Charge{PaymentID: id, OrderRef: in.OrderRef, Scenario: in.Scenario, Amount: in.Amount}

	fctx, cancel := context.WithTimeout(ctx, s.budget)
	v, ferr := s.fraud.Score(fctx, charge)
	cancel()
	switch {
	case ferr != nil && in.Amount > failOpenPaisa:
		s.note(ctx, id, reqID, "Fraud vendor did not answer in %d ms. Over %s, so held for review", s.budget.Milliseconds(), rupees(failOpenPaisa))
		err = s.move(ctx, id, reqID, stReview, stAwaitingProvider)
	case ferr != nil:
		s.note(ctx, id, reqID, "Fraud vendor did not answer in %d ms. %s or less, so allowed", s.budget.Milliseconds(), rupees(failOpenPaisa))
		err = s.charge(ctx, m, charge, reqID)
	case v.Score >= 80:
		s.note(ctx, id, reqID, "Fraud score %d (%s). Blocked before reaching the provider", v.Score, v.Reason)
		err = s.move(ctx, id, reqID, stBlocked, stAwaitingProvider)
	default:
		s.note(ctx, id, reqID, "Fraud score %d (%s)", v.Score, v.Reason)
		err = s.charge(ctx, m, charge, reqID)
	}
	if err != nil {
		return p, false, err
	}
	p, err = s.Get(ctx, id)
	return p, false, err
}

func (s *Service) charge(ctx context.Context, m Method, c Charge, reqID string) error {
	s.note(ctx, c.PaymentID, reqID, "Sent to %s provider", m.Info().Label)
	outcome, err := m.Charge(ctx, c)
	if errors.Is(err, errTimeout) {
		s.note(ctx, c.PaymentID, reqID, "Provider timed out. Money may or may not have moved: do not charge again, ask for status")
		return nil
	}
	if err != nil {
		return err
	}
	return s.apply(ctx, c.PaymentID, reqID, outcome)
}

func (s *Service) apply(ctx context.Context, id, reqID, outcome string) error {
	open := []string{stAwaitingProvider, stAwaitingCustomer}
	switch outcome {
	case approved:
		return s.move(ctx, id, reqID, stSucceeded, open...)
	case declined:
		return s.move(ctx, id, reqID, stDeclined, open...)
	case pending:
		return s.move(ctx, id, reqID, stAwaitingCustomer, stAwaitingProvider)
	case unknown:
		s.note(ctx, id, reqID, "Provider has no record of it, so nothing was charged. Safe to take a new payment")
		return s.move(ctx, id, reqID, stFailed, open...)
	}
	return fmt.Errorf("unknown provider outcome %q", outcome)
}

// move changes status only from an allowed one, and posts the ledger in the same transaction.
func (s *Service) move(ctx context.Context, id, reqID, to string, from ...string) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	var status, method string
	var amount int64
	if err := tx.QueryRowContext(ctx, "SELECT status, method, amount FROM payments WHERE id=? FOR UPDATE", id).Scan(&status, &method, &amount); err != nil {
		return err
	}
	if !slices.Contains(from, status) {
		return nil
	}
	if _, err := tx.ExecContext(ctx, "UPDATE payments SET status=? WHERE id=?", to, id); err != nil {
		return err
	}
	detail := "Status: " + status + " to " + to
	if to == stSucceeded {
		if _, err := tx.ExecContext(ctx, "INSERT INTO ledger (payment_id, account, debit, credit) VALUES (?,?,?,0), (?,?,0,?)",
			id, "receivable:"+method, amount, id, "payable:merchant", amount); err != nil {
			return err
		}
		detail += ". Ledger posted " + rupees(amount)
	}
	if _, err := tx.ExecContext(ctx, "INSERT INTO events (payment_id, request_id, detail) VALUES (?,?,?)", id, reqID, detail); err != nil {
		return err
	}
	return tx.Commit()
}

// Inquire asks the provider what happened instead of charging again.
func (s *Service) Inquire(ctx context.Context, id, reqID string) (Payment, error) {
	p, err := s.Get(ctx, id)
	if err != nil {
		return p, err
	}
	if p.Status != stAwaitingProvider && p.Status != stAwaitingCustomer {
		return p, apiErr(409, "nothing_to_ask", "This payment is "+p.Status+"; its outcome is already known or it never reached the provider.", "Ask only while a payment is awaiting the provider or the customer.")
	}
	m, _ := s.method(p.Method)
	outcome, err := m.Inquire(ctx, id)
	if err != nil {
		return p, err
	}
	s.note(ctx, id, reqID, "Asked provider for status. Answer: %s", outcome)
	if err := s.apply(ctx, id, reqID, outcome); err != nil {
		return p, err
	}
	return s.Get(ctx, id)
}

// Review is the person's decision on a payment held for fraud review.
func (s *Service) Review(ctx context.Context, id, reqID string, allow bool) (Payment, error) {
	p, err := s.Get(ctx, id)
	if err != nil {
		return p, err
	}
	to := stBlocked
	if allow {
		to = stAwaitingProvider
	}
	// The status guard lets only one reviewer win, so only one charge is sent.
	res, err := s.db.ExecContext(ctx, "UPDATE payments SET status=? WHERE id=? AND status=?", to, id, stReview)
	if err != nil {
		return p, err
	}
	if n, _ := res.RowsAffected(); n != 1 {
		return p, apiErr(409, "not_in_review", "This payment is not waiting for review.", "Only payments with status in_review can be approved or rejected.")
	}
	ctx = context.WithoutCancel(ctx)
	if !allow {
		s.note(ctx, id, reqID, "Reviewer rejected it. Never sent to the provider")
		return s.Get(ctx, id)
	}
	s.note(ctx, id, reqID, "Reviewer approved it")
	m, _ := s.method(p.Method)
	// The held scenario already had its effect on screening; the provider now answers normally.
	if err := s.charge(ctx, m, Charge{PaymentID: id, OrderRef: p.OrderRef, Scenario: approved, Amount: p.Amount}, reqID); err != nil {
		return p, err
	}
	return s.Get(ctx, id)
}

// Webhook applies a provider notification once; repeats and late contradictions change nothing.
func (s *Service) Webhook(ctx context.Context, reqID, eventID, paymentID, outcome string) (string, error) {
	p, err := s.Get(ctx, paymentID)
	if err != nil {
		return "", err
	}
	if eventID == "" || len(eventID) > 64 || (outcome != approved && outcome != declined) {
		return "", apiErr(400, "webhook_invalid", "Webhook needs event_id and an outcome of approved or declined.", "See the webhook example in the README.")
	}
	var seen int
	if err := s.db.QueryRowContext(ctx, "SELECT COUNT(*) FROM webhook_events WHERE event_id=?", eventID).Scan(&seen); err != nil {
		return "", err
	}
	if seen > 0 {
		s.note(ctx, paymentID, reqID, "Webhook %s delivered again. Ignored", eventID)
		return "duplicate", nil
	}
	s.note(ctx, paymentID, reqID, "Webhook %s from provider: %s", eventID, outcome)
	result := "applied"
	if p.Status != stAwaitingCustomer && p.Status != stAwaitingProvider {
		s.note(ctx, paymentID, reqID, "Payment is already %s. Webhook changes nothing", p.Status)
		result = "ignored"
	} else if err := s.apply(ctx, paymentID, reqID, outcome); err != nil {
		return "", err
	}
	// Recorded after applying: a crash in between leaves the provider's redelivery able to finish the job.
	_, err = s.db.ExecContext(ctx, "INSERT IGNORE INTO webhook_events (event_id, payment_id) VALUES (?,?)", eventID, paymentID)
	return result, err
}
