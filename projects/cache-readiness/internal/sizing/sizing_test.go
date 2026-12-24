package sizing

import (
	"strings"
	"testing"
)

func TestCompute(t *testing.T) {
	in := Default()
	in.Records, in.RecordBytes, in.ShortKeys, in.GrowthMonthly = 100e6, 1<<8, 0, 0
	// 100e6 x 256 B = 23.84 GiB; 13.07 x 0.75 x 0.8 = 7.84 GiB per shard: 4 shards.
	in.PeakRPS = 100
	r, err := Compute(in)
	if err != nil || r.Shards != 4 || r.Nodes != 8 || r.BoundBy != "memory" {
		t.Fatalf("%+v %v", r, err)
	}
	// 100k x 5 = 500k commands over 40k per shard: 13 shards.
	in.PeakRPS = 100_000
	if r, _ = Compute(in); r.Shards != 13 || r.BoundBy != "throughput" {
		t.Fatalf("%d %s", r.Shards, r.BoundBy)
	}
	in.PeakRPS, in.Records, in.Zones = 100, 1e6, 2
	if r, _ = Compute(in); len(r.ZoneLoss) != 3 {
		t.Fatalf("one shard in two zones cannot keep a majority: %v", r.ZoneLoss)
	}
	for _, bad := range []func(*Input){func(i *Input) { i.NodeType = "x" }, func(i *Input) { i.Records = -1 }, func(i *Input) { i.Headroom = 0 }, func(i *Input) { i.Zones = 0 }} {
		x := Default()
		bad(&x)
		if _, err := Compute(x); err == nil {
			t.Errorf("accepted %+v", x)
		}
	}
}

func TestShapeThatNoClusterCanHave(t *testing.T) {
	for name, set := range map[string]func(*Input){
		"throughput": func(i *Input) { i.PeakRPS = 999999999999 },
		"memory":     func(i *Input) { i.Records, i.RecordBytes = 1e13, 1e13 },
	} {
		in := Default()
		set(&in)
		if r, err := Compute(in); err == nil || !strings.Contains(err.Error(), "500 nodes") {
			t.Errorf("%s: %d shards, %v", name, r.Shards, err)
		}
	}
	// 250 shards with one replica each is the last shape that fits.
	in := Default()
	in.CmdsPerReq, in.PeakRPS = 1, 250*40000
	r, err := Compute(in)
	if err != nil || r.Nodes != MaxNodes {
		t.Fatalf("%d nodes, %v", r.Nodes, err)
	}
	in.PeakRPS++
	if _, err := Compute(in); err == nil {
		t.Fatal("accepted 502 nodes")
	}
}
