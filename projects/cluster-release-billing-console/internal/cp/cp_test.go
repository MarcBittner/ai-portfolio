package cp

import (
	"fmt"
	"sync"
	"testing"
)

func ev(id, cl, tenant, metric string, q int64, period string) Event {
	return Event{ID: id, Cluster: cl, Tenant: tenant, Metric: metric, Qty: q, Period: period}
}

func TestRetryStormRecordsOnce(t *testing.T) {
	w := NewWorld()
	var wg sync.WaitGroup
	for i := 0; i < 200; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			w.Ingest(ev("evt-1", "cl-001", "acme-research", "ingest_gb", 5, OpenPeriod))
		}()
	}
	wg.Wait()
	st := w.Stats()
	if st.Recorded != 1 || st.Dupes != 199 {
		t.Fatalf("recorded %d dupes %d", st.Recorded, st.Dupes)
	}
}

func TestSameIDDifferentNumbersRefused(t *testing.T) {
	w := NewWorld()
	w.Ingest(ev("e", "cl-001", "acme-research", "ingest_gb", 5, OpenPeriod))
	if v := w.Ingest(ev("e", "cl-001", "acme-research", "ingest_gb", 9, OpenPeriod)); v.Status != "rejected" {
		t.Fatal(v)
	}
}

func TestEventForAnotherTenantsClusterRefused(t *testing.T) {
	w := NewWorld()
	if v := w.Ingest(ev("e", "cl-003", "acme-research", "ingest_gb", 1, OpenPeriod)); v.Status != "rejected" {
		t.Fatal(v)
	}
}

func TestOutageThenRetryDeliversOnceAndReconciles(t *testing.T) {
	w := NewWorld()
	for i := 0; i < 5; i++ {
		w.Ingest(ev(fmt.Sprint("e", i), "cl-001", "acme-research", "queries_1k", 10, OpenPeriod))
	}
	w.SetProviderDown(true)
	if _, err := w.Flush(); err == nil {
		t.Fatal("flush should fail during outage")
	}
	if inv := w.Invoice(); inv.Ok {
		t.Fatal("must not reconcile with undelivered events")
	}
	w.SetProviderDown(false)
	n, err := w.Flush()
	if err != nil || n != 5 {
		t.Fatal(n, err)
	}
	if n, _ := w.Flush(); n != 0 {
		t.Fatal("second flush resent", n)
	}
	inv := w.Invoice()
	if !inv.Ok || inv.Totals["acme-research"] != 50*1500 {
		t.Fatalf("%+v", inv)
	}
}

func TestLateEventBilledAsAdjustment(t *testing.T) {
	w := NewWorld()
	if v := w.Ingest(ev("old", "cl-001", "acme-research", "ingest_gb", 2, "2026-11")); v.Status != "late" {
		t.Fatal(v)
	}
	inv := w.Invoice()
	if len(inv.Lines) != 1 || inv.Lines[0].Qty != 0 || inv.Lines[0].Late != 2 || inv.Lines[0].Micros != 2*20000 {
		t.Fatalf("%+v", inv.Lines)
	}
}

func TestProdNeedsPassingPreProd(t *testing.T) {
	w := NewWorld()
	if err := w.Promote("fr-100", "prod"); err == nil {
		t.Fatal("fr-100 never ran in pre-prod")
	}
	if err := w.Promote("fr-101", "pre-prod"); err != nil {
		t.Fatal(err)
	}
	if err := w.Promote("fr-101", "prod"); err == nil {
		t.Fatal("failed checks must block prod")
	}
	if err := w.Promote("fr-100", "pre-prod"); err != nil {
		t.Fatal(err)
	}
	if err := w.Promote("fr-100", "prod"); err != nil {
		t.Fatal(err)
	}
	if w.stage("prod").Current != "fr-100" {
		t.Fatal("prod not on fr-100")
	}
	for _, c := range w.Clusters {
		if c.Env == "prod" && c.Freight != "fr-100" {
			t.Fatalf("%s runs %s", c.Name, c.Freight)
		}
	}
}

func TestRollback(t *testing.T) {
	w := NewWorld()
	w.Promote("fr-100", "pre-prod")
	w.Promote("fr-100", "prod")
	if err := w.Rollback("prod"); err != nil || w.stage("prod").Current != "fr-099" {
		t.Fatal(err)
	}
	if err := w.Rollback("prod"); err == nil {
		t.Fatal("second rollback has nothing to go back to")
	}
}

func TestCreateValidationAndReconcile(t *testing.T) {
	w := NewWorld()
	bad := []struct{ n, cloud, region, size string }{
		{"X", "aws", "us-east-1", "small"},
		{"ok-name", "aws", "europe-west4", "small"},
		{"ok-name", "aws", "us-east-1", "huge"},
		{"acme-search", "aws", "us-east-1", "small"},
	}
	for _, b := range bad {
		if _, err := w.Create("acme-research", b.n, b.cloud, b.region, b.size, "pre-prod"); err == nil {
			t.Fatalf("accepted %+v", b)
		}
	}
	c, err := w.Create("acme-research", "new-one", "aws", "eu-west-1", "small", "pre-prod")
	if err != nil || c.State != "provisioning" {
		t.Fatal(err)
	}
	if _, err := w.Create("acme-research", "third", "aws", "eu-west-1", "small", "pre-prod"); err != nil {
		t.Fatal(err)
	}
	if _, err := w.Create("acme-research", "fourth", "aws", "eu-west-1", "small", "pre-prod"); err == nil {
		t.Fatal("quota not enforced")
	}
	w.Advance()
	w.Advance()
	if c.State != "ready" {
		t.Fatal(c.State)
	}
}
