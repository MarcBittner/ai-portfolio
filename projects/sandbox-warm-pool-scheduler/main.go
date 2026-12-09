package main

import (
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io/fs"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

//go:embed web
var webFS embed.FS

const maxClusters = 300

type server struct {
	llm   *LLM
	mu    sync.Mutex
	byID  map[string]*Cluster
	order []string
}

func newServer(l *LLM) *server { return &server{llm: l, byID: map[string]*Cluster{}} }

func visitor(r *http.Request) string {
	if f := r.Header.Get("X-Forwarded-For"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func (s *server) create() (string, *Cluster) {
	b := make([]byte, 8)
	rand.Read(b)
	id := hex.EncodeToString(b)
	c := NewCluster()
	s.mu.Lock()
	defer s.mu.Unlock()
	s.byID[id] = c
	s.order = append(s.order, id)
	for len(s.order) > maxClusters {
		delete(s.byID, s.order[0])
		s.order = s.order[1:]
	}
	return id, c
}

func (s *server) get(id string) *Cluster {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.byID[id]
}

type in struct {
	C     string `json:"c"`
	Line  string `json:"line"`
	N     int    `json:"n"`
	Ms    int    `json:"ms"`
	Host  string `json:"host"`
	ID    string `json:"id"`
	From  string `json:"from"`
	To    string `json:"to"`
	On    bool   `json:"on"`
	Prof  string `json:"profile"`
	Facts string `json:"facts"`
}

// act decodes the body, finds the caller's own cluster and runs f on it.
func (s *server) act(f func(c *Cluster, q in, r *http.Request) (any, int)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, 16<<10)
		var q in
		if err := json.NewDecoder(r.Body).Decode(&q); err != nil {
			writeJSON(w, 400, map[string]string{"error": "bad request body"})
			return
		}
		c := s.get(q.C)
		if c == nil {
			writeJSON(w, 404, map[string]string{"error": "unknown cluster: reload the page"})
			return
		}
		v, code := f(c, q, r)
		writeJSON(w, code, v)
	}
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		n := len(s.byID)
		s.mu.Unlock()
		writeJSON(w, 200, map[string]any{"status": "ok", "clusters": n, "model_gateway": s.llm.Base != ""})
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, RunEval()) })
	mux.HandleFunc("POST /api/cluster", func(w http.ResponseWriter, r *http.Request) {
		id, c := s.create()
		writeJSON(w, 200, map[string]any{"c": id, "state": c.Snapshot()})
	})
	mux.HandleFunc("POST /api/state", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		return map[string]any{"state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/start", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		res := c.Start(q.Line)
		return map[string]any{"result": res, "state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/burst", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		if profileByName(q.Prof) == nil {
			return map[string]string{"error": "unknown profile"}, 400
		}
		return map[string]any{"burst": c.Burst(q.N, q.Prof), "state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/advance", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		c.Advance(q.Ms)
		return map[string]any{"state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/retire", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		if !c.Retire(q.ID) {
			return map[string]string{"error": "no such sandbox"}, 404
		}
		return map[string]any{"state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/fail-host", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		rep, ok := c.FailHost(q.Host)
		if !ok {
			return map[string]string{"error": "unknown or already failed host"}, 400
		}
		return map[string]any{"report": rep, "state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/probe", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		p, e := c.Probe(q.From, q.To)
		if e != "" {
			return map[string]string{"error": e}, 400
		}
		return map[string]any{"probe": p}, 200
	}))
	mux.HandleFunc("POST /api/matrix", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		return map[string]any{"matrix": c.CrossTenantMatrix()}, 200
	}))
	mux.HandleFunc("POST /api/isolation", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		c.SetIsolation(q.On)
		return map[string]any{"state": c.Snapshot()}, 200
	}))
	mux.HandleFunc("POST /api/explain", s.act(func(c *Cluster, q in, r *http.Request) (any, int) {
		if q.Facts == "" || len(q.Facts) > 600 {
			return map[string]string{"error": "facts missing or too long"}, 400
		}
		return map[string]any{"note": s.llm.Explain(q.Facts, visitor(r))}, 200
	}))
	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		rep := RunEval()
		fmt.Print(rep)
		if !rep.Gate {
			os.Exit(1)
		}
		return
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := newServer(&LLM{Base: os.Getenv("LLM_GATEWAY_URL"), Client: &http.Client{Timeout: 80 * time.Second}})
	srv := &http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 5 * time.Second}
	fmt.Println("listening on :" + port)
	if err := srv.ListenAndServe(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
