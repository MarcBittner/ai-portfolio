// Command matchrecovery serves the page and, as "gameserver", runs one match server.
package main

import (
	"errors"
	"log"
	"net/http"
	"os"
	"time"
)

var errBadInterval = errors.New("choose 1, 5 or 30 seconds")

func main() {
	if len(os.Args) > 1 && os.Args[1] == "gameserver" {
		runGameServer(os.Args[2:])
		return
	}
	url := os.Getenv("REDIS_URL")
	if url == "" {
		url = "redis://127.0.0.1:6379/0"
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	a, err := newApp(url)
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		for range time.Tick(time.Second) {
			a.reap(time.Now())
		}
	}()
	srv := &http.Server{Addr: ":" + port, Handler: a.handler(), ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout: 10 * time.Second, WriteTimeout: 15 * time.Second, IdleTimeout: 60 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
