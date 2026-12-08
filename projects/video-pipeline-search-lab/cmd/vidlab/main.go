package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"vidlab/internal/answer"
	"vidlab/internal/corpus"
	"vidlab/internal/llm"
	"vidlab/internal/pipeline"
	"vidlab/internal/search"
)

//go:embed web
var webFS embed.FS

type server struct {
	chat llm.Chatter
	idx  map[string]*search.Index
	sem  chan struct{}
}

func newServer(chat llm.Chatter) *server {
	s := &server{chat: chat, idx: map[string]*search.Index{}, sem: make(chan struct{}, 3)}
	for _, t := range corpus.Tenants {
		s.idx[t] = search.Build(t)
	}
	return s
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	return r.RemoteAddr
}

var samples = []map[string]string{
	{"tenant": "warehouse", "q": "how do I check the forklift tires", "note": "answered, with the segment cited"},
	{"tenant": "warehouse", "q": "what makes a pallet jack fall through", "note": "paraphrase of the trailer floor segment"},
	{"tenant": "clinic", "q": "cannot afford the whole bill", "note": "paraphrase: the segment says payment plan"},
	{"tenant": "clinic", "q": "can I chew gum before surgery", "note": "second tenant"},
	{"tenant": "clinic", "q": "how do I check the forklift tires", "note": "another tenant's video: the system abstains"},
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/info", func(w http.ResponseWriter, _ *http.Request) {
		var st []string
		for _, x := range pipeline.Stages {
			n := x.Name
			if x.GPU {
				n += " (GPU)"
			}
			st = append(st, n)
		}
		cfg := pipeline.DefaultConfig()
		writeJSON(w, 200, map[string]any{"tenants": corpus.Tenants, "videos": corpus.Videos, "samples": samples, "stages": st,
			"modes": search.Modes, "gateway": s.chat != nil, "config": cfg})
	})
	mux.HandleFunc("GET /api/pipeline", func(w http.ResponseWriter, _ *http.Request) {
		cfg := pipeline.DefaultConfig()
		writeJSON(w, 200, map[string]any{"checkpoint": pipeline.Run(cfg, pipeline.Checkpoint), "whole_asset": pipeline.Run(cfg, pipeline.WholeAsset)})
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"rows": search.Eval(), "abstention": answer.Abstention()})
	})
	mux.HandleFunc("GET /api/search", s.search)
	mux.HandleFunc("POST /api/ask", s.ask)
	mux.HandleFunc("GET /metrics", s.metrics)
	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func (s *server) search(w http.ResponseWriter, r *http.Request) {
	ix := s.idx[r.URL.Query().Get("tenant")]
	if ix == nil {
		writeJSON(w, 400, map[string]string{"error": "unknown tenant"})
		return
	}
	q := r.URL.Query().Get("q")
	if len(q) == 0 || len(q) > 200 {
		writeJSON(w, 400, map[string]string{"error": "question must be 1 to 200 characters"})
		return
	}
	mode := search.Mode(r.URL.Query().Get("mode"))
	hits := ix.Search(q, mode, 5)
	if hits == nil && mode != search.BM25 {
		hits = []search.Hit{}
	}
	writeJSON(w, 200, map[string]any{"mode": mode, "hits": hits})
}

func (s *server) ask(w http.ResponseWriter, r *http.Request) {
	var in struct{ Tenant, Q string }
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&in); err != nil {
		writeJSON(w, 400, map[string]string{"error": "bad json"})
		return
	}
	ix := s.idx[in.Tenant]
	if ix == nil || len(in.Q) == 0 || len(in.Q) > 200 {
		writeJSON(w, 400, map[string]string{"error": "need a known tenant and a question of 1 to 200 characters"})
		return
	}
	select {
	case s.sem <- struct{}{}:
		defer func() { <-s.sem }()
	default:
		writeJSON(w, 429, map[string]string{"error": "three questions are already being answered; try again in a few seconds"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	writeJSON(w, 200, answer.Ask(ctx, s.chat, ix, in.Q, visitor(r)))
}

func (s *server) metrics(w http.ResponseWriter, _ *http.Request) {
	w.Header().Set("content-type", "text/plain; version=0.0.4")
	cfg := pipeline.DefaultConfig()
	for _, m := range []pipeline.Mode{pipeline.Checkpoint, pipeline.WholeAsset} {
		r := pipeline.Run(cfg, m)
		fmt.Fprintf(w, "vidlab_pipeline_wasted_cost_usd{mode=%q} %v\nvidlab_pipeline_cost_per_video_minute_usd{mode=%q} %v\nvidlab_pipeline_makespan_ticks{mode=%q} %d\nvidlab_pipeline_dead_lettered{mode=%q} %d\n",
			m, r.WastedCost, m, r.CostPerMinute, m, r.Makespan, m, len(r.DeadLettered))
	}
	for _, e := range search.Eval() {
		fmt.Fprintf(w, "vidlab_eval_mrr{mode=%q} %v\n", e.Mode, e.MRR)
	}
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		runEval()
		return
	}
	var chat llm.Chatter
	if c := llm.New(os.Getenv("LLM_GATEWAY_URL")); c != nil {
		chat = c
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Printf("listening on :%s (gateway=%v)", port, chat != nil)
	log.Fatal((&http.Server{Addr: ":" + port, Handler: newServer(chat).routes(), ReadHeaderTimeout: 5 * time.Second}).ListenAndServe())
}
