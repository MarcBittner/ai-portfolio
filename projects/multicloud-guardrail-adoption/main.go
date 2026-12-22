package main

import (
	"log"
	"net/http"
	"os"
	"time"

	"guardrailadoption/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		r, err := (&http.Client{Timeout: 2 * time.Second}).Get("http://127.0.0.1:" + port + "/health")
		if err != nil || r.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	h, err := server.New()
	if err != nil {
		log.Fatal(err)
	}
	log.Fatal((&http.Server{Addr: ":" + port, Handler: h, ReadHeaderTimeout: 5 * time.Second}).ListenAndServe())
}
