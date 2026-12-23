package main

import (
	"embed"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/airgap-gpu-storage-desk/internal/desk"
)

//go:embed web
var web embed.FS

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "healthcheck":
			c := http.Client{Timeout: 2 * time.Second}
			r, err := c.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || r.StatusCode != 200 {
				os.Exit(1)
			}
			return
		case "eval":
			bad := 0
			for _, c := range desk.Eval() {
				mark := "PASS"
				if !c.OK {
					mark, bad = "FAIL", bad+1
				}
				fmt.Printf("%s  %s  %s\n", mark, c.Name, c.Note)
			}
			if bad > 0 {
				os.Exit(1)
			}
			return
		}
	}
	sub, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	srv := &http.Server{Addr: ":" + port, Handler: desk.Handler(desk.New(), sub), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
