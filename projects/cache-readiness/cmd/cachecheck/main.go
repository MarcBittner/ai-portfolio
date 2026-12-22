// cachecheck answers one question about a Redis cluster: is it ready for its
// next peak, or for this change?
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/sizing"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

const usage = `cachecheck: is this Redis cluster ready for its next peak, or for this change?

  cachecheck collect --addr host:6379 [--user u --password-env VAR --tls] -o snap.json
  cachecheck review  (--snapshot snap.json | --addr host:6379) [--plan plan.json]
                     [--metrics http://prometheus:9090 | cloudwatch.csv] [--peak 2]
                     [--format text|json|md]
  cachecheck serve   --addr host:6379 [--user u --password-env VAR --tls]
                     [--listen :8080 --interval 60s]  review on a schedule, /metrics
  cachecheck sizing  [--peak-rps n --records n ...]
  cachecheck serve-lab        the web page and the lab cluster (used by the container)

review exits 0 with no failing check, 1 with one or more, 2 if it could not run.
It only reads. See docs/RUN-ON-YOURS.md for the exact ACL user and commands.
`

var errNotReady = errors.New("not ready")

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	err := run(ctx, os.Args[1:], os.Stdout)
	switch {
	case errors.Is(err, errNotReady):
		os.Exit(1)
	case err != nil:
		fmt.Fprintln(os.Stderr, "cachecheck: "+err.Error())
		os.Exit(2)
	}
}

func run(ctx context.Context, args []string, out io.Writer) error {
	if len(args) == 0 {
		fmt.Fprint(out, usage)
		return errors.New("name a command")
	}
	switch args[0] {
	case "collect":
		return collect(ctx, args[1:], out)
	case "review":
		return review(ctx, args[1:], out)
	case "serve":
		return serve(ctx, args[1:])
	case "sizing":
		return size(args[1:], out)
	case "serve-lab":
		return serveLab(ctx, args[1:])
	case "help", "-h", "--help":
		fmt.Fprint(out, usage)
		return nil
	}
	return fmt.Errorf("unknown command %q", args[0])
}

func connFlags(f *flag.FlagSet) func() (snapshot.Options, error) {
	var o snapshot.Options
	var env string
	f.StringVar(&o.Addr, "addr", "", "one node or the configuration endpoint, host:port")
	f.StringVar(&o.User, "user", "", "ACL user")
	f.StringVar(&env, "password-env", "", "name of the environment variable holding the password")
	f.BoolVar(&o.TLS, "tls", false, "use TLS")
	f.IntVar(&o.SampleKeys, "sample", 3000, "keys to sample per shard, -1 for none")
	f.DurationVar(&o.ScanPause, "scan-pause", 2*time.Millisecond, "pause between SCAN pages")
	f.BoolVar(&o.ScanOnPrimary, "scan-primary", false, "sample on primaries instead of a replica")
	f.BoolVar(&o.KeepKeyNames, "keep-key-names", false, "keep full key names (default: identifiers masked)")
	f.DurationVar(&o.Window, "window", 2*time.Second, "time between the two INFO samples for rates")
	return func() (snapshot.Options, error) {
		if env != "" {
			v, ok := os.LookupEnv(env)
			if !ok {
				return o, fmt.Errorf("environment variable %s is not set", env)
			}
			o.Password = v
		}
		return o, nil
	}
}

func collect(ctx context.Context, args []string, out io.Writer) error {
	f := flag.NewFlagSet("collect", flag.ContinueOnError)
	conn := connFlags(f)
	dest := f.String("o", "-", "output file")
	if err := f.Parse(args); err != nil {
		return err
	}
	o, err := conn()
	if err != nil {
		return err
	}
	if o.Addr == "" {
		return errors.New("collect needs --addr")
	}
	s, err := snapshot.Collect(ctx, o)
	if err != nil {
		return err
	}
	b, err := json.MarshalIndent(s, "", " ")
	if err != nil {
		return err
	}
	if *dest == "-" {
		_, err = out.Write(append(b, '\n'))
		return err
	}
	if err := os.WriteFile(*dest, append(b, '\n'), 0o600); err != nil {
		return err
	}
	total := 0
	for _, n := range s.Issued {
		total += n
	}
	fmt.Fprintf(out, "wrote %s: %d shards, %d commands in %d ms, %d item(s) not collected\n", *dest, len(s.Shards), total, s.DurationMS, len(s.Gaps))
	return nil
}

func review(ctx context.Context, args []string, out io.Writer) error {
	f := flag.NewFlagSet("review", flag.ContinueOnError)
	conn := connFlags(f)
	snapPath := f.String("snapshot", "", "snapshot from `cachecheck collect`")
	planPath := f.String("plan", "", "terraform show -json of a plan")
	statePath := f.String("state", "", "terraform show -json of the state")
	met := f.String("metrics", "", "Prometheus URL, or a CSV of CloudWatch data")
	window := f.Duration("metrics-window", 24*time.Hour, "how far back to query Prometheus: the busiest minute in it is judged")
	peak := f.Float64("peak", 1.5, "expected traffic as a multiple of now, 1 or more")
	growth := f.Int64("growth-bytes", 0, "data growth per shard expected before the peak")
	timeout := f.Int("node-timeout-ms", 0, "cluster-node-timeout, self-managed clusters")
	cores := f.Int("node-cores", 0, "vCPUs per node; 2 or fewer uses host CPU")
	thresholds := f.String("thresholds", "", "JSON file overriding the limits marked ours")
	format := f.String("format", "text", "text, json or md")
	if err := f.Parse(args); err != nil {
		return err
	}
	o, err := conn()
	if err != nil {
		return err
	}
	if !(*peak >= 1) || *growth < 0 {
		return errors.New("--peak must be 1 or more and --growth-bytes cannot be negative")
	}
	in := checks.Input{Peak: *peak, GrowthBytes: *growth, NodeTimeoutMS: *timeout, NodeCores: *cores, T: checks.Defaults()}
	switch {
	case *snapPath != "":
		file, err := os.Open(*snapPath)
		if err != nil {
			return err
		}
		defer file.Close()
		if in.Snap, err = snapshot.Read(file); err != nil {
			return err
		}
		in.Now = in.Snap.TakenAt
	case o.Addr != "":
		if in.Snap, err = snapshot.Collect(ctx, o); err != nil {
			return err
		}
		in.Now = time.Now()
	}
	for _, p := range []string{*planPath, *statePath} {
		if p == "" {
			continue
		}
		file, err := os.Open(p)
		if err != nil {
			return err
		}
		defer file.Close()
		if in.Plan, err = plan.Read(file); err != nil {
			return fmt.Errorf("%s: %w", p, err)
		}
	}
	switch {
	case strings.HasPrefix(*met, "http://") || strings.HasPrefix(*met, "https://"):
		if in.Metrics, err = metrics.Prometheus(ctx, *met, *window); err != nil {
			return err
		}
	case *met != "":
		file, err := os.Open(*met)
		if err != nil {
			return err
		}
		defer file.Close()
		if in.Metrics, err = metrics.ReadCSV(file); err != nil {
			return err
		}
	}
	if in.Snap == nil && in.Plan == nil && in.Metrics == nil {
		return errors.New("review needs --snapshot, --addr, --plan, --state or --metrics")
	}
	if *thresholds != "" {
		b, err := os.ReadFile(*thresholds)
		if err != nil {
			return err
		}
		if err := checks.ReadThresholds(b, &in.T); err != nil {
			return fmt.Errorf("%s: %w", *thresholds, err)
		}
	}
	rep := checks.Review(in)
	switch *format {
	case "json":
		e := json.NewEncoder(out)
		e.SetIndent("", " ")
		if err := e.Encode(rep); err != nil {
			return err
		}
	case "md":
		rep.WriteMarkdown(out)
	case "text":
		rep.WriteText(out)
	default:
		return fmt.Errorf("unknown format %q", *format)
	}
	if rep.Fails > 0 {
		return errNotReady
	}
	return nil
}

func size(args []string, out io.Writer) error {
	in := sizing.Default()
	f := flag.NewFlagSet("sizing", flag.ContinueOnError)
	f.Float64Var(&in.PeakRPS, "peak-rps", in.PeakRPS, "requests a second at peak")
	f.Float64Var(&in.CmdsPerReq, "commands", in.CmdsPerReq, "Redis commands per request")
	f.Float64Var(&in.Records, "records", in.Records, "long-lived records")
	f.Float64Var(&in.RecordBytes, "record-bytes", in.RecordBytes, "bytes per record, with key overhead")
	f.Float64Var(&in.ShortKeys, "short-keys", in.ShortKeys, "short-lived keys held at once")
	f.Float64Var(&in.ShortBytes, "short-bytes", in.ShortBytes, "bytes per short-lived key")
	f.Float64Var(&in.GrowthMonthly, "growth", in.GrowthMonthly, "growth percent per month")
	f.Float64Var(&in.Months, "months", in.Months, "horizon in months")
	f.Float64Var(&in.ShardOps, "shard-ops", in.ShardOps, "commands a second one shard sustains: measure yours")
	f.IntVar(&in.Replicas, "replicas", in.Replicas, "replicas per shard")
	f.IntVar(&in.Zones, "zones", in.Zones, "availability zones")
	f.StringVar(&in.NodeType, "node-type", in.NodeType, "ElastiCache node type")
	if err := f.Parse(args); err != nil {
		return err
	}
	r, err := sizing.Compute(in)
	if err != nil {
		return err
	}
	fmt.Fprintf(out, "%d shards x (1 primary + %d replica) = %d x %s, bound by %s\n", r.Shards, r.Replicas, r.Nodes, in.NodeType, r.BoundBy)
	for _, s := range r.Steps {
		fmt.Fprintf(out, "  %-26s %-50s %s\n", s.Name, s.Formula, s.Value)
	}
	for _, z := range r.ZoneLoss {
		fmt.Fprintln(out, "zone loss: "+z)
	}
	return nil
}
