// Package web is the REST API and the single page in front of the control plane.
package web

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"sync"
	"time"

	"vmplacementdesk/internal/migrate"
	"vmplacementdesk/internal/place"
)

//go:embed static
var static embed.FS

// Server runs one migration at a time: each one is two real QEMU processes.
type Server struct {
	Migrate func(context.Context, *migrate.Run)
	mu      sync.Mutex
	runs    map[string]*migrate.Run
	order   []string
	active  string
	next    int
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, err error) {
	reply(w, code, map[string]string{"error": err.Error()})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096))
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		fail(w, http.StatusBadRequest, fmt.Errorf("bad request body: %w", err))
		return false
	}
	return true
}

func (s *Server) Handler() http.Handler {
	s.runs = map[string]*migrate.Run{}
	fleet := place.Sample()
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/fleet", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"hosts": fleet.Hosts, "vms": fleet.VMs, "usage": fleet.Usage(), "policies": place.Policies,
			"cpu_overcommit": place.CPUOvercommit, "reserved_mem_gb": place.ReservedMemGB})
	})
	mux.HandleFunc("POST /api/place", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			place.VM
			Policy string `json:"policy"`
		}
		if !decode(w, r, &in) {
			return
		}
		in.VM.Name, in.VM.Host = "new-vm", ""
		d, err := fleet.Place(in.VM, in.Policy)
		if err != nil {
			fail(w, 422, err)
			return
		}
		xml := ""
		if d.Host != "" {
			xml = place.DomainXML(in.VM)
		}
		reply(w, 200, map[string]any{"decision": d, "domain_xml": xml})
	})
	mux.HandleFunc("POST /api/drain", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Host     string `json:"host"`
			Policy   string `json:"policy"`
			Parallel int    `json:"parallel"`
			LinkGbit int    `json:"link_gbit"`
		}
		if !decode(w, r, &in) {
			return
		}
		d, err := fleet.PlanDrain(in.Host, in.Policy, in.Parallel, in.LinkGbit)
		if err != nil {
			fail(w, 422, err)
			return
		}
		reply(w, 200, d)
	})
	mux.HandleFunc("GET /api/compare", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, fleet.Compare(40))
	})
	mux.HandleFunc("POST /api/migrations", s.start)
	mux.HandleFunc("GET /api/migrations/{id}", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		run := s.runs[r.PathValue("id")]
		s.mu.Unlock()
		if run == nil {
			fail(w, 404, fmt.Errorf("no such migration (the service may have restarted)"))
			return
		}
		reply(w, 200, run.Snapshot())
	})
	pages, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(pages))
	return mux
}

func (s *Server) start(w http.ResponseWriter, r *http.Request) {
	var p migrate.Params
	if !decode(w, r, &p) {
		return
	}
	if err := p.Validate(); err != nil {
		fail(w, 422, err)
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.active != "" {
		reply(w, 409, map[string]string{"error": "a migration is already running; showing that one", "id": s.active})
		return
	}
	s.next++
	id := fmt.Sprintf("mig-%d-%d", time.Now().Unix(), s.next)
	run := migrate.NewRun(id, p)
	s.runs[id], s.active = run, id
	if s.order = append(s.order, id); len(s.order) > 20 {
		delete(s.runs, s.order[0])
		s.order = s.order[1:]
	}
	go func() {
		ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
		defer cancel()
		s.Migrate(ctx, run)
		s.mu.Lock()
		s.active = ""
		s.mu.Unlock()
	}()
	reply(w, 202, map[string]string{"id": id})
}
