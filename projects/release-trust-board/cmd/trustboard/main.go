package main

import (
	"log"
	"net/http"
	"os"
	"time"

	"releasetrust/internal/trust"
	"releasetrust/internal/web"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		r, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || r.StatusCode != http.StatusOK {
			os.Exit(1)
		}
		return
	}
	s, err := trust.NewSigner()
	if err != nil {
		log.Fatal(err)
	}
	srv := &http.Server{Addr: ":" + port, Handler: web.Handler(trust.NewEngine(s, time.Now)), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
