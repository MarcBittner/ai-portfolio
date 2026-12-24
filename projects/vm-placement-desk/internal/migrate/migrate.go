// Package migrate is the control-plane side of a live migration: an explicit state
// machine that talks to the source and destination host agents over gRPC.
package migrate

import (
	"context"
	"fmt"
	"slices"
	"sync"
	"time"

	pb "vmplacementdesk/internal/agentpb"
)

type State string

const (
	Requested   State = "requested"
	Booting     State = "booting-source"
	Preparing   State = "preparing-destination"
	Copying     State = "copying-memory"
	Switchover  State = "switchover"
	Verifying   State = "verifying"
	Completed   State = "completed"
	Cancelling  State = "cancelling"
	RollingBack State = "rolling-back"
	RolledBack  State = "rolled-back"
	Failed      State = "failed"
)

var Transitions = map[State][]State{
	Requested:   {Booting, Failed},
	Booting:     {Preparing, Failed},
	Preparing:   {Copying, Failed},
	Copying:     {Switchover, Cancelling, RollingBack, Failed},
	Cancelling:  {RollingBack, Switchover, Failed},
	RollingBack: {RolledBack, Failed},
	Switchover:  {Verifying, Failed},
	Verifying:   {Completed, Failed},
}

func Terminal(s State) bool { return len(Transitions[s]) == 0 }

type Params struct {
	BusyMB        int    `json:"busy_mb"`
	BandwidthMBps int    `json:"bandwidth_mbps"`
	DowntimeMS    int    `json:"downtime_ms"`
	DeadlineS     int    `json:"deadline_s"`
	Fault         string `json:"fault"` // "" or "destination-dies"
}

func (p Params) Validate() error {
	in := func(name string, v, lo, hi int) error {
		if v < lo || v > hi {
			return fmt.Errorf("%s must be between %d and %d", name, lo, hi)
		}
		return nil
	}
	for _, err := range []error{
		in("busy_mb", p.BusyMB, 1, 32), in("bandwidth_mbps", p.BandwidthMBps, 2, 2000),
		in("downtime_ms", p.DowntimeMS, 20, 5000), in("deadline_s", p.DeadlineS, 3, 45),
	} {
		if err != nil {
			return err
		}
	}
	if p.Fault != "" && p.Fault != "destination-dies" {
		return fmt.Errorf("unknown fault %q", p.Fault)
	}
	return nil
}

type Step struct {
	State State  `json:"state"`
	AtMS  int64  `json:"at_ms"`
	Note  string `json:"note"`
}

type Sample struct {
	AtMS        int64 `json:"at_ms"`
	Transferred int64 `json:"transferred"`
	Remaining   int64 `json:"remaining"`
	Passes      int64 `json:"passes"`
}

type Line struct {
	Host string `json:"host"`
	Dir  string `json:"dir"`
	JSON string `json:"json"`
}

type Run struct {
	ID         string   `json:"id"`
	Params     Params   `json:"params"`
	State      State    `json:"state"`
	Done       bool     `json:"done"`
	Steps      []Step   `json:"steps"`
	Samples    []Sample `json:"samples"`
	DowntimeMS int64    `json:"downtime_ms"`
	GuestOn    string   `json:"guest_on"`
	CountFrom  uint32   `json:"counter_before"`
	CountTo    uint32   `json:"counter_after"`
	Summary    string   `json:"summary"`
	QMP        []Line   `json:"qmp"`

	mu    sync.Mutex
	start time.Time
}

func NewRun(id string, p Params) *Run {
	r := &Run{ID: id, Params: p, State: Requested, start: time.Now(), Steps: []Step{{State: Requested, Note: "accepted"}}, Samples: []Sample{}, QMP: []Line{}}
	return r
}

func (r *Run) to(s State, note string) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if !slices.Contains(Transitions[r.State], s) {
		return fmt.Errorf("illegal transition %s -> %s", r.State, s)
	}
	r.State = s
	r.Steps = append(r.Steps, Step{State: s, AtMS: time.Since(r.start).Milliseconds(), Note: note})
	return nil
}

func (r *Run) set(f func()) {
	r.mu.Lock()
	defer r.mu.Unlock()
	f()
}

// Snapshot is a copy safe to encode while the run goes on.
func (r *Run) Snapshot() *Run {
	r.mu.Lock()
	defer r.mu.Unlock()
	return &Run{ID: r.ID, Params: r.Params, State: r.State, Done: r.Done, DowntimeMS: r.DowntimeMS,
		GuestOn: r.GuestOn, CountFrom: r.CountFrom, CountTo: r.CountTo, Summary: r.Summary,
		Steps: append([]Step{}, r.Steps...), Samples: append([]Sample{}, r.Samples...), QMP: append([]Line{}, r.QMP...)}
}

type Orchestrator struct {
	Source, Dest pb.HostAgentClient
	URI          string
	Poll         time.Duration
	BootTimeout  time.Duration
}

const vm = "vm-under-test"

var ref = &pb.Ref{Name: vm}

// advances waits until the guest counter moves past its first reading.
func (o Orchestrator) advances(ctx context.Context, h pb.HostAgentClient) (from, to uint32, state string, err error) {
	ctx, cancel := context.WithTimeout(ctx, o.BootTimeout)
	defer cancel()
	first := true
	for {
		s, err := h.Status(ctx, ref)
		if err != nil {
			return from, to, state, err
		}
		state = s.RunState
		if first && s.GuestCounter > 0 {
			from, first = s.GuestCounter, false
		} else if !first && s.GuestCounter > from && s.RunState == "running" {
			return from, s.GuestCounter, state, nil
		}
		select {
		case <-ctx.Done():
			return from, s.GuestCounter, state, fmt.Errorf("guest is not executing (%s)", state)
		case <-time.After(o.Poll):
		}
	}
}

// Execute runs one migration to a terminal state and always removes both domains.
func (o Orchestrator) Execute(ctx context.Context, r *Run) {
	defer func() {
		cleanup := context.Background()
		for _, h := range []struct {
			name string
			c    pb.HostAgentClient
		}{{"source", o.Source}, {"destination", o.Dest}} {
			_, _ = h.c.Destroy(cleanup, ref)
			if t, err := h.c.Transcript(cleanup, ref); err == nil {
				r.set(func() {
					for _, l := range t.Lines {
						r.QMP = append(r.QMP, Line{h.name, l.Dir, l.Json})
					}
				})
			}
		}
		r.set(func() { r.Done = true })
	}()
	if err := o.run(ctx, r); err != nil {
		_ = r.to(Failed, err.Error())
		r.set(func() { r.Summary = "Failed: " + err.Error() })
	}
}

func (o Orchestrator) run(ctx context.Context, r *Run) error {
	p := r.Params
	if err := r.to(Booting, "source agent starts QEMU and the guest boots"); err != nil {
		return err
	}
	if _, err := o.Source.Start(ctx, &pb.StartRequest{Name: vm, BusyMb: int32(p.BusyMB)}); err != nil {
		return fmt.Errorf("source start: %w", err)
	}
	if _, _, _, err := o.advances(ctx, o.Source); err != nil {
		return fmt.Errorf("source boot: %w", err)
	}
	if err := r.to(Preparing, "destination agent starts QEMU waiting for the incoming stream"); err != nil {
		return err
	}
	if _, err := o.Dest.Start(ctx, &pb.StartRequest{Name: vm, BusyMb: int32(p.BusyMB), IncomingUri: o.URI}); err != nil {
		return fmt.Errorf("destination start: %w", err)
	}
	if _, err := o.Source.Migrate(ctx, &pb.MigrateRequest{Name: vm, Uri: o.URI,
		MaxBandwidth: int64(p.BandwidthMBps) << 20, DowntimeLimitMs: int64(p.DowntimeMS)}); err != nil {
		return fmt.Errorf("migrate: %w", err)
	}
	if err := r.to(Copying, fmt.Sprintf("guest keeps running; copy capped at %d MB/s", p.BandwidthMBps)); err != nil {
		return err
	}

	deadline := time.Now().Add(time.Duration(p.DeadlineS) * time.Second)
	var last *pb.MigrationProgress
	faulted, cancelled := false, false
	for {
		pr, err := o.Source.Progress(ctx, ref)
		if err != nil {
			return fmt.Errorf("progress: %w", err)
		}
		last = pr
		if pr.Status == "active" || pr.Status == "completed" {
			r.set(func() {
				if len(r.Samples) < 400 {
					r.Samples = append(r.Samples, Sample{time.Since(r.start).Milliseconds(), pr.Transferred, pr.Remaining, pr.Passes})
				}
			})
		}
		if pr.Status == "completed" || pr.Status == "failed" || pr.Status == "cancelled" {
			break
		}
		if p.Fault == "destination-dies" && !faulted && pr.Status == "active" {
			faulted = true
			if _, err := o.Dest.Destroy(ctx, ref); err != nil {
				return fmt.Errorf("fault injection: %w", err)
			}
		}
		if time.Now().After(deadline) {
			if cancelled {
				return fmt.Errorf("migration did not stop after cancel")
			}
			cancelled = true
			if err := r.to(Cancelling, fmt.Sprintf("not converged after %d s (%d passes), sending migrate_cancel", p.DeadlineS, pr.Passes)); err != nil {
				return err
			}
			if _, err := o.Source.Cancel(ctx, ref); err != nil {
				return fmt.Errorf("cancel: %w", err)
			}
			deadline = time.Now().Add(o.BootTimeout)
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(o.Poll):
		}
	}

	if last.Status != "completed" {
		why := "cancelled at the deadline"
		if last.Status == "failed" {
			why = "the stream broke"
			if faulted {
				why = "the destination died mid-copy"
			}
		}
		if err := r.to(RollingBack, why+"; checking the source still runs the guest"); err != nil {
			return err
		}
		from, to, _, err := o.advances(ctx, o.Source)
		if err != nil {
			return fmt.Errorf("rollback: %w", err)
		}
		r.set(func() {
			r.GuestOn, r.CountFrom, r.CountTo = "source", from, to
			r.Summary = "Rolled back: " + why + ". The guest never left the source and is still executing."
		})
		return r.to(RolledBack, "source is running")
	}

	if err := r.to(Switchover, fmt.Sprintf("guest paused %d ms while the last pages and device state moved", last.DowntimeMs)); err != nil {
		return err
	}
	r.set(func() { r.DowntimeMS = last.DowntimeMs })
	if err := r.to(Verifying, "destination must be running and its guest counter must rise"); err != nil {
		return err
	}
	from, to, _, err := o.advances(ctx, o.Dest)
	if err != nil {
		return fmt.Errorf("verify destination: %w", err)
	}
	src, err := o.Source.Status(ctx, ref)
	if err != nil {
		return fmt.Errorf("verify source: %w", err)
	}
	if src.RunState == "running" {
		return fmt.Errorf("guest is running on both hosts")
	}
	r.set(func() {
		r.GuestOn, r.CountFrom, r.CountTo = "destination", from, to
		r.Summary = fmt.Sprintf("Moved with %d ms of pause. Destination is running; source is %q.", last.DowntimeMs, src.RunState)
	})
	return r.to(Completed, "source domain can be removed")
}
