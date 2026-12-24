package migrate

import (
	"context"
	"errors"
	"testing"
	"time"

	"google.golang.org/grpc"

	pb "vmplacementdesk/internal/agentpb"
)

type fake struct {
	pb.HostAgentClient
	state     string
	counter   uint32
	progress  []string
	cancelled bool
	destroyed bool
	startErr  error
}

func (f *fake) Start(context.Context, *pb.StartRequest, ...grpc.CallOption) (*pb.Empty, error) {
	return &pb.Empty{}, f.startErr
}
func (f *fake) Status(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.DomainStatus, error) {
	f.counter++
	return &pb.DomainStatus{RunState: f.state, GuestCounter: f.counter}, nil
}
func (f *fake) Migrate(context.Context, *pb.MigrateRequest, ...grpc.CallOption) (*pb.Empty, error) {
	return &pb.Empty{}, nil
}
func (f *fake) Progress(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.MigrationProgress, error) {
	s := f.progress[0]
	if len(f.progress) > 1 {
		f.progress = f.progress[1:]
	}
	if f.cancelled {
		s = "cancelled"
	}
	if s == "completed" {
		f.state = "postmigrate"
	}
	return &pb.MigrationProgress{Status: s, DowntimeMs: 12}, nil
}
func (f *fake) Cancel(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.Empty, error) {
	f.cancelled = true
	return &pb.Empty{}, nil
}
func (f *fake) Destroy(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.Empty, error) {
	f.destroyed = true
	return &pb.Empty{}, nil
}
func (f *fake) Transcript(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.QmpTranscript, error) {
	return &pb.QmpTranscript{Lines: []*pb.QmpLine{{Dir: ">", Json: "{}"}}}, nil
}

func execute(t *testing.T, p Params, src, dst *fake) *Run {
	t.Helper()
	r := NewRun("t", p)
	Orchestrator{Source: src, Dest: dst, URI: "unix:/x", Poll: time.Millisecond, BootTimeout: time.Second}.Execute(context.Background(), r)
	s := r.Snapshot()
	if !s.Done || !Terminal(s.State) || !src.destroyed || !dst.destroyed {
		t.Fatalf("not cleaned up: %+v", s)
	}
	for i := 1; i < len(s.Steps); i++ {
		ok := false
		for _, n := range Transitions[s.Steps[i-1].State] {
			ok = ok || n == s.Steps[i].State
		}
		if !ok {
			t.Fatalf("illegal step %v", s.Steps)
		}
	}
	return s
}

var params = Params{BusyMB: 4, BandwidthMBps: 64, DowntimeMS: 300, DeadlineS: 3}

func TestCompletes(t *testing.T) {
	r := execute(t, params, &fake{state: "running", progress: []string{"active", "completed"}}, &fake{state: "running"})
	if r.State != Completed || r.GuestOn != "destination" || r.DowntimeMS != 12 || len(r.QMP) != 2 {
		t.Fatalf("%+v", r)
	}
}

func TestDeadlineCancelsAndKeepsSource(t *testing.T) {
	p := params
	p.DeadlineS = 0
	r := execute(t, p, &fake{state: "running", progress: []string{"active"}}, &fake{state: "running"})
	if r.State != RolledBack || r.GuestOn != "source" || r.CountTo <= r.CountFrom {
		t.Fatalf("%+v", r)
	}
}

func TestDestinationDies(t *testing.T) {
	p := params
	p.Fault = "destination-dies"
	r := execute(t, p, &fake{state: "running", progress: []string{"active", "failed"}}, &fake{state: "running"})
	if r.State != RolledBack || r.GuestOn != "source" {
		t.Fatalf("%+v", r)
	}
}

func TestBothRunningIsFailure(t *testing.T) {
	src := &fake{state: "running", progress: []string{"active"}}
	// A source that reports completed yet never leaves "running".
	stuck := &stillRunning{src}
	r := NewRun("t", params)
	Orchestrator{Source: stuck, Dest: &fake{state: "running"}, Poll: time.Millisecond, BootTimeout: time.Second}.Execute(context.Background(), r)
	if r.Snapshot().State != Failed {
		t.Fatalf("%+v", r.Snapshot())
	}
}

type stillRunning struct{ *fake }

func (s *stillRunning) Progress(context.Context, *pb.Ref, ...grpc.CallOption) (*pb.MigrationProgress, error) {
	return &pb.MigrationProgress{Status: "completed"}, nil
}

func TestStartFailure(t *testing.T) {
	r := execute(t, params, &fake{startErr: errors.New("no qemu")}, &fake{})
	if r.State != Failed {
		t.Fatalf("%+v", r)
	}
}

func TestValidateAndTransitions(t *testing.T) {
	bad := params
	bad.BusyMB = 500
	if bad.Validate() == nil || params.Validate() != nil {
		t.Fatal("validate")
	}
	r := NewRun("t", params)
	if r.to(Completed, "") == nil {
		t.Fatal("requested cannot complete")
	}
}
