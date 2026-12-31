package main

import (
	"io"
	"syscall"
	"time"
)

const (
	phaseRecovering = "recovering"
	phaseWaking     = "waking" // players are back; the frozen server has to wake
	phaseDone       = "done"
)

const recoveryLimit = 15 * time.Second

type backIn struct {
	At            int64
	Before, After Player
	LostTicks     int
	Twice         bool
}

type refusal struct {
	At            int64
	Sent, Current int64
	Old, Live     State // the refused copy, and the match the players are in
}

// incident is what happened after one press, measured as it happens.
type incident struct {
	Kind     string // kill, freeze, lost
	phase    string
	From, To int
	Interval int
	Started  time.Time
	Pressed  int64
	LastBeat int64
	GivenUp  int64
	Loaded   int64
	Back     [players]*backIn
	BackAll  time.Time
	Woke     int64
	Refused  *refusal
	Failed   bool
	held     *State
}

// run is one line in the visitor's own comparison of settings.
type run struct {
	Kind        string
	Interval    int
	LostSeconds float64
}

// newIncident is called with r.mu held.
func (r *Room) newIncident(kind string) *incident {
	interval := defaultInterval
	if m, err := r.store.Load(r.ctx, r.id); err == nil {
		interval = m.Applied
	}
	return &incident{Kind: kind, phase: phaseRecovering, From: r.owner, To: -1, Interval: interval, Started: time.Now()}
}

func (r *Room) back(player int, before, after tickMsg, twice bool) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.inc == nil || r.inc.phase != phaseRecovering || r.inc.Back[player] != nil {
		return
	}
	r.inc.Back[player] = &backIn{At: time.Now().UnixMilli(), Before: before.Player, After: after.Player,
		LostTicks: max(0, before.Tick-after.Tick), Twice: twice}
}

// advance moves the incident on. It is called with r.mu held.
func (r *Room) advance(now time.Time, fresh func(int) bool) {
	inc := r.inc
	// A dead server is replaced once the players are back.
	if inc == nil || inc.phase == phaseDone {
		for i, s := range r.servers {
			if s.dead && i != r.owner { // an owner is moved away from first
				_ = r.spawn(i)
			} else if s.givenUp && !s.frozen && fresh(i) {
				s.givenUp = false
			}
		}
		return
	}
	if now.Sub(inc.Started) > recoveryLimit {
		inc.phase, inc.Failed = phaseDone, true
		for _, s := range r.servers {
			if s.frozen {
				s.frozen = false
				_ = s.cmd.Process.Signal(syscall.SIGCONT)
				_, _ = io.WriteString(s.stdin, "go\n")
			}
		}
		return
	}
	old := r.servers[inc.From]
	switch inc.phase {
	case phaseRecovering:
		lost := 0
		for _, b := range inc.Back {
			if b == nil {
				return
			}
			lost = max(lost, b.LostTicks)
		}
		if inc.Loaded == 0 {
			return
		}
		inc.BackAll = now
		r.runs = append(r.runs, run{Kind: inc.Kind, Interval: inc.Interval, LostSeconds: seconds(lost)})
		if len(r.runs) > 6 {
			r.runs = r.runs[1:]
		}
		if inc.Kind == "freeze" {
			inc.phase = phaseWaking
		} else {
			inc.phase = phaseDone
		}
	case phaseWaking:
		// Let the new server play on for a moment, so the two states differ.
		if old.frozen && now.Sub(inc.BackAll) >= freezeExtra {
			old.frozen = false
			inc.Woke = now.UnixMilli()
			_ = old.cmd.Process.Signal(syscall.SIGCONT)
			_, _ = io.WriteString(old.stdin, "go\n")
		}
		if inc.Refused != nil {
			inc.phase = phaseDone
		}
	}
}
