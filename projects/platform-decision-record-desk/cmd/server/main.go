package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"

	"decisiondesk/internal/advisor"
)

//go:embed static
var static embed.FS

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusInternalServerError
	switch {
	case errors.Is(err, advisor.ErrInvalid):
		code = http.StatusUnprocessableEntity
	case errors.Is(err, advisor.ErrNotFound):
		code = http.StatusNotFound
	}
	writeJSON(w, code, map[string]string{"error": err.Error()})
}

func newMux(st *advisor.Store) http.Handler {
	mux := http.NewServeMux()
	sub, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/catalog", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"criteria": advisor.Criteria, "standards": advisor.Standards, "scenarios": advisor.Scenarios})
	})
	mux.HandleFunc("POST /api/analyse", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Scenario string         `json:"scenario"`
			Weights  map[string]int `json:"weights"`
		}
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&in) != nil {
			writeJSON(w, 400, map[string]string{"error": "bad json"})
			return
		}
		sc, ok := advisor.FindScenario(in.Scenario)
		if !ok {
			writeJSON(w, 404, map[string]string{"error": "unknown scenario"})
			return
		}
		if err := advisor.ValidateWeights(in.Weights); err != nil {
			writeJSON(w, 422, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, 200, advisor.Analyse(sc, in.Weights))
	})
	mux.HandleFunc("GET /api/decisions", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, st.List())
	})
	mux.HandleFunc("POST /api/decisions", func(w http.ResponseWriter, r *http.Request) {
		var p advisor.Proposal
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&p) != nil {
			writeJSON(w, 400, map[string]string{"error": "bad json"})
			return
		}
		d, err := st.Propose(p)
		if err != nil {
			fail(w, err)
			return
		}
		writeJSON(w, 201, d)
	})
	mux.HandleFunc("POST /api/decisions/{id}/reviews", func(w http.ResponseWriter, r *http.Request) {
		var rv advisor.Review
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&rv) != nil {
			writeJSON(w, 400, map[string]string{"error": "bad json"})
			return
		}
		d, err := st.Review(r.PathValue("id"), rv)
		if err != nil {
			fail(w, err)
			return
		}
		writeJSON(w, 200, d)
	})
	mux.HandleFunc("GET /api/decisions/{id}/adr.md", func(w http.ResponseWriter, r *http.Request) {
		d, ok := st.Get(r.PathValue("id"))
		if !ok {
			fail(w, advisor.ErrNotFound)
			return
		}
		w.Header().Set("Content-Type", "text/markdown; charset=utf-8")
		_, _ = w.Write([]byte(d.Markdown()))
	})
	return mux
}

func main() {
	port := strings.TrimPrefix(os.Getenv("PORT"), ":")
	if port == "" {
		port = "8080"
	}
	log.Printf("listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, newMux(advisor.NewStore())))
}
