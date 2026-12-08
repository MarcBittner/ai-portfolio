// Package engine runs a fleet of simulated pods executing journaled onboarding workflows.
// Pods are goroutines; the journal, idempotency keys, replay and reconciler are the real logic.
package engine

import (
	"errors"
	"fmt"
	"math"
	"sort"
	"sync"
	"time"

	"durablefleet/internal/cloud"
)

type Mode string

const (
	Durable Mode = "durable"
	Naive   Mode = "naive"
)

type Step struct {
	Name string
	Op   cloud.Op
}

var Steps = []Step{
	{"assume-customer-role", cloud.Op{Name: "session"}},
	{"create-vpc-endpoint", cloud.Op{Name: "vpce", Resource: true, Monthly: 7.30}},
	{"create-namespace-and-quota", cloud.Op{Name: "ns", Resource: true, Unique: true}},
	{"provision-load-balancer", cloud.Op{Name: "lb", Resource: true, Monthly: 18}},
	{"deploy-runtime", cloud.Op{Name: "runtime", Resource: true, Monthly: 0}},
	{"smoke-test", cloud.Op{Name: "probe"}},
}

const resourcesPerWorkflow = 4

var Tenants = []string{"northwind", "contoso-bank", "helio-labs", "arcadia", "kestrel-pay", "lumen-health"}

type Config struct {
	StepDelay   time.Duration
	DetectDelay time.Duration
	SLOLatency  time.Duration
	SLOTarget   float64
}

func DefaultConfig() Config {
	return Config{StepDelay: 150 * time.Millisecond, DetectDelay: 600 * time.Millisecond,
		SLOLatency: 3 * time.Second, SLOTarget: 0.95}
}

type Fault struct {
	Pod      string `json:"pod"`
	Workflow string `json:"workflow"` // empty: first workflow that reaches an after-effect window
	Step     int    `json:"step"`     // -1: any
	fired    bool
}

// Preset is the scripted incident: pod-2 dies after the load balancer call succeeded and
// before its result was journaled.
func Preset() Fault { return Fault{Pod: "pod-2", Workflow: "wf-3", Step: 3} }

type WFState string

const (
	Queued    WFState = "queued"
	Running   WFState = "running"
	Orphaned  WFState = "orphaned"
	Completed WFState = "completed"
	Failed    WFState = "failed"
)

type Workflow struct {
	ID       string  `json:"id"`
	Tenant   string  `json:"tenant"`
	Pod      string  `json:"pod"`
	State    WFState `json:"state"`
	Step     int     `json:"step"`
	Resumed  bool    `json:"resumed"`
	Error    string  `json:"error,omitempty"`
	Replayed int     `json:"replayed_steps"`
	DurMS    int64   `json:"duration_ms"`
	start    time.Time
}

type Event struct {
	AtMS int64  `json:"at_ms"`
	Kind string `json:"kind"`
	Text string `json:"text"`
}

type PodInfo struct {
	Name  string `json:"name"`
	State string `json:"state"` // running, dead, replaced
}

type entry struct {
	kind string // intent or result
	id   string
}

type Fleet struct {
	ID   string
	Mode Mode
	cfg  Config

	mu      sync.Mutex
	cloud   *cloud.Cloud
	journal map[string]entry // key "wf/step/kind"
	wfs     []*Workflow
	pods    map[string]*PodInfo
	faults  []*Fault
	events  []Event
	t0      time.Time
	killAt  time.Time
	doneAt  time.Time
	done    bool
	wg      sync.WaitGroup
}

var errPodDied = errors.New("pod died")

func NewFleet(id string, mode Mode, cfg Config) *Fleet {
	return &Fleet{ID: id, Mode: mode, cfg: cfg, cloud: cloud.New(), journal: map[string]entry{},
		pods: map[string]*PodInfo{}}
}

func (f *Fleet) logLocked(kind, format string, a ...any) {
	f.events = append(f.events, Event{time.Since(f.t0).Milliseconds(), kind, fmt.Sprintf(format, a...)})
}

// Arm schedules a pod kill. It returns false if the run is over.
func (f *Fleet) Arm(fl Fault) bool {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.done || f.pods[fl.Pod] == nil || f.pods[fl.Pod].State != "running" {
		return false
	}
	f.faults = append(f.faults, &fl)
	return true
}

func (f *Fleet) Start(preset bool) {
	f.mu.Lock()
	f.t0 = time.Now()
	queues := map[string][]*Workflow{}
	for i, t := range Tenants {
		pod := fmt.Sprintf("pod-%d", i%3)
		w := &Workflow{ID: fmt.Sprintf("wf-%d", i+1), Tenant: t, Pod: pod, State: Queued}
		f.wfs = append(f.wfs, w)
		queues[pod] = append(queues[pod], w)
	}
	for _, p := range []string{"pod-0", "pod-1", "pod-2"} {
		f.pods[p] = &PodInfo{p, "running"}
	}
	if preset {
		fl := Preset()
		f.faults = append(f.faults, &fl)
	}
	f.logLocked("start", "mode=%s: 6 onboarding workflows queued across 3 pods", f.Mode)
	f.mu.Unlock()
	for _, p := range []string{"pod-0", "pod-1", "pod-2"} {
		f.spawn(p, queues[p])
	}
	go f.reconcile()
}

func (f *Fleet) spawn(pod string, q []*Workflow) {
	f.wg.Add(1)
	go func() {
		defer f.wg.Done()
		for _, w := range q {
			if err := f.runWorkflow(pod, w); errors.Is(err, errPodDied) {
				return
			}
		}
	}()
}

func (f *Fleet) takeFault(pod, wf string, step int) bool {
	for _, fl := range f.faults {
		if fl.fired || fl.Pod != pod {
			continue
		}
		if (fl.Workflow == "" || fl.Workflow == wf) && (fl.Step < 0 || fl.Step == step) {
			fl.fired = true
			return true
		}
	}
	return false
}

func (f *Fleet) runWorkflow(pod string, w *Workflow) error {
	f.mu.Lock()
	if w.State == Completed || w.State == Failed {
		f.mu.Unlock()
		return nil
	}
	w.State, w.Pod = Running, pod
	if w.start.IsZero() {
		w.start = time.Now()
	}
	f.mu.Unlock()

	for i, st := range Steps {
		key := ""
		if f.Mode == Durable {
			key = fmt.Sprintf("%s/%d", w.ID, i)
			f.mu.Lock()
			if r, ok := f.journal[key+"/result"]; ok {
				w.Replayed++
				w.Step = i + 1
				f.logLocked("replay", "%s step %d %s: result %s read from journal, no cloud call", w.ID, i+1, st.Name, r.id)
				f.mu.Unlock()
				continue
			}
			f.journal[key+"/intent"] = entry{"intent", ""}
			f.mu.Unlock()
		}
		time.Sleep(f.cfg.StepDelay)
		id, replayed, err := f.cloud.Do(st.Op, w.Tenant, w.ID, key)
		if err != nil {
			f.finish(w, Failed, fmt.Sprintf("step %d %s: %v", i+1, st.Name, err))
			f.mu.Lock()
			f.logLocked("fail", "%s failed at step %d %s: %v", w.ID, i+1, st.Name, err)
			f.mu.Unlock()
			return nil
		}
		f.mu.Lock()
		if replayed {
			f.logLocked("dedupe", "%s step %d %s: cloud returned the earlier result %s for key %s, nothing created", w.ID, i+1, st.Name, id, key)
		}
		if f.takeFault(pod, w.ID, i) {
			f.pods[pod].State = "dead"
			f.killAt = time.Now()
			w.State = Orphaned
			f.logLocked("kill", "%s killed (SIGKILL) during %s step %d %s: the cloud call succeeded, the journal write did not happen", pod, w.ID, i+1, st.Name)
			f.mu.Unlock()
			return errPodDied
		}
		if f.Mode == Durable {
			f.journal[key+"/result"] = entry{"result", id}
		}
		w.Step = i + 1
		f.mu.Unlock()
	}
	f.finish(w, Completed, "")
	f.mu.Lock()
	f.logLocked("done", "%s (%s) completed on %s", w.ID, w.Tenant, pod)
	f.mu.Unlock()
	return nil
}

func (f *Fleet) finish(w *Workflow, s WFState, msg string) {
	f.mu.Lock()
	w.State, w.Error = s, msg
	w.DurMS = time.Since(w.start).Milliseconds()
	f.mu.Unlock()
}

// reconcile plays the control plane: it notices a dead pod after DetectDelay and starts a
// replacement that adopts every unfinished workflow of the dead pod.
func (f *Fleet) reconcile() {
	for {
		time.Sleep(20 * time.Millisecond)
		f.mu.Lock()
		var dead string
		for _, p := range sortedKeys(f.pods) {
			if f.pods[p].State == "dead" {
				dead = p
				break
			}
		}
		if dead == "" {
			if f.allTerminalLocked() {
				f.done, f.doneAt = true, time.Now()
				f.logLocked("end", "all workflows finished")
				f.mu.Unlock()
				return
			}
			f.mu.Unlock()
			continue
		}
		f.mu.Unlock()
		time.Sleep(f.cfg.DetectDelay)
		f.mu.Lock()
		f.pods[dead].State = "replaced"
		repl := dead + "b"
		f.pods[repl] = &PodInfo{repl, "running"}
		var adopt []*Workflow
		for _, w := range f.wfs {
			if w.Pod == dead && w.State != Completed && w.State != Failed {
				w.Resumed, w.Pod = true, repl
				adopt = append(adopt, w)
			}
		}
		f.logLocked("reconcile", "reconciler: %s missed heartbeats, started %s, adopted %d unfinished workflows", dead, repl, len(adopt))
		f.mu.Unlock()
		f.spawn(repl, adopt)
	}
}

func (f *Fleet) allTerminalLocked() bool {
	for _, w := range f.wfs {
		if w.State != Completed && w.State != Failed {
			return false
		}
	}
	return len(f.wfs) > 0
}

func sortedKeys(m map[string]*PodInfo) []string {
	k := make([]string, 0, len(m))
	for n := range m {
		k = append(k, n)
	}
	sort.Strings(k)
	return k
}

type SLO struct {
	Target        float64 `json:"target"`
	LatencyMS     int64   `json:"latency_ms"`
	Total         int     `json:"total"`
	Good          int     `json:"good"`
	SLI           float64 `json:"sli"`
	BudgetAllowed float64 `json:"budget_allowed_bad"`
	BudgetUsedPct float64 `json:"budget_used_pct"`
	BurnRate      float64 `json:"burn_rate"`
	P95MS         int64   `json:"p95_ms"`
}

type Summary struct {
	Completed          int     `json:"completed"`
	Failed             int     `json:"failed"`
	Total              int     `json:"total"`
	Resources          int     `json:"resources"`
	DuplicateResources int     `json:"duplicate_resources"`
	LeakedResources    int     `json:"leaked_resources"`
	LeakedMonthlyUSD   float64 `json:"leaked_monthly_usd"`
	CloudCalls         int     `json:"cloud_calls"`
	DedupedCalls       int     `json:"deduped_calls"`
	ReplayedSteps      int     `json:"replayed_steps"`
	Resumed            int     `json:"resumed_workflows"`
	PodsKilled         int     `json:"pods_killed"`
	MTTRMS             int64   `json:"mttr_ms"`
	SLO                SLO     `json:"slo"`
}

func (f *Fleet) summaryLocked() Summary {
	var s Summary
	s.Total = len(f.wfs)
	var durs []int64
	for _, w := range f.wfs {
		switch w.State {
		case Completed:
			s.Completed++
		case Failed:
			s.Failed++
		}
		if w.Resumed {
			s.Resumed++
		}
		s.ReplayedSteps += w.Replayed
		if w.State == Completed {
			durs = append(durs, w.DurMS)
		}
	}
	res := f.cloud.Resources()
	s.Resources = len(res)
	seen := map[string]bool{}
	for _, r := range res {
		k := r.Op + "/" + r.Tenant
		if seen[k] {
			s.DuplicateResources++
		}
		seen[k] = true
	}
	s.LeakedResources = s.Resources - resourcesPerWorkflow*s.Completed
	if s.LeakedResources < 0 {
		s.LeakedResources = 0
	}
	owned := map[string]int{}
	var total float64
	for _, w := range f.wfs {
		if w.State == Completed {
			owned[w.Tenant] = resourcesPerWorkflow
		}
	}
	perTenant := map[string][]cloud.Resource{}
	for _, r := range res {
		perTenant[r.Tenant] = append(perTenant[r.Tenant], r)
	}
	for t, rs := range perTenant {
		sort.Slice(rs, func(i, j int) bool { return rs[i].ID < rs[j].ID })
		extra := len(rs) - owned[t]
		for i := 0; i < extra; i++ {
			total += rs[len(rs)-1-i].Monthly
		}
	}
	s.LeakedMonthlyUSD = math.Round(total*100) / 100
	s.CloudCalls, s.DedupedCalls = f.cloud.Counters()
	for _, p := range f.pods {
		if p.State != "running" {
			s.PodsKilled++
		}
	}
	if !f.killAt.IsZero() {
		end := f.doneAt
		if end.IsZero() {
			end = time.Now()
		}
		s.MTTRMS = end.Sub(f.killAt).Milliseconds()
	}
	s.SLO = f.sloLocked(durs)
	return s
}

func (f *Fleet) sloLocked(durs []int64) SLO {
	o := SLO{Target: f.cfg.SLOTarget, LatencyMS: f.cfg.SLOLatency.Milliseconds(), Total: len(f.wfs)}
	for _, d := range durs {
		if d <= o.LatencyMS {
			o.Good++
		}
	}
	if o.Total == 0 {
		return o
	}
	o.SLI = float64(o.Good) / float64(o.Total)
	bad := float64(o.Total - o.Good)
	o.BudgetAllowed = float64(o.Total) * (1 - o.Target)
	o.BudgetUsedPct = math.Round(bad / o.BudgetAllowed * 100)
	o.BurnRate = math.Round(bad/float64(o.Total)/(1-o.Target)*100) / 100
	sort.Slice(durs, func(i, j int) bool { return durs[i] < durs[j] })
	if len(durs) > 0 {
		o.P95MS = durs[int(math.Ceil(0.95*float64(len(durs))))-1]
	}
	return o
}

type Snapshot struct {
	ID        string           `json:"id"`
	Mode      Mode             `json:"mode"`
	Done      bool             `json:"done"`
	Workflows []Workflow       `json:"workflows"`
	Pods      []PodInfo        `json:"pods"`
	Events    []Event          `json:"events"`
	Resources []cloud.Resource `json:"resources"`
	Summary   Summary          `json:"summary"`
}

func (f *Fleet) Snapshot() Snapshot {
	f.mu.Lock()
	defer f.mu.Unlock()
	s := Snapshot{ID: f.ID, Mode: f.Mode, Done: f.done, Summary: f.summaryLocked(),
		Events: append([]Event(nil), f.events...), Resources: f.cloud.Resources()}
	for _, w := range f.wfs {
		s.Workflows = append(s.Workflows, *w)
	}
	for _, p := range sortedKeys(f.pods) {
		s.Pods = append(s.Pods, *f.pods[p])
	}
	return s
}

func (f *Fleet) Wait() { <-f.doneCh() }

func (f *Fleet) doneCh() chan struct{} {
	ch := make(chan struct{})
	go func() {
		for {
			f.mu.Lock()
			d := f.done
			f.mu.Unlock()
			if d {
				close(ch)
				return
			}
			time.Sleep(5 * time.Millisecond)
		}
	}()
	return ch
}
