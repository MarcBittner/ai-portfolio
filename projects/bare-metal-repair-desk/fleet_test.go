package main

import (
	"errors"
	"net/http/httptest"
	"regexp"
	"strings"
	"testing"
)

func TestRentedServerIsNotRebootedWithoutApproval(t *testing.T) {
	f := NewFleet()
	if _, _, err := f.Run("sao-r2-07"); !errors.Is(err, errRefused) {
		t.Fatalf("got %v", err)
	}
	if err := f.Approve("sao-r2-07"); err != nil {
		t.Fatal(err)
	}
	if _, _, err := f.Run("sao-r2-07"); err != nil || f.Faults["sao-r2-07"].State != "fixed" {
		t.Fatalf("not fixed: %v", err)
	}
}

func TestSharedRackFaultStopsAutomation(t *testing.T) {
	f := NewFleet()
	for _, id := range []string{"fra-r3-02", "fra-r3-04", "fra-r3-07"} {
		if v := f.Decide(f.Faults[id]).Verdict; v != "hold" {
			t.Errorf("%s: %s", id, v)
		}
		if err := f.Approve(id); err == nil {
			t.Errorf("%s: approval must not lift a hold", id)
		}
	}
	if err := f.PageNetwork("fra-r3"); err != nil {
		t.Fatal(err)
	}
	if err := f.PageNetwork("fra-r3"); !errors.Is(err, errRefused) {
		t.Fatal("paged twice")
	}
}

func TestBatchRunFixesSafeOnesAndEscalatesTheFailedCheck(t *testing.T) {
	f := NewFleet()
	ran, _, err := f.Run("")
	if err != nil || len(ran) == 0 {
		t.Fatal("nothing ran", err)
	}
	if f.Faults["dal-r3-01"].State != "escalated" {
		t.Error("the failed check did not escalate")
	}
	for _, id := range ran {
		want := "fixed"
		if id == "dal-r3-01" {
			want = "escalated"
		}
		if got := f.Faults[id].State; got != want {
			t.Errorf("%s: %s want %s", id, got, want)
		}
	}
	for _, id := range []string{"sao-r2-07", "fra-r3-02", "tyo-r2-03"} {
		if f.Faults[id].State != "open" {
			t.Errorf("%s was touched", id)
		}
	}
}

func TestSiteConcurrencyLimit(t *testing.T) {
	f := NewFleet()
	ran, queued, _ := f.Run("")
	per := map[string]int{}
	for _, id := range ran {
		per[f.Servers[id].Site]++
	}
	for s, n := range per {
		if n > maxRepairsAtSite {
			t.Errorf("%s ran %d", s, n)
		}
	}
	if len(queued) != 1 || queued[0] != "dal-r2-06" {
		t.Errorf("queued %v", queued)
	}
}

func TestAlertRulesUseExportedMetrics(t *testing.T) {
	rules, _ := files.ReadFile("deploy/alerts.yml")
	metrics := NewFleet().Metrics()
	for _, name := range regexp.MustCompile(`fleet_[a-z_]+`).FindAllString(string(rules), -1) {
		if !strings.Contains(metrics, "# TYPE "+name+" ") {
			t.Errorf("%s is not exported", name)
		}
	}
}

func TestEveryFaultHasARunbook(t *testing.T) {
	for _, k := range kinds {
		if _, err := files.ReadFile("runbooks/" + k.Runbook + ".md"); err != nil {
			t.Error(err)
		}
	}
}

func TestHTTP(t *testing.T) {
	h := (&app{fleet: NewFleet()}).routes()
	for _, c := range []struct {
		method, path string
		code         int
	}{
		{"GET", "/", 200}, {"GET", "/health", 200}, {"GET", "/metrics", 200}, {"GET", "/alerts.yml", 200},
		{"GET", "/runbooks/disk-failing", 200}, {"GET", "/runbooks/nope", 404}, {"GET", "/api/state", 200},
		{"POST", "/api/run?server=fra-r3-02", 409}, {"GET", "/api/review?server=fra-r3-02", 200}, {"POST", "/api/reset", 200},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, nil))
		if w.Code != c.code {
			t.Errorf("%s %s: %d", c.method, c.path, w.Code)
		}
	}
}
