// Package pipeline simulates a video-processing fleet on a virtual clock (1 tick = 1 minute of cluster time):
// five stages per asset, a CPU pool and a small spot-GPU pool with backpressure, spot preemptions,
// one corrupt upload and one lost acknowledgement. Two recovery strategies run against the same faults.
package pipeline

import (
	"fmt"
	"math"

	"vidlab/internal/corpus"
)

type Mode string

const (
	Checkpoint Mode = "checkpoint"
	WholeAsset Mode = "whole-asset"
)

type Stage struct {
	Name   string
	GPU    bool
	Factor float64
}

var Stages = []Stage{
	{"transcode", false, 0.5},
	{"frames", false, 0.3},
	{"asr", true, 0.8},
	{"embed", true, 0.4},
	{"index", false, 0.1},
}

type Config struct {
	CPUSlots    int
	GPUSlots    int
	CPURate     float64
	GPURate     float64
	MaxAttempts int
	Preempt     []int
	Poison      string
	LostAck     string
	SegPerMin   int
}

func DefaultConfig() Config {
	return Config{CPUSlots: 4, GPUSlots: 2, CPURate: 0.04, GPURate: 0.25, MaxAttempts: 3,
		Preempt: []int{14, 40}, Poison: "v04", LostAck: "v03", SegPerMin: 2}
}

type AssetReport struct {
	ID       string   `json:"id"`
	Tenant   string   `json:"tenant"`
	Minutes  int      `json:"minutes"`
	Status   string   `json:"status"`
	Done     int      `json:"stages_done"`
	Attempts []int    `json:"attempts"`
	Note     string   `json:"note,omitempty"`
	StageLog []string `json:"stage_log"`
}

type Event struct {
	Tick int    `json:"tick"`
	Kind string `json:"kind"`
	Text string `json:"text"`
}

type Report struct {
	Mode          Mode          `json:"mode"`
	Makespan      int           `json:"makespan"`
	Completed     int           `json:"completed"`
	DeadLettered  []string      `json:"dead_lettered"`
	VideoMinutes  int           `json:"video_minutes_done"`
	Cost          float64       `json:"cost_usd"`
	WastedCost    float64       `json:"wasted_cost_usd"`
	WastedPct     float64       `json:"wasted_pct"`
	CostPerMinute float64       `json:"cost_per_video_minute_usd"`
	DupIndexDocs  int           `json:"duplicate_index_docs"`
	DedupedWrites int           `json:"deduped_writes"`
	Retries       int           `json:"retries"`
	Preemptions   int           `json:"preemptions"`
	PeakGPUQueue  int           `json:"peak_gpu_queue"`
	Assets        []AssetReport `json:"assets"`
	Events        []Event       `json:"events"`
}

type task struct {
	asset, stage, total, left int
}

type asset struct {
	v        corpus.Video
	stage    int
	attempts []int
	assetTry int
	status   string
	spent    []int
	lostAck  bool
	note     string
	log      []string
}

func ticks(minutes int, f float64) int { return int(math.Ceil(float64(minutes) * f)) }

func Run(cfg Config, mode Mode) Report {
	rep := Report{Mode: mode, DeadLettered: []string{}}
	as := make([]*asset, len(corpus.Videos))
	var cpuQ, gpuQ []task
	for i, v := range corpus.Videos {
		as[i] = &asset{v: v, attempts: make([]int, len(Stages)), spent: make([]int, len(Stages)), status: "queued", lostAck: v.ID == cfg.LostAck}
		cpuQ = append(cpuQ, task{i, 0, ticks(v.Minutes, Stages[0].Factor), ticks(v.Minutes, Stages[0].Factor)})
	}
	cpuRun := make([]*task, cfg.CPUSlots)
	gpuRun := make([]*task, cfg.GPUSlots)
	var cpuTicks, gpuTicks, wasteCPU, wasteGPU int
	ev := func(t int, kind, f string, a ...any) {
		rep.Events = append(rep.Events, Event{t, kind, fmt.Sprintf(f, a...)})
	}
	enqueue := func(t task) {
		if Stages[t.stage].GPU {
			gpuQ = append(gpuQ, t)
		} else {
			cpuQ = append(cpuQ, t)
		}
	}
	waste := func(stage, n int) {
		if Stages[stage].GPU {
			wasteGPU += n
		} else {
			wasteCPU += n
		}
	}
	restartAsset := func(t int, a *asset, ai int, why string) {
		for s := 0; s < a.stage; s++ {
			waste(s, a.spent[s])
			a.spent[s] = 0
		}
		a.stage = 0
		a.assetTry++
		a.status = "retrying"
		a.log = append(a.log, fmt.Sprintf("t=%d restart whole asset (%s)", t, why))
		rep.Retries++
		enqueue(task{ai, 0, ticks(a.v.Minutes, Stages[0].Factor), ticks(a.v.Minutes, Stages[0].Factor)})
	}
	dlq := func(t, ai int, why string) {
		a := as[ai]
		a.status = "dead-letter"
		a.note = why
		rep.DeadLettered = append(rep.DeadLettered, a.v.ID)
		ev(t, "dlq", "%s moved to the dead-letter queue: %s", a.v.ID, why)
	}
	preempts := map[int]int{}
	for _, t := range cfg.Preempt {
		preempts[t]++
	}
	pendingPreempt := 0
	finished := func() bool {
		for _, a := range as {
			if a.status != "done" && a.status != "dead-letter" {
				return false
			}
		}
		return true
	}
	t := 0
	for ; t < 10000 && !finished(); t++ {
		pendingPreempt += preempts[t]
		for pendingPreempt > 0 {
			hit := false
			for s, r := range gpuRun {
				if r == nil {
					continue
				}
				a := as[r.asset]
				used := r.total - r.left
				rep.Preemptions++
				pendingPreempt--
				hit = true
				gpuRun[s] = nil
				ev(t, "preempt", "spot GPU %d reclaimed while %s ran %s (%d of %d ticks done)", s, a.v.ID, Stages[r.stage].Name, used, r.total)
				if mode == Checkpoint {
					waste(r.stage, used)
					a.spent[r.stage] = 0
					a.attempts[r.stage]++
					a.log = append(a.log, fmt.Sprintf("t=%d %s preempted, retry that stage only", t, Stages[r.stage].Name))
					rep.Retries++
					gpuQ = append([]task{{r.asset, r.stage, r.total, r.total}}, gpuQ...)
				} else {
					waste(r.stage, used)
					a.spent[r.stage] = 0
					a.attempts[r.stage]++
					restartAsset(t, a, r.asset, "spot preemption")
				}
				break
			}
			if !hit {
				break
			}
		}
		for s := range cpuRun {
			if cpuRun[s] == nil && len(cpuQ) > 0 {
				x := cpuQ[0]
				cpuQ = cpuQ[1:]
				cpuRun[s] = &x
				as[x.asset].status = "running"
			}
		}
		for s := range gpuRun {
			if gpuRun[s] == nil && len(gpuQ) > 0 {
				x := gpuQ[0]
				gpuQ = gpuQ[1:]
				gpuRun[s] = &x
				as[x.asset].status = "running"
			}
		}
		if len(gpuQ) > rep.PeakGPUQueue {
			rep.PeakGPUQueue = len(gpuQ)
		}
		step := func(run []*task, gpu bool) {
			for s, r := range run {
				if r == nil {
					continue
				}
				if gpu {
					gpuTicks++
				} else {
					cpuTicks++
				}
				r.left--
				as[r.asset].spent[r.stage]++
				if r.left > 0 {
					continue
				}
				run[s] = nil
				a := as[r.asset]
				st := Stages[r.stage]
				a.attempts[r.stage]++
				if a.v.ID == cfg.Poison && st.Name == "frames" {
					ev(t, "fail", "%s frames failed: corrupt container (attempt %d)", a.v.ID, a.attempts[r.stage])
					waste(r.stage, a.spent[r.stage])
					a.spent[r.stage] = 0
					if mode == Checkpoint {
						if a.attempts[r.stage] >= cfg.MaxAttempts {
							dlq(t, r.asset, "frames failed 3 times: corrupt container")
							continue
						}
						rep.Retries++
						a.log = append(a.log, fmt.Sprintf("t=%d frames failed, retry that stage only", t))
						enqueue(task{r.asset, r.stage, r.total, r.total})
					} else {
						if a.assetTry+1 >= cfg.MaxAttempts {
							for s := 0; s < r.stage; s++ {
								waste(s, a.spent[s])
								a.spent[s] = 0
							}
							dlq(t, r.asset, "whole asset failed 3 times: corrupt container")
							continue
						}
						restartAsset(t, a, r.asset, "frames failed")
					}
					continue
				}
				if st.Name == "index" && a.lostAck {
					a.lostAck = false
					docs := a.v.Minutes * cfg.SegPerMin
					ev(t, "fail", "%s index committed but the worker lost its acknowledgement", a.v.ID)
					if mode == Checkpoint {
						rep.DedupedWrites += docs
						rep.Retries++
						a.spent[r.stage] = 0
						a.log = append(a.log, fmt.Sprintf("t=%d ack lost, index re-run with idempotency key: %d writes deduplicated", t, docs))
						enqueue(task{r.asset, r.stage, r.total, r.total})
					} else {
						rep.DupIndexDocs += docs
						waste(r.stage, a.spent[r.stage])
						a.spent[r.stage] = 0
						restartAsset(t, a, r.asset, "ack lost")
					}
					continue
				}
				a.stage = r.stage + 1
				if a.stage == len(Stages) {
					a.status = "done"
					ev(t, "done", "%s fully indexed", a.v.ID)
					continue
				}
				ft := ticks(a.v.Minutes, Stages[a.stage].Factor)
				enqueue(task{r.asset, a.stage, ft, ft})
			}
		}
		step(cpuRun, false)
		step(gpuRun, true)
	}
	rep.Makespan = t
	rep.Cost = round(float64(cpuTicks)*cfg.CPURate + float64(gpuTicks)*cfg.GPURate)
	rep.WastedCost = round(float64(wasteCPU)*cfg.CPURate + float64(wasteGPU)*cfg.GPURate)
	if rep.Cost > 0 {
		rep.WastedPct = math.Round(rep.WastedCost/rep.Cost*1000) / 10
	}
	for _, a := range as {
		if a.status == "done" {
			rep.Completed++
			rep.VideoMinutes += a.v.Minutes
		}
		rep.Assets = append(rep.Assets, AssetReport{ID: a.v.ID, Tenant: a.v.Tenant, Minutes: a.v.Minutes, Status: a.status,
			Done: a.stage, Attempts: a.attempts, Note: a.note, StageLog: a.log})
	}
	if rep.VideoMinutes > 0 {
		rep.CostPerMinute = math.Round(rep.Cost/float64(rep.VideoMinutes)*10000) / 10000
	}
	return rep
}

func round(x float64) float64 { return math.Round(x*100) / 100 }
