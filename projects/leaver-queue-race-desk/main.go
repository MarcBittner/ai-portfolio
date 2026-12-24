// Command leaverqueue serves the replay desk. It keeps nothing between requests.
package main

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"leaverqueue/engine"
)

//go:embed web
var files embed.FS

const maxBody = 300_000

type request struct {
	Log     string         `json:"log"`
	Policy  engine.Policy  `json:"policy"`
	Targets engine.Targets `json:"targets"`
}

type replayed struct {
	*engine.Outcome
	Score engine.Score `json:"score"`
}

type refused struct {
	status int
	text   string
}

func (r refused) Error() string { return r.text }

// Replays are pure computation, so a few at a time is as fast as many and keeps memory flat.
// A search replays the log many times. It has its own slot, so it does not hold up single replays, and it ends in time.
var (
	replays    = make(chan struct{}, 2)
	searches   = make(chan struct{}, 1)
	searchTime = 20 * time.Second
)

var errTooLong = refused{http.StatusServiceUnavailable, "This took too long and was stopped. Try again, or use a shorter log."}

func handle[T any](slots chan struct{}, work func(context.Context, request, []engine.Event) (T, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		req, events, err := read(w, r)
		if err != nil {
			status := http.StatusUnprocessableEntity
			var ref refused
			if errors.As(err, &ref) {
				status = ref.status
			}
			reply(w, status, map[string]string{"error": err.Error()})
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), searchTime)
		defer cancel()
		select {
		case slots <- struct{}{}:
			defer func() { <-slots }()
		case <-ctx.Done():
			reply(w, errTooLong.status, map[string]string{"error": errTooLong.text})
			return
		}
		out, err := work(ctx, req, events)
		if err != nil {
			reply(w, errTooLong.status, map[string]string{"error": errTooLong.text})
			return
		}
		reply(w, http.StatusOK, out)
	}
}

func read(w http.ResponseWriter, r *http.Request) (request, []engine.Event, error) {
	var req request
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&req); err != nil {
		var big *http.MaxBytesError
		if errors.As(err, &big) {
			return req, nil, refused{http.StatusRequestEntityTooLarge, "The log is too long for this demo. 300,000 characters are the limit."}
		}
		return req, nil, refused{http.StatusBadRequest, "The request could not be read. Every setting must be a whole number."}
	}
	if err := check(req); err != nil {
		return req, nil, err
	}
	events, err := engine.ParseLog(req.Log)
	return req, events, err
}

func check(r request) error {
	p, t := r.Policy, r.Targets
	switch {
	case p.Workers < 1 || p.Workers > 200:
		return errors.New("workers must be between 1 and 200")
	case p.Reserved < 0 || p.Reserved >= p.Workers:
		return errors.New("reserved workers must be fewer than all workers, or no aggregation would ever run")
	case p.TenantCap < 0 || p.TenantCap > p.Workers:
		return errors.New("the limit for one tenant must be between 0 and the number of workers")
	case min(t.LeaverMinutes, t.JoinerMinutes, t.JobMinutes) < 1 || max(t.LeaverMinutes, t.JoinerMinutes, t.JobMinutes) > 1440:
		return errors.New("targets must be between 1 and 1,440 minutes")
	}
	return nil
}

func reply(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(body); err != nil {
		log.Printf("reply: %v", err)
	}
}

func routes() http.Handler {
	mux := http.NewServeMux()
	web, err := fs.Sub(files, "web")
	if err != nil {
		panic(err)
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/sample", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		f, err := web.Open("sample.csv")
		if err != nil {
			http.Error(w, "no sample", http.StatusNotFound)
			return
		}
		defer f.Close()
		if _, err := io.Copy(w, f); err != nil {
			log.Printf("sample: %v", err)
		}
	})
	mux.Handle("POST /api/replay", handle(replays, func(_ context.Context, r request, ev []engine.Event) (replayed, error) {
		o := engine.Run(ev, r.Policy)
		return replayed{o, engine.Judge(o, r.Targets, r.Policy.Workers)}, nil
	}))
	mux.Handle("POST /api/advice", handle(searches, func(ctx context.Context, r request, ev []engine.Event) (map[string]any, error) {
		advice, err := engine.Advise(ctx, ev, r.Policy.Workers, r.Targets)
		if err != nil {
			return nil, err
		}
		needed, err := engine.WorkersNeeded(ctx, ev, r.Policy.Workers, r.Targets, 480)
		return map[string]any{"advice": advice, "workers_needed": needed}, err
	}))
	mux.Handle("POST /api/rollout", handle(searches, func(ctx context.Context, r request, ev []engine.Event) (map[string]any, error) {
		queue, err := engine.Rollout(ctx, ev, r.Policy.Workers, r.Targets, false)
		if err != nil {
			return nil, err
		}
		guard, err := engine.Rollout(ctx, ev, r.Policy.Workers, r.Targets, true)
		return map[string]any{"queue_first": queue, "guard_first": guard}, err
	}))
	static := http.FileServerFS(web)
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/", "/app.js", "/style.css":
			w.Header().Set("Cache-Control", "no-cache")
			static.ServeHTTP(w, r)
		default:
			http.NotFound(w, r)
		}
	})
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 20 * time.Second}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	go func() {
		<-ctx.Done()
		wait, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = srv.Shutdown(wait)
	}()
	log.Printf("listening on %s", srv.Addr)
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		log.Fatal(err)
	}
}
