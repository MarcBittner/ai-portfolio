package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net/http"
	"os"
	"sync"
	"time"

	"rpcrouter/internal/lab"
	"rpcrouter/internal/llm"
	"rpcrouter/internal/node"
	"rpcrouter/internal/router"
)

//go:embed web
var web embed.FS

const requests = 600

// Shared by /rpc calls so the block height keeps advancing between them.
var liveChain = node.NewChain()

type server struct {
	model *llm.Client
	// One load test at a time: concurrent runs would distort each other's latency numbers.
	busy sync.Mutex

	mu      sync.Mutex
	reports map[string]lab.Report
	eval    *lab.EvalResult
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

type scenario struct {
	Fault node.Fault `json:"fault"`
	Node  string     `json:"node"`
}

func (s *server) report(ctx context.Context, sc scenario, fresh bool) (lab.Report, error) {
	key := string(sc.Fault) + "/" + sc.Node
	s.mu.Lock()
	rep, ok := s.reports[key]
	s.mu.Unlock()
	if ok && !fresh {
		return rep, nil
	}
	s.busy.Lock()
	defer s.busy.Unlock()
	rep, err := lab.Run(ctx, sc.Fault, sc.Node, requests)
	if err != nil || ctx.Err() != nil {
		return rep, fmt.Errorf("run failed: %w", firstErr(err, ctx.Err()))
	}
	s.mu.Lock()
	s.reports[key] = rep
	s.mu.Unlock()
	return rep, nil
}

func firstErr(a, b error) error {
	if a != nil {
		return a
	}
	return b
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(io.LimitReader(r.Body, 4096)).Decode(v); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid JSON body"})
		return false
	}
	return true
}

func (s *server) run(w http.ResponseWriter, r *http.Request) {
	var sc scenario
	if !decode(w, r, &sc) {
		return
	}
	rep, err := s.report(r.Context(), sc, true)
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
		return
	}
	writeJSON(w, http.StatusOK, rep)
}

const system = "You edit on-call notes. Rewrite the draft in at most 4 short plain sentences for an engineer who was just paged. Copy every node name and number exactly. Add nothing that is not in the draft."

func (s *server) explain(w http.ResponseWriter, r *http.Request) {
	var sc scenario
	if !decode(w, r, &sc) {
		return
	}
	rep, err := s.report(r.Context(), sc, false)
	if err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 80*time.Second)
	defer cancel()
	writeJSON(w, http.StatusOK, s.model.Ask(ctx, system, "Draft: "+rep.Note(), rep.Facts()+"\n"+rep.Note(), rep.Note(), "rpcrouter", 200))
}

// rpc serves one JSON-RPC call through the health-aware router, with the route attached.
func (s *server) rpc(w http.ResponseWriter, r *http.Request) {
	var req struct {
		ID     json.RawMessage `json:"id"`
		Method string          `json:"method"`
	}
	if !decode(w, r, &req) {
		return
	}
	fault, bad := node.Fault(r.URL.Query().Get("fault")), r.URL.Query().Get("node")
	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()
	var targets []router.Target
	for _, n := range node.Fleet(liveChain, bad, fault, time.Now().UnixNano()) {
		targets = append(targets, router.Target{Name: n.Name, Up: n})
	}
	rt := router.New(router.HealthAware, router.Defaults(), targets)
	rt.Start(ctx)
	res, err := rt.Do(ctx, req.Method)
	out := map[string]any{"jsonrpc": "2.0", "id": req.ID, "x_route": map[string]any{
		"node": res.Node, "attempts": res.Attempts, "hedged": res.Hedged, "ms": res.Latency.Milliseconds()}}
	if err != nil {
		out["error"] = map[string]any{"code": -32000, "message": err.Error()}
	} else {
		// The simulated fleet only models which block answered, so every method returns that height.
		out["result"] = fmt.Sprintf("0x%x", res.Block)
	}
	writeJSON(w, http.StatusOK, out)
}

func (s *server) evalHandler(w http.ResponseWriter, r *http.Request) {
	s.busy.Lock()
	defer s.busy.Unlock()
	s.mu.Lock()
	cached := s.eval
	s.mu.Unlock()
	if cached == nil {
		res := lab.Eval(context.WithoutCancel(r.Context()))
		cached = &res
		s.mu.Lock()
		s.eval = cached
		s.mu.Unlock()
	}
	writeJSON(w, http.StatusOK, cached)
}

func handler(s *server) http.Handler {
	static, err := fs.Sub(web, "web")
	if err != nil {
		panic(err)
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{"status": "ok", "model_gateway": s.model != nil})
	})
	mux.HandleFunc("GET /api/scenarios", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{"faults": node.Faults, "nodes": node.Names()})
	})
	mux.HandleFunc("POST /api/run", s.run)
	mux.HandleFunc("POST /api/explain", s.explain)
	mux.HandleFunc("GET /api/eval", s.evalHandler)
	mux.HandleFunc("POST /rpc", s.rpc)
	mux.Handle("GET /", http.FileServerFS(static))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	arg := ""
	if len(os.Args) > 1 {
		arg = os.Args[1]
	}
	switch arg {
	case "eval":
		res := lab.Eval(context.Background())
		for _, r := range res.Rows {
			fmt.Printf("%-10s %d/%d\n", r.Class, r.Correct, r.Cases)
		}
		if !res.Pass {
			log.Fatal("eval gate failed: a class is below 90%")
		}
		fmt.Println("eval gate passed")
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || resp.StatusCode != http.StatusOK {
			os.Exit(1)
		}
	default:
		s := &server{model: llm.New(os.Getenv("LLM_GATEWAY_URL")), reports: map[string]lab.Report{}}
		srv := &http.Server{Addr: ":" + port, Handler: handler(s), ReadHeaderTimeout: 5 * time.Second}
		log.Printf("listening on :%s", port)
		log.Fatal(srv.ListenAndServe())
	}
}
