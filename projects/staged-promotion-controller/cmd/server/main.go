package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"staged-promotion-controller/internal/promo"
)

func main() {
	ctx := context.Background()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		log.Fatal("DATABASE_URL is not set")
	}
	store, err := promo.Open(ctx, url)
	if err != nil {
		log.Fatal(err)
	}
	defer store.Close()
	c := promo.NewController(store)
	go c.Run(ctx, 4)
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: promo.Handler(c), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
