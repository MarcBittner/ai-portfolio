package main

import (
	"cmp"
	"log"
	"net/http"
	"os"
	"time"

	"remote-build-slowdown-triage/internal/api"
)

func main() {
	addr := ":" + cmp.Or(os.Getenv("PORT"), "8080")
	srv := &http.Server{
		Addr:              addr,
		Handler:           api.New(cmp.Or(os.Getenv("WEB_DIST"), "web/dist")),
		ReadHeaderTimeout: 10 * time.Second,
		ReadTimeout:       60 * time.Second,
		WriteTimeout:      90 * time.Second,
		IdleTimeout:       60 * time.Second,
	}
	log.Printf("listening on %s", addr)
	log.Fatal(srv.ListenAndServe())
}
