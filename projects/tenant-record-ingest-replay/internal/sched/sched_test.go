package sched

import "testing"

func TestSharedQueueMissesPointOfCare(t *testing.T) {
	r := Run("shared", 4, Tenants)
	if r.Rows[0].Met || r.Rows[1].Met {
		t.Fatalf("backfill should break point-of-care targets: %+v", r.Rows)
	}
}

func TestFairShareMeetsEveryTarget(t *testing.T) {
	r := Run("fair", 4, Tenants)
	if r.Missed != 0 {
		t.Fatalf("fair share missed %d: %+v", r.Missed, r.Rows)
	}
}

func TestNoRecordLost(t *testing.T) {
	a, b := Run("shared", 4, Tenants), Run("fair", 4, Tenants)
	for i := range a.Rows {
		if a.Rows[i].Records != b.Rows[i].Records || a.Rows[i].Records == 0 {
			t.Fatalf("%s: %d vs %d", a.Rows[i].Name, a.Rows[i].Records, b.Rows[i].Records)
		}
	}
}
