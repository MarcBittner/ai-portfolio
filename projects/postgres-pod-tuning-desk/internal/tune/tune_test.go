package tune

import (
	"strings"
	"testing"
)

func find(r Report, name string) *Finding {
	for i := range r.Findings {
		if r.Findings[i].Setting == name {
			return &r.Findings[i]
		}
	}
	return nil
}

func report(t *testing.T, name string) Report {
	t.Helper()
	for _, in := range Fleet() {
		if in.Name == name {
			r, err := Analyze(in)
			if err != nil {
				t.Fatal(err)
			}
			return r
		}
	}
	t.Fatal("no instance " + name)
	return Report{}
}

func TestOverCommittedPodIsBroughtUnderItsLimit(t *testing.T) {
	r := report(t, "orders-primary-0")
	if r.MemoryNowMB <= r.MemoryLimitMB {
		t.Fatalf("now %d, limit %d", r.MemoryNowMB, r.MemoryLimitMB)
	}
	f := find(r, "work_mem")
	if f == nil || f.Severity != "high" || f.Restart {
		t.Fatalf("work_mem finding: %+v", f)
	}
	if r.MemoryAfterMB > r.MemoryLimitMB {
		t.Fatalf("after %d, limit %d", r.MemoryAfterMB, r.MemoryLimitMB)
	}
}

func TestDefaultsOnALargePod(t *testing.T) {
	r := report(t, "telemetry-ingest-0")
	if f := find(r, "shared_buffers"); f == nil || f.Proposed != "8GB" || !f.Restart {
		t.Fatalf("shared_buffers: %+v", f)
	}
	if f := find(r, "max_wal_size"); f == nil || r.Proposed.MaxWALSizeMB < 16384 {
		t.Fatalf("max_wal_size: %+v", f)
	}
	if !strings.Contains(strings.Join(r.SQL, "\n"), "ALTER SYSTEM SET shared_buffers = '8GB';") || !r.RestartNeeded {
		t.Fatalf("sql: %v", r.SQL)
	}
}

func TestAWellSetInstanceGetsNothing(t *testing.T) {
	if r := report(t, "catalog-primary-0"); len(r.Findings) != 0 || len(r.SQL) != 0 {
		t.Fatalf("%+v", r.Findings)
	}
}

func TestWrongValueNamesTheField(t *testing.T) {
	in := Fleet()[0]
	in.Settings.WorkMemMB = -1
	if _, err := Analyze(in); err == nil || !strings.HasPrefix(err.Error(), "work_mem:") {
		t.Fatalf("got %v", err)
	}
}

func TestParsePgSettingsUnits(t *testing.T) {
	s := Settings{MaxConnections: 7}
	got, err := Parse("name|setting|unit\nshared_buffers|16384|8kB\nwork_mem|4096|kB\ncheckpoint_timeout,15,min\nrandom_page_cost|4|\n(4 rows)", &s)
	if err != nil || len(got) != 4 {
		t.Fatal(got, err)
	}
	if s.SharedBuffersMB != 128 || s.WorkMemMB != 4 || s.CheckpointTimeoutS != 900 || s.RandomPageCost != 4 || s.MaxConnections != 7 {
		t.Fatalf("%+v", s)
	}
	if _, err := Parse("hello", &s); err == nil {
		t.Fatal("accepted nothing")
	}
}
