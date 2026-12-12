package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"outreachdesk/internal/outreach"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	static := os.Getenv("STATIC_DIR")
	if static == "" {
		static = "web/dist"
	}
	var drafter outreach.Drafter
	if g := outreach.GatewayFromEnv(); g != nil {
		drafter = g
	}
	q := outreach.NewMemQueue(2*time.Second, 5)
	srv := outreach.NewServer(drafter, q, static)
	go srv.Worker.Run(context.Background(), 500*time.Millisecond)
	log.Printf("listening on :%s", port)
	log.Fatal((&http.Server{Addr: ":" + port, Handler: srv.Handler(), ReadHeaderTimeout: 5 * time.Second}).ListenAndServe())
}
