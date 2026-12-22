package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"
)

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}

func main() {
	ctx := context.Background()
	db, err := pgxpool.New(ctx, env("DATABASE_URL", "postgres://localhost:5432/postgres"))
	if err != nil {
		log.Fatal(err)
	}
	if err := setup(ctx, db); err != nil {
		log.Fatal(err)
	}
	ropts, err := redis.ParseURL(env("REDIS_URL", "redis://127.0.0.1:6379/0"))
	if err != nil {
		log.Fatal(err)
	}
	ropts.DialTimeout, ropts.ReadTimeout, ropts.MaxRetries = 250*time.Millisecond, 250*time.Millisecond, -1
	srv := &http.Server{
		Addr:              ":" + env("PORT", "8080"),
		Handler:           handler(db, redis.NewClient(ropts)),
		ReadHeaderTimeout: 5 * time.Second,
	}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
