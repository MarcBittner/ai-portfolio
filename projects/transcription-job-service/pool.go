package main

import (
	"context"
	"errors"
	"log"
	"math"
	"sort"
	"strconv"
	"sync"
	"time"
)

type Policy struct {
	Key   string `json:"key"`
	Label string `json:"label"`
	Min   int    `json:"min"`
	Max   int    `json:"max"`
}

var policies = []Policy{
	{"auto", "Autoscale 1 to 8", 1, 8},
	{"fixed2", "Fixed 2 workers", 2, 2},
	{"fixed8", "Fixed 8 workers", 8, 8},
}

type Config struct {
	PerMinute        time.Duration // wall time the engine needs per media minute
	Lease            time.Duration
	Backoff          time.Duration
	Tick             time.Duration
	TargetClear      time.Duration // the autoscaler sizes the fleet to empty the queue in this long
	IdleBeforeShrink time.Duration
}

func DefaultConfig() Config {
	return Config{PerMinute: 50 * time.Millisecond, Lease: 2 * time.Second, Backoff: 500 * time.Millisecond,
		Tick: 100 * time.Millisecond, TargetClear: 8 * time.Second, IdleBeforeShrink: time.Second}
}

// Illustrative price. One wall second of the demo stands for one minute of fleet time.
const dollarsPerWorkerHour = 0.90

func desiredWorkers(p Policy, backlogMinutes, open int, c Config) int {
	n := int(math.Ceil(float64(time.Duration(backlogMinutes)*c.PerMinute) / float64(c.TargetClear)))
	return min(max(min(n, open), p.Min), p.Max)
}

type worker struct {
	id     int
	cancel context.CancelFunc
	stop   chan struct{}
	busy   bool
}

type Run struct {
	Policy      string  `json:"policy"`
	Files       int     `json:"files"`
	ClearSec    float64 `json:"clearSeconds"`
	P95Sec      float64 `json:"p95Seconds"`
	PeakWorkers int     `json:"peakWorkers"`
	Cost        float64 `json:"cost"`
	Done        bool    `json:"done"`
	Minutes     int     `json:"mediaMinutes"`
	IdlePerHour float64 `json:"idlePerHour"`

	ids      map[int64]bool
	started  time.Time
	lastTick time.Time
}

type Sample struct {
	Waiting int `json:"waiting"`
	Workers int `json:"workers"`
}

type Pool struct {
	store  *Store
	engine Engine
	cfg    Config

	mu         sync.Mutex
	policy     Policy
	workers    map[int]*worker
	nextID     int
	idleSince  time.Time
	runs       []*Run
	samples    []Sample
	duplicates int
	crashes    int
	ctx        context.Context
}

func NewPool(store *Store, engine Engine, cfg Config) *Pool {
	return &Pool{store: store, engine: engine, cfg: cfg, policy: policies[0], workers: map[int]*worker{}}
}

func (p *Pool) Start(ctx context.Context) {
	p.mu.Lock()
	p.ctx = ctx
	p.mu.Unlock()
	go func() {
		t := time.NewTicker(p.cfg.Tick)
		defer t.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
				p.tick(ctx)
			}
		}
	}()
}

func (p *Pool) tick(ctx context.Context) {
	minutes, open, err := p.store.Backlog(ctx)
	if err != nil {
		if ctx.Err() == nil {
			log.Printf("backlog: %v", err)
		}
		return
	}
	jobs, err := p.store.Jobs(ctx)
	if err != nil {
		return
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	want := desiredWorkers(p.policy, minutes, open, p.cfg)
	switch {
	case want >= len(p.workers):
		p.idleSince = time.Time{}
	case p.idleSince.IsZero():
		p.idleSince = time.Now()
		want = len(p.workers)
	case time.Since(p.idleSince) < p.cfg.IdleBeforeShrink:
		want = len(p.workers)
	}
	p.resize(want)

	busy := 0
	for _, w := range p.workers {
		if w.busy {
			busy++
		}
	}
	if open > 0 || len(p.samples) > 0 && p.samples[len(p.samples)-1].Workers != len(p.workers) {
		p.samples = append(p.samples, Sample{Waiting: max(open-busy, 0), Workers: len(p.workers)})
		if len(p.samples) > 150 {
			p.samples = p.samples[1:]
		}
	}
	p.measure(jobs)
}

// measure updates the open batch run from the database state.
func (p *Pool) measure(jobs []Job) {
	if len(p.runs) == 0 {
		return
	}
	r := p.runs[len(p.runs)-1]
	if r.Done {
		return
	}
	now := time.Now()
	r.Cost += float64(len(p.workers)) * now.Sub(r.lastTick).Seconds() / 60 * dollarsPerWorkerHour
	r.lastTick = now
	r.PeakWorkers = max(r.PeakWorkers, len(p.workers))
	r.ClearSec = now.Sub(r.started).Seconds()
	var turnaround []float64
	finished, minutes := 0, 0
	first, last := math.MaxFloat64, 0.0
	for _, j := range jobs {
		if !r.ids[j.ID] {
			continue
		}
		first, last = min(first, j.Created), max(last, j.Finished)
		if j.State == "done" {
			turnaround = append(turnaround, j.Seconds)
			minutes += j.Minutes
		}
		if j.State == "done" || j.State == "dead" {
			finished++
		}
	}
	r.Minutes = minutes
	r.P95Sec = percentile(turnaround, 0.95)
	r.Done = finished == len(r.ids)
	if r.Done && last > first {
		// Same clock as the turnaround column.
		r.ClearSec = last - first
	}
}

func percentile(v []float64, q float64) float64 {
	if len(v) == 0 {
		return 0
	}
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	return s[int(math.Ceil(q*float64(len(s))))-1]
}

func (p *Pool) resize(want int) {
	for len(p.workers) < want {
		p.nextID++
		ctx, cancel := context.WithCancel(p.ctx)
		w := &worker{id: p.nextID, cancel: cancel, stop: make(chan struct{})}
		p.workers[w.id] = w
		go p.work(ctx, w)
	}
	// Scale in by draining idle workers only, so shrinking never loses work.
	for id, w := range p.workers {
		if len(p.workers) <= want {
			break
		}
		if !w.busy {
			close(w.stop)
			delete(p.workers, id)
		}
	}
}

func (p *Pool) work(ctx context.Context, w *worker) {
	defer w.cancel()
	for {
		select {
		case <-ctx.Done():
			return
		case <-w.stop:
			return
		default:
		}
		p.setBusy(w, true)
		j, ok, err := p.store.Claim(ctx, w.id, p.cfg.Lease)
		if err != nil || !ok {
			p.setBusy(w, false)
			select {
			case <-ctx.Done():
				return
			case <-w.stop:
				return
			case <-time.After(p.cfg.Tick):
				continue
			}
		}
		p.process(ctx, j)
		p.setBusy(w, false)
	}
}

func (p *Pool) process(ctx context.Context, j Job) {
	jobCtx, cancel := context.WithCancel(ctx)
	defer cancel()
	go func() {
		t := time.NewTicker(p.cfg.Lease / 3)
		defer t.Stop()
		for {
			select {
			case <-jobCtx.Done():
				return
			case <-t.C:
				if err := p.store.Renew(jobCtx, j, p.cfg.Lease); errors.Is(err, errStale) {
					cancel()
				}
			}
		}
	}()
	segs, err := p.engine.Transcribe(jobCtx, j)
	// A cancelled context is a dead worker: it writes nothing and its lease runs out.
	if jobCtx.Err() != nil {
		return
	}
	if err != nil {
		err = p.store.Fail(ctx, j, err, p.cfg.Backoff)
	} else {
		err = p.store.Complete(ctx, j, segs)
	}
	if err != nil && ctx.Err() == nil {
		log.Printf("job %d: %v", j.ID, err)
	}
}

func (p *Pool) setBusy(w *worker, busy bool) {
	p.mu.Lock()
	w.busy = busy
	p.mu.Unlock()
}

// Crash kills a worker that holds a job, without letting it report anything.
func (p *Pool) Crash(ctx context.Context) (Job, error) {
	jobs, err := p.store.Jobs(ctx)
	if err != nil {
		return Job{}, err
	}
	p.mu.Lock()
	var victim Job
	for i := len(jobs) - 1; i >= 0; i-- {
		j := jobs[i]
		if w := p.workers[j.Worker]; j.State == "running" && w != nil {
			w.cancel()
			delete(p.workers, w.id)
			p.crashes++
			victim = j
			break
		}
	}
	p.mu.Unlock()
	if victim.ID == 0 {
		return Job{}, errors.New("no worker is holding a file right now: send a batch first")
	}
	return victim, p.store.event(ctx, victim.ID, "Worker %d crashed mid-file: the job returns when its lease runs out", victim.Worker)
}

func (p *Pool) SetPolicy(key string) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	for _, x := range policies {
		if x.Key == key {
			p.policy = x
			return nil
		}
	}
	return errors.New("unknown worker policy")
}

var itoa = strconv.Itoa

var customers = []string{"City council", "Evening news desk", "County court", "Sports network", "Podcast studio"}

var recordings = []struct {
	name    string
	minutes int
}{
	{"council-session.mp4", 62}, {"six-oclock-bulletin.mp4", 28}, {"hearing-room-b.wav", 45}, {"match-commentary.mp3", 55},
	{"episode.mp3", 38}, {"press-briefing.mp4", 22}, {"interview.wav", 14}, {"call-in-hour.mp3", 60},
}

// SendBatch queues 40 files, with one engine outage, one broken file and one repeated upload.
func (p *Pool) SendBatch(ctx context.Context) error {
	p.mu.Lock()
	if n := len(p.runs); n > 0 && !p.runs[n-1].Done {
		p.mu.Unlock()
		return errors.New("a batch is still being processed")
	}
	batch := len(p.runs) + 1
	policy := p.policy
	p.samples = nil
	p.mu.Unlock()

	run := &Run{Policy: policy.Label, IdlePerHour: float64(policy.Min) * dollarsPerWorkerHour, Files: 40, ids: map[int64]bool{}}
	start := time.Now()
	for i := range 40 {
		rec := recordings[i%len(recordings)]
		fault := ""
		switch i {
		case 6:
			fault = faultEngine
		case 17:
			fault = faultCorrupt
		}
		key := "batch" + itoa(batch) + "-file" + itoa(i)
		file := itoa(batch) + "-" + itoa(i+1) + "-" + rec.name
		j, _, err := p.store.Submit(ctx, key, customers[i%len(customers)], file, rec.minutes, fault)
		if err != nil {
			return err
		}
		run.ids[j.ID] = true
		if i == 2 {
			if _, created, err := p.store.Submit(ctx, key, customers[i%len(customers)], file, rec.minutes, fault); err != nil {
				return err
			} else if !created {
				p.mu.Lock()
				p.duplicates++
				p.mu.Unlock()
			}
		}
	}
	run.started, run.lastTick = start, time.Now()
	p.mu.Lock()
	p.runs = append(p.runs, run)
	p.mu.Unlock()
	return nil
}

func (p *Pool) Reset(ctx context.Context) error {
	p.mu.Lock()
	for id, w := range p.workers {
		w.cancel()
		delete(p.workers, id)
	}
	p.policy, p.runs, p.samples = policies[0], nil, nil
	p.duplicates, p.crashes, p.nextID = 0, 0, 0
	p.mu.Unlock()
	return p.store.Reset(ctx)
}
