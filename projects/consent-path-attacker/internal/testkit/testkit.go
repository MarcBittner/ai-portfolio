// Package testkit builds the programs once for each test package and starts them against a real PostgreSQL.
package testkit

import (
	"bufio"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	embedded "github.com/fergusstrange/embedded-postgres"
)

var (
	Bin         string
	DatabaseURL string
	schemas     atomic.Int64
)

// Root is the project folder.
func Root() string {
	_, file, _, _ := runtime.Caller(0)
	return filepath.Join(filepath.Dir(file), "..", "..")
}

func Example(name string) string { return filepath.Join(Root(), "examples", "gatekeep", name) }

// Main prepares the programs and the database, runs the tests and cleans up.
func Main(m *testing.M) {
	code, err := run(m)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	os.Exit(code)
}

func run(m *testing.M) (int, error) {
	dir, err := os.MkdirTemp("", "cpa-test-")
	if err != nil {
		return 0, err
	}
	defer os.RemoveAll(dir)
	Bin = dir
	build := exec.Command("go", "build", "-o", dir+"/", "./cmd/gatekeep", "./cmd/cpa")
	build.Dir = Root()
	if out, err := build.CombinedOutput(); err != nil {
		return 0, fmt.Errorf("go build: %w\n%s", err, out)
	}
	DatabaseURL = os.Getenv("DATABASE_URL")
	if DatabaseURL == "" {
		l, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			return 0, err
		}
		port := l.Addr().(*net.TCPAddr).Port
		l.Close()
		pg := embedded.NewDatabase(embedded.DefaultConfig().Port(uint32(port)).RuntimePath(filepath.Join(dir, "pg")).Logger(io.Discard))
		if err := pg.Start(); err != nil {
			return 0, fmt.Errorf("DATABASE_URL is not set, and a PostgreSQL of our own did not start (it refuses to run as root): %w", err)
		}
		defer func() { _ = pg.Stop() }()
		DatabaseURL = fmt.Sprintf("postgres://postgres:postgres@127.0.0.1:%d/postgres", port)
	}
	return m.Run(), nil
}

// Service starts a build of Gatekeep with these flags and returns its address.
func Service(t testing.TB, flags ...string) string {
	t.Helper()
	file := filepath.Join(t.TempDir(), "flags")
	if err := os.WriteFile(file, []byte(strings.Join(flags, "\n")), 0o600); err != nil {
		t.Fatal(err)
	}
	schema := fmt.Sprintf("test_%d_%d_%d", os.Getpid(), schemas.Add(1), time.Now().UnixNano()%1e6)
	cmd := exec.Command(filepath.Join(Bin, "gatekeep"), "-listen", "127.0.0.1:0", "-schema", schema, "-flags", file)
	cmd.Env = []string{"DATABASE_URL=" + DatabaseURL}
	cmd.Stderr = os.Stderr
	out, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
		drop(t, schema)
	})
	line, err := bufio.NewReader(out).ReadString('\n')
	if err != nil {
		t.Fatal("the service did not start")
	}
	return strings.TrimSpace(line)
}
