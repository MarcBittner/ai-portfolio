// Package tune checks the settings of one Postgres instance against its pod size and its counters.
package tune

import (
	"fmt"
	"math"
)

type Settings struct {
	SharedBuffersMB      int     `json:"shared_buffers"`
	EffectiveCacheMB     int     `json:"effective_cache_size"`
	WorkMemMB            int     `json:"work_mem"`
	MaintenanceWorkMemMB int     `json:"maintenance_work_mem"`
	MaxConnections       int     `json:"max_connections"`
	MaxWALSizeMB         int     `json:"max_wal_size"`
	CheckpointTimeoutS   int     `json:"checkpoint_timeout"`
	RandomPageCost       float64 `json:"random_page_cost"`
	IOConcurrency        int     `json:"effective_io_concurrency"`
	VacuumScaleFactor    float64 `json:"autovacuum_vacuum_scale_factor"`
}

type Stats struct {
	PeakConnections      int     `json:"peak_connections"`
	CacheHitPct          float64 `json:"cache_hit_pct"`
	TempMBPerHour        int     `json:"temp_mb_per_hour"`
	CheckpointsTimed     int     `json:"checkpoints_timed"`
	CheckpointsRequested int     `json:"checkpoints_requested"`
	WALMBPerHour         int     `json:"wal_mb_per_hour"`
	DeadTuplePct         float64 `json:"dead_tuple_pct"`
}

type Instance struct {
	Name     string   `json:"name"`
	MemoryMB int      `json:"memory_mb"`
	VCPU     int      `json:"vcpu"`
	SSD      bool     `json:"ssd"`
	Settings Settings `json:"settings"`
	Stats    Stats    `json:"stats"`
}

type Finding struct {
	Severity string `json:"severity"`
	Setting  string `json:"setting"`
	Current  string `json:"current"`
	Proposed string `json:"proposed"`
	Why      string `json:"why"`
	Restart  bool   `json:"restart"`
}

type Report struct {
	Findings      []Finding `json:"findings"`
	Proposed      Settings  `json:"proposed"`
	MemoryNowMB   int       `json:"memory_now_mb"`
	MemoryAfterMB int       `json:"memory_after_mb"`
	MemoryLimitMB int       `json:"memory_limit_mb"`
	SQL           []string  `json:"sql"`
	RestartNeeded bool      `json:"restart_needed"`
}

const (
	autovacuumWorkers = 3
	perConnectionMB   = 10
	nodesPerQuery     = 2
)

type FieldError struct {
	Field, Problem string
}

func (e *FieldError) Error() string { return e.Field + ": " + e.Problem }

func (in Instance) Validate() error {
	s, st := in.Settings, in.Stats
	for _, c := range []struct {
		name      string
		v, lo, hi float64
	}{
		{"memory_mb", float64(in.MemoryMB), 256, 4 << 20},
		{"vcpu", float64(in.VCPU), 1, 1024},
		{"shared_buffers", float64(s.SharedBuffersMB), 1, 4 << 20},
		{"effective_cache_size", float64(s.EffectiveCacheMB), 1, 4 << 20},
		{"work_mem", float64(s.WorkMemMB), 1, 1 << 20},
		{"maintenance_work_mem", float64(s.MaintenanceWorkMemMB), 1, 1 << 20},
		{"max_connections", float64(s.MaxConnections), 1, 100000},
		{"max_wal_size", float64(s.MaxWALSizeMB), 32, 16 << 20},
		{"checkpoint_timeout", float64(s.CheckpointTimeoutS), 30, 86400},
		{"random_page_cost", s.RandomPageCost, 0, 100},
		{"effective_io_concurrency", float64(s.IOConcurrency), 0, 1000},
		{"autovacuum_vacuum_scale_factor", s.VacuumScaleFactor, 0, 100},
		{"peak_connections", float64(st.PeakConnections), 0, 100000},
		{"cache_hit_pct", st.CacheHitPct, 0, 100},
		{"temp_mb_per_hour", float64(st.TempMBPerHour), 0, 1 << 30},
		{"checkpoints_timed", float64(st.CheckpointsTimed), 0, 1 << 30},
		{"checkpoints_requested", float64(st.CheckpointsRequested), 0, 1 << 30},
		{"wal_mb_per_hour", float64(st.WALMBPerHour), 0, 1 << 30},
		{"dead_tuple_pct", st.DeadTuplePct, 0, 100},
	} {
		if math.IsNaN(c.v) || c.v < c.lo || c.v > c.hi {
			return &FieldError{c.name, fmt.Sprintf("must be between %.0f and %.0f", c.lo, c.hi)}
		}
	}
	return nil
}

func conns(in Instance, s Settings) int {
	c := in.Stats.PeakConnections
	if c == 0 || c > s.MaxConnections {
		c = s.MaxConnections
	}
	return c
}

// Memory estimates what the server can ask for at the observed peak of connections.
func Memory(in Instance, s Settings) int {
	c := conns(in, s)
	return s.SharedBuffersMB + autovacuumWorkers*s.MaintenanceWorkMemMB + c*(perConnectionMB+nodesPerQuery*s.WorkMemMB)
}

func mb(v int) string {
	if v >= 1024 && v%1024 == 0 {
		return fmt.Sprintf("%dGB", v/1024)
	}
	return fmt.Sprintf("%dMB", v)
}

func Analyze(in Instance) (Report, error) {
	if err := in.Validate(); err != nil {
		return Report{}, err
	}
	s, st, mem := in.Settings, in.Stats, in.MemoryMB
	p := s
	r := Report{Findings: []Finding{}, SQL: []string{}, MemoryLimitMB: mem, MemoryNowMB: Memory(in, s)}
	add := func(sev, name, cur, next string, restart bool, why string, args ...any) {
		r.Findings = append(r.Findings, Finding{sev, name, cur, next, fmt.Sprintf(why, args...), restart})
		val := next
		if name != "max_connections" && name != "effective_io_concurrency" && name != "random_page_cost" && name != "autovacuum_vacuum_scale_factor" {
			val = "'" + next + "'"
		}
		r.SQL = append(r.SQL, fmt.Sprintf("ALTER SYSTEM SET %s = %s;", name, val))
		r.RestartNeeded = r.RestartNeeded || restart
	}

	if want := max(100, (st.PeakConnections*5/4+9)/10*10); s.MaxConnections >= 300 && st.PeakConnections > 0 && want < s.MaxConnections/2 {
		p.MaxConnections = want
		add("medium", "max_connections", fmt.Sprint(s.MaxConnections), fmt.Sprint(want), true,
			"The peak was %d connections. Each backend costs about %dMB before it runs a query. Put a pooler in front and lower the limit.", st.PeakConnections, perConnectionMB)
	}

	if share := float64(s.SharedBuffersMB) / float64(mem); share < 0.15 || share > 0.40 {
		p.SharedBuffersMB = mem / 4
		add("high", "shared_buffers", mb(s.SharedBuffersMB), mb(p.SharedBuffersMB), true,
			"It is %.0f%% of the pod's %s. A quarter of memory is the usual start; the cache hit ratio is %.1f%%.", share*100, mb(mem), st.CacheHitPct)
	}

	if share := float64(s.EffectiveCacheMB) / float64(mem); share < 0.5 || share > 0.85 {
		p.EffectiveCacheMB = mem * 3 / 4
		add("low", "effective_cache_size", mb(s.EffectiveCacheMB), mb(p.EffectiveCacheMB), false,
			"The planner is told the cache is %.0f%% of pod memory. About 75%% matches what a dedicated pod has.", share*100)
	}

	maint := min(max(mem/16, 16), 2048)
	if s.MaintenanceWorkMemMB < maint/2 || autovacuumWorkers*s.MaintenanceWorkMemMB > mem/4 {
		p.MaintenanceWorkMemMB = maint
		add("low", "maintenance_work_mem", mb(s.MaintenanceWorkMemMB), mb(maint), false,
			"Three autovacuum workers and index builds use it. One sixteenth of pod memory, at most 2GB, fits this size.")
	}

	c := conns(in, p)
	free := mem*8/10 - p.SharedBuffersMB - autovacuumWorkers*p.MaintenanceWorkMemMB - c*perConnectionMB
	safe := min(max(free/(c*nodesPerQuery), 4), 256)
	switch {
	case r.MemoryNowMB > mem && s.WorkMemMB > safe:
		p.WorkMemMB = safe
		add("high", "work_mem", mb(s.WorkMemMB), mb(safe), false,
			"At %d connections the server can ask for %s, more than the pod limit of %s. Kubernetes then kills the pod (OOMKilled).", conns(in, s), mb(r.MemoryNowMB), mb(mem))
	case st.TempMBPerHour >= 100 && safe > s.WorkMemMB:
		p.WorkMemMB = min(safe, s.WorkMemMB*4)
		add("medium", "work_mem", mb(s.WorkMemMB), mb(p.WorkMemMB), false,
			"Sorts and hashes spill %dMB an hour to temp files, and the pod has room for more.", st.TempMBPerHour)
	}

	if total := st.CheckpointsTimed + st.CheckpointsRequested; total > 0 && st.CheckpointsRequested*100/total >= 30 {
		if s.CheckpointTimeoutS < 900 {
			p.CheckpointTimeoutS = 900
			add("medium", "checkpoint_timeout", fmt.Sprintf("%ds", s.CheckpointTimeoutS), "900s", false,
				"Longer intervals write fewer full page images.")
		}
		need := max(st.WALMBPerHour*p.CheckpointTimeoutS/3600*3, s.MaxWALSizeMB*2)
		p.MaxWALSizeMB = (need + 1023) / 1024 * 1024
		add("medium", "max_wal_size", mb(s.MaxWALSizeMB), mb(p.MaxWALSizeMB), false,
			"%d%% of checkpoints were forced by WAL volume, not by the timer. Allow about three intervals of WAL at %dMB an hour, and check the volume has that room.", st.CheckpointsRequested*100/total, st.WALMBPerHour)
	}

	if in.SSD && s.RandomPageCost > 2 {
		p.RandomPageCost = 1.1
		add("medium", "random_page_cost", fmt.Sprint(s.RandomPageCost), "1.1", false,
			"On SSD a random read costs about the same as a sequential one. A high value pushes the planner away from indexes.")
	}
	if in.SSD && s.IOConcurrency < 100 {
		p.IOConcurrency = 200
		add("low", "effective_io_concurrency", fmt.Sprint(s.IOConcurrency), "200", false,
			"SSD volumes serve many reads at once; bitmap heap scans can prefetch.")
	}
	if st.DeadTuplePct >= 10 && s.VacuumScaleFactor > 0.05 {
		p.VacuumScaleFactor = 0.05
		add("medium", "autovacuum_vacuum_scale_factor", fmt.Sprint(s.VacuumScaleFactor), "0.05", false,
			"%.0f%% of tuples are dead. Vacuum should start earlier.", st.DeadTuplePct)
	}

	r.Proposed = p
	r.MemoryAfterMB = Memory(in, p)
	if r.MemoryAfterMB > mem {
		r.Findings = append(r.Findings, Finding{"high", "pod memory", mb(mem), "more memory or a pooler",
			fmt.Sprintf("Even with the new values the server can ask for %s. Settings alone do not fix this.", mb(r.MemoryAfterMB)), false})
	}
	if len(r.SQL) > 0 {
		r.SQL = append(r.SQL, "SELECT pg_reload_conf();")
	}
	return r, nil
}
