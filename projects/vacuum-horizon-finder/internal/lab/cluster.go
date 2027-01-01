package lab

import (
	"context"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"syscall"
	"time"

	"github.com/jackc/pgx/v5"
)

const (
	primaryPort = "5432"
	replicaPort = "5433"
)

// binDir finds the PostgreSQL server programs: PG_BIN, then the Debian path, then pg_config.
func binDir() (string, error) {
	if d := os.Getenv("PG_BIN"); d != "" {
		return d, nil
	}
	if found, _ := filepath.Glob("/usr/lib/postgresql/*/bin/initdb"); len(found) > 0 {
		sort.Strings(found)
		return filepath.Dir(found[len(found)-1]), nil
	}
	if out, err := exec.Command("pg_config", "--bindir").Output(); err == nil {
		return strings.TrimSpace(string(out)), nil
	}
	return "", errors.New("no PostgreSQL server found: install one or set PG_BIN to the folder that holds initdb")
}

// servers is one primary and one streaming replica in a folder of their own.
type servers struct {
	dir   string
	procs []*exec.Cmd
	done  []chan struct{}
	said  tail
}

// tail keeps the last lines the servers printed, for the day one of them does not start.
type tail struct {
	mu  sync.Mutex
	buf []byte
}

func (t *tail) Write(p []byte) (int, error) {
	t.mu.Lock()
	defer t.mu.Unlock()
	t.buf = append(t.buf, p...)
	if extra := len(t.buf) - 4096; extra > 0 {
		t.buf = t.buf[extra:]
	}
	return len(p), nil
}

func (t *tail) String() string {
	t.mu.Lock()
	defer t.mu.Unlock()
	return string(t.buf)
}

func (s *servers) start(bin, name, port string, settings ...string) error {
	args := []string{"-D", filepath.Join(s.dir, name), "-p", port, "-k", s.dir, "-c", "listen_addresses="}
	for _, v := range append([]string{
		"shared_buffers=16MB", "fsync=off", "full_page_writes=off", "jit=off",
		"wal_level=logical", "max_prepared_transactions=5", "max_slot_wal_keep_size=96MB",
		"max_standby_streaming_delay=-1", "log_min_messages=fatal",
		// The lab's VACUUM runs are the ones a visitor starts.
		"autovacuum=off",
	}, settings...) {
		args = append(args, "-c", v)
	}
	cmd := exec.Command(filepath.Join(bin, "postgres"), args...)
	cmd.Stderr = &s.said
	if err := cmd.Start(); err != nil {
		return err
	}
	done := make(chan struct{})
	go func() { _ = cmd.Wait(); close(done) }()
	s.procs, s.done = append(s.procs, cmd), append(s.done, done)
	return nil
}

func (s *servers) stop() {
	for i, p := range s.procs {
		_ = p.Process.Signal(syscall.SIGINT)
		select {
		case <-s.done[i]:
		case <-time.After(4 * time.Second):
			// SIGQUIT makes the postmaster take its children with it; SIGKILL would orphan them.
			_ = p.Process.Signal(syscall.SIGQUIT)
			<-s.done[i]
		}
	}
	_ = os.RemoveAll(s.dir)
}

func (s *servers) connect(ctx context.Context, port, db, app string) (*pgx.Conn, error) {
	return pgx.Connect(ctx, fmt.Sprintf("host=%s port=%s user=app dbname=%s application_name=%s connect_timeout=5", s.dir, port, db, app))
}

func (s *servers) waitUp(ctx context.Context, port string) error {
	for {
		c, err := s.connect(ctx, port, "postgres", "lab")
		if err == nil {
			return c.Close(ctx)
		}
		select {
		case <-ctx.Done():
			return fmt.Errorf("server on port %s did not start: %w\n%s", port, err, s.said.String())
		case <-time.After(50 * time.Millisecond):
		}
	}
}

// launch copies one freshly initialised data folder twice, so the replica needs no base backup.
func launch(ctx context.Context, parent string) (*servers, error) {
	bin, err := binDir()
	if err != nil {
		return nil, err
	}
	dir, err := os.MkdirTemp(parent, "vhf-")
	if err != nil {
		return nil, err
	}
	s := &servers{dir: dir}
	fail := func(err error) (*servers, error) { s.stop(); return nil, err }

	primary, replica := filepath.Join(dir, "primary"), filepath.Join(dir, "replica")
	if template := os.Getenv("PG_TEMPLATE"); template != "" {
		err = copyDir(template, primary)
	} else {
		var out []byte
		if out, err = exec.CommandContext(ctx, filepath.Join(bin, "initdb"), "-D", primary, "-U", "app", "--auth=trust", "--no-sync", "--wal-segsize=1").CombinedOutput(); err != nil {
			err = fmt.Errorf("initdb: %w: %s", err, out)
		}
	}
	if err != nil {
		return fail(err)
	}
	if err = copyDir(primary, replica); err != nil {
		return fail(err)
	}
	if err = os.WriteFile(filepath.Join(replica, "standby.signal"), nil, 0o600); err != nil {
		return fail(err)
	}
	if err = s.start(bin, "primary", primaryPort); err != nil {
		return fail(err)
	}
	if err = s.waitUp(ctx, primaryPort); err != nil {
		return fail(err)
	}
	c, err := s.connect(ctx, primaryPort, "postgres", "lab")
	if err != nil {
		return fail(err)
	}
	_, err = c.Exec(ctx, "SELECT pg_create_physical_replication_slot('replica_1', true)")
	_ = c.Close(ctx)
	if err != nil {
		return fail(err)
	}
	if err = s.start(bin, "replica", replicaPort,
		"primary_conninfo=host="+dir+" port="+primaryPort+" user=app application_name=replica_1",
		"primary_slot_name=replica_1", "hot_standby_feedback=on", "wal_receiver_status_interval=1"); err != nil {
		return fail(err)
	}
	if err = s.waitUp(ctx, replicaPort); err != nil {
		return fail(err)
	}
	return s, nil
}

func copyDir(from, to string) error {
	return filepath.WalkDir(from, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(from, path)
		if err != nil {
			return err
		}
		target := filepath.Join(to, rel)
		if d.IsDir() {
			return os.Mkdir(target, 0o700)
		}
		data, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		return os.WriteFile(target, data, 0o600)
	})
}
