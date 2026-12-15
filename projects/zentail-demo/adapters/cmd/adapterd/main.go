package main

import (
	"log"
	"net/http"
	"os"
	"strconv"
	"time"

	"channelhub/adapters/internal/channel"
	"channelhub/adapters/internal/server"
)

func main() {
	scale := 1.0
	if v := os.Getenv("ADAPTER_RATE_SCALE"); v != "" {
		if f, err := strconv.ParseFloat(v, 64); err == nil && f > 0 {
			scale = f
		}
	}
	addr := os.Getenv("ADAPTER_ADDR")
	if addr == "" {
		addr = "127.0.0.1:9100"
	}
	srv := &http.Server{
		Addr:              addr,
		Handler:           server.New(channel.NewRegistry(scale, time.Now)),
		ReadHeaderTimeout: 5 * time.Second,
	}
	log.Printf("channel adapters listening on %s (rate scale %.1f)", addr, scale)
	log.Fatal(srv.ListenAndServe())
}
