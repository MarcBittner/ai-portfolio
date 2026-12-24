// Command fleet runs the 60 sensors of the demo in one process.
package main

import (
	"context"
	"flag"
	"log"
	"net/http"
	"path/filepath"
	"time"

	"fleetgate/internal/fleet"
)

func main() {
	dir := flag.String("dir", "", "folder for keys and spools")
	gatewayDir := flag.String("gateway-dir", "", "folder with the factory keys and the gateway certificate")
	url := flag.String("gateway", "https://127.0.0.1:8443", "address of the gateway")
	listen := flag.String("listen", "127.0.0.1:9102", "address of the second channel")
	flag.Parse()
	log.SetPrefix("fleet: ")
	f, err := fleet.Open(*dir, filepath.Join(*gatewayDir, "provision"), *url, filepath.Join(*gatewayDir, "gateway.crt"))
	if err != nil {
		log.Fatal(err)
	}
	f.Run(context.Background())
	s := &http.Server{Addr: *listen, Handler: f.Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(s.ListenAndServe())
}
