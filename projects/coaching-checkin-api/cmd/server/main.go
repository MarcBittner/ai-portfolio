package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"coachingapi/internal/coach"
)

func main() {
	ctx := context.Background()
	store, err := coach.Open(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal(err)
	}
	if err := store.Reset(ctx); err != nil {
		log.Fatal(err)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{
		Addr:              ":" + port,
		Handler:           coach.Handler(store, coach.NewDrafter(os.Getenv("LLM_GATEWAY_URL"))),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       15 * time.Second,
		WriteTimeout:      60 * time.Second,
	}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
