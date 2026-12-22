package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"regexp"
	"slices"
	"strings"
	"testing"
)

func spec() Spec {
	return Spec{"payments-prod", "production", "gcp", "europe-west1", "medium", 3, 200, 14, []string{"10.20.0.0/16"}}
}

func ready(t *testing.T, s Spec) *Service {
	t.Helper()
	w := &world{keys: map[string]replay{}}
	svc := w.add(s)
	svc.Settle()
	if svc.Condition != "Ready" {
		t.Fatalf("condition %s, events %+v", svc.Condition, svc.Events)
	}
	return svc
}

func TestValidateReportsEveryBrokenRule(t *testing.T) {
	if v := Validate(spec()); len(v) != 0 {
		t.Fatalf("good spec refused: %v", v)
	}
	s := spec()
	s.Replicas, s.BackupRetentionDays, s.Region, s.AllowedCIDRs = 1, 3, "us-east-1", []string{"0.0.0.0/0"}
	var fields []string
	for _, v := range Validate(s) {
		fields = append(fields, v.Field)
	}
	slices.Sort(fields)
	want := []string{"allowed_cidrs", "backup_retention_days", "region", "replicas"}
	if !slices.Equal(fields, want) {
		t.Fatalf("got %v want %v", fields, want)
	}
}

func TestProvisionSpreadsNodesAcrossZones(t *testing.T) {
	svc := ready(t, spec())
	zones := map[string]bool{}
	for _, n := range svc.Observed.Nodes {
		zones[n.Zone] = true
	}
	if len(zones) != 3 || svc.primary() == nil || svc.Endpoint == "" {
		t.Fatalf("nodes %+v", svc.Observed.Nodes)
	}
}

func TestFailoverPromotesTheStandbyThatHasEveryAcknowledgedWrite(t *testing.T) {
	svc := ready(t, spec())
	svc.Reconcile()
	if _, err := svc.Fault("kill_primary"); err != nil {
		t.Fatal(err)
	}
	acked, old := svc.Acked, svc.primary().Name
	best := svc.mostCaughtUp().Name
	svc.Reconcile()
	p := svc.primary()
	if p.Name != best || p.Name == old || p.GTID != acked || svc.Lost != 0 {
		t.Fatalf("primary %+v acked %d lost %d", p, acked, svc.Lost)
	}
	svc.Settle()
	if svc.Condition != "Ready" || len(svc.Observed.Nodes) != 3 {
		t.Fatalf("not repaired: %s %d", svc.Condition, len(svc.Observed.Nodes))
	}
}

func TestDriftIsPutBack(t *testing.T) {
	svc := ready(t, spec())
	if _, err := svc.Fault("edit_backup"); err != nil {
		t.Fatal(err)
	}
	svc.Settle()
	if svc.Observed.BackupRetentionDays != 14 || svc.Condition != "Ready" {
		t.Fatalf("%+v", svc.Observed)
	}
}

func TestNoCapacityChangesNothing(t *testing.T) {
	svc := ready(t, spec())
	svc.Fault("no_capacity")
	svc.Spec.Replicas = 5
	svc.Settle()
	if svc.Condition != "Blocked" || len(svc.Observed.Nodes) != 3 {
		t.Fatalf("%s %d", svc.Condition, len(svc.Observed.Nodes))
	}
	svc.Fault("restore_capacity")
	svc.Settle()
	if svc.Condition != "Ready" || len(svc.Observed.Nodes) != 5 {
		t.Fatalf("%s %d", svc.Condition, len(svc.Observed.Nodes))
	}
}

func TestResizeNeverHasTwoNodesOutAndMovesPrimaryFirst(t *testing.T) {
	svc := ready(t, spec())
	svc.Spec.Size = "large"
	switched := false
	for range 30 {
		e, done := svc.Reconcile()
		if done {
			break
		}
		switched = switched || strings.HasPrefix(e.Message, "planned switchover")
		out := 0
		for _, n := range svc.Observed.Nodes {
			if n.State != "ready" {
				out++
			}
		}
		if out > 1 || svc.primary().State != "ready" {
			t.Fatalf("after %q: %d nodes out", e.Message, out)
		}
	}
	if !switched || svc.Lost != 0 || slices.ContainsFunc(svc.Observed.Nodes, func(n *Node) bool { return n.Size != "large" }) {
		t.Fatalf("switched=%v nodes=%+v", switched, svc.Observed.Nodes)
	}
}

func TestDeleteTakesABackupThenRemovesEverything(t *testing.T) {
	svc := ready(t, spec())
	svc.Deleting = true
	events := svc.Settle()
	if !strings.HasPrefix(events[0].Message, "final backup") || svc.Condition != "Deleted" || len(svc.Observed.Nodes) != 0 {
		t.Fatalf("%s %+v", svc.Condition, events)
	}
}

// Every argument the generated Terraform passes must be a declared module variable, and the reverse.
func TestTerraformMatchesModuleVariables(t *testing.T) {
	declared := regexp.MustCompile(`variable "([a-z_]+)"`)
	for cloud, r := range regions {
		s := spec()
		s.Cloud, s.Region = cloud, r[0]
		var root struct {
			Module map[string]map[string]any `json:"module"`
		}
		if err := json.Unmarshal(Terraform(s), &root); err != nil {
			t.Fatal(err)
		}
		var passed, want []string
		for k := range root.Module["payments_prod"] {
			if k != "source" {
				passed = append(passed, k)
			}
		}
		src, err := os.ReadFile("terraform/modules/" + cloud + "/variables.tf")
		if err != nil {
			t.Fatal(err)
		}
		for _, m := range declared.FindAllStringSubmatch(string(src), -1) {
			want = append(want, m[1])
		}
		slices.Sort(passed)
		slices.Sort(want)
		if !slices.Equal(passed, want) {
			t.Fatalf("%s: passed %v, declared %v", cloud, passed, want)
		}
	}
}

func TestAPIRefusesAndIsIdempotent(t *testing.T) {
	h := Handler()
	post := func(body, key string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(http.MethodPost, "/v1/services", strings.NewReader(body))
		r.Header.Set("Idempotency-Key", key)
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	good, _ := json.Marshal(spec())
	if w := post(`{"name":"x"}`, ""); w.Code != 422 {
		t.Fatalf("bad spec: %d", w.Code)
	}
	first, again := post(string(good), "k1"), post(string(good), "k1")
	if first.Code != 201 || again.Code != 200 || first.Body.String() != again.Body.String() {
		t.Fatalf("%d %d", first.Code, again.Code)
	}
	other := spec()
	other.Name = "another-prod"
	changed, _ := json.Marshal(other)
	if w := post(string(changed), "k1"); w.Code != 409 {
		t.Fatalf("reused key: %d", w.Code)
	}
}
