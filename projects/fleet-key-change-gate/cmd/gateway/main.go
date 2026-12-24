// Command gateway receives signed evidence over HTTPS and keeps keys and ledger in SQLite.
package main

import (
	"crypto/tls"
	"flag"
	"io"
	"log"
	"net/http"
	"os"
	"time"

	"fleetgate/internal/gateway"
)

func main() {
	dir := flag.String("dir", "", "data directory")
	public := flag.String("listen", "127.0.0.1:8443", "address for the sensors")
	private := flag.String("private", "127.0.0.1:9101", "address for metrics and keys")
	// Inside the cluster the mesh ends TLS at its ingress and encrypts again up to the pod.
	plain := flag.Bool("mesh", false, "no TLS of its own, because a service mesh does it")
	flag.Parse()
	log.SetPrefix("gateway: ")
	if err := os.MkdirAll(*dir, 0o700); err != nil {
		log.Fatal(err)
	}
	g, err := gateway.Open(*dir, time.Now, 8)
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		for range time.Tick(time.Second) {
			if err := g.Tick(); err != nil {
				log.Print("tick: ", err)
			}
		}
	}()
	quiet := log.New(io.Discard, "", 0)
	cert, err := g.Certificate(*dir)
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		s := &http.Server{Addr: *private, Handler: g.Private(), ReadHeaderTimeout: 5 * time.Second}
		log.Fatal(s.ListenAndServe())
	}()
	s := &http.Server{Addr: *public, Handler: g.Public(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second,
		IdleTimeout: 60 * time.Second, ErrorLog: quiet, TLSConfig: &tls.Config{Certificates: []tls.Certificate{cert}, MinVersion: tls.VersionTLS12}}
	if *plain {
		log.Fatal(s.ListenAndServe())
	}
	log.Fatal(s.ListenAndServeTLS("", ""))
}
