package main

import (
	"log"
	"net/http"
	"os"
	"time"

	"cloud-address-planner/internal/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		c := http.Client{Timeout: 2 * time.Second}
		r, err := c.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || r.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	s := &http.Server{Addr: ":" + port, Handler: server.New(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second, IdleTimeout: time.Minute}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
