// Command maskd runs the shared log masking service.
package main

import (
	"crypto/rand"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/shared-phi-log-masking-service/internal/mask"
	"github.com/MarcBittner/ai-portfolio/projects/shared-phi-log-masking-service/internal/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		res, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || res.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	key := []byte(os.Getenv("MASK_KEY"))
	if len(key) == 0 {
		key = make([]byte, 32)
		if _, err := rand.Read(key); err != nil {
			log.Fatal(err)
		}
	}
	srv := &http.Server{Addr: ":" + port, Handler: server.New(mask.New(key)), ReadTimeout: 10 * time.Second, WriteTimeout: 10 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
