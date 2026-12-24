package recovery

import (
	"bytes"
	"reflect"
	"strings"
	"testing"
	"time"
)

func files(invoices, log, export string) Op {
	s := rules
	return Op{Type: "files", Invoices: "invoice_id,merchant,currency,status,billed_minor\n" + invoices, Log: log,
		Export:        "charge_id,created_at,idempotency_key,invoice_id,amount_minor,currency,status,refunded_minor\n" + export,
		ExportThrough: "2026-12-01T03:00:00Z", Settings: &s}
}

func request(ts, version, id, invoice, key string) string {
	return `{"ts":"2026-12-01T` + ts + `Z","event":"charge.request","version":"` + version + `","call_id":"` + id +
		`","invoice_id":"` + invoice + `","idempotency_key":"` + key + `","amount_minor":10000,"currency":"USD"}` + "\n"
}

// The worker can die between any two lines of the journal, so every shorter journal must lead to the
// same money and the same books. G1 has a partial refund, which is the write that is easy to add twice.
func TestAnyLostEndOfTheJournalLeadsToTheSameMoneyAndBooks(t *testing.T) {
	op := own()
	op.Invoices += "G1,Billed too much,USD,paid,6000\n"
	op.Export += "c5,2026-12-01T02:20:01Z,,G1,10000,USD,succeeded\n"
	ops := approveAndRun(t, []Op{op}, 0)
	whole := replay(t, ops...)
	journal := bytes.SplitAfter(whole.journal, []byte("\n"))
	for keep := 1; keep < len(journal); keep++ {
		d := replay(t, ops...)
		d.journal = bytes.Join(journal[:keep], nil)
		d.execute(d.last, 0)
		if !reflect.DeepEqual(d.processor.Export(), whole.processor.Export()) {
			t.Errorf("%d lines kept: the processor moved money again", keep)
		}
		if !reflect.DeepEqual(d.known, whole.known) || !reflect.DeepEqual(d.invoices, whole.invoices) {
			t.Errorf("%d lines kept: books differ\n%+v\n%+v", keep, d.known, whole.known)
		}
	}
}

type watchedBooks struct {
	journal *[]byte
	early   *bool
}

func (w watchedBooks) Record(Step, Result, time.Time) {
	*w.early = !bytes.Contains(*w.journal, []byte(`"done"`))
}

// A step marked done is skipped by the next worker. So the ledger has to be written before that mark.
func TestTheLedgerIsWrittenBeforeTheStepIsMarkedDone(t *testing.T) {
	var journal []byte
	early := false
	step := Step{ID: "mark_paid:A", Action: MarkPaid, Invoice: "A"}
	Execute("p", []Step{step}, &journal, NewProcessor(nil, nil), watchedBooks{&journal, &early}, at("08:30"), 0)
	if !early || !bytes.Contains(journal, []byte(`"done"`)) {
		t.Fatalf("early %v, journal %s", early, journal)
	}
}

func TestKeysThatDoNotShowTheInvoiceAreJudgedByTheRetries(t *testing.T) {
	d := replay(t, files("A,A,USD,open,10000\nB,B,USD,open,10000\n",
		request("02:30:00", "1", "1", "A", "9f1c")+request("02:30:20", "1", "2", "A", "9f1c")+request("02:31:00", "1", "3", "B", "77ab"),
		"c1,2026-12-01T02:30:01Z,9f1c,A,10000,USD,succeeded,0\nc2,2026-12-01T02:31:01Z,77ab,B,10000,USD,succeeded,0\n"))
	v := ReadKeys(d.files.Calls)[0]
	if v.Kind != "same" {
		t.Fatalf("the one retry repeated its key, got %+v", v)
	}
	if o := d.Rerun(v); o.Again != 0 {
		t.Fatalf("both keys are known to the processor: %+v", o)
	}
	fresh := ReadKeys(append(d.files.Calls, Call{ID: "4", At: at("02:32"), Version: "1", Invoice: "B", Key: "other"}))[0]
	if fresh.Kind != "changes" {
		t.Fatalf("%+v", fresh)
	}
	if once := ReadKeys(d.files.Calls[2:])[0]; once.Kind != "unproven" {
		t.Fatalf("one call without a retry proves nothing: %+v", once)
	}
}

func TestARerunIsJudgedEvenWithoutAWorkerLog(t *testing.T) {
	d := replay(t, files("A,A,USD,open,10000\n", "", "c1,2026-12-01T02:30:01Z,k,A,10000,USD,succeeded,0\n"))
	v := d.View(Query{})
	if !strings.Contains(v.Verdict, "it would charge 1 merchant a second time") {
		t.Fatal(v.Verdict)
	}
	if v.Versions == nil {
		t.Fatal("the page reads versions as a list, and nil is sent as null")
	}
}

func TestAPendingChargeIsTakenAsGoneThroughAndEnds(t *testing.T) {
	ops := []Op{files("A,A,USD,open,10000\n", request("02:30:00", "1", "1", "A", "k:A:1"), "c1,2026-12-01T02:30:01Z,k:A:1,A,10000,USD,pending,0\n")}
	d := replay(t, ops...)
	if d.Phase() != "waiting" {
		t.Fatal(d.Phase())
	}
	if o := d.Rerun(VersionKeys{Version: "2"}); o.Again != 1 {
		t.Fatalf("%+v", o)
	}
	if d = replay(t, append(ops, Op{Type: "export"})...); d.decisions["A"].Action != MarkPaid {
		t.Fatalf("%+v", d.decisions["A"])
	}
}

func TestTheUpdateSaysTwiceOnlyWhenARerunWouldDoIt(t *testing.T) {
	d := replay(t, files("A,A,USD,open,10000\n", "", ""))
	if v := d.View(Query{}); strings.Contains(v.Update, "twice") {
		t.Fatal(v.Update)
	}
	d = replay(t, own())
	if v := d.View(Query{}); !strings.Contains(v.Update, "would charge 4 merchants twice") {
		t.Fatal(v.Update)
	}
}

func TestAFormatThatVariesIsNotCalledAProvenNewKey(t *testing.T) {
	d := replay(t, files("A,A,USD,open,10000\nB,B,USD,open,10000\n",
		request("02:30:00", "1", "1", "A", "core:A")+request("02:30:20", "1", "2", "A", "core:A")+request("02:31:00", "1", "3", "B", "growth:B"), ""))
	if v := ReadKeys(d.files.Calls)[0]; v.Kind != "varies" || v.next("A") != "" {
		t.Fatalf("%+v", v)
	}
}

func TestAKeyFormatNoRetryHasProvenIsNotTrusted(t *testing.T) {
	d := replay(t, files("A,A,USD,open,10000\n", request("02:30:00", "1", "1", "A", "k:A:1"),
		"c1,2026-12-01T02:30:01Z,k:A:1,A,10000,USD,succeeded,0\n"))
	v := d.View(Query{})
	if !strings.Contains(v.Verdict, "it would charge 1 merchant a second time") || !strings.Contains(v.Why, "assumes it does not") {
		t.Fatal(v.Verdict, v.Why)
	}
}

func TestAKeyIsNotTrustedInItsLastHalfHour(t *testing.T) {
	e := Evidence{Invoice: Invoice{ID: "A", Currency: "USD", Status: "open"}, Due: 10000, ExportThrough: at("03:00"),
		Calls: []Call{{ID: "1", At: at("03:05"), Invoice: "A", Key: "k", Amount: 10000, Currency: "USD", Outcome: "unknown"}}}
	for left, want := range map[time.Duration]string{31 * time.Minute: RetrySameKey, 30 * time.Minute: Wait, 29 * time.Minute: Wait} {
		s := rules
		s.Now = at("03:05").Add(s.KeyLife() - left)
		if got := Classify(e, s).Action; got != want {
			t.Errorf("%s left: got %s, want %s", left, got, want)
		}
	}
}
