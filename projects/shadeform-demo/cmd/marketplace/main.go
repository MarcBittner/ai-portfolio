package main

import (
	"embed"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"shadeform-demo/internal/server"
)

//go:embed web
var webFS embed.FS

func main() {
	sub, err := fs.Sub(webFS, "web")
	if err != nil {
		log.Fatal(err)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{
		Addr:              ":" + port,
		Handler:           server.New(sub).Handler(),
		ReadHeaderTimeout: 5 * time.Second,
	}
	log.Printf("marketplace control plane demo on :%s (synthetic data)", port)
	log.Fatal(srv.ListenAndServe())
}
