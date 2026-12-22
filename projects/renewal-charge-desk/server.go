package main

import (
	"context"
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"sync"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"
)

//go:embed web
var web embed.FS

func handler(db *pgxpool.Pool, rdb *redis.Client) http.Handler {
	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	// One run or comparison at a time keeps a small shared instance responsive.
	var busy sync.Mutex
	mux := http.NewServeMux()
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, req *http.Request) {
		ctx, cancel := context.WithTimeout(req.Context(), 3*time.Second)
		defer cancel()
		if err := db.Ping(ctx); err != nil {
			http.Error(w, "database down", http.StatusServiceUnavailable)
			return
		}
		redisState := "ok"
		if rdb.Ping(ctx).Err() != nil {
			redisState = "down"
		}
		reply(w, map[string]string{"status": "ok", "redis": redisState})
	})
	mux.HandleFunc("POST /api/run", func(w http.ResponseWriter, req *http.Request) {
		var o options
		if err := json.NewDecoder(http.MaxBytesReader(w, req.Body, 1024)).Decode(&o); err != nil {
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
		busy.Lock()
		defer busy.Unlock()
		ctx, cancel := context.WithTimeout(req.Context(), time.Minute)
		defer cancel()
		res, err := (&renewer{db: db, rdb: rdb, proc: processor{db}}).run(ctx, o)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, res)
	})
	mux.HandleFunc("POST /api/query-plan", func(w http.ResponseWriter, req *http.Request) {
		busy.Lock()
		defer busy.Unlock()
		ctx, cancel := context.WithTimeout(req.Context(), time.Minute)
		defer cancel()
		c, err := compare(ctx, db)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, c)
	})
	return mux
}

func reply(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	log.Print(err)
	http.Error(w, "the request failed, see the server log", http.StatusInternalServerError)
}
