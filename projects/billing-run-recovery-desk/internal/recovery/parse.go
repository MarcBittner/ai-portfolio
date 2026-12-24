package recovery

import (
	"bufio"
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"time"
)

const (
	MaxInvoices = 5000
	maxCalls    = 25000
	maxAmount   = int64(1_000_000_000_000)
	maxProblems = 8
)

// BadInput lists what is wrong with the reader's files, by file and line.
type BadInput struct{ Problems []string }

func (b *BadInput) Error() string { return strings.Join(b.Problems, "\n") }

func (b *BadInput) add(format string, a ...any) {
	if len(b.Problems) < maxProblems {
		b.Problems = append(b.Problems, fmt.Sprintf(format, a...))
	}
}

func (b *BadInput) orNil() error {
	if len(b.Problems) == 0 {
		return nil
	}
	return b
}

var currencyCode = regexp.MustCompile(`^[A-Z]{3}$`)

type record struct {
	file   string
	line   int
	fields map[string]string
	bad    *BadInput
}

func (r record) text(name string, required bool) string {
	v := r.fields[name]
	if required && v == "" {
		r.bad.add("%s line %d: %s is empty", r.file, r.line, name)
	}
	if len(v) > 200 {
		r.bad.add("%s line %d: %s is longer than 200 characters", r.file, r.line, name)
	}
	return v
}

func (r record) number(name string, fallback int64) int64 {
	v := r.fields[name]
	if v == "" {
		return fallback
	}
	n, err := strconv.ParseInt(v, 10, 64)
	if err != nil || n < 0 || n > maxAmount {
		r.bad.add("%s line %d: %s must be a whole number, 0 or more, in the smallest unit (cents), not %q", r.file, r.line, name, v)
	}
	return n
}

func (r record) currency() string {
	v := strings.ToUpper(r.fields["currency"])
	if !currencyCode.MatchString(v) {
		r.bad.add("%s line %d: currency must be three letters, not %q", r.file, r.line, v)
	}
	return v
}

func (r record) time(name string) time.Time {
	t, err := time.Parse(time.RFC3339, r.fields[name])
	if err != nil {
		r.bad.add("%s line %d: %s must look like 2026-12-01T02:41:00Z, not %q", r.file, r.line, name, r.fields[name])
	}
	return t.UTC()
}

func (r record) oneOf(name string, allowed ...string) string {
	v := strings.ToLower(r.fields[name])
	if !slices.Contains(allowed, v) {
		r.bad.add("%s line %d: %s must be one of %s, not %q", r.file, r.line, name, strings.Join(allowed, ", "), v)
	}
	return v
}

func readCSV(file, body string, required []string, bad *BadInput, each func(record)) {
	r := csv.NewReader(strings.NewReader(strings.TrimPrefix(body, "\ufeff")))
	r.TrimLeadingSpace = true
	header, err := r.Read()
	if err != nil {
		bad.add("%s: no header line", file)
		return
	}
	for i := range header {
		header[i] = strings.ToLower(strings.TrimSpace(header[i]))
	}
	for _, name := range required {
		if !slices.Contains(header, name) {
			bad.add("%s: column %s is missing", file, name)
		}
	}
	if len(bad.Problems) > 0 {
		return
	}
	for {
		row, err := r.Read()
		if errors.Is(err, io.EOF) {
			return
		}
		if err != nil {
			bad.add("%s: %v", file, err)
			return
		}
		line, _ := r.FieldPos(0)
		fields := make(map[string]string, len(header))
		for i, name := range header {
			fields[name] = strings.TrimSpace(row[i])
		}
		each(record{file: file, line: line, fields: fields, bad: bad})
	}
}

func ParseInvoices(body string) ([]Invoice, error) {
	bad := &BadInput{}
	var out []Invoice
	seen := map[string]bool{}
	readCSV("invoices", body, []string{"invoice_id", "merchant", "currency", "status", "billed_minor"}, bad, func(r record) {
		inv := Invoice{
			ID: r.text("invoice_id", true), Merchant: r.text("merchant", false), Currency: r.currency(),
			Status: r.oneOf("status", "open", "paid", "past_due", "void"), Billed: r.number("billed_minor", -1),
			Plan: strings.ToLower(r.text("plan", false)), Orders: r.number("orders", 0),
			ServiceDays: r.number("service_days", 1), PeriodDays: r.number("period_days", 1),
			Credit: r.number("credit_minor", 0), TaxBps: r.number("tax_bps", 0),
		}
		if inv.Billed < 0 && r.fields["billed_minor"] == "" {
			r.bad.add("invoices line %d: billed_minor is empty", r.line)
		}
		if seen[inv.ID] {
			r.bad.add("invoices line %d: %s is listed twice", r.line, inv.ID)
		}
		seen[inv.ID] = true
		out = append(out, inv)
	})
	if len(out) == 0 {
		bad.add("invoices: no rows")
	}
	if len(out) > MaxInvoices {
		bad.add("invoices: %d rows, the limit is %d", len(out), MaxInvoices)
	}
	return out, bad.orNil()
}

func ParseCharges(body string) ([]Charge, error) {
	bad := &BadInput{}
	var out []Charge
	seen := map[string]bool{}
	readCSV("processor export", body, []string{"charge_id", "created_at", "idempotency_key", "invoice_id", "amount_minor", "currency", "status"}, bad, func(r record) {
		c := Charge{
			ID: r.text("charge_id", true), At: r.time("created_at"), Key: r.text("idempotency_key", false),
			Invoice: r.text("invoice_id", false), Amount: r.number("amount_minor", 0), Currency: r.currency(),
			Status:   r.oneOf("status", "succeeded", "declined", "pending", "disputed"),
			Refunded: r.number("refunded_minor", 0),
		}
		if c.Refunded > c.Amount {
			r.bad.add("processor export line %d: more was refunded than charged", r.line)
		}
		if seen[c.ID] {
			r.bad.add("processor export line %d: charge %s is listed twice", r.line, c.ID)
		}
		seen[c.ID] = true
		out = append(out, c)
	})
	if len(out) > maxCalls {
		bad.add("processor export: %d rows, the limit is %d", len(out), maxCalls)
	}
	return out, bad.orNil()
}

type logLine struct {
	TS       string `json:"ts"`
	Event    string `json:"event"`
	Version  string `json:"version"`
	Worker   string `json:"worker"`
	CallID   string `json:"call_id"`
	Invoice  string `json:"invoice_id"`
	Key      string `json:"idempotency_key"`
	Amount   int64  `json:"amount_minor"`
	Currency string `json:"currency"`
	Outcome  string `json:"outcome"`
	ChargeID string `json:"charge_id"`
}

// ParseLog reads the worker log. A killed worker leaves requests without a response, which stay
// "unknown", and often a last line cut in the middle. That line is dropped: a cut request was never
// sent, and a cut response leaves its request unknown, which is the careful reading in both cases.
func ParseLog(body string) (calls []Call, notes []string, err error) {
	bad := &BadInput{}
	index := map[string]int{}
	other := 0
	var broken string
	scan := bufio.NewScanner(strings.NewReader(body))
	scan.Buffer(make([]byte, 64*1024), 1<<20)
	for n := 1; scan.Scan(); n++ {
		text := strings.TrimSpace(scan.Text())
		if text == "" {
			continue
		}
		if broken != "" {
			bad.add("%s", broken)
			broken = ""
		}
		var l logLine
		if e := json.Unmarshal([]byte(text), &l); e != nil {
			var typed *json.UnmarshalTypeError
			if errors.As(e, &typed) {
				bad.add("worker log line %d: %s has the wrong type", n, typed.Field)
			} else {
				broken = fmt.Sprintf("worker log line %d is not JSON", n)
			}
			continue
		}
		switch l.Event {
		case "charge.request":
			t, e := time.Parse(time.RFC3339, l.TS)
			if e != nil {
				bad.add("worker log line %d: ts must look like 2026-12-01T02:41:00Z", n)
			}
			if l.CallID == "" || l.Invoice == "" || l.Key == "" || l.Amount < 0 || l.Amount > maxAmount || !currencyCode.MatchString(l.Currency) {
				bad.add("worker log line %d: a charge.request needs call_id, invoice_id, idempotency_key, amount_minor and currency", n)
			}
			if _, dup := index[l.CallID]; dup {
				bad.add("worker log line %d: call %s was already requested", n, l.CallID)
			}
			index[l.CallID] = len(calls)
			calls = append(calls, Call{ID: l.CallID, At: t.UTC(), Version: l.Version, Worker: l.Worker, Invoice: l.Invoice,
				Key: l.Key, Amount: l.Amount, Currency: l.Currency, Outcome: "unknown"})
		case "charge.response":
			i, ok := index[l.CallID]
			if !ok {
				bad.add("worker log line %d: a response for call %q, which was never requested", n, l.CallID)
				continue
			}
			if slices.Contains([]string{"succeeded", "declined", "rejected"}, l.Outcome) {
				calls[i].Outcome, calls[i].ChargeID = l.Outcome, l.ChargeID
			}
		default:
			other++
		}
	}
	if scan.Err() != nil {
		bad.add("worker log: a line is longer than 1 MB")
	}
	if len(calls) > maxCalls {
		bad.add("worker log: %d calls, the limit is %d", len(calls), maxCalls)
	}
	if broken != "" {
		notes = append(notes, "The last line of the worker log is cut off, as a killed worker leaves it. It was dropped.")
	}
	if other > 0 {
		notes = append(notes, fmt.Sprintf("%d log lines about other events were skipped.", other))
	}
	return calls, notes, bad.orNil()
}
