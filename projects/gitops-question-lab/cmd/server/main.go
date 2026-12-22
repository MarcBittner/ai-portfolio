package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/gitops-question-lab/internal/lab"
)

//go:embed static
var static embed.FS

type runRequest struct {
	Lesson string `json:"lesson"`
	Git    string `json:"git"`
	App    string `json:"app"`
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func body(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(v); err != nil {
		reply(w, http.StatusBadRequest, map[string]string{"error": "send JSON under 64 KB"})
		return false
	}
	return true
}

func answer(w http.ResponseWriter, v any, err error) {
	if err != nil {
		reply(w, http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
		return
	}
	reply(w, http.StatusOK, v)
}

func routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/lessons", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]any{"lessons": lab.Lessons(), "feedback": lab.SeedFeedback})
	})
	mux.HandleFunc("POST /api/run", func(w http.ResponseWriter, r *http.Request) {
		var in runRequest
		if body(w, r, &in) {
			res, err := lab.Run(in.Lesson, in.Git, in.App)
			answer(w, res, err)
		}
	})
	mux.HandleFunc("POST /api/tutorial", func(w http.ResponseWriter, r *http.Request) {
		var in runRequest
		if body(w, r, &in) {
			md, err := lab.Tutorial(in.Lesson, in.Git, in.App)
			answer(w, map[string]string{"markdown": md}, err)
		}
	})
	mux.HandleFunc("POST /api/digest", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Items []lab.Feedback `json:"items"`
		}
		if body(w, r, &in) {
			md, err := lab.Digest(in.Items)
			answer(w, map[string]string{"markdown": md}, err)
		}
	})
	files, err := fs.Sub(static, "static")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
