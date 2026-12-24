// Command gatekeep runs one release of the invented consent service on a loopback port.
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"consentpath/internal/gatekeep"
)

func main() {
	listen := flag.String("listen", "127.0.0.1:9000", "address; port 0 picks one and prints it")
	schema := flag.String("schema", "gatekeep", "database schema to create")
	flagFile := flag.String("flags", "", "file with the holes in this release, one per line")
	forget := flag.Bool("forget-flags", false, "delete the flag file once read, before the first request")
	flag.Parse()

	flags := gatekeep.Flags{}
	if *flagFile != "" {
		f, err := os.Open(*flagFile)
		if err != nil {
			log.Fatal(err)
		}
		if flags, err = gatekeep.ReadFlags(f); err != nil {
			log.Fatal(err)
		}
		f.Close()
		if *forget {
			if err := os.Remove(*flagFile); err != nil {
				log.Fatal(err)
			}
		}
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	// A database that was started a moment ago does not take connections yet.
	svc, err := gatekeep.Start(ctx, os.Getenv("DATABASE_URL"), *schema, flags)
	for end := time.Now().Add(30 * time.Second); err != nil && ctx.Err() == nil && time.Now().Before(end); {
		time.Sleep(time.Second)
		svc, err = gatekeep.Start(ctx, os.Getenv("DATABASE_URL"), *schema, flags)
	}
	if err != nil {
		log.Fatal(err)
	}
	defer svc.Close()
	l, err := net.Listen("tcp", *listen)
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("http://%s\n", l.Addr())
	srv := &http.Server{Handler: svc.Handler()}
	go func() {
		<-ctx.Done()
		srv.Close()
	}()
	if err := srv.Serve(l); err != http.ErrServerClosed {
		log.Fatal(err)
	}
}
