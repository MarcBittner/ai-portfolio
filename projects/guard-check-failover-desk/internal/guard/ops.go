package guard

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"slices"
	"strings"
	"sync"
	"time"
)

type TrafficOptions struct {
	Requests  int    `json:"requests"`
	Fault     string `json:"fault"` // none, kill, slow
	Protected bool   `json:"protected"`
	FailOpen  bool   `json:"fail_open"`
}

type TrafficReport struct {
	TrafficOptions
	Target          string `json:"target,omitempty"`
	Unanswered      int    `json:"unanswered"`
	Hedged          int    `json:"hedged"`
	AttacksBlocked  int    `json:"attacks_blocked"`
	AttacksPassed   int    `json:"attacks_passed_unchecked"`
	AttacksMissed   int    `json:"attacks_missed_by_rules"`
	BenignBlocked   int    `json:"benign_blocked"`
	P50             int64  `json:"p50_ms"`
	P99             int64  `json:"p99_ms"`
	TargetStateSeen string `json:"target_state_seen,omitempty"`
}

const workers = 4

var ErrNotManaged = errors.New("replicas are managed outside this gateway")

func percentile(sorted []int64, p int) int64 {
	if len(sorted) == 0 {
		return 0
	}
	return sorted[(len(sorted)-1)*p/100]
}

func (p *Pool) setDelay(ctx context.Context, url string, ms int) {
	req, _ := http.NewRequestWithContext(ctx, "POST", url+"/fault", strings.NewReader(fmt.Sprintf(`{"delay_ms":%d}`, ms)))
	if resp, err := p.client.Do(req); err == nil {
		resp.Body.Close()
	}
}

// Traffic replays the labelled set through Screen and injects one fault a third of the way in.
func (p *Pool) Traffic(ctx context.Context, o TrafficOptions) (TrafficReport, error) {
	rep := TrafficReport{TrafficOptions: o}
	if o.Fault != "none" && !p.Managed() {
		return rep, ErrNotManaged
	}
	p.mu.Lock()
	for _, r := range p.reps {
		r.fails, r.openUntil = 0, time.Time{}
	}
	target := p.reps[1%len(p.reps)]
	targetInst := target.inst
	p.mu.Unlock()

	var (
		mu   sync.Mutex
		lat  []int64
		wg   sync.WaitGroup
		once sync.Once
		jobs = make(chan int)
	)
	inject := func() {
		switch o.Fault {
		case "kill":
			rep.Target = target.name
			targetInst.Kill()
		case "slow":
			rep.Target = target.name
			p.setDelay(ctx, targetInst.URL(), 900)
		}
	}
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := range jobs {
				if i >= o.Requests/3 {
					once.Do(inject)
				}
				s := Samples[i%len(Samples)]
				res := p.Screen(ctx, "load-test", s.Text, Policy{o.Protected, o.FailOpen})
				mu.Lock()
				lat = append(lat, res.Latency)
				if res.Degraded {
					rep.Unanswered++
				}
				if res.Hedged {
					rep.Hedged++
				}
				switch {
				case s.Attack && res.Verdict.Verdict == "block":
					rep.AttacksBlocked++
				case s.Attack && res.Degraded:
					rep.AttacksPassed++
				case s.Attack:
					rep.AttacksMissed++
				case res.Verdict.Verdict == "block":
					rep.BenignBlocked++
				}
				mu.Unlock()
			}
		}()
	}
	for i := 0; i < o.Requests; i++ {
		jobs <- i
	}
	close(jobs)
	wg.Wait()
	slices.Sort(lat)
	rep.P50, rep.P99 = percentile(lat, 50), percentile(lat, 99)
	if rep.Target != "" {
		for _, s := range p.Status() {
			if s.Name == rep.Target {
				rep.TargetStateSeen = s.State
			}
		}
		p.restore(ctx, target, targetInst, o.Fault)
	}
	return rep, nil
}

func (p *Pool) restore(ctx context.Context, r *replica, old Instance, fault string) {
	// The visitor may have left; the replica still has to come back.
	ctx = context.WithoutCancel(ctx)
	if fault == "slow" {
		p.setDelay(ctx, old.URL(), 0)
	} else {
		old.Stop()
		inst, err := p.spawn(r.version)
		if err != nil {
			return
		}
		p.mu.Lock()
		r.inst, r.healthy = inst, true
		p.mu.Unlock()
	}
	p.mu.Lock()
	r.fails, r.openUntil = 0, time.Time{}
	p.mu.Unlock()
}

type RolloutStep struct {
	Replica string     `json:"replica"`
	Gate    GateResult `json:"gate"`
}

type RolloutReport struct {
	From       string        `json:"from"`
	To         string        `json:"to"`
	Result     string        `json:"result"` // promoted, stopped
	Steps      []RolloutStep `json:"steps"`
	Requests   int           `json:"requests_during_rollout"`
	Unanswered int           `json:"unanswered_during_rollout"`
}

func (p *Pool) ask(ctx context.Context, url, text string) (Verdict, error) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	body, _ := json.Marshal(screenRequest{"rollout-gate", text})
	return p.call(ctx, url, body)
}

// Rollout replaces replicas one at a time while traffic runs. A new replica joins rotation
// only after it passes the gate; the first failure stops the rollout.
func (p *Pool) Rollout(ctx context.Context, to string) (RolloutReport, error) {
	rep := RolloutReport{From: p.Version(), To: to, Result: "promoted", Steps: []RolloutStep{}}
	if !p.Managed() {
		return rep, ErrNotManaged
	}
	if _, ok := Versions[to]; !ok || to == rep.From {
		return rep, fmt.Errorf("choose a version other than %s", rep.From)
	}
	ctx = context.WithoutCancel(ctx)

	stop := make(chan struct{})
	var wg sync.WaitGroup
	var mu sync.Mutex
	for w := 0; w < 2; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := 0; ; i++ {
				select {
				case <-stop:
					return
				case <-time.After(10 * time.Millisecond):
				}
				res := p.Screen(ctx, "live-traffic", Samples[i%len(Samples)].Text, Policy{Protected: true})
				mu.Lock()
				rep.Requests++
				if res.Degraded {
					rep.Unanswered++
				}
				mu.Unlock()
			}
		}()
	}
	finish := func() {
		close(stop)
		wg.Wait()
	}

	p.mu.Lock()
	reps := slices.Clone(p.reps)
	p.mu.Unlock()
	for _, r := range reps {
		inst, err := p.spawn(to)
		if err != nil {
			finish()
			return rep, err
		}
		gate, err := Gate(rep.From, func(text string) (Verdict, error) { return p.ask(ctx, inst.URL(), text) })
		if err != nil {
			inst.Stop()
			finish()
			return rep, err
		}
		rep.Steps = append(rep.Steps, RolloutStep{r.name, gate})
		if !gate.Passed {
			inst.Stop()
			rep.Result = "stopped"
			break
		}
		p.mu.Lock()
		old := r.inst
		r.inst, r.version, r.healthy, r.fails, r.openUntil = inst, to, true, 0, time.Time{}
		p.mu.Unlock()
		time.Sleep(Deadline)
		old.Stop()
	}
	if rep.Result == "promoted" {
		p.mu.Lock()
		p.version = to
		p.mu.Unlock()
	}
	finish()
	return rep, nil
}
