package main

import (
	"log"
	"net/http"
	"os"
	"time"
)

const seed = 7

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: Handler(Simulate(seed)), ReadHeaderTimeout: 5 * time.Second, WriteTimeout: 30 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
