package main

import (
	"log"
	"net/http"
	"os"
	"time"

	"sleepportal/internal/portal"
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
	srv := portal.NewServer(portal.NewStore(), static)
	log.Printf("listening on :%s", port)
	log.Fatal((&http.Server{Addr: ":" + port, Handler: srv.Handler(), ReadHeaderTimeout: 5 * time.Second}).ListenAndServe())
}
