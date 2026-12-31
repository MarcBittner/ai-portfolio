package main

import (
	"fmt"
	"math"
	"sort"
)

type Inputs struct {
	RPS            float64 `json:"rps"`
	Target         float64 `json:"target"`
	PodRPS         float64 `json:"podRps"`
	MaxPods        float64 `json:"maxPods"`
	PodCPU         float64 `json:"podCpu"`
	MaxNodes       float64 `json:"maxNodes"`
	NodeCPU        float64 `json:"nodeCpu"`
	ConnsPerPod    float64 `json:"connsPerPod"`
	MaxConns       float64 `json:"maxConns"`
	Pooler         bool    `json:"pooler"`
	QueriesPerReq  float64 `json:"queriesPerReq"`
	QueryMs        float64 `json:"queryMs"`
	DBCPUs         float64 `json:"dbCpus"`
	JobsPerReq     float64 `json:"jobsPerReq"`
	Workers        float64 `json:"workers"`
	JobsPerWorkerS float64 `json:"jobsPerWorker"`
}

type field struct {
	name     string
	get      func(Inputs) float64
	min, max float64
}

var fields = []field{
	{"rps", func(i Inputs) float64 { return i.RPS }, 1, 1e6},
	{"target", func(i Inputs) float64 { return i.Target }, 1, 100},
	{"podRps", func(i Inputs) float64 { return i.PodRPS }, 1, 1e6},
	{"maxPods", func(i Inputs) float64 { return i.MaxPods }, 1, 1e5},
	{"podCpu", func(i Inputs) float64 { return i.PodCPU }, 0.05, 128},
	{"maxNodes", func(i Inputs) float64 { return i.MaxNodes }, 1, 5000},
	{"nodeCpu", func(i Inputs) float64 { return i.NodeCPU }, 1, 512},
	{"connsPerPod", func(i Inputs) float64 { return i.ConnsPerPod }, 0, 1000},
	{"maxConns", func(i Inputs) float64 { return i.MaxConns }, 20, 1e5},
	{"queriesPerReq", func(i Inputs) float64 { return i.QueriesPerReq }, 0, 1000},
	{"queryMs", func(i Inputs) float64 { return i.QueryMs }, 0.05, 60000},
	{"dbCpus", func(i Inputs) float64 { return i.DBCPUs }, 1, 512},
	{"jobsPerReq", func(i Inputs) float64 { return i.JobsPerReq }, 0, 100},
	{"workers", func(i Inputs) float64 { return i.Workers }, 0, 1e5},
	{"jobsPerWorker", func(i Inputs) float64 { return i.JobsPerWorkerS }, 0.01, 1e5},
}

type FieldError struct {
	Field   string `json:"field"`
	Message string `json:"error"`
}

func (e *FieldError) Error() string { return e.Field + ": " + e.Message }

func Validate(in Inputs) *FieldError {
	for _, f := range fields {
		v := f.get(in)
		if math.IsNaN(v) || v < f.min || v > f.max {
			return &FieldError{f.name, fmt.Sprintf("must be between %g and %g", f.min, f.max)}
		}
	}
	return nil
}

const (
	cpuSafe      = 0.70
	reservedConn = 15
	nodeReserve  = 0.5
	minPods      = 3
	poolerConns  = 60
	maxMultiple  = 100.0
)

type Part struct {
	ID      string  `json:"id"`
	Name    string  `json:"name"`
	Unit    string  `json:"unit"`
	Now     float64 `json:"now"`
	At      float64 `json:"atTarget"`
	Limit   float64 `json:"limit"`
	BreaksX float64 `json:"breaksAt"`
	Over    bool    `json:"breaksBeforeTarget"`
	Why     string  `json:"why"`
}

type component struct {
	id, name, unit, why string
	limit               float64
	load                func(Inputs, float64) float64
}

func podsNeeded(in Inputs, m float64) float64 {
	return math.Max(minPods, math.Ceil(in.RPS*m/(in.PodRPS*cpuSafe)-1e-9))
}

func components(in Inputs) []component {
	pods := func(in Inputs, m float64) float64 { return math.Min(podsNeeded(in, m), in.MaxPods) }
	cs := []component{
		{"pods", "Application pods (autoscaler maximum)", "pods",
			"The autoscaler stops at its maximum; past 70% busy per pod, latency climbs.",
			in.MaxPods, podsNeeded},
		{"nodes", "Cluster CPU (node group maximum)", "CPU",
			"Pods stay Pending when no node has room for their CPU request.",
			in.MaxNodes * (in.NodeCPU - nodeReserve),
			func(in Inputs, m float64) float64 { return pods(in, m) * in.PodCPU }},
		{"dbcpu", "Postgres CPU", "busy cores",
			"Query time grows sharply once the database cores are about 70% busy.",
			in.DBCPUs * cpuSafe,
			func(in Inputs, m float64) float64 { return in.RPS * m * in.QueriesPerReq * in.QueryMs / 1000 }},
	}
	if in.Pooler {
		cs = append(cs, component{"pool", "Connection pooler (server connections)", "queries in flight",
			"Queries wait for a free server connection behind the pooler.",
			math.Min(poolerConns, in.MaxConns-reservedConn),
			func(in Inputs, m float64) float64 { return in.RPS * m * in.QueriesPerReq * in.QueryMs / 1000 }})
	} else {
		cs = append(cs, component{"conns", "Postgres connections", "connections",
			"Every new pod opens its own pool; Postgres refuses connections past max_connections.",
			in.MaxConns - reservedConn,
			func(in Inputs, m float64) float64 { return pods(in, m) * in.ConnsPerPod }})
	}
	if in.JobsPerReq > 0 {
		cs = append(cs, component{"workers", "Queue workers", "jobs/s",
			"Jobs arrive faster than they finish, so the backlog grows without end.",
			in.Workers * in.JobsPerWorkerS,
			func(in Inputs, m float64) float64 { return in.RPS * m * in.JobsPerReq }})
	}
	return cs
}

// Every load is non-decreasing in the multiple, so bisection finds the first multiple past the limit.
func breaksAt(c component, in Inputs) float64 {
	if c.load(in, maxMultiple) <= c.limit {
		return maxMultiple
	}
	lo, hi := 0.0, maxMultiple
	for i := 0; i < 50; i++ {
		mid := (lo + hi) / 2
		if c.load(in, mid) > c.limit {
			hi = mid
		} else {
			lo = mid
		}
	}
	return math.Round(lo*100) / 100
}

func Analyze(in Inputs) []Part {
	var out []Part
	for _, c := range components(in) {
		x := breaksAt(c, in)
		out = append(out, Part{c.id, c.name, c.unit, round1(c.load(in, 1)), round1(c.load(in, in.Target)),
			round1(c.limit), x, c.load(in, in.Target) > c.limit, c.why})
	}
	sort.SliceStable(out, func(a, b int) bool { return out[a].BreaksX < out[b].BreaksX })
	return out
}

func round1(v float64) float64 { return math.Round(v*10) / 10 }

type Step struct {
	Part    string  `json:"part"`
	Name    string  `json:"name"`
	BreaksX float64 `json:"breaksAt"`
	Change  string  `json:"change"`
	After   Inputs  `json:"after"`
}

var dbSizes = []float64{2, 4, 8, 16, 32, 48, 64, 96, 128, 192}

// Fix applies the change that clears one part at the target and says what it was.
func Fix(in Inputs, id string) (Inputs, string) {
	switch id {
	case "pods":
		n := math.Ceil(podsNeeded(in, in.Target) * 1.2)
		s := fmt.Sprintf("Raise the autoscaler maximum from %g to %g pods.", in.MaxPods, n)
		in.MaxPods = n
		return in, s
	case "nodes":
		need := math.Min(podsNeeded(in, in.Target), in.MaxPods) * in.PodCPU
		n := math.Ceil(need * 1.2 / (in.NodeCPU - nodeReserve))
		s := fmt.Sprintf("Raise the node group maximum from %g to %g nodes.", in.MaxNodes, n)
		in.MaxNodes = n
		return in, s
	case "conns":
		in.Pooler = true
		return in, fmt.Sprintf("Put a transaction pooler (PgBouncer or RDS Proxy) in front of Postgres, with %d server connections.", poolerConns)
	case "dbcpu", "pool":
		busy := in.RPS * in.Target * in.QueriesPerReq * in.QueryMs / 1000
		var size float64
		for _, v := range dbSizes {
			if v*cpuSafe >= busy && v >= in.DBCPUs {
				size = v
				break
			}
		}
		if id == "dbcpu" && size > 0 && size <= in.DBCPUs*4 {
			s := fmt.Sprintf("Move Postgres from %g to %g vCPUs.", in.DBCPUs, size)
			in.DBCPUs = size
			return in, s
		}
		// Too big for one step up in size (or the pool is the limit): cut the work per request.
		ceiling := in.DBCPUs * cpuSafe
		if id == "pool" {
			ceiling = math.Min(poolerConns, in.MaxConns-reservedConn)
		}
		q := ceiling / (in.RPS * in.Target * in.QueryMs / 1000) * 0.9
		s := fmt.Sprintf("Cut database queries per request from %g to %.2g (cache hot reads, batch, or add a read replica).", in.QueriesPerReq, q)
		in.QueriesPerReq = q
		return in, s
	case "workers":
		n := math.Ceil(in.RPS * in.Target * in.JobsPerReq * 1.2 / in.JobsPerWorkerS)
		s := fmt.Sprintf("Raise queue workers from %g to %g, scaled on queue age.", in.Workers, n)
		in.Workers = n
		return in, s
	}
	return in, ""
}

// Plan fixes the first part to break until nothing breaks below the target.
func Plan(in Inputs) (steps []Step, after Inputs) {
	for i := 0; i < 12; i++ {
		var first *Part
		for _, p := range Analyze(in) {
			if p.Over {
				first = &p
				break
			}
		}
		if first == nil {
			break
		}
		next, change := Fix(in, first.ID)
		steps = append(steps, Step{first.ID, first.Name, first.BreaksX, change, next})
		in = next
	}
	return steps, in
}

func Summary(in Inputs, parts []Part, steps []Step) string {
	p := parts[0]
	if !p.Over {
		return fmt.Sprintf("The service holds %gx today's traffic (%.0f requests a second). The first limit after that is %s at %gx.", in.Target, in.RPS*in.Target, p.Name, p.BreaksX)
	}
	plural := "changes"
	if len(steps) == 1 {
		plural = "change"
	}
	when := fmt.Sprintf("is reached at about %gx", p.BreaksX)
	if p.BreaksX < 1 {
		when = "is already passed today"
	}
	verb := "get"
	if len(steps) == 1 {
		verb = "gets"
	}
	return fmt.Sprintf("Today's traffic is %.0f requests a second. It will not reach %gx (%.0f a second) as it stands: the first limit, %s, %s. %d %s, in the order listed, %s it there.",
		in.RPS, in.Target, in.RPS*in.Target, p.Name, when, len(steps), plural, verb)
}

var loadExpr = map[string]string{
	"pods":    "count(kube_pod_status_ready{condition=\"true\",pod=~\"api-.*\"} == 1)",
	"nodes":   "sum(kube_pod_container_resource_requests{resource=\"cpu\"})",
	"dbcpu":   "avg_over_time(aws_rds_cpuutilization_average[5m]) / 100 * %g",
	"conns":   "sum(pg_stat_activity_count)",
	"pool":    "sum(pgbouncer_pools_server_active_connections)",
	"workers": "sum(rate(jobs_enqueued_total[5m]))",
}

// Alerts writes a Prometheus rule per part that warns at 80% of its limit.
func Alerts(in Inputs) string {
	s := "groups:\n- name: scale-limits\n  rules:\n"
	for _, p := range Analyze(in) {
		expr := loadExpr[p.ID]
		if p.ID == "dbcpu" {
			expr = fmt.Sprintf(expr, in.DBCPUs)
		}
		s += fmt.Sprintf("  - alert: Near_%s_limit\n    expr: '%s > %g'\n    for: 10m\n    annotations:\n      summary: \"%s at 80%% of its limit (%g %s)\"\n",
			p.ID, expr, round1(p.Limit*0.8), p.Name, p.Limit, p.Unit)
	}
	return s
}
