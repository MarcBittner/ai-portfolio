package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

const plans = "../../infra/plans"

// observed builds the cluster an expected.json says it assumes.
func observed(shards, replicas int, policy string) *snapshot.Snapshot {
	s := &snapshot.Snapshot{Version: 1, TakenAt: time.Now(), ClusterMode: true, ClusterState: "ok", SlotsAssigned: 16384, WindowMS: 2000, Slowlog: []snapshot.SlowEntry{}}
	for i := 0; i < shards; i++ {
		sh := snapshot.Shard{Slots: []snapshot.SlotRange{{From: i * 16384 / shards, To: (i+1)*16384/shards - 1}}, Primary: &snapshot.Node{Addr: "p", Reachable: true, Policy: policy,
			Keys: 100, Expires: 50, UsedMemory: 1, MaxMemory: 100, OpsPerSec: 1000, DatasetSize: 1}}
		for j := 0; j < replicas; j++ {
			sh.Replicas = append(sh.Replicas, snapshot.Node{Addr: "r", Reachable: true, LinkUp: true})
		}
		s.Shards = append(s.Shards, sh)
	}
	return s
}

// The Terraform lane states, per plan file, which findings the tool must raise.
func TestTerraformPlanCases(t *testing.T) {
	dirs, err := os.ReadDir(plans)
	if err != nil {
		t.Fatal(err)
	}
	cases := 0
	for _, d := range dirs {
		raw, err := os.ReadFile(filepath.Join(plans, d.Name(), "expected.json"))
		if !d.IsDir() || err != nil {
			continue
		}
		cases++
		var want struct {
			Observed struct {
				Shards   int    `json:"shards"`
				Replicas int    `json:"replicas_per_shard"`
				Policy   string `json:"maxmemory_policy"`
			} `json:"assumes_observed"`
			Findings []struct {
				ID      string   `json:"id"`
				Verdict []string `json:"verdict"`
			} `json:"findings"`
		}
		if err := json.Unmarshal(raw, &want); err != nil {
			t.Fatal(d.Name(), err)
		}
		verdicts := map[string]map[string]string{}
		for _, file := range []string{"plan.json", "state.json"} {
			f, err := os.Open(filepath.Join(plans, d.Name(), file))
			if err != nil {
				continue
			}
			p, err := plan.Read(f)
			f.Close()
			if err != nil {
				t.Fatal(d.Name(), file, err)
			}
			r := checks.Review(checks.Input{Plan: p, Snap: observed(want.Observed.Shards, want.Observed.Replicas, want.Observed.Policy)})
			verdicts[file] = map[string]string{}
			for _, x := range r.Findings {
				verdicts[file][x.ID] = string(x.Verdict)
			}
		}
		for _, w := range want.Findings {
			file := "plan.json"
			if w.ID == "TF2" && verdicts["state.json"] != nil {
				file = "state.json"
			}
			if got := verdicts[file][w.ID]; !slices.Contains(w.Verdict, got) {
				t.Errorf("%s: %s = %q, want one of %v", d.Name(), w.ID, got, w.Verdict)
			}
		}
	}
	if cases < 5 {
		t.Fatalf("only %d plan cases found", cases)
	}
}

func TestReviewCommandExitsOnFailure(t *testing.T) {
	var out strings.Builder
	err := run(context.Background(), []string{"review", "--plan", plans + "/replace-kms-key/plan.json"}, &out)
	if !errors.Is(err, errNotReady) || !strings.Contains(out.String(), "NOT CHECKED") || !strings.Contains(out.String(), "TF1") {
		t.Fatalf("%v\n%s", err, out.String())
	}
	if err := run(context.Background(), []string{"review", "--plan", plans + "/safe-add-replica/plan.json"}, io.Discard); err != nil {
		t.Fatal(err)
	}
	if err := run(context.Background(), []string{"review"}, io.Discard); err == nil || errors.Is(err, errNotReady) {
		t.Fatalf("no input must be an error, not a verdict: %v", err)
	}
}

func TestServeMetrics(t *testing.T) {
	s := &service{}
	r := checks.Review(checks.Input{Snap: observed(3, 0, "volatile-lru")})
	s.report = &r
	rec := httptest.NewRecorder()
	s.handler().ServeHTTP(rec, httptest.NewRequest("GET", "/metrics", nil))
	if !strings.Contains(rec.Body.String(), `cachecheck_findings{id="FO1",verdict="fail"} 1`) {
		t.Fatal(rec.Body.String())
	}
	s.reviewOnce(context.Background(), snapshot.Options{Addr: "127.0.0.1:1"}, 1.5)
	rec = httptest.NewRecorder()
	s.handler().ServeHTTP(rec, httptest.NewRequest("GET", "/metrics", nil))
	if strings.Contains(rec.Body.String(), "cachecheck_findings") {
		t.Fatal("stale verdicts after a failed review")
	}
}
