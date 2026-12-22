package web

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"time"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/lab"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
)

// latestFor is how long a review is shown to the next visitor before a new one is run.
const latestFor = 2 * time.Minute

func (s *Server) keep(out *reviewResponse) {
	out.At = time.Now().UnixMilli()
	if run := s.Lab.State(1 << 62).Run; run != nil {
		out.run = run.ID
	}
	s.mu.Lock()
	s.latest = out
	s.mu.Unlock()
}

func (s *Server) latestReview(w http.ResponseWriter, r *http.Request) {
	me := visitor(w, r)
	s.Lab.Watch()
	state := s.Lab.State(1 << 62)
	s.mu.Lock()
	last := s.latest
	s.mu.Unlock()
	stale := last == nil || time.Since(time.UnixMilli(last.At)) > latestFor || state.Run != nil && state.Run.ID != last.run && state.Run.State != "running"
	if stale {
		out, err := s.review(r.Context(), reviewRequest{Peak: 1.5})
		if err != nil {
			fail(w, http.StatusServiceUnavailable, err)
			return
		}
		out.By = me
		if len(out.Notes) == 0 {
			s.keep(out)
		} else {
			out.At = time.Now().UnixMilli()
		}
		last = out
	}
	shown := *last
	shown.AgeMS = time.Since(time.UnixMilli(last.At)).Milliseconds()
	reply(w, 200, shown)
}

type foolResult struct {
	Case   string        `json:"case"`
	Did    string        `json:"did"`
	Report checks.Report `json:"report"`
	Run    int           `json:"run,omitempty"`
}

func (s *Server) reviewFrozen(ctx context.Context, run *lab.Run) (string, error) {
	out, err := s.review(ctx, reviewRequest{Peak: 1.5})
	if err != nil {
		return "no verdict, the review could not run: " + err.Error(), nil
	}
	s.mu.Lock()
	s.frozen = &foolResult{Case: "freeze", Did: "One primary was stopped with SIGSTOP: alive, holding its connections, answering nothing.", Report: out.Report, Run: run.ID}
	s.mu.Unlock()
	return out.Report.Overall, nil
}

func (s *Server) fool(w http.ResponseWriter, r *http.Request) {
	me := visitor(w, r)
	s.Lab.Watch()
	kind := r.PathValue("case")
	if kind == "freeze" {
		run, err := s.Lab.Do("freeze", me)
		switch {
		case errors.Is(err, lab.ErrBusy):
			reply(w, http.StatusConflict, map[string]any{"error": fmt.Sprintf("%s is running %q. Watch it, or wait.", run.By, run.Title), "run": run})
		case err != nil:
			fail(w, http.StatusInternalServerError, err)
		default:
			reply(w, http.StatusAccepted, map[string]any{"run": run})
		}
		return
	}
	if kind != "stale" && kind != "names" && kind != "encryption" {
		fail(w, http.StatusNotFound, errors.New("no such case"))
		return
	}
	done, err := s.turn()
	if err != nil {
		fail(w, http.StatusTooManyRequests, err)
		return
	}
	defer done()
	ctx, cancel := context.WithTimeout(r.Context(), 20*time.Second)
	defer cancel()
	snap, err := s.Collect(ctx)
	if err != nil {
		fail(w, http.StatusServiceUnavailable, err)
		return
	}
	out := foolResult{Case: kind}
	in := checks.Input{Snap: snap, Peak: 1.5, NodeTimeoutMS: nodeTimeout}
	switch kind {
	case "stale":
		snap.TakenAt = snap.TakenAt.Add(-30 * 24 * time.Hour)
		for i := range snap.Slowlog {
			snap.Slowlog[i].At = snap.Slowlog[i].At.Add(-30 * 24 * time.Hour)
		}
		out.Did = "A snapshot of this cluster, healthy as it stands, with its date moved back 30 days."
	case "names":
		in.Metrics = otherNames(time.Now())
		out.Did = "An hour of generated CloudWatch data with EngineCPUUtilization at 97% on prod-0001-001, prod-0002-001 and prod-0003-001. None of those is a node of this cluster."
	case "encryption":
		if in.Plan, err = encryptionOff(); err != nil {
			fail(w, http.StatusInternalServerError, err)
			return
		}
		out.Did = "The sample plan safe-add-replica, edited so that its only change is in-transit encryption from true to false."
	}
	out.Report = checks.Review(in)
	reply(w, http.StatusOK, out)
}

func otherNames(now time.Time) *metrics.Series {
	m := &metrics.Series{Source: "generated CSV", Data: map[string]map[string][]metrics.Point{}}
	for _, n := range []string{"prod-0001-001", "prod-0002-001", "prod-0003-001"} {
		var pts []metrics.Point
		for i := 60; i >= 0; i-- {
			pts = append(pts, metrics.Point{At: now.Add(-time.Duration(i) * time.Minute), Value: 97})
		}
		m.Data[n] = map[string][]metrics.Point{metrics.EngineCPU: pts}
	}
	return m
}

func encryptionOff() (*plan.Declared, error) {
	_, raw, err := loadCase("safe-add-replica")
	if err != nil {
		return nil, err
	}
	var doc map[string]any
	if err := json.Unmarshal(raw, &doc); err != nil {
		return nil, err
	}
	changes, _ := doc["resource_changes"].([]any)
	for _, r := range changes {
		rc, _ := r.(map[string]any)
		if rc["type"] != "aws_elasticache_replication_group" {
			continue
		}
		ch, _ := rc["change"].(map[string]any)
		before, _ := ch["before"].(map[string]any)
		after, _ := ch["after"].(map[string]any)
		if before == nil || after == nil {
			continue
		}
		after["replicas_per_node_group"] = before["replicas_per_node_group"]
		before["transit_encryption_enabled"], after["transit_encryption_enabled"] = true, false
	}
	b, err := json.Marshal(doc)
	if err != nil {
		return nil, err
	}
	return plan.Read(bytes.NewReader(b))
}
