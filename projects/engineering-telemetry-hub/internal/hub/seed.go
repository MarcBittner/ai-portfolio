package hub

import (
	"fmt"
	"math"
	"time"
)

type seedTest struct {
	service, suite, name string
	ms                   int
}

var seedTests = []seedTest{
	{"cluster-manager", "e2e/provision", "TestCreateClusterFromTemplate", 4200},
	{"cluster-manager", "e2e/provision", "TestScaleWorkerPool", 3100},
	{"cluster-manager", "e2e/upgrade", "TestRollingControlPlaneUpgrade", 5200},
	{"cluster-manager", "controllers", "TestReconcileDeletedCredential", 140},
	{"gpu-scheduler", "scheduler", "TestLeaseRenewalUnderContention", 620},
	{"gpu-scheduler", "scheduler", "TestQuotaAdmission", 90},
	{"gpu-scheduler", "scheduler", "TestTopologyAwarePlacement", 410},
	{"gpu-scheduler", "api", "TestListAllocationsPaging", 75},
	{"inference-gateway", "routing", "TestFailoverToHealthyReplica", 880},
	{"inference-gateway", "routing", "TestStreamingBackpressure", 560},
	{"inference-gateway", "api", "TestModelCatalogContract", 60},
}

var releases = []string{"v0.7.0", "v0.8.0", "v0.9.0", "v0.10.0"}

const commitsPerRelease = 4

// SeedData is deterministic apart from the clock: invented history ending now.
func SeedData(now time.Time) ([]Run, []Sample) {
	var runs []Run
	total := len(releases) * commitsPerRelease
	n := 0
	for ri, rel := range releases {
		for ci := 0; ci < commitsPerRelease; ci++ {
			at := now.Add(-time.Duration(total-n) * 30 * time.Hour)
			commit := fmt.Sprintf("%07x", 0x3a1f000+n*7919)
			latest := ri == len(releases)-1
			byService := map[string][]Case{}
			retry := map[string][]Case{}
			var order []string
			for ti, t := range seedTests {
				c := Case{Suite: t.suite, Name: t.name, Status: "passed", DurationMS: t.ms + (n*37+ti*53)%(t.ms/10+1)}
				if latest && t.name == "TestRollingControlPlaneUpgrade" {
					c.DurationMS = c.DurationMS * 19 / 10
				}
				if latest && ci >= 2 && t.name == "TestQuotaAdmission" {
					c.Status = "failed"
				}
				flaked := (t.name == "TestLeaseRenewalUnderContention" && n%3 == 1) ||
					(t.name == "TestFailoverToHealthyReplica" && n%7 == 4)
				if flaked {
					c.Status = "failed"
				}
				if _, ok := byService[t.service]; !ok {
					order = append(order, t.service)
				}
				byService[t.service] = append(byService[t.service], c)
				if c.Status == "failed" {
					again := c
					if flaked {
						again.Status = "passed"
					}
					retry[t.service] = append(retry[t.service], again)
				}
			}
			for _, svc := range order {
				run := Run{Service: svc, Env: "dev", Release: rel, Commit: commit, CIRun: fmt.Sprintf("ci-%d", 4100+n), Attempt: 1, Started: at, Cases: byService[svc]}
				runs = append(runs, run)
				if len(retry[svc]) > 0 {
					run.Attempt, run.Cases, run.Started = 2, retry[svc], at.Add(20*time.Minute)
					runs = append(runs, run)
				}
			}
			n++
		}
	}

	var samples []Sample
	series := func(service, env, metric string, base, swing float64) {
		for i := 0; i < 24; i++ {
			v := base + swing*math.Sin(float64(i)*1.7)
			samples = append(samples, Sample{service, env, metric, round1(v), now.Add(-time.Duration(24-i) * time.Hour)})
		}
	}
	series("cluster-manager", "prod", "p95_latency_ms", 240, 12)
	series("cluster-manager", "staging", "p95_latency_ms", 260, 15)
	series("gpu-scheduler", "prod", "p95_latency_ms", 120, 8)
	series("gpu-scheduler", "staging", "error_rate_pct", 0.6, 0.2)
	series("inference-gateway", "prod", "error_rate_pct", 0.4, 0.1)
	series("inference-gateway", "staging", "p95_latency_ms", 310, 18)
	return runs, samples
}
