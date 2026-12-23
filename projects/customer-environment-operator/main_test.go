package main

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func TestSampleClusterStartsReady(t *testing.T) {
	for _, e := range NewCluster().Envs {
		if e.Status != "Ready" {
			t.Fatalf("%s is %s", e.Name, e.Status)
		}
	}
}

func TestCreateBuildsEveryPartInOrder(t *testing.T) {
	c := NewCluster()
	if err := c.Apply("acme", "small"); err != nil {
		t.Fatal(err)
	}
	c.Pass()
	e := c.find("acme")
	if !e.Have["namespace"] || e.Have["network policy"] {
		t.Fatal("one pass must create only the namespace")
	}
	c.Settle()
	if e.Status != "Ready" || len(e.Pods) != 2 {
		t.Fatalf("status %s pods %d", e.Status, len(e.Pods))
	}
}

func TestRemoveSnapshotsBeforeDroppingTheDatabase(t *testing.T) {
	c := NewCluster()
	if err := c.Remove("harbor-clinics"); err != nil {
		t.Fatal(err)
	}
	e := c.find("harbor-clinics")
	for e.Have["database"] {
		c.Pass()
		if !e.Have["database"] && !e.Snapshot {
			t.Fatal("database dropped without a snapshot")
		}
	}
	c.Settle()
	if c.find("harbor-clinics") != nil {
		t.Fatal("environment still listed")
	}
}

func TestLostNodeLeavesPodsPendingThenRecovers(t *testing.T) {
	c := NewCluster()
	for _, n := range []string{"node-a", "node-b"} {
		if err := c.FailNode(n); err != nil {
			t.Fatal(err)
		}
	}
	c.Settle()
	c.usage()
	pending := 0
	for _, e := range c.Envs {
		if e.Status == "Pending pods" {
			pending++
		}
	}
	for _, n := range c.Nodes {
		if n.Used > n.CPU || (!n.Ready && n.Used != 0) {
			t.Fatalf("%s overbooked: %d", n.Name, n.Used)
		}
	}
	if pending == 0 {
		t.Fatal("one node cannot hold everything")
	}
	_ = c.FailNode("node-a")
	_ = c.FailNode("node-b")
	c.Settle()
	for _, e := range c.Envs {
		if e.Status != "Ready" {
			t.Fatalf("%s is %s after recovery", e.Name, e.Status)
		}
	}
}

func TestDriftIsPutBack(t *testing.T) {
	c := NewCluster()
	if err := c.Drift("bluefin-logistics"); err != nil {
		t.Fatal(err)
	}
	c.Settle()
	if !c.find("bluefin-logistics").Have["network policy"] {
		t.Fatal("policy not restored")
	}
}

func TestResizeReplacesPods(t *testing.T) {
	c := NewCluster()
	_ = c.Apply("harbor-clinics", "medium")
	c.Settle()
	e := c.find("harbor-clinics")
	if e.Status != "Ready" || len(e.Pods) != 3 || e.Pods[0].CPU != 2 {
		t.Fatalf("%s %+v", e.Status, e.Pods)
	}
}

func TestBadNameRefused(t *testing.T) {
	if NewCluster().Apply("Bad Name", "small") == nil {
		t.Fatal("accepted")
	}
}

func TestStagedChangesStallLess(t *testing.T) {
	for _, ch := range changes {
		p, err := PlanChange(ch.ID, 40)
		if err != nil {
			t.Fatal(err)
		}
		if p.Safe.StalledSeconds >= p.Direct.StalledSeconds {
			t.Fatalf("%s: staged stalls %v, direct %v", ch.ID, p.Safe.StalledSeconds, p.Direct.StalledSeconds)
		}
	}
}

func TestRewriteDoesNotFitOnDisk(t *testing.T) {
	p, _ := PlanChange("widen-id", 0)
	if p.Direct.Fits || !p.Safe.Fits {
		t.Fatalf("direct fits %v, staged fits %v", p.Direct.Fits, p.Safe.Fits)
	}
}

func TestPipelineCriticalPath(t *testing.T) {
	before, _ := RunPipeline(Options{Shards: 1, RunsPerDay: 40})
	after, err := RunPipeline(Options{CacheDeps: true, Layers: true, Parallel: true, Shards: 4, Spot: true, RunsPerDay: 40})
	if err != nil {
		t.Fatal(err)
	}
	if before.WallMinutes != 46 {
		t.Fatalf("before %v", before.WallMinutes)
	}
	// 0.8 install, 18/4+1.5 tests, 4 deploy, 3 smoke
	if after.WallMinutes < 13.79 || after.WallMinutes > 13.81 {
		t.Fatalf("after %v", after.WallMinutes)
	}
	if after.MonthlyDollars >= before.MonthlyDollars {
		t.Fatal("not cheaper")
	}
}

func TestHTTP(t *testing.T) {
	h := routes()
	for _, tc := range []struct {
		method, url, body string
		code              int
	}{
		{"GET", "/health", "", 200},
		{"GET", "/", "", 200},
		{"POST", "/api/cluster/apply", `{"name":"X","size":"small"}`, 422},
		{"POST", "/api/cluster/settle", `{}`, 200},
		{"GET", "/api/manifests?name=harbor-clinics", "", 200},
		{"GET", "/api/database/plan?change=add-index&longQuery=NaN", "", 422},
		{"POST", "/api/pipeline", `{"shards":0,"runsPerDay":5}`, 422},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(tc.method, tc.url, strings.NewReader(tc.body)))
		if w.Code != tc.code {
			t.Errorf("%s %s: %d want %d", tc.method, tc.url, w.Code, tc.code)
		}
	}
}
