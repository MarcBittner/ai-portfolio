// Command interface-change-who-breaks serves the demo.
package main

import (
	"log"
	"net/http"
	"os"
	"time"

	"interfacechange/internal/lab"
	"interfacechange/internal/web"
)

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}

func main() {
	l, err := lab.New(env("PROTO_DIR", "protos"), env("CLIENT_DIR", "bin"))
	if err != nil {
		log.Fatal(err)
	}
	srv := &http.Server{
		Addr:              ":" + env("PORT", "8080"),
		Handler:           web.Handler(l),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      60 * time.Second,
	}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
