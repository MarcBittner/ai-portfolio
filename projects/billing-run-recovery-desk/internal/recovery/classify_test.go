package recovery

import (
	"strings"
	"testing"
	"time"
)

func at(hhmm string) time.Time {
	t, err := time.Parse("2006-01-02 15:04", "2026-12-01 "+hhmm)
	if err != nil {
		panic(err)
	}
	return t
}

var rules = Settings{Now: at("08:30"), KeyLifeHours: 24, ExportLagMin: 20, RefundLimitMain: 500}

func call(hhmm, key, outcome string) Call {
	return Call{At: at(hhmm), Invoice: "A", Key: key, Amount: 10000, Currency: "USD", Outcome: outcome}
}

func paid(id, hhmm, key string, amount int64) Charge {
	return Charge{ID: id, At: at(hhmm), Invoice: "A", Key: key, Amount: amount, Currency: "USD", Status: "succeeded"}
}

// The invoice is for USD 100.00. The export runs to 03:00 and may be 20 minutes behind,
// so it proves a charge is absent only for calls up to 02:40.
func TestClassify(t *testing.T) {
	cases := []struct {
		name   string
		edit   func(*Evidence, *Settings)
		action string
		amount int64
		says   string
	}{
		{"settled on both sides", func(e *Evidence, _ *Settings) {
			e.Invoice.Status = "paid"
			e.Charges = []Charge{paid("c1", "02:10", "k", 10000)}
		}, None, 0, ""},
		{"charged, but our ledger write was lost", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:50", "k", "unknown")}
			e.Charges = []Charge{paid("c1", "02:50", "k", 10000)}
		}, MarkPaid, 10000, ""},
		{"never reached", func(e *Evidence, _ *Settings) {}, ChargeNew, 10000, "never"},
		{"charged twice under two keys", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:45", "k1", "unknown"), call("02:46", "k2", "succeeded")}
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000), paid("c2", "02:46", "k2", 10000)}
		}, Refund, 10000, "2 charges"},
		{"charged too much once", func(e *Evidence, _ *Settings) {
			e.Charges = []Charge{paid("c1", "02:45", "k1", 12000)}
		}, Refund, 2000, ""},
		{"charged too little", func(e *Evidence, _ *Settings) {
			e.Charges = []Charge{paid("c1", "02:45", "k1", 9000)}
		}, CarryForward, 1000, "next invoice"},
		{"shortfall already carried", func(e *Evidence, _ *Settings) {
			e.Invoice.Status, e.Invoice.Carried = "paid", 1000
			e.Charges = []Charge{paid("c1", "02:45", "k1", 9000)}
		}, None, 0, ""},
		{"one unanswered call, key still remembered", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("03:05", "k1", "unknown")}
		}, RetrySameKey, 10000, "same key"},
		{"one unanswered call, key forgotten, too new for the export", func(e *Evidence, s *Settings) {
			e.Calls = []Call{call("03:05", "k1", "unknown")}
			s.Now = s.Now.Add(24 * time.Hour)
		}, Wait, 0, "03:25"},
		{"one unanswered call, key forgotten, export proves it did not land", func(e *Evidence, s *Settings) {
			e.Calls = []Call{call("02:40", "k1", "unknown")}
			s.Now = s.Now.Add(24 * time.Hour)
		}, ChargeNew, 10000, "02:40"},
		{"key about to expire is not trusted", func(e *Evidence, s *Settings) {
			e.Calls = []Call{call("03:05", "k1", "unknown")}
			s.Now = at("02:36").Add(24 * time.Hour)
		}, Wait, 0, ""},
		{"key life counts from the first call, not the last", func(e *Evidence, s *Settings) {
			e.Calls = []Call{call("02:30", "k1", "unknown"), call("03:05", "k1", "unknown")}
			s.Now = at("02:10").Add(24 * time.Hour)
		}, Wait, 0, ""},
		{"two unanswered calls under two keys", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("03:05", "k1", "unknown"), call("03:06", "k2", "unknown")}
		}, Wait, 0, "2 different keys"},
		{"two unanswered calls, both proven absent", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:30", "k1", "unknown"), call("02:31", "k2", "unknown")}
		}, ChargeNew, 10000, ""},
		{"same key would carry another amount", func(e *Evidence, _ *Settings) {
			c := call("03:05", "k1", "unknown")
			c.Amount = 12000
			e.Calls = []Call{c}
		}, Wait, 0, "amount"},
		{"paid once, second call still unanswered", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:58", "k1", "succeeded"), call("03:05", "k2", "unknown")}
			e.Charges = []Charge{paid("c1", "02:58", "k1", 10000)}
		}, Wait, 0, ""},
		{"certain double charge is returned even while a third call is open", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("03:05", "k3", "unknown")}
			e.Charges = []Charge{paid("c1", "02:50", "k1", 10000), paid("c2", "02:51", "k2", 10000)}
		}, Refund, 10000, ""},
		{"declined card", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:10", "k1", "declined")}
		}, Dunning, 10000, ""},
		{"declined card already with dunning", func(e *Evidence, _ *Settings) {
			e.Invoice.Status = "past_due"
			e.Calls = []Call{call("02:10", "k1", "declined")}
		}, None, 0, ""},
		{"request refused outright was never a charge", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("03:05", "k1", "rejected")}
		}, ChargeNew, 10000, ""},
		{"refusal after a timeout proves nothing about the first call", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("03:05", "k1", "unknown"), call("03:06", "k2", "rejected")}
		}, RetrySameKey, 10000, ""},
		{"dispute is never refunded", func(e *Evidence, _ *Settings) {
			d := paid("c2", "02:46", "k2", 10000)
			d.Status = "disputed"
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000), d}
		}, Hold, 0, "twice"},
		{"wrong currency", func(e *Evidence, _ *Settings) {
			c := paid("c1", "02:45", "k1", 10000)
			c.Currency = "CAD"
			e.Charges = []Charge{c}
		}, Hold, 0, "CAD"},
		{"ledger says paid, processor has nothing", func(e *Evidence, _ *Settings) {
			e.Invoice.Status = "paid"
		}, Hold, 0, ""},
		{"log says succeeded, export that should show it does not", func(e *Evidence, _ *Settings) {
			e.Calls = []Call{call("02:10", "k1", "succeeded")}
		}, Hold, 0, ""},
		{"log says succeeded, export not that far yet", func(e *Evidence, _ *Settings) {
			c := call("03:05", "k1", "succeeded")
			c.ChargeID = "c9"
			e.Calls = []Call{c}
		}, MarkPaid, 10000, ""},
		{"refund above the limit", func(e *Evidence, s *Settings) {
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000), paid("c2", "02:46", "k2", 10000)}
			s.RefundLimitMain = 99
		}, Hold, 10000, "limit"},
		{"refund above the limit, released by a person", func(e *Evidence, s *Settings) {
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000), paid("c2", "02:46", "k2", 10000)}
			s.RefundLimitMain, e.Released = 99, true
		}, Refund, 10000, ""},
		{"pending charge", func(e *Evidence, _ *Settings) {
			c := paid("c1", "02:45", "k1", 10000)
			c.Status = "pending"
			e.Charges = []Charge{c}
		}, Wait, 0, ""},
		{"void invoice that was charged", func(e *Evidence, _ *Settings) {
			e.Invoice.Status = "void"
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000)}
		}, Refund, 10000, "void"},
		{"nothing due", func(e *Evidence, _ *Settings) { e.Due = 0 }, MarkPaid, 0, ""},
		{"processor refused a step after this export was made", func(e *Evidence, _ *Settings) {
			e.Charges = []Charge{paid("c1", "02:45", "k1", 10000), paid("c2", "02:46", "k2", 10000)}
			e.RefusedAt, e.RefusedWhy = at("08:30"), "already refunded"
		}, Wait, 0, "already refunded"},
		{"cannot be rated", func(e *Evidence, _ *Settings) { e.RateError = "no such plan" }, Hold, 0, "no such plan"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			e := Evidence{Invoice: Invoice{ID: "A", Currency: "USD", Status: "open", Billed: 10000}, Due: 10000, ExportThrough: at("03:00")}
			s := rules
			c.edit(&e, &s)
			d := Classify(e, s)
			if d.Action != c.action || d.Amount != c.amount || !strings.Contains(d.Reason, c.says) {
				t.Fatalf("got %s %d %q, want %s %d containing %q", d.Action, d.Amount, d.Reason, c.action, c.amount, c.says)
			}
		})
	}
}

func TestRefundKeepsTheFirstCorrectCharge(t *testing.T) {
	e := Evidence{Invoice: Invoice{ID: "A", Currency: "USD", Status: "paid"}, Due: 10000, ExportThrough: at("03:00"),
		Charges: []Charge{paid("wrong", "02:44", "k0", 7000), paid("right", "02:45", "k1", 10000), paid("again", "02:46", "k2", 10000)}}
	d := Classify(e, rules)
	if len(d.Refunds) != 2 || d.Refunds[0].ChargeID != "wrong" || d.Refunds[1].ChargeID != "again" || d.Amount != 17000 {
		t.Fatalf("%+v", d)
	}
}

func TestExcessIsTakenFromTheNewestChargeWhenNoneIsRight(t *testing.T) {
	// 60 + 70 against 100 due: 30 too much, all of it from the newer charge.
	e := Evidence{Invoice: Invoice{ID: "A", Currency: "USD", Status: "paid"}, Due: 10000, ExportThrough: at("03:00"),
		Charges: []Charge{paid("c1", "02:44", "k0", 6000), paid("c2", "02:45", "k1", 7000)}}
	d := Classify(e, rules)
	if len(d.Refunds) != 1 || d.Refunds[0].ChargeID != "c2" || d.Refunds[0].Amount != 3000 {
		t.Fatalf("%+v", d)
	}
}
