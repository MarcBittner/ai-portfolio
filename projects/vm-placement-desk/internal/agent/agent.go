// Package agent is the software that runs on a hypervisor host: a gRPC service that
// starts QEMU and drives it over QMP.
package agent

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"

	pb "vmplacementdesk/internal/agentpb"
	"vmplacementdesk/internal/guest"
	"vmplacementdesk/internal/qmp"
)

const monitorTimeout = 30 * time.Second

type domain struct {
	cmd   *exec.Cmd
	stdin io.Closer
	qmp   *qmp.Client
	dir   string
	mu    sync.Mutex
	lines []qmp.Line
}

func (d *domain) log(l qmp.Line) {
	d.mu.Lock()
	defer d.mu.Unlock()
	if len(d.lines) < 4000 {
		d.lines = append(d.lines, l)
	}
}

type Agent struct {
	pb.UnimplementedHostAgentServer
	Binary string
	mu     sync.Mutex
	doms   map[string]*domain
	done   map[string][]qmp.Line // transcripts of destroyed domains
}

func New(binary string) *Agent {
	return &Agent{Binary: binary, doms: map[string]*domain{}, done: map[string][]qmp.Line{}}
}

func Args(image, incoming string) []string {
	a := []string{
		"-accel", "tcg,tb-size=16", "-machine", "pc", "-m", "64", "-smp", "1",
		"-nodefaults", "-display", "none", "-vga", "none",
		"-drive", "file=" + image + ",format=raw,if=floppy,readonly=on", "-boot", "a",
		"-qmp", "stdio",
	}
	if incoming != "" {
		a = append(a, "-incoming", "defer")
	}
	return a
}

func (a *Agent) Start(_ context.Context, r *pb.StartRequest) (*pb.Empty, error) {
	dir, err := os.MkdirTemp("", "vm-")
	if err != nil {
		return nil, err
	}
	image := filepath.Join(dir, "boot.img")
	if err := os.WriteFile(image, guest.Image(int(r.BusyMb), 0), 0o600); err != nil {
		return nil, err
	}
	d := &domain{dir: dir, cmd: exec.Command(a.Binary, Args(image, r.IncomingUri)...)}
	d.cmd.SysProcAttr = &syscall.SysProcAttr{Pdeathsig: syscall.SIGKILL}
	in, err := d.cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	out, err := d.cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	d.stdin = in
	if err := d.cmd.Start(); err != nil {
		os.RemoveAll(dir)
		return nil, status.Errorf(codes.FailedPrecondition, "start QEMU: %v", err)
	}
	// Guests spin; keep the control plane responsive on a small machine.
	_ = syscall.Setpriority(syscall.PRIO_PROCESS, d.cmd.Process.Pid, 10)
	d.qmp, err = qmp.New(out, in, d.log, monitorTimeout)
	if err == nil && r.IncomingUri != "" {
		_, err = d.qmp.Execute("migrate-incoming", map[string]any{"uri": r.IncomingUri})
	}
	if err != nil {
		d.kill()
		return nil, err
	}
	a.mu.Lock()
	defer a.mu.Unlock()
	if old := a.doms[r.Name]; old != nil {
		old.kill()
	}
	a.doms[r.Name] = d
	delete(a.done, r.Name)
	return &pb.Empty{}, nil
}

func (d *domain) kill() {
	_ = d.cmd.Process.Kill()
	_ = d.cmd.Wait()
	_ = d.stdin.Close()
	_ = os.RemoveAll(d.dir)
}

func (a *Agent) get(name string) (*domain, error) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if d := a.doms[name]; d != nil {
		return d, nil
	}
	return nil, status.Errorf(codes.NotFound, "no domain %q on this host", name)
}

func (a *Agent) Status(_ context.Context, r *pb.Ref) (*pb.DomainStatus, error) {
	d, err := a.get(r.Name)
	if err != nil {
		return nil, err
	}
	raw, err := d.qmp.Execute("query-status", nil)
	if err != nil {
		return nil, err
	}
	var s struct{ Status string }
	if err := json.Unmarshal(raw, &s); err != nil {
		return nil, err
	}
	raw, err = d.qmp.Execute("human-monitor-command", map[string]any{"command-line": fmt.Sprintf("xp /1wx %#x", guest.CounterAddr)})
	if err != nil {
		return nil, err
	}
	var text string
	if err := json.Unmarshal(raw, &text); err != nil {
		return nil, err
	}
	n, err := ParseWord(text)
	if err != nil {
		return nil, err
	}
	return &pb.DomainStatus{RunState: s.Status, GuestCounter: n}, nil
}

// ParseWord reads the value out of an "xp /1wx" answer.
func ParseWord(text string) (uint32, error) {
	_, v, ok := strings.Cut(strings.TrimSpace(text), ": ")
	if !ok {
		return 0, fmt.Errorf("unexpected monitor answer %q", text)
	}
	n, err := strconv.ParseUint(strings.TrimSpace(v), 0, 32)
	return uint32(n), err
}

func (a *Agent) Migrate(_ context.Context, r *pb.MigrateRequest) (*pb.Empty, error) {
	d, err := a.get(r.Name)
	if err != nil {
		return nil, err
	}
	if _, err := d.qmp.Execute("migrate-set-parameters", map[string]any{
		"max-bandwidth": r.MaxBandwidth, "downtime-limit": r.DowntimeLimitMs,
	}); err != nil {
		return nil, err
	}
	_, err = d.qmp.Execute("migrate", map[string]any{"uri": r.Uri})
	return &pb.Empty{}, err
}

func (a *Agent) Progress(_ context.Context, r *pb.Ref) (*pb.MigrationProgress, error) {
	d, err := a.get(r.Name)
	if err != nil {
		return nil, err
	}
	raw, err := d.qmp.Execute("query-migrate", nil)
	if err != nil {
		return nil, err
	}
	return ParseProgress(raw)
}

func ParseProgress(raw []byte) (*pb.MigrationProgress, error) {
	var m struct {
		Status    string `json:"status"`
		Error     string `json:"error-desc"`
		TotalTime int64  `json:"total-time"`
		Downtime  int64  `json:"downtime"`
		RAM       struct {
			Transferred int64   `json:"transferred"`
			Remaining   int64   `json:"remaining"`
			Passes      int64   `json:"dirty-sync-count"`
			Mbps        float64 `json:"mbps"`
		} `json:"ram"`
	}
	if err := json.Unmarshal(raw, &m); err != nil {
		return nil, err
	}
	return &pb.MigrationProgress{
		Status: m.Status, Error: m.Error, TotalMs: m.TotalTime, DowntimeMs: m.Downtime,
		Transferred: m.RAM.Transferred, Remaining: m.RAM.Remaining, Passes: m.RAM.Passes, Mbps: m.RAM.Mbps,
	}, nil
}

func (a *Agent) Cancel(_ context.Context, r *pb.Ref) (*pb.Empty, error) {
	d, err := a.get(r.Name)
	if err != nil {
		return nil, err
	}
	_, err = d.qmp.Execute("migrate_cancel", nil)
	return &pb.Empty{}, err
}

func (a *Agent) Destroy(_ context.Context, r *pb.Ref) (*pb.Empty, error) {
	a.mu.Lock()
	d := a.doms[r.Name]
	delete(a.doms, r.Name)
	a.mu.Unlock()
	if d != nil {
		d.kill()
		d.mu.Lock()
		lines := d.lines
		d.mu.Unlock()
		a.mu.Lock()
		a.done[r.Name] = lines
		a.mu.Unlock()
	}
	return &pb.Empty{}, nil
}

func (a *Agent) Transcript(_ context.Context, r *pb.Ref) (*pb.QmpTranscript, error) {
	a.mu.Lock()
	d, lines := a.doms[r.Name], a.done[r.Name]
	a.mu.Unlock()
	if d != nil {
		d.mu.Lock()
		lines = append([]qmp.Line(nil), d.lines...)
		d.mu.Unlock()
	}
	out := &pb.QmpTranscript{}
	for _, l := range Compact(lines) {
		out.Lines = append(out.Lines, &pb.QmpLine{Dir: l.Dir, Json: l.JSON})
	}
	return out, nil
}

// Compact keeps the first and last of a run of identical polling commands, with replies.
func Compact(lines []qmp.Line) []qmp.Line {
	var groups [][]qmp.Line
	for _, l := range lines {
		if l.Dir == ">" || len(groups) == 0 {
			groups = append(groups, []qmp.Line{l})
		} else {
			groups[len(groups)-1] = append(groups[len(groups)-1], l)
		}
	}
	key := func(g []qmp.Line) string {
		for _, c := range []string{"query-migrate\"", "query-status\"", "human-monitor-command\""} {
			if g[0].Dir == ">" && strings.Contains(g[0].JSON, c) {
				// Status and counter reads alternate, so they count as one kind of poll.
				if c == "query-migrate\"" {
					return "migrate"
				}
				return "status"
			}
		}
		return ""
	}
	var out []qmp.Line
	for i := 0; i < len(groups); {
		j, k := i+1, key(groups[i])
		for k != "" && j < len(groups) && key(groups[j]) == k {
			j++
		}
		if j-i > 4 {
			for _, g := range groups[i : i+2] {
				out = append(out, g...)
			}
			out = append(out, qmp.Line{Dir: "…", JSON: fmt.Sprintf("%d more polls", j-i-4)})
			for _, g := range groups[j-2 : j] {
				out = append(out, g...)
			}
		} else {
			for _, g := range groups[i:j] {
				out = append(out, g...)
			}
		}
		i = j
	}
	return out
}
