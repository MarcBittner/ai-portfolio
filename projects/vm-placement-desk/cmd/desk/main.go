// Command desk runs the control plane and two host agents in one process. Each agent
// has its own gRPC socket and owns its own QEMU processes.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"

	"vmplacementdesk/internal/agent"
	pb "vmplacementdesk/internal/agentpb"
	"vmplacementdesk/internal/migrate"
	"vmplacementdesk/internal/web"
)

func host(dir, name, qemu string) (pb.HostAgentClient, error) {
	sock := filepath.Join(dir, name+".sock")
	l, err := net.Listen("unix", sock)
	if err != nil {
		return nil, err
	}
	g := grpc.NewServer()
	pb.RegisterHostAgentServer(g, agent.New(qemu))
	go func() { log.Fatal(g.Serve(l)) }()
	c, err := grpc.NewClient("unix:"+sock, grpc.WithTransportCredentials(insecure.NewCredentials()))
	if err != nil {
		return nil, err
	}
	return pb.NewHostAgentClient(c), nil
}

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func main() {
	once := flag.String("once", "", `run one migration from JSON parameters and print it, e.g. '{"busy_mb":4,"bandwidth_mbps":64,"downtime_ms":300,"deadline_s":20}'`)
	flag.Parse()
	dir, err := os.MkdirTemp("", "desk-")
	if err != nil {
		log.Fatal(err)
	}
	qemu := env("QEMU_BIN", "qemu-system-x86_64")
	src, err := host(dir, "source", qemu)
	if err != nil {
		log.Fatal(err)
	}
	dst, err := host(dir, "destination", qemu)
	if err != nil {
		log.Fatal(err)
	}
	orch := migrate.Orchestrator{Source: src, Dest: dst, URI: "unix:" + filepath.Join(dir, "stream.sock"),
		Poll: 250 * time.Millisecond, BootTimeout: 90 * time.Second}

	if *once != "" {
		var p migrate.Params
		if err := json.Unmarshal([]byte(*once), &p); err != nil {
			log.Fatal(err)
		}
		if err := p.Validate(); err != nil {
			log.Fatal(err)
		}
		r := migrate.NewRun("once", p)
		orch.Execute(context.Background(), r)
		b, _ := json.MarshalIndent(r.Snapshot(), "", " ")
		fmt.Println(string(b))
		os.RemoveAll(dir)
		return
	}
	// A stale stream socket from the previous run would stop the destination listening.
	s := &web.Server{Migrate: func(ctx context.Context, r *migrate.Run) {
		_ = os.Remove(filepath.Join(dir, "stream.sock"))
		orch.Execute(ctx, r)
	}}
	addr := ":" + env("PORT", "8080")
	log.Printf("listening on %s", addr)
	srv := &http.Server{Addr: addr, Handler: s.Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
