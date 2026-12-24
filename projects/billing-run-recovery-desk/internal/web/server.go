// Package web serves the page and the two calls behind it.
package web

import (
	"compress/gzip"
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"strings"
	"time"

	"billingrecovery/internal/recovery"
	"billingrecovery/sample"
)

//go:embed static
var static embed.FS

const maxBody = 6 << 20

type request struct {
	Ops   []recovery.Op  `json:"ops"`
	Query recovery.Query `json:"query"`
}

type failure struct {
	Error    string   `json:"error"`
	Problems []string `json:"problems,omitempty"`
	Index    int      `json:"index"`
}

func Handler(rate recovery.Rater) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte(`{"status":"ok"}`))
	})
	mux.HandleFunc("POST /api/v1/desk", func(w http.ResponseWriter, r *http.Request) {
		if desk, req, ok := replay(w, r, rate); ok {
			answer(w, r, http.StatusOK, desk.View(req.Query))
		}
	})
	mux.HandleFunc("POST /api/v1/plan.csv", func(w http.ResponseWriter, r *http.Request) {
		desk, _, ok := replay(w, r, rate)
		if !ok {
			return
		}
		raw, err := desk.CSV()
		if err != nil {
			answer(w, r, http.StatusUnprocessableEntity, failure{Error: err.Error()})
			return
		}
		w.Header().Set("Content-Type", "text/csv; charset=utf-8")
		w.Write(raw)
	})
	for name, body := range map[string]string{"invoices.csv": sample.Invoices, "worker.log": sample.Log, "processor.csv": sample.Export} {
		mux.HandleFunc("GET /sample/"+name, func(w http.ResponseWriter, _ *http.Request) {
			w.Header().Set("Content-Type", "text/plain; charset=utf-8")
			w.Write([]byte(body))
		})
	}
	page, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(page))
	return guard(mux)
}

func replay(w http.ResponseWriter, r *http.Request, rate recovery.Rater) (*recovery.Desk, request, bool) {
	var req request
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&req); err != nil {
		var tooBig *http.MaxBytesError
		if errors.As(err, &tooBig) {
			answer(w, r, http.StatusRequestEntityTooLarge, failure{Error: "the files are larger than 6 MB together"})
		} else {
			answer(w, r, http.StatusUnprocessableEntity, failure{Error: "the request could not be read: " + err.Error()})
		}
		return nil, req, false
	}
	ctx, cancel := context.WithTimeout(r.Context(), 12*time.Second)
	defer cancel()
	desk, err := recovery.Replay(ctx, req.Ops, sample.Files, rate)
	if err == nil {
		return desk, req, true
	}
	status, f := http.StatusConflict, failure{Error: err.Error()}
	var opErr *recovery.OpError
	if errors.As(err, &opErr) {
		f.Index = opErr.Index
		if opErr.Retry {
			status = http.StatusFailedDependency
		}
	}
	var bad *recovery.BadInput
	if errors.As(err, &bad) {
		status, f.Error, f.Problems = http.StatusUnprocessableEntity, "These files cannot be read yet.", bad.Problems
	}
	answer(w, r, status, f)
	return nil, req, false
}

func answer(w http.ResponseWriter, r *http.Request, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	if !strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
		w.WriteHeader(status)
		json.NewEncoder(w).Encode(body)
		return
	}
	w.Header().Set("Content-Encoding", "gzip")
	w.WriteHeader(status)
	z := gzip.NewWriter(w)
	json.NewEncoder(z).Encode(body)
	z.Close()
}

func guard(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors *; base-uri 'none'; form-action 'none'")
		defer func() {
			if p := recover(); p != nil {
				log.Printf("panic on %s: %v", r.URL.Path, p)
				w.WriteHeader(http.StatusInternalServerError)
			}
		}()
		next.ServeHTTP(w, r)
	})
}
