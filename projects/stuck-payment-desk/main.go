package main

import (
	"cmp"
	"context"
	"database/sql"
	"log"
	"net/http"
	"os"
	"time"

	_ "github.com/go-sql-driver/mysql"
	"github.com/redis/go-redis/v9"
)

// open waits for MySQL and Redis, which start alongside the service.
func open(ctx context.Context, dsn, redisURL string) (*Service, error) {
	db, err := sql.Open("mysql", dsn+"?parseTime=true&interpolateParams=true")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(12)
	db.SetMaxIdleConns(12)
	opt, err := redis.ParseURL(redisURL)
	if err != nil {
		return nil, err
	}
	rdb := redis.NewClient(opt)
	for i := 0; ; i++ {
		err = db.PingContext(ctx)
		if err == nil {
			err = rdb.Ping(ctx).Err()
		}
		if err == nil {
			break
		}
		if i == 120 {
			return nil, err
		}
		time.Sleep(500 * time.Millisecond)
	}
	for _, stmt := range schema {
		if _, err := db.ExecContext(ctx, stmt); err != nil {
			return nil, err
		}
	}
	return &Service{db: db, rdb: rdb, methods: newMethods(db), fraud: simVendor{slow: time.Second}, budget: 150 * time.Millisecond}, nil
}

func main() {
	ctx := context.Background()
	s, err := open(ctx, cmp.Or(os.Getenv("MYSQL_DSN"), "app:app@tcp(127.0.0.1:3306)/app"), cmp.Or(os.Getenv("REDIS_URL"), "redis://127.0.0.1:6379"))
	if err != nil {
		log.Fatal(err)
	}
	api := NewAPI(s)
	if err := api.Reset(ctx); err != nil {
		log.Fatal(err)
	}
	addr := ":" + cmp.Or(os.Getenv("PORT"), "8080")
	log.Printf("listening on %s", addr)
	srv := &http.Server{Addr: addr, Handler: api, ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
