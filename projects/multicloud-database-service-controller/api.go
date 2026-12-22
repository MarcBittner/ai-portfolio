package main

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"io"
	"io/fs"
	"net/http"
	"slices"
	"sync"
)

//go:embed static
var static embed.FS

const maxServices, maxSessions = 12, 300

type replay struct {
	hash [32]byte
	id   string
}

// world is one visitor's set of databases.
type world struct {
	services []*Service
	keys     map[string]replay
}

type server struct {
	mu     sync.Mutex
	worlds map[string]*world
	order  []string
}

func newWorld() *world {
	w := &world{keys: map[string]replay{}}
	for _, s := range []Spec{
		{"orders-prod", "production", "aws", "us-east-1", "large", 3, 500, 30, []string{"10.0.0.0/16"}},
		{"ledger-prod", "production", "azure", "westeurope", "medium", 3, 200, 35, []string{"10.40.0.0/16"}},
		{"reports-dev", "development", "gcp", "us-central1", "small", 1, 50, 7, []string{"10.8.0.0/16"}},
	} {
		w.add(s).Settle()
	}
	return w
}

func (w *world) add(s Spec) *Service {
	svc := &Service{ID: "db-" + random(4), Spec: s, Generation: 1, Condition: "Pending"}
	svc.Observed.Nodes = []*Node{}
	w.services = append(w.services, svc)
	return svc
}

func (w *world) find(id string) *Service {
	for _, s := range w.services {
		if s.ID == id {
			return s
		}
	}
	return nil
}

func random(n int) string {
	b := make([]byte, n)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

// world returns the caller's world, keyed by the X-Workspace header or a cookie.
func (s *server) world(r *http.Request) *world {
	key := r.Header.Get("X-Workspace")
	if c, err := r.Cookie("workspace"); key == "" && err == nil {
		key = c.Value
	}
	if len(key) > 64 {
		key = key[:64]
	}
	w, ok := s.worlds[key]
	if !ok {
		w = newWorld()
		s.worlds[key] = w
		s.order = append(s.order, key)
		if len(s.order) > maxSessions {
			delete(s.worlds, s.order[0])
			s.order = s.order[1:]
		}
	}
	return w
}

func reply(rw http.ResponseWriter, code int, v any) {
	rw.Header().Set("Content-Type", "application/json")
	rw.WriteHeader(code)
	_ = json.NewEncoder(rw).Encode(v)
}

func fail(rw http.ResponseWriter, code int, msg string, violations ...Violation) {
	reply(rw, code, map[string]any{"error": msg, "violations": violations})
}

func Handler() http.Handler {
	s := &server{worlds: map[string]*world{}}
	mux := http.NewServeMux()
	files, _ := fs.Sub(static, "static")
	web := http.FileServerFS(files)

	mux.HandleFunc("GET /health", func(rw http.ResponseWriter, _ *http.Request) { reply(rw, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /", func(rw http.ResponseWriter, r *http.Request) {
		if _, err := r.Cookie("workspace"); err != nil && r.URL.Path == "/" {
			http.SetCookie(rw, &http.Cookie{Name: "workspace", Value: random(16), Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode})
		}
		web.ServeHTTP(rw, r)
	})

	locked := func(h func(http.ResponseWriter, *http.Request, *world)) http.HandlerFunc {
		return func(rw http.ResponseWriter, r *http.Request) {
			r.Body = http.MaxBytesReader(rw, r.Body, 16<<10)
			// Read before locking, so a slow client cannot hold everyone else up.
			body, err := io.ReadAll(r.Body)
			if err != nil {
				fail(rw, 413, "request body is too large")
				return
			}
			r.Body = io.NopCloser(bytes.NewReader(body))
			s.mu.Lock()
			defer s.mu.Unlock()
			h(rw, r, s.world(r))
		}
	}
	one := func(h func(http.ResponseWriter, *http.Request, *Service)) http.HandlerFunc {
		return locked(func(rw http.ResponseWriter, r *http.Request, w *world) {
			svc := w.find(r.PathValue("id"))
			if svc == nil {
				fail(rw, 404, "no such service")
				return
			}
			h(rw, r, svc)
		})
	}

	mux.HandleFunc("GET /v1/catalog", func(rw http.ResponseWriter, _ *http.Request) {
		reply(rw, 200, map[string]any{"regions": regions, "sizes": sizes})
	})
	mux.HandleFunc("GET /v1/services", locked(func(rw http.ResponseWriter, _ *http.Request, w *world) {
		reply(rw, 200, w.services)
	}))
	mux.HandleFunc("POST /v1/services", locked(func(rw http.ResponseWriter, r *http.Request, w *world) {
		body, _ := io.ReadAll(r.Body)
		var spec Spec
		if err := json.Unmarshal(body, &spec); err != nil {
			fail(rw, 400, "body must be a JSON service spec")
			return
		}
		key, hash := r.Header.Get("Idempotency-Key"), sha256.Sum256(body)
		if old, ok := w.keys[key]; ok && key != "" {
			svc := w.find(old.id)
			if old.hash != hash || svc == nil {
				fail(rw, 409, "this Idempotency-Key was already used for a different request")
				return
			}
			rw.Header().Set("Idempotent-Replay", "true")
			reply(rw, 200, svc)
			return
		}
		if v := Validate(spec); len(v) > 0 {
			fail(rw, 422, "the request breaks platform rules", v...)
			return
		}
		if slices.ContainsFunc(w.services, func(x *Service) bool { return x.Spec.Name == spec.Name && x.Condition != "Deleted" }) {
			fail(rw, 409, "a service with that name already exists")
			return
		}
		w.services = slices.DeleteFunc(w.services, func(x *Service) bool { return x.Condition == "Deleted" })
		if len(w.services) >= maxServices {
			fail(rw, 429, "this demo holds 12 databases; delete one or press Reset")
			return
		}
		svc := w.add(spec)
		if key != "" && len(key) <= 128 && len(w.keys) < 100 {
			w.keys[key] = replay{hash, svc.ID}
		}
		reply(rw, 201, svc)
	}))
	mux.HandleFunc("GET /v1/services/{id}", one(func(rw http.ResponseWriter, _ *http.Request, svc *Service) { reply(rw, 200, svc) }))
	mux.HandleFunc("PATCH /v1/services/{id}", one(func(rw http.ResponseWriter, r *http.Request, svc *Service) {
		var p struct {
			Size                *string `json:"size"`
			Replicas            *int    `json:"replicas"`
			StorageGB           *int    `json:"storage_gb"`
			BackupRetentionDays *int    `json:"backup_retention_days"`
		}
		d := json.NewDecoder(r.Body)
		d.DisallowUnknownFields()
		if err := d.Decode(&p); err != nil {
			fail(rw, 400, "only size, replicas, storage_gb and backup_retention_days can change")
			return
		}
		if svc.Deleting {
			fail(rw, 409, "the service is being deleted")
			return
		}
		next := svc.Spec
		if p.Size != nil {
			next.Size = *p.Size
		}
		if p.Replicas != nil {
			next.Replicas = *p.Replicas
		}
		if p.StorageGB != nil {
			next.StorageGB = *p.StorageGB
		}
		if p.BackupRetentionDays != nil {
			next.BackupRetentionDays = *p.BackupRetentionDays
		}
		v := Validate(next)
		if next.StorageGB < svc.Spec.StorageGB {
			v = append(v, Violation{"storage_gb", "disks can grow but not shrink"})
		}
		if len(v) > 0 {
			fail(rw, 422, "the change breaks platform rules", v...)
			return
		}
		svc.Spec = next
		svc.Generation++
		svc.emit("Updating", "spec generation %d accepted", svc.Generation)
		reply(rw, 202, svc)
	}))
	mux.HandleFunc("DELETE /v1/services/{id}", one(func(rw http.ResponseWriter, _ *http.Request, svc *Service) {
		svc.Deleting = true
		reply(rw, 202, svc)
	}))
	mux.HandleFunc("POST /v1/services/{id}/reconcile", one(func(rw http.ResponseWriter, r *http.Request, svc *Service) {
		events := []Event{}
		if r.URL.Query().Get("until") == "settled" {
			events = svc.Settle()
		} else if e, done := svc.Reconcile(); !done {
			events = append(events, e)
		}
		reply(rw, 200, map[string]any{"events": events, "service": svc})
	}))
	mux.HandleFunc("POST /v1/services/{id}/faults", one(func(rw http.ResponseWriter, r *http.Request, svc *Service) {
		var f struct {
			Type string `json:"type"`
		}
		_ = json.NewDecoder(r.Body).Decode(&f)
		e, err := svc.Fault(f.Type)
		if err != nil {
			fail(rw, 409, err.Error())
			return
		}
		reply(rw, 200, map[string]any{"events": []Event{e}, "service": svc})
	}))
	mux.HandleFunc("GET /v1/services/{id}/events", one(func(rw http.ResponseWriter, _ *http.Request, svc *Service) {
		reply(rw, 200, append([]Event{}, svc.Events...))
	}))
	mux.HandleFunc("GET /v1/services/{id}/terraform", one(func(rw http.ResponseWriter, _ *http.Request, svc *Service) {
		rw.Header().Set("Content-Type", "application/json")
		_, _ = rw.Write(Terraform(svc.Spec))
	}))
	mux.HandleFunc("GET /v1/services/{id}/kubernetes", one(func(rw http.ResponseWriter, _ *http.Request, svc *Service) {
		rw.Header().Set("Content-Type", "text/yaml; charset=utf-8")
		_, _ = io.WriteString(rw, Kubernetes(svc.Spec))
	}))
	mux.HandleFunc("POST /v1/reset", locked(func(rw http.ResponseWriter, _ *http.Request, w *world) {
		*w = *newWorld()
		reply(rw, 200, w.services)
	}))
	return mux
}
