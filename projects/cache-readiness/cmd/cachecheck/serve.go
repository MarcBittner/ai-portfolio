package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"sync"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

type service struct {
	mu     sync.Mutex
	report *checks.Report
	errors int
}

func (s *service) metrics(w io.Writer) {
	s.mu.Lock()
	defer s.mu.Unlock()
	fmt.Fprintf(w, "# TYPE cachecheck_review_errors_total counter\ncachecheck_review_errors_total %d\n", s.errors)
	if s.report == nil {
		return
	}
	fmt.Fprintf(w, "# TYPE cachecheck_review_timestamp_seconds gauge\ncachecheck_review_timestamp_seconds %d\n# TYPE cachecheck_findings gauge\n", s.report.At.Unix())
	for _, f := range s.report.Findings {
		fmt.Fprintf(w, "cachecheck_findings{id=%q,verdict=%q} 1\n", f.ID, f.Verdict)
	}
}

func (s *service) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "ok\n") })
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		s.metrics(w)
	})
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.report == nil {
			http.Error(w, "no review has succeeded yet", http.StatusServiceUnavailable)
			return
		}
		w.Header().Set("Content-Type", "text/markdown; charset=utf-8")
		s.report.WriteMarkdown(w)
	})
	return mux
}

func (s *service) reviewOnce(ctx context.Context, o snapshot.Options, peak float64) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Minute)
	defer cancel()
	snap, err := snapshot.Collect(ctx, o)
	s.mu.Lock()
	defer s.mu.Unlock()
	if err != nil {
		// A failed review drops the old verdicts, so an alert on their absence fires.
		s.errors, s.report = s.errors+1, nil
		log.Printf("review failed: %v", err)
		return
	}
	r := checks.Review(checks.Input{Snap: snap, Peak: peak, Now: time.Now()})
	s.report = &r
}

func serve(ctx context.Context, args []string) error {
	f := flag.NewFlagSet("serve", flag.ContinueOnError)
	conn := connFlags(f)
	listen := f.String("listen", ":8080", "address for /health, /metrics and the latest report")
	interval := f.Duration("interval", time.Minute, "time between reviews")
	peak := f.Float64("peak", 1.5, "expected traffic as a multiple of now")
	if err := f.Parse(args); err != nil {
		return err
	}
	o, err := conn()
	if err != nil {
		return err
	}
	if o.Addr == "" || *interval < 10*time.Second {
		return errors.New("serve needs --addr and an --interval of at least 10s")
	}
	s := &service{}
	go func() {
		for ctx.Err() == nil {
			s.reviewOnce(ctx, o, *peak)
			select {
			case <-ctx.Done():
			case <-time.After(*interval):
			}
		}
	}()
	srv := &http.Server{Addr: *listen, Handler: s.handler(), ReadHeaderTimeout: 5 * time.Second}
	go func() { <-ctx.Done(); srv.Close() }()
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}
