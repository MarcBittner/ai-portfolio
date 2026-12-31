package tune

import (
	"math"
	"strconv"
	"strings"
)

var unitKB = map[string]float64{"B": 1.0 / 1024, "kB": 1, "8kB": 8, "16kB": 16, "MB": 1024, "16MB": 16384, "GB": 1 << 20}
var unitS = map[string]float64{"ms": 0.001, "s": 1, "min": 60, "h": 3600}

// Parse reads rows of pg_settings (name, setting, unit) separated by |, comma or tab
// into s, and returns the names it took.
func Parse(text string, s *Settings) ([]string, error) {
	taken := []string{}
	for _, line := range strings.Split(text, "\n") {
		f := strings.FieldsFunc(line+" ", func(r rune) bool { return r == '|' || r == ',' || r == '\t' })
		if len(f) < 2 {
			continue
		}
		name, raw, unit := strings.TrimSpace(f[0]), strings.TrimSpace(f[1]), ""
		if len(f) > 2 {
			unit = strings.TrimSpace(f[2])
		}
		var size, secs *int
		var whole *int
		var frac *float64
		switch name {
		case "shared_buffers":
			size = &s.SharedBuffersMB
		case "effective_cache_size":
			size = &s.EffectiveCacheMB
		case "work_mem":
			size = &s.WorkMemMB
		case "maintenance_work_mem":
			size = &s.MaintenanceWorkMemMB
		case "max_wal_size":
			size = &s.MaxWALSizeMB
		case "checkpoint_timeout":
			secs = &s.CheckpointTimeoutS
		case "max_connections":
			whole = &s.MaxConnections
		case "effective_io_concurrency":
			whole = &s.IOConcurrency
		case "random_page_cost":
			frac = &s.RandomPageCost
		case "autovacuum_vacuum_scale_factor":
			frac = &s.VacuumScaleFactor
		default:
			continue
		}
		v, err := strconv.ParseFloat(raw, 64)
		if err != nil || math.IsNaN(v) || v < 0 || v > 1e12 {
			return nil, &FieldError{name, "setting must be a number, as pg_settings shows it"}
		}
		switch {
		case size != nil:
			k, ok := unitKB[unit]
			if !ok {
				return nil, &FieldError{name, "unit must be one of kB, 8kB, MB or GB"}
			}
			*size = int(math.Round(v * k / 1024))
		case secs != nil:
			k, ok := unitS[unit]
			if !ok {
				return nil, &FieldError{name, "unit must be s or min"}
			}
			*secs = int(math.Round(v * k))
		case whole != nil:
			*whole = int(v)
		default:
			*frac = v
		}
		taken = append(taken, name)
	}
	if len(taken) == 0 {
		return nil, &FieldError{"text", "no known setting found; paste rows of name|setting|unit"}
	}
	return taken, nil
}
