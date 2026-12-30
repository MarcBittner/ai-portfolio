package main

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
)

func apply(t *testing.T, s Spec, r Result) Spec {
	raw, _ := json.Marshal(s)
	m := map[string]any{}
	_ = json.Unmarshal(raw, &m)
	for _, f := range r.Findings {
		for k, v := range f.Patch {
			m[k] = v
		}
	}
	raw, _ = json.Marshal(m)
	if err := json.Unmarshal(raw, &s); err != nil {
		t.Fatal(err)
	}
	return s
}

func TestSampleIsHeldAndItsOwnFixesMakeItReady(t *testing.T) {
	r := Review(Sample)
	if r.Ready || len(r.Findings) != 6 || r.Expected <= r.Budget || r.Zones[0].State != "down" {
		t.Fatalf("sample should be held with six findings: %+v", r)
	}
	fixed := apply(t, Sample, r)
	after := Review(fixed)
	if !after.Ready || len(after.Findings) != 0 || after.Expected > after.Budget {
		t.Fatalf("fixes should clear every finding: %+v", after.Findings)
	}
	for _, z := range after.Zones {
		if z.State != "up" || z.Left < after.Need {
			t.Fatalf("losing zone %s should not take the service down: %+v", z.Zone, z)
		}
	}
}

func TestLosingAZoneCountsTheReplicasLeft(t *testing.T) {
	s := Sample
	s.Zones, s.Replicas, s.Database = 2, 4, "multi"
	z := Review(s).Zones[0]
	if z.Left != 2 || z.Need != 3 || z.State != "degraded" {
		t.Fatalf("want 2 of 3 needed, degraded: %+v", z)
	}
}

func TestFilesFollowTheForm(t *testing.T) {
	s := Sample
	s.Cloud, s.Database, s.Rollout, s.Access = "gcp", "multi", "canary", "storage.objects.get"
	all := ""
	for _, f := range Review(s).Files {
		all += f.Body
	}
	for _, want := range []string{`availability_type = "REGIONAL"`, `permissions = ["storage.objects.get"]`, "kind: Rollout", "> 14.4 * 0.001"} {
		if !strings.Contains(all, want) {
			t.Errorf("generated files lack %q", want)
		}
	}
}

func TestWrongInputNamesTheField(t *testing.T) {
	body := `{"name":"Bad Name","cloud":"aws","replicas":0,"zones":1,"peak":1,"per_replica":1,"database":"none","rollout":"all","slo":99.9,"access":"a\"b"}`
	w := httptest.NewRecorder()
	handler().ServeHTTP(w, httptest.NewRequest("POST", "/api/review", strings.NewReader(body)))
	var got struct{ Errors map[string]string }
	_ = json.Unmarshal(w.Body.Bytes(), &got)
	if w.Code != 422 || got.Errors["name"] == "" || got.Errors["replicas"] == "" || got.Errors["access"] == "" || len(got.Errors) != 3 {
		t.Fatalf("%d %v", w.Code, got.Errors)
	}
}
