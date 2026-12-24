package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"errors"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/lab"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/web"
)

// startHelper starts a process that the kernel should end first if memory runs out:
// a helper comes back by itself, while the main process takes the cluster with it.
func startHelper(cmd *exec.Cmd) error {
	if err := cmd.Start(); err != nil {
		return err
	}
	if err := os.WriteFile(fmt.Sprintf("/proc/%d/oom_score_adj", cmd.Process.Pid), []byte("500"), 0o644); err != nil {
		log.Printf("%s: %v", cmd.Path, err)
	}
	return nil
}

// keep restarts a helper process for as long as the lab runs.
func keep(ctx context.Context, name string, mk func() *exec.Cmd) {
	go func() {
		for ctx.Err() == nil {
			cmd := mk()
			cmd.Stderr = os.Stderr
			start := time.Now()
			if err := startHelper(cmd); err != nil {
				log.Printf("%s: %v", name, err)
				return
			}
			done := make(chan error, 1)
			go func() { done <- cmd.Wait() }()
			select {
			case <-ctx.Done():
				cmd.Process.Signal(syscall.SIGTERM)
				<-done
				return
			case err := <-done:
				log.Printf("%s exited after %s: %v", name, time.Since(start).Round(time.Second), err)
				time.Sleep(3 * time.Second)
			}
		}
	}()
}

func defaultListen() string {
	if p := os.Getenv("PORT"); p != "" {
		return ":" + p
	}
	return ":8080"
}

// prometheusConfig copies the config and its rules, with the scrape target on the port in use.
func prometheusConfig(deploy, data, listen string) (string, error) {
	_, port, err := net.SplitHostPort(listen)
	if err != nil {
		return "", err
	}
	dir := filepath.Join(data, "prom-config")
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return "", err
	}
	for _, name := range []string{"prometheus.yml", "rules.yml"} {
		b, err := os.ReadFile(filepath.Join(deploy, name))
		if err != nil {
			return "", err
		}
		b = bytes.ReplaceAll(b, []byte("127.0.0.1:8080"), []byte("127.0.0.1:"+port))
		if err := os.WriteFile(filepath.Join(dir, name), b, 0o600); err != nil {
			return "", err
		}
	}
	return filepath.Join(dir, "prometheus.yml"), nil
}

const grafanaURL = "http://127.0.0.1:3000"

// helpers starts Prometheus and redis_exporter when the image has them, and readies Grafana.
func helpers(ctx context.Context, l *lab.Lab, deploy, data, listen string) (prom string, graf *onDemand, err error) {
	have := func(bin string) (string, bool) { p, err := exec.LookPath(bin); return p, err == nil }
	if bin, ok := have("redis_exporter"); ok {
		keep(ctx, "redis_exporter", func() *exec.Cmd {
			c := exec.Command(bin, "--web.listen-address=127.0.0.1:9121", "--redis.addr=", "--config-command=-")
			c.Env = append(os.Environ(), "REDIS_USER=exporter", "REDIS_PASSWORD="+l.Cluster.ExPass)
			return c
		})
	}
	if bin, ok := have("prometheus"); ok {
		prom = "http://127.0.0.1:9090"
		config, err := prometheusConfig(deploy, data, listen)
		if err != nil {
			return "", nil, err
		}
		keep(ctx, "prometheus", func() *exec.Cmd {
			return exec.Command(bin, "--config.file="+config, "--storage.tsdb.path="+filepath.Join(data, "prom"),
				"--storage.tsdb.retention.time=6h", "--storage.tsdb.retention.size=200MB", "--web.listen-address=127.0.0.1:9090", "--log.level=warn", "--query.timeout=10s", "--query.max-samples=5000000", "--query.max-concurrency=4")
		})
	}
	if bin, ok := have("grafana"); ok {
		home := os.Getenv("GRAFANA_HOME")
		provisioning := filepath.Join(deploy, "grafana", "provisioning")
		gdata := filepath.Join(data, "grafana")
		if err := os.MkdirAll(gdata, 0o700); err != nil {
			return "", nil, err
		}
		env := os.Environ()
		for _, kv := range []string{"GF_PATHS_DATA=" + gdata, "GF_PATHS_LOGS=" + gdata + "/logs", "GF_PATHS_PLUGINS=" + gdata + "/plugins",
			"GF_PATHS_PROVISIONING=" + provisioning, "GF_DASHBOARD_DIR=" + filepath.Join(deploy, "grafana", "dashboards"),
			// Nobody signs in: the password is random and never shown, and the form is off.
			"GF_SECURITY_ADMIN_PASSWORD=" + randomPassword()} {
			env = append(env, kv)
		}
		graf = &onDemand{name: "grafana", ready: grafanaURL + "/grafana/api/health", idle: 10 * time.Minute,
			mk: func() *exec.Cmd {
				c := exec.Command(bin, "server", "--homepath="+home, "--config="+filepath.Join(deploy, "grafana", "grafana.ini"))
				c.Env = env
				return c
			},
			paused: func() bool {
				run := l.State(1 << 62).Run
				return run != nil && run.State == "running"
			}}
		go graf.watch(ctx, 300*time.Millisecond)
	}
	return prom, graf, nil
}

func serveLab(ctx context.Context, args []string) error {
	f := flag.NewFlagSet("serve-lab", flag.ContinueOnError)
	listen := f.String("listen", defaultListen(), "address of the page; the default port is $PORT, or 8080")
	data := f.String("data", filepath.Join(os.TempDir(), "cachecheck-lab"), "working directory, wiped at start")
	deploy := f.String("deploy", "deploy", "directory with prometheus.yml and grafana/")
	redisBin := f.String("redis-server", "redis-server", "redis-server binary")
	// Redis fsyncs nodes.conf on every CLUSTER SETSLOT, so a slow disk paces a reshard.
	redisDir := f.String("redis-dir", "", "directory for the Redis nodes (default /dev/shm if present)")
	if err := f.Parse(args); err != nil {
		return err
	}
	if err := os.RemoveAll(*data); err != nil {
		return err
	}
	if err := os.MkdirAll(*data, 0o700); err != nil {
		return err
	}
	abs, err := filepath.Abs(*deploy)
	if err != nil {
		return err
	}
	if *redisDir == "" {
		*redisDir = filepath.Join(*data, "redis")
		if st, err := os.Stat("/dev/shm"); err == nil && st.IsDir() {
			*redisDir = "/dev/shm/cachecheck-" + strings.TrimPrefix(*listen, ":")
		}
	}
	l := lab.New(lab.Config{Dir: *redisDir, RedisServer: *redisBin})
	if err := l.Start(ctx); err != nil {
		return fmt.Errorf("start the lab cluster: %w", err)
	}
	prom, graf, err := helpers(ctx, l, abs, *data, *listen)
	if err != nil {
		return err
	}
	s := &web.Server{Lab: l, PrometheusURL: prom}
	if graf != nil {
		s.GrafanaURL, s.WakeGrafana = grafanaURL, graf.Wake
	}
	srv := &http.Server{Addr: *listen, Handler: s.Handler(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 30 * time.Second, IdleTimeout: 2 * time.Minute}
	go func() {
		<-ctx.Done()
		shut, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		srv.Shutdown(shut)
		l.Cluster.Stop()
	}()
	log.Printf("lab ready on %s", *listen)
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

func randomPassword() string {
	b := make([]byte, 24)
	rand.Read(b)
	return hex.EncodeToString(b)
}
