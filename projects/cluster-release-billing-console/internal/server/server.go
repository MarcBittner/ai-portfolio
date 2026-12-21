// Package server is the HTTP face of the control-plane console.
package server

import (
	"encoding/json"
	"fmt"
	"net/http"
	"sync"

	"cpconsole/internal/cp"
)

const maxSessions = 300

type server struct {
	mu       sync.Mutex
	sessions map[string]*cp.World
}

func (s *server) world(id string) *cp.World {
	if len(id) > 64 {
		id = id[:64]
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if w := s.sessions[id]; w != nil {
		return w
	}
	if len(s.sessions) >= maxSessions {
		s.sessions = map[string]*cp.World{}
	}
	w := cp.NewWorld()
	s.sessions[id] = w
	return w
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

type req struct {
	Session string    `json:"session"`
	Tenant  string    `json:"tenant"`
	Name    string    `json:"name"`
	Cloud   string    `json:"cloud"`
	Region  string    `json:"region"`
	Size    string    `json:"size"`
	Env     string    `json:"env"`
	ID      string    `json:"id"`
	Freight string    `json:"freight"`
	Stage   string    `json:"stage"`
	Down    bool      `json:"down"`
	Count   int       `json:"count"`
	Copies  int       `json:"copies"`
	Event   *cp.Event `json:"event"`
}

func New(page []byte) http.Handler {
	s := &server{sessions: map[string]*cp.World{}}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		w.Write(page)
	})
	m.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		reply(w, 200, s.world(r.URL.Query().Get("session")).Snapshot())
	})
	act := func(path string, f func(w *cp.World, b req) (any, error)) {
		m.HandleFunc("POST /api/"+path, func(rw http.ResponseWriter, r *http.Request) {
			var b req
			if err := json.NewDecoder(http.MaxBytesReader(rw, r.Body, 4096)).Decode(&b); err != nil {
				reply(rw, 400, map[string]string{"error": "bad request"})
				return
			}
			out, err := f(s.world(b.Session), b)
			if err != nil {
				reply(rw, 409, map[string]string{"error": err.Error()})
				return
			}
			reply(rw, 200, out)
		})
	}
	ok := map[string]string{"status": "ok"}
	act("clusters", func(w *cp.World, b req) (any, error) {
		c, err := w.Create(b.Tenant, b.Name, b.Cloud, b.Region, b.Size, b.Env)
		return c, err
	})
	act("resize", func(w *cp.World, b req) (any, error) { return ok, w.Resize(b.ID, b.Size) })
	act("tick", func(w *cp.World, _ req) (any, error) { w.Advance(); return ok, nil })
	act("promote", func(w *cp.World, b req) (any, error) { return ok, w.Promote(b.Freight, b.Stage) })
	act("rollback", func(w *cp.World, b req) (any, error) { return ok, w.Rollback(b.Stage) })
	act("provider", func(w *cp.World, b req) (any, error) { w.SetProviderDown(b.Down); return ok, nil })
	act("flush", func(w *cp.World, _ req) (any, error) {
		n, err := w.Flush()
		return map[string]int{"delivered": n}, err
	})
	act("event", func(w *cp.World, b req) (any, error) {
		if b.Event == nil {
			return nil, fmt.Errorf("event missing")
		}
		return w.Ingest(*b.Event), nil
	})
	// A retry storm: Count distinct events, each delivered Copies times.
	act("storm", func(w *cp.World, b req) (any, error) {
		if b.Count < 1 || b.Count > 200 || b.Copies < 1 || b.Copies > 10 {
			return nil, fmt.Errorf("count 1-200, copies 1-10")
		}
		before := w.Stats()
		var wg sync.WaitGroup
		for c := 0; c < b.Copies; c++ {
			for i := 0; i < b.Count; i++ {
				wg.Add(1)
				go func(i int) {
					defer wg.Done()
					metric := cp.MetricOrder[i%3]
					w.Ingest(cp.Event{ID: fmt.Sprintf("storm-%s-%d", b.Stage, i), Cluster: "cl-001", Tenant: "acme-research", Metric: metric, Qty: int64(i%7 + 1), Period: cp.OpenPeriod})
				}(i)
			}
		}
		wg.Wait()
		after := w.Stats()
		return map[string]int{"sent": b.Count * b.Copies, "recorded": after.Recorded - before.Recorded, "duplicates": after.Dupes - before.Dupes}, nil
	})
	return m
}
