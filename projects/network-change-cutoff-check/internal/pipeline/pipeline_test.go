package pipeline_test

import (
	"context"
	"encoding/json"
	"errors"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/pipeline"
)

var ctx = context.Background()

type lab struct {
	tf      pipeline.Terraform
	dir     string
	client  devices.Client
	service *devices.Service
	topo    netmodel.Topology
}

// newLab builds the provider, applies the written network to an empty device service
// with a real Terraform, and returns the pieces.
func newLab(t *testing.T) lab {
	t.Helper()
	binary := os.Getenv("TF_ACC_TERRAFORM_PATH")
	if os.Getenv("TF_ACC") == "" || binary == "" {
		t.Skip("set TF_ACC=1 and TF_ACC_TERRAFORM_PATH to run Terraform")
	}
	root := t.TempDir()
	plugin := filepath.Join(root, "terraform-provider-netlab")
	if out, err := exec.Command("go", "build", "-o", plugin, "../../cmd/terraform-provider-netlab").CombinedOutput(); err != nil {
		t.Fatalf("%v: %s", err, out)
	}
	l := lab{tf: pipeline.Terraform{Binary: binary, Mirror: filepath.Join(root, "mirror")}, dir: filepath.Join(root, "network"), service: devices.New()}
	if err := pipeline.InstallProvider(plugin, l.tf.Mirror); err != nil {
		t.Fatal(err)
	}
	if err := pipeline.CopyNetwork("../../network", l.dir); err != nil {
		t.Fatal(err)
	}
	raw, err := os.ReadFile(filepath.Join(l.dir, "topology.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &l.topo); err != nil {
		t.Fatal(err)
	}
	server := httptest.NewServer(l.service.Handler())
	t.Cleanup(server.Close)
	l.client = devices.Client{Base: server.URL, Space: "test"}
	if err := l.tf.Init(ctx, l.dir); err != nil {
		t.Fatal(err)
	}
	l.apply(t, l.plan(t), nil)
	return l
}

func (l lab) plan(t *testing.T) *pipeline.Plan {
	t.Helper()
	p, err := l.tf.Plan(ctx, l.dir, l.client)
	if err != nil {
		t.Fatal(err)
	}
	return p
}

func (l lab) apply(t *testing.T, p *pipeline.Plan, found []pipeline.Found) {
	t.Helper()
	if err := l.tf.Apply(ctx, l.dir, l.client, p.Revision, pipeline.Remove(found)); err != nil {
		t.Fatal(err)
	}
}

func (l lab) objects(t *testing.T) []netmodel.Object {
	t.Helper()
	list, err := l.client.List(ctx)
	if err != nil {
		t.Fatal(err)
	}
	return list.Objects
}

func (l lab) edit(t *testing.T, label, attribute, value string) []code.Line {
	t.Helper()
	res, err := code.Load(l.dir)
	if err != nil {
		t.Fatal(err)
	}
	for _, r := range res {
		if r.Label == label {
			lines, err := code.Edit(l.dir, r, attribute, value)
			if err != nil {
				t.Fatal(err)
			}
			return lines
		}
	}
	t.Fatalf("no %s", label)
	return nil
}

func TestTheWaitingChangeIsStoppedAndTheSafeOneApplied(t *testing.T) {
	l := newLab(t)
	if n := len(l.objects(t)); n != 58 {
		t.Fatalf("objects on the devices: %d", n)
	}
	lines := l.edit(t, "core_warehouse", "destination", "10.20.16.0/20")
	if len(lines) != 2 || !strings.Contains(lines[0].Text, "10.20.0.0/19") || !strings.Contains(lines[1].Text, "10.20.16.0/20") {
		t.Fatalf("one line changes: %+v", lines)
	}
	p := l.plan(t)
	if len(p.Changes) != 1 || p.Changes[0].Action != "update" || !strings.Contains(p.Text, "10.20.16.0/20") {
		t.Fatalf("changes %+v", p.Changes)
	}
	r, err := pipeline.Judge(l.topo, p, l.objects(t))
	if err != nil || !r.Report.Stopped || len(r.Found) != 0 {
		t.Fatalf("%v %+v", err, r.Found)
	}
	l.edit(t, "core_warehouse", "destination", "10.20.0.0/16")
	p = l.plan(t)
	r, err = pipeline.Judge(l.topo, p, l.objects(t))
	if err != nil || r.Report.Stopped {
		t.Fatalf("%v %+v", err, r.Report.Broken)
	}
	l.apply(t, p, nil)
	if again := l.plan(t); len(again.Changes) != 0 {
		t.Fatalf("after apply nothing is left to do: %+v", again.Changes)
	}
}

func TestAValueChangedByHandIsFoundByTerraformsReadAndPutBack(t *testing.T) {
	l := newLab(t)
	hand := netmodel.Object{Kind: "route", Device: "core", Name: "warehouse",
		Body: []byte(`{"device":"core","name":"warehouse","destination":"10.20.0.0/19","next_hop":"edge","metric":10}`)}
	if err := l.client.Put(ctx, hand); err != nil {
		t.Fatal(err)
	}
	p := l.plan(t)
	r, err := pipeline.JudgeDrift(l.topo, p, l.objects(t))
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Found) != 1 || r.Found[0].How != pipeline.ByRead || r.Found[0].Name != "warehouse" || r.Report.LostPieces == 0 {
		t.Fatalf("found %+v lost %d", r.Found, r.Report.LostPieces)
	}
	l.apply(t, p, r.Found)
	if again := l.plan(t); len(again.Changes)+len(again.Drift) != 0 {
		t.Fatalf("not put back: %+v %+v", again.Changes, again.Drift)
	}
}

func TestARuleAddedByHandIsFoundByTheListOnly(t *testing.T) {
	l := newLab(t)
	hand := netmodel.Object{Kind: "firewall_rule", Device: "fw", Name: "quick-fix",
		Body: []byte(`{"device":"fw","name":"quick-fix","position":5,"action":"permit","source":"10.10.10.0/24","destination":"10.30.20.5/32","protocol":"tcp","port":"5432"}`)}
	if err := l.client.Put(ctx, hand); err != nil {
		t.Fatal(err)
	}
	p := l.plan(t)
	if len(p.Changes)+len(p.Drift) != 0 || !strings.Contains(p.Text, "No changes.") {
		t.Fatalf("plain Terraform should not see it: %+v %+v", p.Changes, p.Drift)
	}
	r, err := pipeline.JudgeDrift(l.topo, p, l.objects(t))
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Found) != 1 || r.Found[0].How != pipeline.ByList || r.Report.OpenPieces == 0 || len(r.Report.Broken) != 1 {
		t.Fatalf("found %+v opened %d", r.Found, r.Report.OpenPieces)
	}
	l.apply(t, p, r.Found)
	if n := len(l.objects(t)); n != 58 {
		t.Fatalf("the rule is still there: %d objects", n)
	}
}

func TestApplyIsRefusedWhenTheDevicesChangedAfterThePlan(t *testing.T) {
	l := newLab(t)
	l.edit(t, "core_warehouse", "destination", "10.20.0.0/16")
	p := l.plan(t)
	hand := netmodel.Object{Kind: "route", Device: "hq", Name: "by-hand",
		Body: []byte(`{"device":"hq","name":"by-hand","destination":"10.99.0.0/16","next_hop":"discard","metric":10}`)}
	if err := l.client.Put(ctx, hand); err != nil {
		t.Fatal(err)
	}
	err := l.tf.Apply(ctx, l.dir, l.client, p.Revision, nil)
	if !errors.Is(err, devices.ErrChanged) {
		t.Fatalf("got %v", err)
	}
	if o, err := l.client.Get(ctx, "route", "core", "warehouse"); err != nil || !strings.Contains(string(o.Body), "10.20.0.0/19") {
		t.Fatalf("something was applied: %s %v", o.Body, err)
	}
}

func TestAnApplyThatBreaksOffLeavesAStateTheNextPlanGetsRight(t *testing.T) {
	l := newLab(t)
	l.edit(t, "core_warehouse", "destination", "10.20.0.0/16")
	l.edit(t, "fw_offices", "metric", "20")
	l.edit(t, "hq_default", "metric", "20")
	p := l.plan(t)
	l.service.BreakAfter("test", 1)
	if err := l.tf.Apply(ctx, l.dir, l.client, p.Revision, nil); err == nil || !strings.Contains(err.Error(), "broke") {
		t.Fatalf("got %v", err)
	}
	l.service.BreakAfter("test", -1)
	next := l.plan(t)
	if len(next.Changes) != 2 || len(next.Drift) != 0 || len(pipeline.Unmanaged(next, l.objects(t))) != 0 {
		t.Fatalf("one of three got through: %+v %+v", next.Changes, next.Drift)
	}
	l.apply(t, next, nil)
	var left []string
	for _, c := range l.plan(t).Changes {
		left = append(left, c.Address)
	}
	if !slices.Equal(left, nil) {
		t.Fatalf("left over: %v", left)
	}
}
