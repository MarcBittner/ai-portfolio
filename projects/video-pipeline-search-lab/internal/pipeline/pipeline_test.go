package pipeline

import (
	"reflect"
	"testing"
)

func TestCheckpointBeatsWholeAssetOnSameFaults(t *testing.T) {
	c, w := Run(DefaultConfig(), Checkpoint), Run(DefaultConfig(), WholeAsset)
	if c.Preemptions != w.Preemptions || c.Preemptions != 2 {
		t.Fatalf("faults differ: %d vs %d", c.Preemptions, w.Preemptions)
	}
	if c.Completed != 7 || w.Completed != 7 {
		t.Fatalf("both must finish the 7 good assets: %d %d", c.Completed, w.Completed)
	}
	if !(c.WastedCost < w.WastedCost && c.CostPerMinute < w.CostPerMinute && c.Makespan < w.Makespan) {
		t.Fatalf("checkpointing should waste less: %+v vs %+v", c.WastedCost, w.WastedCost)
	}
}

func TestPoisonAssetGoesToDeadLetterNotLoopForever(t *testing.T) {
	for _, m := range []Mode{Checkpoint, WholeAsset} {
		r := Run(DefaultConfig(), m)
		if len(r.DeadLettered) != 1 || r.DeadLettered[0] != "v04" {
			t.Fatalf("%s: %v", m, r.DeadLettered)
		}
	}
}

func TestIdempotencyKeyPreventsDuplicateIndexDocs(t *testing.T) {
	c, w := Run(DefaultConfig(), Checkpoint), Run(DefaultConfig(), WholeAsset)
	if c.DupIndexDocs != 0 || c.DedupedWrites != 18 {
		t.Fatalf("checkpoint: dup=%d deduped=%d", c.DupIndexDocs, c.DedupedWrites)
	}
	if w.DupIndexDocs != 18 {
		t.Fatalf("whole-asset should duplicate the 18 docs of the lost-ack asset, got %d", w.DupIndexDocs)
	}
}

func TestGPUBackpressureQueuesInsteadOfDropping(t *testing.T) {
	r := Run(DefaultConfig(), Checkpoint)
	if r.PeakGPUQueue < 2 {
		t.Fatalf("expected a GPU queue, peak=%d", r.PeakGPUQueue)
	}
	cfg := DefaultConfig()
	cfg.GPUSlots = 6
	if wide := Run(cfg, Checkpoint); wide.PeakGPUQueue >= r.PeakGPUQueue {
		t.Fatalf("more GPUs should shrink the queue: %d vs %d", wide.PeakGPUQueue, r.PeakGPUQueue)
	}
}

func TestNoFaultsNoWaste(t *testing.T) {
	cfg := DefaultConfig()
	cfg.Preempt, cfg.Poison, cfg.LostAck = nil, "", ""
	for _, m := range []Mode{Checkpoint, WholeAsset} {
		r := Run(cfg, m)
		if r.Completed != 8 || r.WastedCost != 0 || r.Retries != 0 {
			t.Fatalf("%s: %+v", m, r)
		}
	}
}

func TestDeterministic(t *testing.T) {
	a, b := Run(DefaultConfig(), Checkpoint), Run(DefaultConfig(), Checkpoint)
	if !reflect.DeepEqual(a, b) {
		t.Fatal("runs differ")
	}
}
