package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"sync"
	"syscall"
	"time"
)

// Agones gives a game server up after failureThreshold periods without Health()
// (5 s and 3 by default). The same rule here, with a shorter period.
const (
	beatPeriod    = 500 * time.Millisecond
	beatThreshold = 3
	giveUpAfter   = beatPeriod * beatThreshold
	freezeExtra   = 2 * time.Second
)

const slots = 3

var slotNames = [slots]string{"Server A", "Server B", "Server C"}

// server is the parent's view of one match server process.
type server struct {
	cmd     *exec.Cmd
	stdin   io.WriteCloser
	socket  string
	ready   bool
	givenUp bool
	dead    bool // killed by the visitor
	frozen  bool
}

// Room is one visitor's match: three server processes and four bots.
type Room struct {
	id     string
	store  *Store
	url    string
	dir    string
	ctx    context.Context
	cancel context.CancelFunc
	begun  time.Time

	mu      sync.Mutex
	touched time.Time
	servers [slots]*server
	spawned int
	owner   int
	epoch   int64
	view    [players]tickMsg
	inc     *incident
	runs    []run
	closed  bool
}

func newRoom(id, storeURL string, store *Store) (*Room, error) {
	dir, err := os.MkdirTemp("", "m")
	if err != nil {
		return nil, err
	}
	ctx, cancel := context.WithCancel(context.Background())
	r := &Room{id: id, store: store, url: storeURL, dir: dir, ctx: ctx, cancel: cancel,
		begun: time.Now(), touched: time.Now(), epoch: 1}
	st, _ := json.Marshal(newState())
	if err := store.Create(ctx, id, 0, defaultInterval, st); err != nil {
		r.close()
		return nil, err
	}
	r.mu.Lock()
	for i := range r.servers {
		if err := r.spawn(i); err != nil {
			r.mu.Unlock()
			r.close()
			return nil, err
		}
	}
	r.mu.Unlock()
	for i := 0; i < players; i++ {
		go (&bot{room: r, id: i}).run(ctx)
	}
	go r.watch()
	return r, nil
}

// spawn starts a fresh process in a slot. The caller holds r.mu.
func (r *Room) spawn(i int) error {
	r.store.forgetBeat(r.ctx, r.id, i) // the old process's last beat is not this one's
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	r.spawned++
	sock := filepath.Join(r.dir, strconv.Itoa(r.spawned))
	cmd := exec.Command(exe, "gameserver", r.id, strconv.Itoa(i), sock, r.url)
	cmd.Env = append(os.Environ(), "GOMAXPROCS=1", "GOMEMLIMIT=8MiB", "GOGC=50")
	cmd.Stderr = os.Stderr
	in, err := cmd.StdinPipe()
	if err != nil {
		return err
	}
	out, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	if err := cmd.Start(); err != nil {
		return err
	}
	s := &server{cmd: cmd, stdin: in, socket: sock}
	r.servers[i] = s
	go func() {
		lines := bufio.NewScanner(out)
		for lines.Scan() {
			var e serverEvent
			if json.Unmarshal(lines.Bytes(), &e) == nil {
				r.event(i, s, e)
			}
		}
		_ = cmd.Wait()
		r.mu.Lock()
		s.dead = true // however it ended, it is replaced
		r.mu.Unlock()
	}()
	return nil
}

func (r *Room) socket(i int) string {
	r.mu.Lock()
	defer r.mu.Unlock()
	if i < 0 || i >= slots || r.servers[i] == nil || !r.servers[i].ready || r.servers[i].dead {
		return ""
	}
	return r.servers[i].socket
}

func (r *Room) close() {
	r.cancel()
	r.mu.Lock()
	r.closed = true
	for _, s := range r.servers {
		if s != nil {
			_ = s.cmd.Process.Kill() // SIGKILL also ends a stopped process
		}
	}
	r.mu.Unlock()
	_ = os.RemoveAll(r.dir)
	_ = r.store.Delete(context.Background(), r.id)
}

// watch is the allocator: it reads heartbeats and moves a match off a silent server.
func (r *Room) watch() {
	t := time.NewTicker(25 * time.Millisecond)
	defer t.Stop()
	for {
		select {
		case <-r.ctx.Done():
			return
		case <-t.C:
			r.check()
		}
	}
}

func (r *Room) check() {
	var beats [slots]int64
	for i := range beats {
		beats[i] = r.store.LastBeat(r.ctx, r.id, i)
	}
	now, ms := time.Now(), monoMs()
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.closed {
		return
	}
	fresh := func(i int) bool {
		return beats[i] > 0 && ms-beats[i] < giveUpAfter.Milliseconds()
	}
	for i, s := range r.servers {
		if s.ready && !s.givenUp && beats[i] > 0 && !fresh(i) {
			s.givenUp = true
			if i == r.owner && r.inc != nil && r.inc.phase == phaseRecovering {
				r.inc.LastBeat, r.inc.GivenUp = beats[i], ms
			}
		}
	}
	for i, s := range r.servers {
		if s.givenUp && !s.dead && !s.frozen && i != r.owner && fresh(i) {
			s.givenUp = false // it beats again, so it is a spare again
		}
	}
	if r.servers[r.owner].givenUp {
		if r.inc == nil || r.inc.phase == phaseDone {
			r.inc = r.newIncident("lost")
			r.inc.LastBeat, r.inc.GivenUp = beats[r.owner], ms
		}
		for i, s := range r.servers {
			if i != r.owner && s.ready && !s.givenUp && !s.dead && fresh(i) {
				epoch, ok, err := r.store.Move(r.ctx, r.id, r.epoch, i)
				if err == nil && ok {
					r.inc.From, r.inc.To = r.owner, i
					r.owner, r.epoch = i, epoch
				}
				break
			}
		}
	}
	r.advance(now)
}

func (r *Room) event(i int, s *server, e serverEvent) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.servers[i] != s {
		return
	}
	switch e.Kind {
	case "ready":
		s.ready = true
	case "loaded":
		if r.inc != nil && r.inc.phase == phaseRecovering && i == r.inc.To {
			r.inc.Loaded = e.Ms
		}
	case "holding":
		if r.inc != nil && r.inc.Kind == "freeze" && i == r.inc.From {
			// SIGSTOP: the process is not dead, it just does not run.
			if s.cmd.Process.Signal(syscall.SIGSTOP) == nil {
				s.frozen = true
				r.inc.Pressed = monoMs()
				r.inc.held = e.State
			}
		}
	case "refused":
		if r.inc != nil && r.inc.phase == phaseWaking && i == r.inc.From {
			if e.State != nil {
				var live State
				for p, t := range r.view {
					live.Tick, live.Players[p] = max(live.Tick, t.Tick), t.Player
				}
				r.inc.Refused = &refusal{At: e.Ms, Sent: e.Epoch, Current: e.Current, Old: *e.State, Live: live}
			}
		}
	}
}

func (r *Room) seen(i int, t tickMsg) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.view[i] = t
}

var errBusy = errors.New("the match is still coming back; wait a moment")

// idle says why no server can be stopped right now. The caller holds r.mu.
func (r *Room) idle() error {
	if r.inc != nil && r.inc.phase != phaseDone {
		return errBusy
	}
	for _, v := range r.view {
		if v.Epoch != r.epoch || v.Tick == 0 {
			return errors.New("the match is still starting; wait a moment")
		}
	}
	for i, s := range r.servers {
		if i != r.owner && s.ready && !s.givenUp && !s.dead {
			return nil
		}
	}
	return errors.New("no spare server is ready yet; wait a moment")
}

// Kill ends the server under the match with SIGKILL.
func (r *Room) Kill() error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if err := r.idle(); err != nil {
		return err
	}
	s := r.servers[r.owner]
	r.inc = r.newIncident("kill")
	r.inc.Pressed = monoMs()
	s.dead = true
	return s.cmd.Process.Signal(syscall.SIGKILL)
}

// Freeze asks the server to take a snapshot and then stops it before the write.
func (r *Room) Freeze() error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if err := r.idle(); err != nil {
		return err
	}
	r.inc = r.newIncident("freeze")
	_, err := io.WriteString(r.servers[r.owner].stdin, "hold\n")
	return err
}

// SetInterval changes how often the running match is saved, and returns once the
// server has saved under the new setting.
func (r *Room) SetInterval(ticks int) error {
	r.mu.Lock()
	err := r.idle()
	r.mu.Unlock()
	if err != nil {
		return err
	}
	if err := r.store.SetInterval(r.ctx, r.id, ticks); err != nil {
		return err
	}
	for i := 0; i < 50; i++ {
		if m, err := r.store.Load(r.ctx, r.id); err == nil && m.Applied == ticks {
			return nil
		}
		time.Sleep(20 * time.Millisecond)
	}
	return errors.New("the server has not saved with the new setting yet; try again")
}
