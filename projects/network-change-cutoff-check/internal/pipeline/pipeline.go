// Package pipeline runs Terraform on the network code and checks the plan it makes.
package pipeline

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
)

// PlanFile is the saved plan inside the working folder.
const PlanFile = "tfplan"

type Terraform struct {
	Binary string
	// Mirror is a filesystem mirror that holds the provider, so nothing is downloaded.
	Mirror  string
	Timeout time.Duration
}

// InstallProvider lays the built provider out the way a filesystem mirror expects it.
func InstallProvider(binary, mirror string) error {
	dir := filepath.Join(mirror, "registry.terraform.io", "local", "netlab", "1.0.0", runtime.GOOS+"_"+runtime.GOARCH)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	abs, err := filepath.Abs(binary)
	if err != nil {
		return err
	}
	target := filepath.Join(dir, "terraform-provider-netlab_v1.0.0")
	_ = os.Remove(target)
	return os.Symlink(abs, target)
}

// CopyNetwork copies the code and the wiring, and nothing an earlier run left beside them.
func CopyNetwork(from, to string) error {
	files, err := filepath.Glob(filepath.Join(from, "*.tf"))
	if err != nil {
		return err
	}
	if err := os.MkdirAll(to, 0o755); err != nil {
		return err
	}
	for _, path := range append(files, filepath.Join(from, "topology.json")) {
		raw, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		if err := os.WriteFile(filepath.Join(to, filepath.Base(path)), raw, 0o644); err != nil {
			return err
		}
	}
	return nil
}

func (t Terraform) run(ctx context.Context, dir string, client devices.Client, args ...string) ([]byte, error) {
	limit := t.Timeout
	if limit == 0 {
		limit = 45 * time.Second
	}
	ctx, cancel := context.WithTimeout(ctx, limit)
	defer cancel()
	cmd := exec.CommandContext(ctx, t.Binary, args...)
	cmd.Dir = dir
	cmd.WaitDelay = 2 * time.Second
	// A short, explicit environment: nothing of the server's reaches Terraform.
	cmd.Env = []string{
		"PATH=/usr/local/bin:/usr/bin:/bin", "HOME=" + os.TempDir(), "TMPDIR=" + os.TempDir(),
		"CHECKPOINT_DISABLE=1", "TF_IN_AUTOMATION=1", "TF_INPUT=0",
		// Keep Terraform and the provider small: the whole demo lives in 256 MB.
		"GOGC=30", "GOMEMLIMIT=100MiB", "GOMAXPROCS=2",
		"NETLAB_URL=" + client.Base, "NETLAB_SPACE=" + client.Space, "NETLAB_SESSION=" + client.Session,
	}
	if t.Mirror != "" {
		rc := filepath.Join(t.Mirror, "terraform.rc")
		body := fmt.Sprintf("provider_installation {\n  filesystem_mirror {\n    path = %q\n  }\n}\n", t.Mirror)
		if _, err := os.Stat(rc); err != nil {
			if err := os.WriteFile(rc, []byte(body), 0o644); err != nil {
				return nil, err
			}
		}
		cmd.Env = append(cmd.Env, "TF_CLI_CONFIG_FILE="+rc)
	}
	var out, errs bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &errs
	if err := cmd.Run(); err != nil {
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return out.Bytes(), fmt.Errorf("terraform %s took longer than %s and was stopped", args[0], limit)
		}
		return out.Bytes(), fmt.Errorf("terraform %s failed: %s", args[0], strings.TrimSpace(errs.String()))
	}
	return out.Bytes(), nil
}

func (t Terraform) Init(ctx context.Context, dir string) error {
	_, err := t.run(ctx, dir, devices.Client{}, "init", "-no-color", "-input=false")
	return err
}

// Ref is a resource Terraform reports as changed.
type Ref struct {
	Address string
	Kind    string
	Device  string
	Name    string
	Action  string
}

// Plan is what Terraform's plan says, read from its JSON form.
type Plan struct {
	// Text is what terraform plan printed.
	Text     string
	Revision int
	// Before is what the devices hold that the code manages, after Terraform read them.
	Before []netmodel.Object
	// After is what will be there once the plan is applied.
	After []netmodel.Object
	// Changes are the resources the plan would touch; Drift those that no longer match the state.
	Changes, Drift []Ref
}

type change struct {
	Address string `json:"address"`
	Type    string `json:"type"`
	Mode    string `json:"mode"`
	Change  struct {
		Actions []string        `json:"actions"`
		Before  json.RawMessage `json:"before"`
		After   json.RawMessage `json:"after"`
	} `json:"change"`
}

func object(c change, raw json.RawMessage) (netmodel.Object, bool, error) {
	var id struct{ Device, Name string }
	if len(raw) == 0 || string(raw) == "null" {
		return netmodel.Object{}, false, nil
	}
	if err := json.Unmarshal(raw, &id); err != nil {
		return netmodel.Object{}, false, err
	}
	return netmodel.Object{Kind: strings.TrimPrefix(c.Type, "netlab_"), Device: id.Device, Name: id.Name, Body: raw}, true, nil
}

// ReadPlan takes the output of terraform show -json for a saved plan.
func ReadPlan(raw []byte) (*Plan, error) {
	var doc struct {
		FormatVersion   string   `json:"format_version"`
		ResourceChanges []change `json:"resource_changes"`
		ResourceDrift   []change `json:"resource_drift"`
		Errored         bool     `json:"errored"`
	}
	if err := json.Unmarshal(raw, &doc); err != nil {
		return nil, fmt.Errorf("the plan is not readable: %w", err)
	}
	if !strings.HasPrefix(doc.FormatVersion, "1.") || doc.Errored {
		return nil, fmt.Errorf("the plan is not one this check understands (format %q)", doc.FormatVersion)
	}
	p := &Plan{}
	for _, c := range doc.ResourceChanges {
		if c.Mode != "managed" || !strings.HasPrefix(c.Type, "netlab_") {
			return nil, fmt.Errorf("the plan holds %s, which this check cannot judge", c.Address)
		}
		before, had, err := object(c, c.Change.Before)
		if err != nil {
			return nil, err
		}
		after, has, err := object(c, c.Change.After)
		if err != nil {
			return nil, err
		}
		if had {
			p.Before = append(p.Before, before)
		}
		if has {
			p.After = append(p.After, after)
		}
		if action := strings.Join(c.Change.Actions, " then "); action != "no-op" {
			o := after
			if !has {
				o = before
			}
			p.Changes = append(p.Changes, Ref{c.Address, o.Kind, o.Device, o.Name, action})
		}
	}
	for _, c := range doc.ResourceDrift {
		action := strings.Join(c.Change.Actions, " then ")
		if action == "no-op" {
			continue
		}
		o, ok, err := object(c, c.Change.Before)
		if err != nil || !ok {
			return nil, fmt.Errorf("unreadable drift for %s: %v", c.Address, err)
		}
		p.Drift = append(p.Drift, Ref{c.Address, o.Kind, o.Device, o.Name, action})
	}
	return p, nil
}

// Plan runs terraform plan and notes the revision of the devices it was made against.
func (t Terraform) Plan(ctx context.Context, dir string, client devices.Client) (*Plan, error) {
	listing, err := client.List(ctx)
	if err != nil {
		return nil, err
	}
	text, err := t.run(ctx, dir, client, "plan", "-no-color", "-input=false", "-parallelism=4", "-out="+PlanFile)
	if err != nil {
		return nil, err
	}
	raw, err := t.run(ctx, dir, client, "show", "-json", PlanFile)
	if err != nil {
		return nil, err
	}
	p, err := ReadPlan(raw)
	if err != nil {
		return nil, err
	}
	p.Text, p.Revision = string(text), listing.Revision
	return p, nil
}

// Apply applies the saved plan, and refuses if the devices changed since it was made.
// Extra, if given, runs inside the same locked session.
func (t Terraform) Apply(ctx context.Context, dir string, client devices.Client, revision int, extra func(context.Context, devices.Client) error) error {
	session, err := client.Open(ctx, revision)
	if err != nil {
		return err
	}
	defer session.Close(context.WithoutCancel(ctx))
	if _, err := t.run(ctx, dir, session, "apply", "-no-color", "-input=false", "-parallelism=4", PlanFile); err != nil {
		return err
	}
	if extra != nil {
		return extra(ctx, session)
	}
	return nil
}
