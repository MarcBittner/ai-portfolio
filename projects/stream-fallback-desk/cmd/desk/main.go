package main

import (
	"log"
	"net"
	"net/http"
	"os"
	"time"

	"stream-fallback-desk/internal/gateway"
	"stream-fallback-desk/internal/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		c := http.Client{Timeout: 2 * time.Second}
		r, err := c.Get("http://127.0.0.1:" + port + "/healthz")
		if err != nil || r.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	up, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		log.Fatal((&http.Server{Handler: gateway.Upstream(), ReadHeaderTimeout: 5 * time.Second}).Serve(up))
	}()
	s := &http.Server{Addr: ":" + port, Handler: server.New("http://" + up.Addr().String()), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 15 * time.Second, IdleTimeout: time.Minute}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
