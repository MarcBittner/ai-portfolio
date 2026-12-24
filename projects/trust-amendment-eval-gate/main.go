package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"
)

func main() {
	store, err := open(context.Background(), os.Getenv("DATABASE_URL"))
	if err != nil {
		log.Fatal(err)
	}
	s := &server{store: store}
	if url := os.Getenv("LLM_GATEWAY_URL"); url != "" {
		s.chat = gateway(url)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
