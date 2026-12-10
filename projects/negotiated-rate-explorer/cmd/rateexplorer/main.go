package main

import (
	"embed"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"rateexplorer/internal/ask"
	"rateexplorer/internal/llm"
	"rateexplorer/internal/rates"
	"rateexplorer/internal/server"
)

//go:embed web
var web embed.FS

const rows = 1_200_000

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "healthcheck":
			c := http.Client{Timeout: 2 * time.Second}
			resp, err := c.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
			return
		case "eval":
			eval()
			return
		}
	}
	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	s := &server.Server{Set: rates.Generate(rows, 7), LLM: llm.New(os.Getenv("LLM_GATEWAY_URL")), Web: static}
	srv := &http.Server{Addr: ":" + port, Handler: s.Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("serving %d rates on :%s", s.Set.Len(), port)
	log.Fatal(srv.ListenAndServe())
}

func eval() {
	pass := 0
	for _, c := range ask.Cases {
		got, ok := ask.Keywords(c.Question)
		if ok == (c.Want.Code != "") && (!ok || got == c.Want) {
			pass++
		} else {
			fmt.Printf("FAIL %q got %+v\n", c.Question, got)
		}
	}
	fmt.Printf("question reader: %d/%d labelled questions\n", pass, len(ask.Cases))
	if pass != len(ask.Cases) {
		os.Exit(1)
	}
}
