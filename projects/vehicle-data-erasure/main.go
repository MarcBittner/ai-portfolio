package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strconv"
	"time"
)

//go:embed web
var web embed.FS

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusBadRequest
	switch {
	case errors.Is(err, ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, ErrOpen):
		code = http.StatusConflict
	case errors.Is(err, ErrFull):
		code = http.StatusTooManyRequests
	}
	reply(w, code, map[string]string{"error": err.Error()})
}

func read(w http.ResponseWriter, r *http.Request, v any) bool {
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10))
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		reply(w, http.StatusBadRequest, map[string]string{"error": "not valid: " + err.Error()})
		return false
	}
	return true
}

func routes(s *Service) http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, s.State()) })
	m.HandleFunc("POST /api/reset", func(w http.ResponseWriter, _ *http.Request) { s.Reset(); reply(w, 200, s.State()) })
	m.HandleFunc("POST /api/requests", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Type, Owner, VIN string }
		if !read(w, r, &in) {
			return
		}
		out, err := s.Create(in.Type, in.Owner, in.VIN)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, http.StatusCreated, out)
	})
	m.HandleFunc("POST /api/requests/{id}/retry", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(r.PathValue("id"))
		out, err := s.Retry(id)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, out)
	})
	m.HandleFunc("POST /api/stores/{name}/fault", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Mode string }
		if !read(w, r, &in) {
			return
		}
		if err := s.SetFault(r.PathValue("name"), in.Mode); err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, map[string]string{"mode": in.Mode})
	})
	m.HandleFunc("POST /api/review", func(w http.ResponseWriter, r *http.Request) {
		var spec Spec
		if !read(w, r, &spec) {
			return
		}
		f := Review(spec)
		reply(w, 200, map[string]any{"passed": len(f) == 0, "findings": f})
	})
	m.Handle("GET /", http.FileServerFS(must(fs.Sub(web, "web"))))
	return m
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(NewService()), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
