package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"sync/atomic"
	"time"

	"sponsoredmenu/ads"
)

//go:embed web
var web embed.FS

const maxEvents = 20000

func handler() http.Handler {
	var live atomic.Pointer[ads.Server]
	var writes atomic.Int64
	var heavy = make(chan struct{}, 1)
	live.Store(ads.New())
	mux := http.NewServeMux()

	reply := func(w http.ResponseWriter, status int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(status)
		_ = json.NewEncoder(w).Encode(v)
	}
	fail := func(w http.ResponseWriter, status int, msg string) { reply(w, status, map[string]string{"error": msg}) }
	read := func(w http.ResponseWriter, r *http.Request, v any) bool {
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(v); err != nil {
			fail(w, http.StatusBadRequest, "invalid JSON body")
			return false
		}
		return true
	}
	reset := func() { live.Store(ads.New()); writes.Store(0) }
	// The public demo keeps everything in memory, so it starts over before that grows large.
	bounded := func() *ads.Server {
		if writes.Add(1) > maxEvents {
			reset()
		}
		return live.Load()
	}

	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /v1/catalog", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, ads.Catalog()) })
	mux.HandleFunc("GET /v1/campaigns", func(w http.ResponseWriter, _ *http.Request) {
		s := live.Load()
		reply(w, 200, map[string]any{"hour": s.Hour(), "campaigns": s.Report()})
	})
	mux.HandleFunc("POST /v1/decisions", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Shopper  string `json:"shopper_id"`
			Category string `json:"category"`
			Slots    int    `json:"slots"`
		}
		if !read(w, r, &in) {
			return
		}
		if in.Shopper == "" || len(in.Shopper) > 64 || in.Slots < 1 || in.Slots > 4 {
			fail(w, 400, "shopper_id (up to 64 characters) and slots 1 to 4 are required")
			return
		}
		reply(w, 200, bounded().Decide(in.Shopper, in.Category, in.Slots))
	})
	mux.HandleFunc("POST /v1/events", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Token string `json:"token"`
			Type  string `json:"type"`
		}
		if !read(w, r, &in) {
			return
		}
		res, err := bounded().Event(in.Token, in.Type)
		switch {
		case errors.Is(err, ads.ErrUnknownToken):
			fail(w, 404, err.Error())
		case err != nil:
			fail(w, 400, err.Error())
		default:
			reply(w, 200, res)
		}
	})
	mux.HandleFunc("POST /v1/purchases", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Order   string `json:"order_id"`
			Shopper string `json:"shopper_id"`
			Product string `json:"product_id"`
		}
		if !read(w, r, &in) {
			return
		}
		if in.Order == "" || in.Shopper == "" || len(in.Order) > 64 || len(in.Shopper) > 64 {
			fail(w, 400, "order_id and shopper_id (up to 64 characters) are required")
			return
		}
		res, err := bounded().Purchase(in.Order, in.Shopper, in.Product)
		if err != nil {
			fail(w, 404, err.Error())
			return
		}
		reply(w, 200, res)
	})
	mux.HandleFunc("POST /v1/reset", func(w http.ResponseWriter, _ *http.Request) {
		reset()
		reply(w, 200, map[string]string{"status": "reset"})
	})
	busy := func(run func() any) http.HandlerFunc {
		return func(w http.ResponseWriter, _ *http.Request) {
			select {
			case heavy <- struct{}{}:
				defer func() { <-heavy }()
				reply(w, 200, run())
			default:
				fail(w, 429, "another run is in progress, try again")
			}
		}
	}
	mux.HandleFunc("POST /v1/simulate", busy(func() any {
		return map[string]any{"unpaced": ads.Day(false, 1), "paced": ads.Day(true, 1)}
	}))
	mux.HandleFunc("POST /v1/bench", busy(func() any { return ads.Bench(5000) }))

	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(static))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
