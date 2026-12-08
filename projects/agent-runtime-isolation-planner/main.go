package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net"
	"net/http"
	"os"
	"strings"
	"time"
)

//go:embed web
var webFS embed.FS

type server struct{ llm *LLM }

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

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"status": "ok", "samples": len(samples), "model_gateway": s.llm.Base != ""})
	})
	mux.HandleFunc("GET /api/samples", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, samples) })
	mux.HandleFunc("GET /api/fleet", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, regions) })
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, RunEval()) })
	mux.HandleFunc("POST /api/plan", func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
		var req PlanReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeJSON(w, 400, map[string]string{"error": "bad request body"})
			return
		}
		req.Visitor = visitor(r)
		writeJSON(w, 200, MakePlan(req, s.llm))
	})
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
	s := &server{llm: &LLM{Base: os.Getenv("LLM_GATEWAY_URL"), Client: &http.Client{Timeout: 80 * time.Second}}}
	srv := &http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 5 * time.Second}
	fmt.Println("listening on :" + port)
	if err := srv.ListenAndServe(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
