// Package web serves the page and runs the lab for it. It keeps nothing a visitor sent: finished
// grids stay in a small cache in memory until others push them out.
package web

import (
	"context"
	"crypto/sha256"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"net/http"
	"slices"
	"sync"
	"time"

	"controller-crash-point-lab/internal/controller"
	"controller-crash-point-lab/internal/lab"
	"controller-crash-point-lab/internal/scenario"
)

//go:embed static
var static embed.FS

const (
	maxBody    = 2 * scenario.MaxBytes
	maxWaiting = 16
	maxGrids   = 40
	timeLimit  = 90 * time.Second
)

// guards in the order of the page, each with the switch that turns it.
var guards = []struct {
	name string
	flip func(*controller.Guards)
}{
	{"claimFirst", func(g *controller.Guards) { g.ClaimFirst = !g.ClaimFirst }},
	{"versionCheck", func(g *controller.Guards) { g.VersionCheck = !g.VersionCheck }},
	{"fence", func(g *controller.Guards) { g.Fence = !g.Fence }},
	{"liveCheck", func(g *controller.Guards) { g.LiveCheck = !g.LiveCheck }},
}

type Server struct {
	turn    chan struct{} // one exploration at a time: it uses every core it gets
	waiting chan struct{}
	mu      sync.Mutex
	grids   map[string]*lab.Report
	age     []string
}

func New() http.Handler {
	s := &Server{turn: make(chan struct{}, 1), waiting: make(chan struct{}, maxWaiting), grids: map[string]*lab.Report{}}
	files, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprintln(w, "ok") })
	mux.HandleFunc("GET /api/samples/{name}", sample)
	mux.HandleFunc("POST /api/explore", s.explore)
	mux.HandleFunc("POST /api/replay", s.replay)
	mux.Handle("GET /", http.FileServerFS(files))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Cache-Control", "private, no-store")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Content-Security-Policy", "default-src 'self'; frame-ancestors 'self'")
		mux.ServeHTTP(w, r)
	})
}

func refuse(w http.ResponseWriter, code int, err error) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(map[string]string{"error": err.Error()})
}

func sample(w http.ResponseWriter, r *http.Request) {
	text, ok := scenario.Sample(r.PathValue("name"))
	if !ok {
		refuse(w, http.StatusNotFound, errors.New("there is no such sample"))
		return
	}
	w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	fmt.Fprint(w, text)
}

type request struct {
	Manifests string            `json:"manifests"`
	Guards    controller.Guards `json:"guards"`
	Schedule  lab.Schedule      `json:"schedule"`
}

func read(w http.ResponseWriter, r *http.Request) (req request, s lab.Scenario, ok bool) {
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody))
	if err := dec.Decode(&req); err != nil {
		why := errors.New("the request is not the JSON this page sends")
		if tooLong := (*http.MaxBytesError)(nil); errors.As(err, &tooLong) {
			why = fmt.Errorf("the manifests are longer than %d KB", scenario.MaxBytes>>10)
		}
		refuse(w, http.StatusUnprocessableEntity, why)
		return req, s, false
	}
	s, err := scenario.Parse(req.Manifests)
	if err != nil {
		refuse(w, http.StatusUnprocessableEntity, err)
		return req, s, false
	}
	return req, s, true
}

func (s *Server) replay(w http.ResponseWriter, r *http.Request) {
	req, sc, ok := read(w, r)
	if !ok {
		return
	}
	if p := req.Schedule; p.Write < 1 || !slices.Contains(lab.Faults, p.Fault) || p.Wake < lab.Settled {
		refuse(w, http.StatusUnprocessableEntity, errors.New("a schedule needs a write from 1 on, a known fault and a wake point from -1 on"))
		return
	}
	run, err := lab.Replay(r.Context(), lab.InMemory, sc, req.Guards, req.Schedule)
	if err != nil {
		refuse(w, http.StatusUnprocessableEntity, err)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(run)
}

// Other is the same change with one guard switched the other way.
type Other struct {
	Guard   string   `json:"guard"`
	On      bool     `json:"on"`
	BadRuns int      `json:"badRuns"`
	Runs    int      `json:"runs"`
	Cost    lab.Cost `json:"cost"`
	// Bad names the cells that end in harm, as write text and fault, since a guard can move a write.
	Bad []string `json:"bad"`
}

type line struct {
	Writes []lab.Write `json:"writes,omitempty"`
	Cost   *lab.Cost   `json:"cost,omitempty"`
	Cell   *lab.Cell   `json:"cell,omitempty"`
	Report *lab.Report `json:"report,omitempty"`
	Other  *Other      `json:"other,omitempty"`
	Error  string      `json:"error,omitempty"`
	Done   bool        `json:"done,omitempty"`
}

// explore streams one JSON object a line: the writes, each cell as it is known, the totals, and then
// what each guard is worth.
func (s *Server) explore(w http.ResponseWriter, r *http.Request) {
	req, sc, ok := read(w, r)
	if !ok {
		return
	}
	select {
	case s.waiting <- struct{}{}:
		defer func() { <-s.waiting }()
	default:
		refuse(w, http.StatusTooManyRequests, errors.New("many people are running the lab right now; try again in a minute"))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), timeLimit)
	defer cancel()

	// The lab must not wait for a slow reader, so it writes into a channel that holds everything.
	lines := make(chan line, 4096)
	go func() {
		defer close(lines)
		if err := s.fill(ctx, sc, req, lines); err != nil {
			if errors.Is(err, context.DeadlineExceeded) {
				err = errors.New("this took too long here; run it on your own machine with cmd/crashlab")
			}
			lines <- line{Error: err.Error()}
			return
		}
		lines <- line{Done: true}
	}()
	w.Header().Set("Content-Type", "application/x-ndjson")
	w.Header().Set("X-Accel-Buffering", "no")
	enc, flush := json.NewEncoder(w), http.NewResponseController(w)
	for l := range lines {
		if enc.Encode(l) != nil {
			cancel()
		}
		if len(lines) == 0 {
			_ = flush.Flush()
		}
	}
}

func (s *Server) fill(ctx context.Context, sc lab.Scenario, req request, out chan<- line) error {
	main, err := s.grid(ctx, sc, req.Guards, &lab.Progress{
		Begin: func(writes []lab.Write, cost lab.Cost) { out <- line{Writes: writes, Cost: &cost} },
		Cell:  func(c lab.Cell) { out <- line{Cell: &c} },
	})
	if err != nil {
		return err
	}
	totals := *main
	totals.Cells = nil
	out <- line{Report: &totals}
	for _, g := range guards {
		other := req.Guards
		g.flip(&other)
		r, err := s.grid(ctx, sc, other, nil)
		if err != nil {
			return err
		}
		o := Other{Guard: g.name, On: on(other, g.name), BadRuns: r.BadRuns, Runs: r.Runs, Cost: r.Cost, Bad: []string{}}
		for _, c := range r.Cells {
			if c.Harm != nil {
				o.Bad = append(o.Bad, r.Writes[c.Write-1].Text+"|"+string(c.Fault))
			}
		}
		out <- line{Other: &o}
	}
	return nil
}

func on(g controller.Guards, name string) bool {
	return map[string]bool{"claimFirst": g.ClaimFirst, "versionCheck": g.VersionCheck, "fence": g.Fence, "liveCheck": g.LiveCheck}[name]
}

// grid returns a finished grid from the cache or works it out. A cached one is told in full at once.
func (s *Server) grid(ctx context.Context, sc lab.Scenario, g controller.Guards, p *lab.Progress) (*lab.Report, error) {
	select {
	case s.turn <- struct{}{}:
		defer func() { <-s.turn }()
	case <-ctx.Done():
		return nil, ctx.Err()
	}
	key := fmt.Sprintf("%x", sha256.Sum256(fmt.Appendf(nil, "%#v %v", sc, g)))
	s.mu.Lock()
	r := s.grids[key]
	s.mu.Unlock()
	if r != nil {
		if p != nil {
			p.Begin(r.Writes, r.Cost)
			for _, c := range r.Cells {
				p.Cell(c)
			}
		}
		return r, nil
	}
	r, err := lab.Explore(ctx, lab.InMemory, sc, g, p)
	if err != nil {
		return nil, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.grids[key] = r
	if s.age = append(s.age, key); len(s.age) > maxGrids {
		delete(s.grids, s.age[0])
		s.age = s.age[1:]
	}
	return r, nil
}
