// cutoffcheck serves the demo, and runs the same check as one command for a pipeline.
//
//	cutoffcheck serve                     the web page
//	cutoffcheck devices                   a stand-alone lab device service
//	cutoffcheck check -dir network        plan and check; exit 0 pass, 1 stopped, 2 could not tell
//	cutoffcheck apply -dir network        apply the plan that check saved
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/pipeline"
	"cutoffcheck/internal/web"
)

const (
	passed  = 0
	stopped = 1
	unknown = 2
)

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}

func main() {
	command, args := "serve", os.Args[1:]
	if len(args) > 0 {
		command, args = args[0], args[1:]
	}
	switch command {
	case "serve":
		serve()
	case "devices":
		flags := flag.NewFlagSet("devices", flag.ExitOnError)
		listen := flags.String("listen", "127.0.0.1:9000", "address to listen on")
		_ = flags.Parse(args)
		server := &http.Server{Addr: *listen, Handler: devices.New().Handler(), ReadHeaderTimeout: 5 * time.Second}
		log.Fatal(server.ListenAndServe())
	case "check", "apply":
		flags := flag.NewFlagSet(command, flag.ExitOnError)
		dir := flags.String("dir", "network", "folder with the .tf files and topology.json")
		url := flags.String("url", env("NETLAB_URL", "http://127.0.0.1:9000"), "device service")
		space := flags.String("space", env("NETLAB_SPACE", "lab"), "copy of the lab")
		_ = flags.Parse(args)
		tf := pipeline.Terraform{Binary: env("TERRAFORM", "terraform"), Mirror: os.Getenv("PROVIDER_MIRROR"), Timeout: 5 * time.Minute}
		client := devices.Client{Base: *url, Space: *space}
		run := check
		if command == "apply" {
			run = apply
		}
		code, err := run(context.Background(), tf, *dir, client, os.Stdout)
		if err != nil {
			fmt.Fprintln(os.Stderr, "error:", err)
		}
		os.Exit(code)
	default:
		fmt.Fprintln(os.Stderr, "use: cutoffcheck serve | devices | check | apply")
		os.Exit(unknown)
	}
}

func revisionFile(dir string) string { return filepath.Join(dir, pipeline.PlanFile+".revision") }

func check(ctx context.Context, tf pipeline.Terraform, dir string, client devices.Client, out io.Writer) (int, error) {
	var topo netmodel.Topology
	raw, err := os.ReadFile(filepath.Join(dir, "topology.json"))
	if err != nil {
		return unknown, err
	}
	if err := json.Unmarshal(raw, &topo); err != nil {
		return unknown, err
	}
	if err := os.Remove(revisionFile(dir)); err != nil && !os.IsNotExist(err) {
		return unknown, err
	}
	if err := tf.Init(ctx, dir); err != nil {
		return unknown, err
	}
	plan, err := tf.Plan(ctx, dir, client)
	if err != nil {
		return unknown, err
	}
	listing, err := client.List(ctx)
	if err != nil {
		return unknown, err
	}
	// A lab with nothing on it has no connection to lose yet.
	if len(plan.Before) == 0 && len(listing.Objects) == 0 {
		fmt.Fprintf(out, "First build: %d objects to create, nothing to compare with.\n", len(plan.After))
		return passed, os.WriteFile(revisionFile(dir), []byte(strconv.Itoa(plan.Revision)), 0o600)
	}
	result, err := pipeline.Judge(topo, plan, listing.Objects)
	if err != nil {
		return unknown, err
	}
	report := result.Report
	fmt.Fprintf(out, "Compared all traffic in %d pieces: %d stop working, %d newly open.\n", report.Pieces, report.LostPieces, report.OpenPieces)
	for _, f := range result.Found {
		how := "Terraform's read"
		if f.How == pipeline.ByList {
			how = "the device's list against the state"
		}
		fmt.Fprintf(out, "Not as the code says: %s %s on %s (found by %s)\n", strings.ReplaceAll(f.Kind, "_", " "), f.Name, topo.Name(f.Device), how)
	}
	for _, c := range report.Connections {
		if c.Before && !c.After {
			fmt.Fprintf(out, "LOST: %s\n", c.Short)
			for _, h := range c.Trace.Hops {
				mark := "ok  "
				if !h.OK {
					mark = "DROP"
				}
				fmt.Fprintf(out, "  %s %-7s %s: %s\n", mark, h.Way, h.Name, h.Note)
			}
		}
	}
	for _, v := range report.Broken {
		fmt.Fprintf(out, "BROKEN STANDARD: %s For example %s.\n", v.Standard, v.Example)
	}
	unmanaged := len(pipeline.Unmanaged(plan, listing.Objects)) > 0
	if report.Stopped || unmanaged {
		fmt.Fprintln(out, "STOPPED. Nothing is applied.")
		return stopped, nil
	}
	fmt.Fprintln(out, "PASSED.")
	return passed, os.WriteFile(revisionFile(dir), []byte(strconv.Itoa(plan.Revision)), 0o600)
}

func apply(ctx context.Context, tf pipeline.Terraform, dir string, client devices.Client, out io.Writer) (int, error) {
	raw, err := os.ReadFile(revisionFile(dir))
	if err != nil {
		return stopped, fmt.Errorf("no plan passed the check here: run check first (%w)", err)
	}
	revision, err := strconv.Atoi(strings.TrimSpace(string(raw)))
	if err != nil {
		return unknown, err
	}
	if err := tf.Apply(ctx, dir, client, revision, nil); err != nil {
		return stopped, err
	}
	fmt.Fprintln(out, "Applied.")
	return passed, os.Remove(revisionFile(dir))
}

func serve() {
	server, err := web.New(web.Options{
		Network:   env("NETWORK_DIR", "network"),
		Work:      env("WORK_DIR", filepath.Join(os.TempDir(), "cutoffcheck")),
		Mirror:    os.Getenv("PROVIDER_MIRROR"),
		Terraform: env("TERRAFORM", "terraform"),
	})
	if err != nil {
		log.Fatal(err)
	}
	go func() {
		start := time.Now()
		if err := server.Prepare(context.Background()); err != nil {
			log.Print("the lab did not start: ", err)
			return
		}
		log.Printf("lab ready in %.1fs", time.Since(start).Seconds())
	}()
	public := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: server.Handler(),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, IdleTimeout: time.Minute}
	log.Fatal(public.ListenAndServe())
}
