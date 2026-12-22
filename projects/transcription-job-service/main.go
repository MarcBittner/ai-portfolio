package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"
)

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func main() {
	ctx := context.Background()
	store, err := OpenStore(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatalf("database: %v", err)
	}
	// Run history lives in memory, so a restart starts from an empty queue.
	if err := store.Reset(ctx); err != nil {
		log.Fatalf("reset: %v", err)
	}
	cfg := DefaultConfig()
	pool := NewPool(store, SimEngine{PerMinute: cfg.PerMinute}, cfg)
	pool.Start(ctx)
	srv := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: Handler(store, pool, env("STATIC_DIR", "web/dist")),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
