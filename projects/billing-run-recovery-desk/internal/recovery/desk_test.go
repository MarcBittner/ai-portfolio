package recovery

import (
	"context"
	"errors"
	"fmt"
	"reflect"
	"strings"
	"testing"
	"time"
)

const testLog = `{"ts":"2026-12-01T02:30:00Z","event":"charge.request","version":"1.0","call_id":"1","invoice_id":"A1","idempotency_key":"bill:A1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T02:30:30Z","event":"charge.request","version":"1.0","call_id":"2","invoice_id":"A1","idempotency_key":"bill:A1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T02:30:31Z","event":"charge.response","call_id":"2","outcome":"succeeded","charge_id":"c1"}
{"ts":"2026-12-01T02:41:00Z","event":"deploy","version":"2.0"}
{"ts":"2026-12-01T02:45:00Z","event":"charge.request","version":"2.0","call_id":"3","invoice_id":"B1","idempotency_key":"bill:B1:1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T02:45:30Z","event":"charge.request","version":"2.0","call_id":"4","invoice_id":"B1","idempotency_key":"bill:B1:2","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T02:46:00Z","event":"charge.request","version":"2.0","call_id":"5","invoice_id":"C1","idempotency_key":"bill:C1:1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T03:05:00Z","event":"charge.request","version":"2.0","call_id":"6","invoice_id":"D1","idempotency_key":"bill:D1:1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T03:06:00Z","event":"charge.request","version":"2.0","call_id":"7","invoice_id":"E1","idempotency_key":"bill:E1:1","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T03:06:30Z","event":"charge.request","version":"2.0","call_id":"8","invoice_id":"E1","idempotency_key":"bill:E1:2","amount_minor":10000,"currency":"USD"}
{"ts":"2026-12-01T03:07:00Z","event":"charge.resp`

const testInvoices = `invoice_id,merchant,currency,status,billed_minor
A1,Already fine,USD,paid,10000
B1,Charged twice,USD,open,10000
C1,Ledger write lost,USD,open,10000
D1,One open call,USD,open,10000
E1,Two open calls,USD,open,10000
F1,Never reached,USD,open,10000
`

const testExport = `charge_id,created_at,idempotency_key,invoice_id,amount_minor,currency,status
c1,2026-12-01T02:30:01Z,bill:A1,A1,10000,USD,succeeded
c2,2026-12-01T02:45:01Z,bill:B1:1,B1,10000,USD,succeeded
c3,2026-12-01T02:45:31Z,bill:B1:2,B1,10000,USD,succeeded
c4,2026-12-01T02:46:01Z,bill:C1:1,,10000,USD,succeeded
`

func own() Op {
	s := rules
	return Op{Type: "files", Invoices: testInvoices, Log: testLog, Export: testExport, ExportThrough: "2026-12-01T03:00:00Z", Settings: &s}
}

func noRates(context.Context, []Invoice) (map[string]Rated, error) { return nil, nil }

func replay(t *testing.T, ops ...Op) *Desk {
	t.Helper()
	d, err := Replay(context.Background(), ops, nil, noRates)
	if err != nil {
		t.Fatal(err)
	}
	return d
}

func actions(d *Desk) string {
	var out []string
	for _, id := range d.order {
		out = append(out, id+"="+d.decisions[id].Action)
	}
	return strings.Join(out, " ")
}

func approveAndRun(t *testing.T, ops []Op, dieAt int) []Op {
	t.Helper()
	id, _ := replay(t, ops...).plan()
	return append(append([]Op{}, ops...), Op{Type: "approve", Plan: id}, Op{Type: "run", DieAt: dieAt})
}

func TestPlanFromFiles(t *testing.T) {
	d := replay(t, own())
	want := "A1=none B1=refund C1=mark_paid D1=retry_same_key E1=wait F1=charge"
	if got := actions(d); got != want {
		t.Fatalf("got  %s\nwant %s", got, want)
	}
	if len(d.files.Notes) != 2 || !strings.Contains(d.files.Notes[0], "cut off") {
		t.Fatalf("notes %q", d.files.Notes)
	}
}

// By hand, with every unanswered recent call taken as gone through. Open: B1 C1 D1 E1 F1.
// Version 2.0 sends new keys: B1, C1, D1, E1 are charged on top of a paid amount, F1 is fine.
// Version 1.0 sends bill:X, a key nobody has seen for these five: the same four again.
func TestRerunHarmsAndThePlanDoesNot(t *testing.T) {
	d := replay(t, own())
	versions := ReadKeys(d.files.Calls)
	if versions[0].Kind != "same" || versions[1].Kind != "changes" || versions[1].Doubled != 2 {
		t.Fatalf("%+v", versions)
	}
	for _, v := range versions {
		if o := d.Rerun(v); o.Again != 4 || !reflect.DeepEqual(o.AgainSum, []string{"USD 400.00"}) {
			t.Errorf("%+v", o)
		}
	}
	all := d.Outcomes(versions)
	// Leaving it: B1 and E1 have paid too much, F1 has not paid. After the plan only E1 is left, waiting.
	if first := all[0]; first.Again != 0 || first.Over != 2 || first.Unpaid != 1 {
		t.Errorf("leave it: %+v", first)
	}
	if plan := all[len(all)-1]; plan.Again != 0 || plan.Over != 1 || plan.Unpaid != 0 {
		t.Errorf("plan: %+v", plan)
	}
}

func TestStableKeyRerunReturnsTheFirstChargeUntilTheKeyExpires(t *testing.T) {
	p := NewProcessor([]Charge{paid("c1", "02:50", "bill:A", 10000)}, nil)
	p.keyLife = 24 * time.Hour
	if r := p.Charge(at("08:30"), "bill:A", "A", 10000, "USD"); !r.Replayed || r.ChargeID != "c1" {
		t.Fatalf("%+v", r)
	}
	if r := p.Charge(at("08:30"), "bill:A", "A", 9000, "USD"); r.Outcome != "refused" {
		t.Fatalf("%+v", r)
	}
	if r := p.Charge(at("02:50").Add(24*time.Hour), "bill:A", "A", 10000, "USD"); r.Replayed {
		t.Fatalf("an expired key was still recognised: %+v", r)
	}
}

func TestWorkerKilledAtEveryStepEndsWithTheSameMoney(t *testing.T) {
	base := []Op{own()}
	whole := replay(t, approveAndRun(t, base, 0)...)
	_, steps := replay(t, base...).plan()
	if len(steps) != 4 {
		t.Fatalf("expected 4 steps, got %+v", steps)
	}
	for n := 1; n <= len(steps); n++ {
		t.Run(fmt.Sprint("step ", n), func(t *testing.T) {
			ops := approveAndRun(t, base, n)
			dead := replay(t, ops...)
			if dead.Phase() != "crashed" {
				t.Fatal(dead.Phase())
			}
			d := replay(t, append(ops, Op{Type: "resume"})...)
			if !reflect.DeepEqual(d.processor.Export(), whole.processor.Export()) {
				t.Fatalf("processor differs:\n%+v\n%+v", d.processor.Export(), whole.processor.Export())
			}
			if actions(d) != actions(whole) {
				t.Fatalf("%s\n%s", actions(d), actions(whole))
			}
			if d.last.tally.Resent != 1 || d.last.tally.Skipped != n-1 {
				t.Fatalf("%+v", d.last.tally)
			}
		})
	}
}

func TestFreshExportSettlesWhatHadToWait(t *testing.T) {
	ops := approveAndRun(t, []Op{own()}, 0)
	d := replay(t, ops...)
	if d.Phase() != "waiting" {
		t.Fatal(d.Phase(), actions(d))
	}
	ops = append(ops, Op{Type: "export"})
	if got := replay(t, ops...).decisions["E1"]; got.Action != Refund || got.Amount != 10000 {
		t.Fatalf("%+v", got)
	}
	d = replay(t, approveAndRun(t, ops, 0)...)
	if d.Phase() != "closed" {
		t.Fatal(d.Phase(), actions(d))
	}
	for id, sum := range net(d.processor) {
		if sum != 10000 {
			t.Errorf("%s ends with %d", id, sum)
		}
	}
}

func TestChangingTheClockChangesTheAdviceAndCancelsTheApproval(t *testing.T) {
	ops := []Op{own()}
	id, _ := replay(t, ops...).plan()
	late := rules
	late.Now = late.Now.Add(24 * time.Hour)
	ops = append(ops, Op{Type: "approve", Plan: id}, Op{Type: "settings", Settings: &late})
	d := replay(t, ops...)
	if len(d.changes) != 1 || d.changes[0].From != RetrySameKey || d.changes[0].To != Wait {
		t.Fatalf("%+v", d.changes)
	}
	_, err := Replay(context.Background(), append(ops, Op{Type: "run"}), nil, noRates)
	var opErr *OpError
	if !errors.As(err, &opErr) || opErr.Index != 3 || !strings.Contains(err.Error(), "not approved") {
		t.Fatalf("%v", err)
	}
}

func TestNothingElseIsAllowedWhileTheRecoveryIsHalfDone(t *testing.T) {
	ops := append(approveAndRun(t, []Op{own()}, 2), Op{Type: "export"})
	if _, err := Replay(context.Background(), ops, nil, noRates); err == nil || !strings.Contains(err.Error(), "Resume") {
		t.Fatalf("%v", err)
	}
}

func TestNoApprovalWhileAmountsCannotBeChecked(t *testing.T) {
	down := func(context.Context, []Invoice) (map[string]Rated, error) {
		return nil, errors.New("connection refused")
	}
	d, err := Replay(context.Background(), []Op{own()}, nil, down)
	if err != nil || !d.View(Query{}).RatingDown {
		t.Fatalf("the plan should still be readable: %v", err)
	}
	id, _ := d.plan()
	_, err = Replay(context.Background(), []Op{own(), {Type: "approve", Plan: id}}, nil, down)
	var opErr *OpError
	if !errors.As(err, &opErr) || !opErr.Retry {
		t.Fatalf("%v", err)
	}
}

func TestBadFilesAreNamedByLine(t *testing.T) {
	op := own()
	op.Invoices = "invoice_id,merchant,currency,status,billed_minor\nA1,x,USD,open,12.50\nA1,x,usdollar,maybe,-1\n"
	op.Log = "not json\n" + testLog
	op.Export = "charge_id,created_at\n"
	_, err := Replay(context.Background(), []Op{op}, nil, noRates)
	var bad *BadInput
	if !errors.As(err, &bad) {
		t.Fatal(err)
	}
	for _, want := range []string{`invoices line 2: billed_minor`, `invoices line 3: currency`, `invoices line 3: status`, `A1 is listed twice`, `worker log line 1 is not JSON`, `column idempotency_key is missing`} {
		if !strings.Contains(err.Error(), want) {
			t.Errorf("missing %q in\n%s", want, err)
		}
	}
}

func TestOneKeyForTwoInvoicesIsHeld(t *testing.T) {
	op := own()
	op.Log = strings.ReplaceAll(testLog, "bill:D1:1", "bill:C1:1")
	d := replay(t, op)
	if d.decisions["C1"].Action != Hold || d.decisions["D1"].Action != Hold {
		t.Fatal(actions(d))
	}
}

func TestPlanFileCannotStartASpreadsheetFormula(t *testing.T) {
	op := own()
	op.Invoices = strings.Replace(testInvoices, "Charged twice", "=HYPERLINK(1)", 1)
	raw, err := replay(t, op).CSV()
	if err != nil || !strings.Contains(string(raw), "'=HYPERLINK(1)") {
		t.Fatalf("%v %s", err, raw)
	}
}

func TestMoney(t *testing.T) {
	for _, c := range []struct {
		minor    int64
		currency string
		want     string
	}{{123456789, "USD", "USD 1,234,567.89"}, {15800, "JPY", "JPY 15,800"}, {-5, "EUR", "EUR -0.05"}, {1234567, "KWD", "KWD 1,234.567"}} {
		if got := Money(c.minor, c.currency); got != c.want {
			t.Errorf("got %s, want %s", got, c.want)
		}
	}
}
