package main

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
	"time"

	"vmplacementdesk/internal/migrate"
)

// Runs real QEMU processes; skipped where QEMU is not installed.
func TestLiveMigrationWithQEMU(t *testing.T) {
	if _, err := exec.LookPath("qemu-system-x86_64"); err != nil {
		t.Skip("qemu-system-x86_64 not installed")
	}
	dir, err := os.MkdirTemp("", "desk-test-")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { os.RemoveAll(dir) })
	src, err := host(dir, "source", "qemu-system-x86_64")
	if err != nil {
		t.Fatal(err)
	}
	dst, err := host(dir, "destination", "qemu-system-x86_64")
	if err != nil {
		t.Fatal(err)
	}
	o := migrate.Orchestrator{Source: src, Dest: dst, URI: "unix:" + filepath.Join(dir, "stream.sock"),
		Poll: 100 * time.Millisecond, BootTimeout: 2 * time.Minute}
	for name, c := range map[string]struct {
		p    migrate.Params
		want migrate.State
		on   string
	}{
		"completes": {migrate.Params{BusyMB: 2, BandwidthMBps: 500, DowntimeMS: 2000, DeadlineS: 45}, migrate.Completed, "destination"},
		"cancelled": {migrate.Params{BusyMB: 24, BandwidthMBps: 4, DowntimeMS: 20, DeadlineS: 3}, migrate.RolledBack, "source"},
	} {
		os.Remove(filepath.Join(dir, "stream.sock"))
		r := migrate.NewRun(name, c.p)
		o.Execute(context.Background(), r)
		if got := r.Snapshot(); got.State != c.want || got.GuestOn != c.on || got.CountTo <= got.CountFrom {
			t.Errorf("%s: %s on %q: %s", name, got.State, got.GuestOn, got.Summary)
		}
	}
}
