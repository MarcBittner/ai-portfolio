package main

import (
	_ "embed"
	"log"
	"net/http"
	"os"
	"time"

	"cpconsole/internal/server"
)

//go:embed web/index.html
var page []byte

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		r, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || r.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	s := &http.Server{Addr: ":" + port, Handler: server.New(page), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
