package promo

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"
)

func start(t *testing.T) (*Controller, context.Context) {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx, cancel := context.WithCancel(context.Background())
	s, err := Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	c := NewController(s)
	c.Rollout, c.Resync = 20*time.Millisecond, 10*time.Millisecond
	done := make(chan struct{})
	go func() { c.Run(ctx, 4); close(done) }()
	t.Cleanup(func() { cancel(); <-done })
	return c, ctx
}

func waitFor(t *testing.T, what string, ok func() bool) {
	t.Helper()
	for end := time.Now().Add(20 * time.Second); time.Now().Before(end); time.Sleep(10 * time.Millisecond) {
		if ok() {
			return
		}
	}
	t.Fatal("timed out waiting for " + what)
}

func (c *Controller) status(ctx context.Context, id int64) string {
	p, _, _ := c.Store.Promotion(ctx, id)
	return p.Status
}

func TestBadReleaseStopsInTheEUAndRollsBack(t *testing.T) {
	c, ctx := start(t)
	for _, stage := range []string{"dev", "staging"} {
		id, err := c.Request(ctx, "v2.4.0", stage, "release-engineer")
		if err != nil {
			t.Fatal(err)
		}
		waitFor(t, stage, func() bool { return c.status(ctx, id) == StatusComplete })
	}
	id, err := c.Request(ctx, "v2.4.0", "prod", "release-engineer")
	if err != nil {
		t.Fatal(err)
	}
	if err := c.Approve(ctx, id, "on-call-lead"); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "halt", func() bool { return c.status(ctx, id) == StatusHalted })
	fleet, _ := c.Store.Fleet(ctx)
	for _, cl := range fleet {
		if cl.Name == "prod-euw1-b" && cl.Desired != BaseVersion {
			t.Fatalf("the halted wave still changed %s to %s", cl.Name, cl.Desired)
		}
	}
	if err := c.Rollback(ctx, id, "on-call-lead"); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "rollback", func() bool {
		fleet, _ := c.Store.Fleet(ctx)
		for _, cl := range fleet {
			if cl.Stage == "prod" && (cl.Live != BaseVersion || cl.Phase != PhaseHealthy) {
				return false
			}
		}
		return true
	})
}

func TestHandEditIsRevertedAndRecorded(t *testing.T) {
	c, ctx := start(t)
	if err := c.HandEdit(ctx, "prod-use1-a", "on-call-lead"); err != nil {
		t.Fatal(err)
	}
	waitFor(t, "self heal", func() bool {
		cl, _, _ := c.Store.Cluster(ctx, "prod-use1-a")
		return cl.Live == BaseVersion && cl.Phase == PhaseHealthy
	})
	audit, _ := c.Store.Audit(ctx)
	seen := false
	for _, e := range audit {
		seen = seen || e.Action == "drift.detected"
	}
	if !seen || VerifyChain(audit) != 0 {
		t.Fatalf("drift recorded=%v chain=%d", seen, VerifyChain(audit))
	}
}

func TestAPIRefusalsAndEvidence(t *testing.T) {
	c, _ := start(t)
	h := Handler(c)
	do := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	if w := do("POST", "/api/promotions", `{"actor":"release-engineer","version":"v2.4.1","stage":"prod"}`); w.Code != http.StatusConflict {
		t.Fatalf("skip to prod: %d %s", w.Code, w.Body)
	}
	if w := do("POST", "/api/reset", `{"actor":"nobody"}`); w.Code != http.StatusBadRequest {
		t.Fatalf("unknown actor: %d", w.Code)
	}
	var ev struct {
		ChainIntact bool    `json:"chainIntact"`
		Entries     []Entry `json:"entries"`
	}
	if err := json.Unmarshal(do("GET", "/api/evidence/v2.4.1", "").Body.Bytes(), &ev); err != nil || !ev.ChainIntact || len(ev.Entries) != 1 {
		t.Fatalf("evidence: %v %+v", err, ev)
	}
	if w := do("GET", "/api/clusters/dev-usw2/manifest", ""); !strings.Contains(w.Body.String(), "targetRevision: "+BaseVersion) {
		t.Fatalf("manifest: %s", w.Body)
	}
}
