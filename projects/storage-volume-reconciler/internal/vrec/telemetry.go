package vrec

import (
	"fmt"
	"math"
	"sort"
)

const Ticks = 24

type Series struct {
	Volume   string    `json:"volume"`
	Backend  string    `json:"backend"`
	QoSMBps  int       `json:"qosMBps"`
	MBps     []float64 `json:"mbps"`
	LatMs    []float64 `json:"latMs"`
	P50Ms    float64   `json:"p50Ms"`
	P99Ms    float64   `json:"p99Ms"`
	MeanMBps float64   `json:"meanMBps"`
	PeakMBps float64   `json:"peakMBps"`
	UsedPct  float64   `json:"usedPct"`
}

type BackendTel struct {
	Backend string    `json:"backend"`
	BWMBps  int       `json:"bwMBps"`
	Util    []float64 `json:"util"`
	UtilP95 float64   `json:"utilP95"`
}

type Telemetry struct {
	Backends []BackendTel `json:"backends"`
	Volumes  []Series     `json:"volumes"`
}

// demand is synthetic but deterministic: checkpoint writers burst for three ticks in eight,
// and the two training volumes are phased so their bursts overlap on one tick.
func demand(workload, name string, sizeGiB, t int) float64 {
	switch workload {
	case "checkpoint":
		phase := int(name[len(name)-1]) % 2
		if (t+phase)%8 < 3 {
			return 2400
		}
		return 300
	case "dataset":
		return 0.33 * float64(sizeGiB) * (1 + 0.1*math.Sin(float64(t)/3))
	case "scratch":
		return 150 * (1 + 0.2*math.Sin(float64(t)))
	}
	return 5
}

func pct(xs []float64, q float64) float64 {
	s := append([]float64(nil), xs...)
	sort.Float64s(s)
	return s[int(math.Ceil(q*float64(len(s))))-1]
}

func (c *Cluster) Telemetry() Telemetry {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.telemetryLocked()
}

func (c *Cluster) telemetryLocked() Telemetry {
	work := map[string]string{}
	for _, cl := range c.desired.Claims {
		work[cl.Name] = cl.Workload
	}
	tel := Telemetry{Backends: []BackendTel{}, Volumes: []Series{}}
	for _, n := range c.order {
		d := c.drivers[n]
		vols := d.List()
		bt := BackendTel{Backend: n, BWMBps: d.BandwidthMBps(), Util: make([]float64, Ticks)}
		start := len(tel.Volumes)
		for _, v := range vols {
			tel.Volumes = append(tel.Volumes, Series{Volume: v.Name, Backend: n, QoSMBps: v.QoSMBps, MBps: make([]float64, Ticks), LatMs: make([]float64, Ticks), UsedPct: 100 * v.UsedGiB / float64(v.SizeGiB)})
		}
		mine := tel.Volumes[start:]
		for t := 0; t < Ticks; t++ {
			agg := 0.0
			dem := make([]float64, len(vols))
			for i, v := range vols {
				x := demand(work[v.Name], v.Name, v.SizeGiB, t)
				if v.QoSMBps > 0 && x > float64(v.QoSMBps) {
					x = float64(v.QoSMBps)
				}
				dem[i] = x
				agg += x
			}
			u := agg / float64(bt.BWMBps)
			bt.Util[t] = math.Round(math.Min(u, 1)*1000) / 1000
			scale := math.Min(1, 1/math.Max(u, 1e-9))
			for i := range vols {
				mine[i].MBps[t] = math.Round(dem[i]*scale*10) / 10
				mine[i].LatMs[t] = math.Round(d.Profile().BaseMs/(1-math.Min(u, 0.97))*100) / 100
			}
		}
		bt.UtilP95 = pct(bt.Util, 0.95)
		tel.Backends = append(tel.Backends, bt)
		for i := range mine {
			s := &mine[i]
			s.P50Ms, s.P99Ms = pct(s.LatMs, 0.5), pct(s.LatMs, 0.99)
			sum := 0.0
			for _, x := range s.MBps {
				sum += x
				s.PeakMBps = math.Max(s.PeakMBps, x)
			}
			s.MeanMBps = math.Round(sum/Ticks*10) / 10
		}
	}
	return tel
}

type Finding struct {
	Severity string  `json:"severity"`
	Rule     string  `json:"rule"`
	Subject  string  `json:"subject"`
	Evidence string  `json:"evidence"`
	Advice   string  `json:"advice"`
	Patches  []Patch `json:"patches"`
}

const (
	SaturationUtil = 0.85
	QuotaFullPct   = 90.0
)

// Diagnose reads telemetry and backend state, and where the cure is a manifest edit it returns that edit.
func (c *Cluster) Diagnose() []Finding {
	c.mu.Lock()
	defer c.mu.Unlock()
	tel := c.telemetryLocked()
	out := []Finding{}
	for _, bt := range tel.Backends {
		d := c.drivers[bt.Backend]
		if bt.UtilP95 >= SaturationUtil {
			var heavy []Series
			for _, s := range tel.Volumes {
				if s.Backend == bt.Backend && s.PeakMBps >= 0.4*float64(bt.BWMBps) {
					heavy = append(heavy, s)
				}
			}
			f := Finding{Severity: "high", Rule: "backend-saturated", Subject: bt.Backend,
				Evidence: fmt.Sprintf("p95 bandwidth use %.0f%% of %d MB/s; every volume on it sees p99 latency of %.0f ms against a %.1f ms baseline", 100*bt.UtilP95, bt.BWMBps, worstP99(tel, bt.Backend), d.Profile().BaseMs)}
			if d.Profile().QoS && len(heavy) > 0 {
				cap := int(0.3 * float64(bt.BWMBps))
				names := ""
				for _, s := range heavy {
					f.Patches = append(f.Patches, Patch{Claim: s.Volume, QoSMBps: &cap})
					names += " " + s.Volume
				}
				f.Advice = fmt.Sprintf("noisy neighbours:%s peak above 40%% of the backend. Cap each at %d MB/s in the manifest, then reconcile.", names, cap)
			} else {
				f.Advice = "this backend has no per-volume QoS: move the heaviest claim to a class on a QoS backend."
			}
			out = append(out, f)
		}
	}
	for _, s := range tel.Volumes {
		if s.UsedPct >= QuotaFullPct {
			for _, cl := range c.desired.Claims {
				if cl.Name == s.Volume {
					n := cl.SizeGiB + cl.SizeGiB/2
					out = append(out, Finding{Severity: "medium", Rule: "quota-near-full", Subject: s.Volume,
						Evidence: fmt.Sprintf("%.0f%% of its %d GiB quota is used", s.UsedPct, cl.SizeGiB),
						Advice:   fmt.Sprintf("grow the claim to %d GiB in the manifest, then reconcile (quotas only grow).", n),
						Patches:  []Patch{{Claim: s.Volume, SizeGiB: &n}}})
				}
			}
		}
	}
	for _, b := range c.backendsLocked() {
		for _, v := range b.Volumes {
			if !v.ExportActive {
				out = append(out, Finding{Severity: "high", Rule: "export-inactive", Subject: v.Name,
					Evidence: "the export on " + b.Name + " is not active: clients mounting it get stale handles",
					Advice:   "no manifest change needed: reconcile re-creates the export.", Patches: []Patch{}})
			}
		}
	}
	return out
}

func worstP99(t Telemetry, backend string) float64 {
	w := 0.0
	for _, s := range t.Volumes {
		if s.Backend == backend {
			w = math.Max(w, s.P99Ms)
		}
	}
	return w
}
