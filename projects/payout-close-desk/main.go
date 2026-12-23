package main

import (
	"context"
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"sync/atomic"
	"time"

	"payout-close-desk/store"
)

type server struct {
	db      *store.Store
	posted  atomic.Int64
	refused atomic.Int64
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func (s *server) fail(w http.ResponseWriter, err error) {
	code := http.StatusInternalServerError
	switch {
	case errors.Is(err, store.ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, store.ErrPosted), errors.Is(err, store.ErrClosed), errors.Is(err, store.ErrNotReady):
		code = http.StatusConflict
		s.refused.Add(1)
	}
	msg := err.Error()
	if code == http.StatusInternalServerError {
		log.Print(err)
		msg = "something went wrong on the server"
	}
	writeJSON(w, code, map[string]string{"error": msg})
}

func (s *server) state(w http.ResponseWriter, r *http.Request) {
	st, err := s.db.State(r.Context())
	if err != nil {
		s.fail(w, err)
		return
	}
	writeJSON(w, http.StatusOK, st)
}

func (s *server) after(w http.ResponseWriter, r *http.Request, err error) {
	if err != nil {
		s.fail(w, err)
		return
	}
	s.state(w, r)
}

func cents(n int64) string { return strconv.FormatFloat(float64(n)/100, 'f', 2, 64) }

func (s *server) report(w http.ResponseWriter, r *http.Request) {
	st, err := s.db.State(r.Context())
	if err != nil {
		s.fail(w, err)
		return
	}
	w.Header().Set("Content-Type", "text/csv")
	w.Header().Set("Content-Disposition", `attachment; filename="reconciliation-`+st.Month+`.csv"`)
	c := csv.NewWriter(w)
	c.Write([]string{"section", "item", "detail", "amount", "status"})
	for _, b := range st.Breaks {
		status := "open"
		if b.Posted {
			status = "adjusted"
		}
		c.Write([]string{"break", b.ID, b.Why, cents(b.Amount), status})
	}
	for _, t := range st.Waiting {
		c.Write([]string{"in transit", t.Ref, "charged " + t.ChargedOn, cents(t.Net), "expected next payout"})
	}
	for _, t := range st.TrialBalance {
		c.Write([]string{"trial balance", t.Account, "debit minus credit", cents(t.Debit - t.Credit), ""})
	}
	c.Flush()
}

func (s *server) metrics(w http.ResponseWriter, r *http.Request) {
	st, err := s.db.State(r.Context())
	if err != nil {
		s.fail(w, err)
		return
	}
	w.Header().Set("Content-Type", "text/plain; version=0.0.4")
	for _, m := range []struct {
		name, kind string
		v          int64
	}{
		{"recon_open_breaks", "gauge", int64(st.Open)},
		{"recon_unexplained_cents", "gauge", st.Clearing - st.InTransit},
		{"recon_adjustments_posted_total", "counter", s.posted.Load()},
		{"recon_requests_refused_total", "counter", s.refused.Load()},
	} {
		fmt.Fprintf(w, "# TYPE %s %s\n%s %d\n", m.name, m.kind, m.name, m.v)
	}
}

func (s *server) routes(web string) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := s.db.Ping(r.Context()); err != nil {
			writeJSON(w, http.StatusServiceUnavailable, map[string]string{"status": "database unavailable"})
			return
		}
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/state", s.state)
	mux.HandleFunc("GET /api/reconciliation.csv", s.report)
	mux.HandleFunc("GET /metrics", s.metrics)
	mux.HandleFunc("POST /api/breaks/{id}/post", func(w http.ResponseWriter, r *http.Request) {
		err := s.db.Post(r.Context(), r.PathValue("id"))
		if err == nil {
			s.posted.Add(1)
		}
		s.after(w, r, err)
	})
	mux.HandleFunc("POST /api/close", func(w http.ResponseWriter, r *http.Request) { s.after(w, r, s.db.ClosePeriod(r.Context())) })
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) { s.after(w, r, s.db.Reset(r.Context())) })
	mux.Handle("GET /", http.FileServer(http.Dir(web)))
	return mux
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func main() {
	db, err := store.Open(env("MYSQL_DSN", "root@unix(/tmp/mysql.sock)/books"))
	if err != nil {
		log.Fatal(err)
	}
	ctx := context.Background()
	for i := 0; db.Ping(ctx) != nil; i++ {
		if i == 120 {
			log.Fatal("database did not start")
		}
		time.Sleep(500 * time.Millisecond)
	}
	if err := db.Reset(ctx); err != nil {
		log.Fatal(err)
	}
	s := &server{db: db}
	srv := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: s.routes(env("WEB_DIST", "web/dist")), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
