package main

import (
	"bytes"
	"context"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/pipeline"
)

// The command a pipeline calls: 0 passes, 1 stops the build, 2 could not tell.
func TestTheCommandsExitCodes(t *testing.T) {
	binary := os.Getenv("TF_ACC_TERRAFORM_PATH")
	if os.Getenv("TF_ACC") == "" || binary == "" {
		t.Skip("set TF_ACC=1 and TF_ACC_TERRAFORM_PATH to run Terraform")
	}
	ctx := context.Background()
	root := t.TempDir()
	plugin := filepath.Join(root, "provider")
	if out, err := exec.Command("go", "build", "-o", plugin, "../terraform-provider-netlab").CombinedOutput(); err != nil {
		t.Fatalf("%v: %s", err, out)
	}
	tf := pipeline.Terraform{Binary: binary, Mirror: filepath.Join(root, "mirror")}
	if err := pipeline.InstallProvider(plugin, tf.Mirror); err != nil {
		t.Fatal(err)
	}
	dir := filepath.Join(root, "network")
	if err := pipeline.CopyNetwork("../../network", dir); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(devices.New().Handler())
	t.Cleanup(server.Close)
	client := devices.Client{Base: server.URL, Space: "lab"}

	run := func(f func(context.Context, pipeline.Terraform, string, devices.Client, *bytes.Buffer) (int, error), want int, says string) {
		t.Helper()
		var out bytes.Buffer
		code, err := f(ctx, tf, dir, client, &out)
		if code != want || !strings.Contains(out.String(), says) {
			t.Fatalf("exit %d, want %d (%v)\n%s", code, want, err, out.String())
		}
	}
	checkCmd := func(c context.Context, tf pipeline.Terraform, d string, cl devices.Client, out *bytes.Buffer) (int, error) {
		return check(c, tf, d, cl, out)
	}
	applyCmd := func(c context.Context, tf pipeline.Terraform, d string, cl devices.Client, out *bytes.Buffer) (int, error) {
		return apply(c, tf, d, cl, out)
	}
	run(checkCmd, passed, "First build")
	run(applyCmd, passed, "Applied.")

	routes := filepath.Join(dir, "routes.tf")
	written, err := os.ReadFile(routes)
	if err != nil {
		t.Fatal(err)
	}
	change := func(to string) {
		if err := os.WriteFile(routes, bytes.Replace(written, []byte("10.20.0.0/19"), []byte(to), 1), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	change("10.20.16.0/20")
	run(checkCmd, stopped, "LOST: warehouse scanners lose the order system")
	// Nothing that was stopped can be applied.
	run(applyCmd, stopped, "")
	change("10.20.0.0/16")
	run(checkCmd, passed, "PASSED.")
	run(applyCmd, passed, "Applied.")

	change("not an address")
	run(checkCmd, unknown, "")
}
