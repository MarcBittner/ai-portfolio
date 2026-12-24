// Package site serves the page and runs attacks for its visitors, each with its own processes and schema.
package site

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"

	"consentpath/internal/engine"
	"consentpath/internal/gatekeep"
	"consentpath/internal/releases"
)

type Config struct {
	Gatekeep, CPA string // the two programs
	Files         string // folder with api.yaml, rules.yaml and actors.yaml
	Web           string // the exported page
	DatabaseURL   string
	Budget        time.Duration
	Limit         time.Duration // every process of a run is gone after this
	Pause         time.Duration // between two steps of a replay, for the reader
	Gateway       string
	Slots         int // searches (attacks and fixes) at the same time
}

const (
	maxRuns    = 2 // process pairs at once, searches and replays together
	maxWaiting = 20
	maxKept    = 60
	keepFor    = 30 * time.Minute
	leftAfter  = 20 * time.Second // a visitor who stopped asking has left
)

type job struct {
	id, kind, release string
	flags             gatekeep.Flags
	plan              jobPlan

	mu       sync.Mutex
	state    string // waiting, running, done, failed
	why      string
	events   []json.RawMessage
	progress json.RawMessage
	findings []*engine.Finding
	asked    time.Time
	ended    time.Time
	cancel   context.CancelFunc
}

type jobPlan struct {
	proof *engine.Proof
	fix   *releases.Fix
	known []string // rules that were already broken before the fix
}

func (j *job) add(kind string, data any) {
	raw, err := json.Marshal(map[string]any{"type": kind, "data": data})
	if err != nil {
		return
	}
	j.mu.Lock()
	defer j.mu.Unlock()
	j.events = append(j.events, raw)
}

func (j *job) finish(state, why string) {
	j.mu.Lock()
	defer j.mu.Unlock()
	j.state, j.why, j.ended = state, why, time.Now()
}

type Site struct {
	Config
	ctx context.Context

	mu      sync.Mutex
	jobs    map[string]*job
	waiting []*job
	running int
	// searching counts the running attacks and fixes, which need the processor to themselves.
	searching int
	count     int
	clean     *Clean

	model model
}

// Clean is the last measured result on the release without holes.
type Clean struct {
	FalseAlarms int   `json:"false_alarms"`
	Calls       int64 `json:"calls"`
	Sequences   int64 `json:"sequences"`
}

func New(ctx context.Context, c Config) (*Site, error) {
	if c.Slots == 0 {
		c.Slots = 2
	}
	s := &Site{Config: c, ctx: ctx, jobs: map[string]*job{}}
	if err := s.dropAll(ctx); err != nil {
		return nil, err
	}
	go s.sweep()
	s.askModel()
	return s, nil
}

func (s *Site) start(j *job) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.waiting) >= maxWaiting {
		return errors.New("too many visitors are waiting; try again in a minute")
	}
	s.count++
	j.id = fmt.Sprintf("%d-%s", s.count, randomID())
	j.state, j.asked = "waiting", time.Now()
	s.jobs[j.id] = j
	s.waiting = append(s.waiting, j)
	s.next()
	return nil
}

// next starts waiting runs while there is room. A replay does not wait for a search: it is a few
// calls, and its reader is watching. Only one replay goes on at a time. The caller holds the lock.
func (s *Site) next() {
	for s.running < maxRuns {
		at := slices.IndexFunc(s.waiting, s.free)
		if at < 0 {
			return
		}
		j := s.waiting[at]
		s.waiting = slices.Delete(s.waiting, at, at+1)
		ctx, cancel := context.WithTimeout(s.ctx, s.Limit)
		j.mu.Lock()
		j.state, j.cancel = "running", cancel
		j.mu.Unlock()
		s.running++
		if j.search() {
			s.searching++
		}
		go func() {
			err := s.run(ctx, j)
			switch {
			case err == nil:
				j.finish("done", "")
			case errors.Is(ctx.Err(), context.DeadlineExceeded):
				j.finish("failed", fmt.Sprintf("The run was stopped after %s.", s.Limit))
			case ctx.Err() != nil:
				j.finish("failed", "The run was stopped.")
			default:
				log.Printf("run %s: %v", j.id, err)
				j.finish("failed", "The run could not be finished: "+err.Error())
			}
			cancel()
			s.mu.Lock()
			s.running--
			if j.search() {
				s.searching--
			}
			s.next()
			s.mu.Unlock()
		}()
	}
}

func (j *job) search() bool { return j.kind != "steps" }

func (s *Site) free(j *job) bool {
	if j.search() {
		return s.searching < s.Slots
	}
	return s.running == s.searching
}

// place counts the runs of the same sort that are in front.
func (s *Site) place(j *job) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	n := 0
	for _, x := range s.waiting {
		if x.search() == j.search() {
			n++
		}
		if x == j {
			return n
		}
	}
	return 0
}

// sweep forgets old runs, and stops runs whose visitor has gone.
func (s *Site) sweep() {
	tick := time.NewTicker(2 * time.Second)
	defer tick.Stop()
	for {
		select {
		case <-s.ctx.Done():
			return
		case <-tick.C:
		}
		s.mu.Lock()
		type old struct {
			id  string
			end time.Time
		}
		var ended []old
		for id, j := range s.jobs {
			j.mu.Lock()
			gone := time.Since(j.asked) > leftAfter
			switch {
			case j.state == "waiting" && gone:
				s.waiting = slices.DeleteFunc(s.waiting, func(x *job) bool { return x == j })
				delete(s.jobs, id)
			case j.state == "running" && gone:
				j.cancel()
			case !j.ended.IsZero():
				ended = append(ended, old{id, j.ended})
			}
			j.mu.Unlock()
		}
		slices.SortFunc(ended, func(a, b old) int { return b.end.Compare(a.end) })
		for i, o := range ended {
			if i >= maxKept || time.Since(o.end) > keepFor {
				delete(s.jobs, o.id)
			}
		}
		s.mu.Unlock()
	}
}

func (s *Site) forget(ids []string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, id := range ids {
		j := s.jobs[id]
		if j == nil {
			continue
		}
		s.waiting = slices.DeleteFunc(s.waiting, func(x *job) bool { return x == j })
		j.mu.Lock()
		if j.cancel != nil {
			j.cancel()
		}
		j.mu.Unlock()
		delete(s.jobs, id)
	}
}

func (s *Site) db(ctx context.Context) (*pgx.Conn, error) { return pgx.Connect(ctx, s.DatabaseURL) }

func (s *Site) dropAll(ctx context.Context) error {
	c, err := s.db(ctx)
	if err != nil {
		return err
	}
	defer c.Close(ctx)
	rows, err := c.Query(ctx, `SELECT nspname FROM pg_namespace WHERE nspname LIKE 'cpa\_run\_%'`)
	if err != nil {
		return err
	}
	names, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil {
		return err
	}
	for _, n := range names {
		if _, err := c.Exec(ctx, "DROP SCHEMA "+pgx.Identifier{n}.Sanitize()+" CASCADE"); err != nil {
			return err
		}
	}
	return nil
}

func (s *Site) drop(schema string) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	c, err := s.db(ctx)
	if err == nil {
		defer c.Close(ctx)
		_, err = c.Exec(ctx, "DROP SCHEMA IF EXISTS "+pgx.Identifier{schema}.Sanitize()+" CASCADE")
	}
	if err != nil {
		log.Printf("schema %s stays behind: %v", schema, err)
	}
}

// release starts one build of the service. The flag file is gone before the service answers its first call.
func (s *Site) release(ctx context.Context, dir, schema string, flags gatekeep.Flags) (address string, stop func(), err error) {
	file := filepath.Join(dir, "release")
	if err := os.WriteFile(file, []byte(flags.String()), 0o600); err != nil {
		return "", nil, err
	}
	cmd := exec.CommandContext(ctx, s.Gatekeep, "-listen", "127.0.0.1:0", "-schema", schema, "-flags", file, "-forget-flags")
	cmd.Env = []string{"DATABASE_URL=" + s.DatabaseURL, "GOMEMLIMIT=40MiB"}
	cmd.WaitDelay = 2 * time.Second
	var notes bytes.Buffer
	cmd.Stderr = &capped{&notes, 4096}
	out, err := cmd.StdoutPipe()
	if err != nil {
		return "", nil, err
	}
	if err := cmd.Start(); err != nil {
		return "", nil, err
	}
	stop = func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
	}
	line, err := bufio.NewReader(out).ReadString('\n')
	if err != nil {
		stop()
		return "", nil, fmt.Errorf("the service did not start: %s", strings.TrimSpace(notes.String()))
	}
	return strings.TrimSpace(line), stop, nil
}

type capped struct {
	w    io.Writer
	left int
}

func (c *capped) Write(p []byte) (int, error) {
	n := min(len(p), c.left)
	c.left -= n
	_, _ = c.w.Write(p[:n])
	return len(p), nil
}

func (s *Site) run(ctx context.Context, j *job) error {
	dir, err := os.MkdirTemp("", "cpa-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(dir)
	schema := "cpa_run_" + randomID()
	defer s.drop(schema)
	address, stop, err := s.release(ctx, dir, schema, j.flags)
	if err != nil {
		return err
	}
	defer stop()

	args := []string{"run", "--budget", s.Budget.String(), "--build", j.release}
	switch j.kind {
	case "attack":
		args = append(args, "--compare")
	case "steps":
		args = []string{"replay", "--pause", s.Pause.String()}
	}
	args = append(args, "--stream", "--target", address,
		"--openapi", filepath.Join(s.Files, "api.yaml"), "--rules", filepath.Join(s.Files, "rules.yaml"), "--actors", filepath.Join(s.Files, "actors.yaml"))
	if j.plan.proof != nil {
		raw, err := json.Marshal(j.plan.proof)
		if err != nil {
			return err
		}
		file := filepath.Join(dir, "proof.json")
		if err := os.WriteFile(file, raw, 0o600); err != nil {
			return err
		}
		args = append(args, "--proof", file)
	}
	if hints := s.model.hints(); hints != nil && j.kind == "attack" {
		file := filepath.Join(dir, "hints.yaml")
		if err := os.WriteFile(file, hints, 0o600); err != nil {
			return err
		}
		args = append(args, "--hints", file)
	}
	return s.attack(ctx, j, args)
}

// attack runs the command with an empty environment and passes its events on.
func (s *Site) attack(ctx context.Context, j *job, args []string) error {
	cmd := exec.CommandContext(ctx, s.CPA, args...)
	cmd.Env = []string{"GOMEMLIMIT=80MiB"}
	cmd.WaitDelay = 2 * time.Second
	var notes bytes.Buffer
	cmd.Stderr = &capped{&notes, 4096}
	out, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	if err := cmd.Start(); err != nil {
		return err
	}
	lines := bufio.NewReaderSize(out, 64<<10)
	finished := false
	for {
		line, err := lines.ReadBytes('\n')
		if err != nil {
			break
		}
		finished = s.take(j, line) || finished
	}
	err = cmd.Wait()
	var exit *exec.ExitError
	if errors.As(err, &exit) && exit.ExitCode() == 1 {
		err = nil // a rule was broken: that is a result
	}
	if err == nil && !finished {
		err = errors.New("the attacker ended without a result")
	}
	if err != nil && notes.Len() > 0 {
		err = errors.New(strings.TrimSpace(notes.String()))
	}
	return err
}

func (s *Site) take(j *job, line []byte) (last bool) {
	var e struct {
		Type string          `json:"type"`
		Data json.RawMessage `json:"data"`
	}
	if json.Unmarshal(line, &e) != nil {
		return false
	}
	j.mu.Lock()
	if e.Type == "progress" {
		j.progress = e.Data
		j.mu.Unlock()
		return false
	}
	if e.Type == "finding" {
		f := &engine.Finding{}
		if json.Unmarshal(e.Data, f) == nil {
			j.findings = append(j.findings, f)
		}
	}
	// "done" holds everything once more; the page needs only the parts it has not seen.
	if e.Type != "done" && e.Type != "search" {
		j.events = append(j.events, json.RawMessage(bytes.TrimSpace(line)))
	}
	j.mu.Unlock()
	switch e.Type {
	case "done":
		var ev evidence
		if json.Unmarshal(e.Data, &ev) == nil {
			s.conclude(j, ev, e.Data)
		}
		return true
	case "verdict":
		return j.kind == "steps"
	}
	return false
}

type evidence struct {
	Verdict  string                  `json:"verdict"`
	Search   engine.Summary          `json:"search"`
	Everyday []engine.EverydayResult `json:"everyday"`
	Proof    *engine.Recheck         `json:"earlier_proof"`
}

// Planted compares what was in the release with what the attacker found. The attacker never sees it.
type Planted struct {
	Hole  string `json:"hole"`
	Title string `json:"title"`
	Found bool   `json:"found"`
	MS    int64  `json:"ms"`
}

// FixResult is the verdict on a fix: it holds only if all four parts are true.
type FixResult struct {
	Holds       bool     `json:"holds"`
	ProofGone   bool     `json:"proof_gone"`
	RuleClean   bool     `json:"rule_clean"`
	EverydayOK  bool     `json:"everyday_ok"`
	NothingNew  bool     `json:"nothing_new"`
	StillOpen   []string `json:"still_open"` // other rules this release already broke
	New         []string `json:"new"`
	ProofRecord string   `json:"proof_record"`
}

func (s *Site) conclude(j *job, ev evidence, raw json.RawMessage) {
	if j.kind == "attack" {
		planted := []Planted{}
		for _, h := range releases.Holes {
			if j.flags[h.ID] != gatekeep.Open {
				continue
			}
			p := Planted{Hole: h.ID, Title: h.Title}
			for _, f := range ev.Search.Findings {
				if f.Rule.ID == h.Rule {
					p.Found, p.MS = true, f.FoundMS
				}
			}
			planted = append(planted, p)
		}
		j.add("planted", planted)
		if len(j.flags) == 0 {
			s.mu.Lock()
			s.clean = &Clean{len(ev.Search.Findings), ev.Search.Calls, ev.Search.Sequences}
			s.mu.Unlock()
		}
	}
	if j.kind == "fix" && ev.Proof != nil {
		j.add("fix", judgeFix(j.plan, ev))
	}
	j.mu.Lock()
	defer j.mu.Unlock()
	line, err := json.Marshal(map[string]any{"type": "done", "data": slim(raw)})
	if err == nil {
		j.events = append(j.events, line)
	}
}

func judgeFix(p jobPlan, ev evidence) FixResult {
	r := FixResult{EverydayOK: true, RuleClean: true, StillOpen: []string{}, New: []string{}, ProofRecord: ev.Proof.Record}
	r.ProofGone = ev.Proof.Valid && ev.Proof.Broke == 0 && ev.Proof.Tries > 0
	for _, e := range ev.Everyday {
		r.EverydayOK = r.EverydayOK && e.Works
	}
	for _, f := range ev.Search.Findings {
		switch {
		case f.Rule.ID == p.fix.Rule:
			r.RuleClean = false
		case slices.Contains(p.known, f.Rule.ID):
			r.StillOpen = append(r.StillOpen, f.Rule.ID)
		default:
			r.New = append(r.New, f.Rule.ID)
		}
	}
	r.NothingNew = len(r.New) == 0
	r.Holds = r.ProofGone && r.RuleClean && r.EverydayOK && r.NothingNew
	return r
}

// slim leaves the findings out of the final event, because each was sent when it was proved.
func slim(raw json.RawMessage) any {
	var m map[string]any
	if json.Unmarshal(raw, &m) != nil {
		return nil
	}
	if search, ok := m["search"].(map[string]any); ok {
		delete(search, "findings")
	}
	delete(m, "random_order")
	delete(m, "everyday")
	delete(m, "earlier_proof")
	return m
}
