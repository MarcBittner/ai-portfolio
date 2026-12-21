package cp

import (
	"errors"
	"testing"
)

func TestCreateIdempotent(t *testing.T) {
	p := New()
	c, replay, err := p.CreateCluster("k1", "vector-eu", "eu-west-1", "small")
	if err != nil || replay || c.Status != "provisioning" {
		t.Fatalf("first create: %+v %v %v", c, replay, err)
	}
	c2, replay, err := p.CreateCluster("k1", "vector-eu", "eu-west-1", "small")
	if err != nil || !replay || c2.ID != c.ID || len(p.Clusters()) != 3 {
		t.Fatalf("replay should return the same cluster: %+v %v %v", c2, replay, err)
	}
	if _, _, err = p.CreateCluster("k1", "other-name", "eu-west-1", "small"); !errors.Is(err, ErrConflict) {
		t.Fatalf("same key, new body must conflict: %v", err)
	}
}

func TestCreateValidation(t *testing.T) {
	p := New()
	for _, c := range [][4]string{{"", "abc", "us-east-1", "small"}, {"k", "A", "us-east-1", "small"}, {"k", "abc", "mars-1", "small"}, {"k", "abc", "us-east-1", "huge"}} {
		if _, _, err := p.CreateCluster(c[0], c[1], c[2], c[3]); !errors.Is(err, ErrInvalid) {
			t.Fatalf("%v should be invalid, got %v", c, err)
		}
	}
	if _, _, err := p.CreateCluster("k", "serving-prod", "us-east-1", "small"); !errors.Is(err, ErrConflict) {
		t.Fatalf("duplicate name: %v", err)
	}
}

func TestResizeNeedsRunning(t *testing.T) {
	p := New()
	c, _, _ := p.CreateCluster("k", "newone", "us-east-1", "small")
	if _, err := p.Resize(c.ID, "large"); !errors.Is(err, ErrRefused) {
		t.Fatalf("provisioning cluster must refuse resize: %v", err)
	}
	p.Advance()
	r, err := p.Resize(c.ID, "large")
	if err != nil || r.Nodes != 6 || r.Revision != 2 {
		t.Fatalf("resize: %+v %v", r, err)
	}
}

func TestProdGate(t *testing.T) {
	p := New()
	m := p.Promo
	if _, err := m.Promote("prod", "f-2"); !errors.Is(err, ErrRefused) {
		t.Fatal("prod must refuse freight not in preprod")
	}
	if _, err := m.Promote("preprod", "f-2"); err != nil {
		t.Fatal(err)
	}
	if v, _ := m.Check("prod", "f-2"); v.Allowed {
		t.Fatalf("no soak yet: %+v", v)
	}
	p.Advance()
	p.Advance()
	if _, err := m.Promote("prod", "f-2"); err != nil {
		t.Fatalf("soaked clean freight must pass: %v", err)
	}
}

func TestBadFreightBlockedThenRollback(t *testing.T) {
	p := New()
	m := p.Promo
	m.Promote("preprod", "f-3")
	p.Advance()
	p.Advance()
	v, err := m.Promote("prod", "f-3")
	if !errors.Is(err, ErrRefused) || v.Allowed {
		t.Fatalf("4.2%% errors must be blocked: %+v %v", v, err)
	}
	st, err := m.Rollback("preprod")
	if err != nil || st.Current != "f-1" {
		t.Fatalf("rollback: %+v %v", st, err)
	}
	if _, err := m.Rollback("preprod"); !errors.Is(err, ErrRefused) {
		t.Fatal("rollback past first freight must refuse")
	}
}

func TestBillingDedupeAndReconcile(t *testing.T) {
	p := New()
	p.Advance()
	p.Advance()
	before := p.Bill.Invoice()
	if before.Counts.Accepted != 8 || !before.Reconciled {
		t.Fatalf("2 clusters x 2 metrics x 2 hours = 8: %+v", before.Counts)
	}
	d := p.Bill.Replay()
	if d.Duplicates != 4 || d.Accepted != 0 {
		t.Fatalf("replay of last hour must be all duplicates: %+v", d)
	}
	o := p.Bill.InjectOrphan()
	if o.Rejected != 1 {
		t.Fatalf("orphan event must be rejected: %+v", o)
	}
	after := p.Bill.Invoice()
	if after.TotalMicros != before.TotalMicros || !after.Reconciled {
		t.Fatalf("duplicates and orphans must not change the invoice: %d vs %d", after.TotalMicros, before.TotalMicros)
	}
}

func TestInvoiceAmount(t *testing.T) {
	p := New()
	p.Advance()
	// c-1: 6 nodes, c-2: 3 nodes, one hour: compute 9 x 400000, storage 900 x 200
	want := int64(9*400000 + 900*200)
	if got := p.Bill.Invoice().TotalMicros; got != want {
		t.Fatalf("total %d, want %d", got, want)
	}
}

func TestNewClusterBilledOnlyOnceRunning(t *testing.T) {
	p := New()
	p.CreateCluster("k", "newone", "us-east-1", "medium")
	p.Advance()
	for _, l := range p.Bill.Invoice().Lines {
		if l.Cluster == "newone" {
			t.Fatal("a provisioning cluster must not be metered")
		}
	}
	p.Advance()
	found := false
	for _, l := range p.Bill.Invoice().Lines {
		found = found || l.Cluster == "newone"
	}
	if !found {
		t.Fatal("running cluster must be metered")
	}
}

func TestMalformedEvents(t *testing.T) {
	p := New()
	d := p.Bill.Ingest([]Meter{{EventID: "", ClusterID: "c-1", Metric: MetricCompute, Qty: 1}, {EventID: "x", ClusterID: "c-1", Metric: "bogus", Qty: 1}, {EventID: "y", ClusterID: "c-1", Metric: MetricCompute, Qty: -3}})
	if d.Rejected != 3 {
		t.Fatalf("%+v", d)
	}
}
