package main

import (
	"embed"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"multi-provider-gpu-fleet-console/internal/assist"
	"multi-provider-gpu-fleet-console/internal/server"
)

//go:embed web
var web embed.FS

func main() {
	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	model := assist.Model{URL: os.Getenv("LLM_GATEWAY_URL"), Timeout: 40 * time.Second}
	s := &http.Server{Addr: ":" + port, Handler: server.New(model, static).Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
