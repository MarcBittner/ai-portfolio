package main

import (
	"errors"
	"math"
)

const (
	tableGB        = 1800.0
	tableRows      = 4.2e9
	writesPerSec   = 900.0
	scanMBps       = 400.0
	rewriteMBps    = 150.0
	diskTotalGB    = 8000.0
	diskUsedGB     = 5600.0
	growthGBMonth  = 190.0
	batchRows      = 5000.0
	batchSeconds   = 0.25
	lockTimeoutSec = 2.0
)

type Change struct {
	ID    string `json:"id"`
	Label string `json:"label"`
}

var changes = []Change{
	{"add-column", "Add an empty column"},
	{"add-default", "Add a column filled with a random id"},
	{"add-index", "Add an index"},
	{"widen-id", "Widen a column from int to bigint"},
	{"not-null", "Make a column required (NOT NULL)"},
	{"foreign-key", "Add a foreign key"},
}

type Step struct {
	SQL          string  `json:"sql"`
	Lock         string  `json:"lock"`
	Seconds      float64 `json:"seconds"`
	BlocksReads  bool    `json:"blocksReads"`
	BlocksWrites bool    `json:"blocksWrites"`
}

type Path struct {
	Steps          []Step  `json:"steps"`
	TotalSeconds   float64 `json:"totalSeconds"`
	StalledSeconds float64 `json:"stalledSeconds"`
	StalledWrites  float64 `json:"stalledWrites"`
	ExtraGB        float64 `json:"extraGB"`
	Fits           bool    `json:"fits"`
}

type Plan struct {
	Change Change `json:"change"`
	Direct Path   `json:"direct"`
	Safe   Path   `json:"safe"`
}

type Capacity struct {
	TableGB      float64 `json:"tableGB"`
	Rows         float64 `json:"rows"`
	WritesPerSec float64 `json:"writesPerSec"`
	UsedGB       float64 `json:"usedGB"`
	TotalGB      float64 `json:"totalGB"`
	GrowthGB     float64 `json:"growthGBPerMonth"`
	MonthsTo80   float64 `json:"monthsTo80"`
}

func capacity() Capacity {
	return Capacity{tableGB, tableRows, writesPerSec, diskUsedGB, diskTotalGB, growthGBMonth,
		math.Max(0, math.Round((0.8*diskTotalGB-diskUsedGB)/growthGBMonth*10)/10)}
}

func scan() float64    { return tableGB * 1024 / scanMBps }
func rewrite() float64 { return tableGB * 1024 / rewriteMBps }
func backfill() float64 {
	return math.Ceil(tableRows/batchRows) * batchSeconds
}

const (
	exclusive   = "ACCESS EXCLUSIVE"
	shareUpdate = "SHARE UPDATE EXCLUSIVE"
	shareRow    = "SHARE ROW EXCLUSIVE"
)

func step(sql, lock string, secs float64) Step {
	s := Step{SQL: sql, Lock: lock, Seconds: secs}
	switch lock {
	case exclusive:
		s.BlocksReads, s.BlocksWrites = true, true
	case "SHARE", shareRow:
		s.BlocksWrites = true
	}
	return s
}

func path(extraGB, longQuery float64, safe bool, steps ...Step) Path {
	p := Path{Steps: steps, ExtraGB: extraGB, Fits: diskUsedGB+extraGB < 0.9*diskTotalGB}
	for _, s := range steps {
		p.TotalSeconds += s.Seconds
		if !s.BlocksWrites {
			continue
		}
		// A lock request queues behind the running query, and everyone else queues behind the request.
		wait := longQuery
		if safe {
			wait = math.Min(wait, lockTimeoutSec)
		}
		p.TotalSeconds += wait
		p.StalledSeconds += wait + s.Seconds
	}
	p.StalledWrites = math.Round(p.StalledSeconds * writesPerSec)
	return p
}

// PlanChange compares the one-statement change with the staged one, given the longest query running now.
func PlanChange(id string, longQuery float64) (Plan, error) {
	if !(longQuery >= 0 && longQuery <= 3600) {
		return Plan{}, errors.New("longest running query must be between 0 and 3600 seconds")
	}
	var p Plan
	for _, c := range changes {
		if c.ID == id {
			p.Change = c
		}
	}
	// Catalog-only changes take a few milliseconds once the lock is held.
	const quick = 0.05
	timeout := "SET lock_timeout = '2s';  -- give up and retry rather than queue\n"
	switch id {
	case "add-column":
		sql := "ALTER TABLE events ADD COLUMN source text;"
		p.Direct = path(0, longQuery, false, step(sql, exclusive, quick))
		p.Safe = path(0, longQuery, true, step(timeout+sql, exclusive, quick))
	case "add-default":
		p.Direct = path(tableGB*1.1, longQuery, false, step("ALTER TABLE events ADD COLUMN public_id uuid DEFAULT gen_random_uuid();", exclusive, rewrite()))
		p.Safe = path(tableGB*0.5, longQuery, true,
			step(timeout+"ALTER TABLE events ADD COLUMN public_id uuid;", exclusive, quick),
			step(timeout+"ALTER TABLE events ALTER COLUMN public_id SET DEFAULT gen_random_uuid();", exclusive, quick),
			step("UPDATE events SET public_id = gen_random_uuid()\n WHERE id BETWEEN $1 AND $2 AND public_id IS NULL;  -- batches of 5,000", "ROW EXCLUSIVE", backfill()))
	case "add-index":
		p.Direct = path(120, longQuery, false, step("CREATE INDEX events_account_created ON events (account_id, created_at);", "SHARE", scan()*1.4))
		p.Safe = path(120, longQuery, true, step("CREATE INDEX CONCURRENTLY events_account_created ON events (account_id, created_at);\n-- if it fails, drop the INVALID index and run again", shareUpdate, scan()*2.6))
	case "widen-id":
		p.Direct = path(tableGB*1.3, longQuery, false, step("ALTER TABLE events ALTER COLUMN actor_id TYPE bigint;", exclusive, rewrite()*1.2))
		p.Safe = path(tableGB*0.5, longQuery, true,
			step(timeout+"ALTER TABLE events ADD COLUMN actor_id_big bigint;", exclusive, quick),
			step(timeout+"CREATE TRIGGER copy_actor_id BEFORE INSERT OR UPDATE ON events\n FOR EACH ROW EXECUTE FUNCTION copy_actor_id();", shareRow, quick),
			step("UPDATE events SET actor_id_big = actor_id WHERE id BETWEEN $1 AND $2;  -- batches of 5,000", "ROW EXCLUSIVE", backfill()),
			step("CREATE INDEX CONCURRENTLY events_actor_big ON events (actor_id_big);", shareUpdate, scan()*2.2),
			step(timeout+"BEGIN; DROP TRIGGER copy_actor_id ON events;\n ALTER TABLE events RENAME COLUMN actor_id TO actor_id_old;\n ALTER TABLE events RENAME COLUMN actor_id_big TO actor_id; COMMIT;", exclusive, quick))
	case "not-null":
		p.Direct = path(0, longQuery, false, step("ALTER TABLE events ALTER COLUMN account_id SET NOT NULL;", exclusive, scan()))
		p.Safe = path(0, longQuery, true,
			step(timeout+"ALTER TABLE events ADD CONSTRAINT account_present CHECK (account_id IS NOT NULL) NOT VALID;", exclusive, quick),
			step("ALTER TABLE events VALIDATE CONSTRAINT account_present;", shareUpdate, scan()),
			step(timeout+"ALTER TABLE events ALTER COLUMN account_id SET NOT NULL;  -- uses the valid check, no scan\nALTER TABLE events DROP CONSTRAINT account_present;", exclusive, quick))
	case "foreign-key":
		sql := "ALTER TABLE events ADD CONSTRAINT events_account_fk FOREIGN KEY (account_id) REFERENCES accounts (id)"
		p.Direct = path(0, longQuery, false, step(sql+";", shareRow, scan()*1.5))
		p.Safe = path(0, longQuery, true,
			step(timeout+sql+" NOT VALID;", shareRow, quick),
			step("ALTER TABLE events VALIDATE CONSTRAINT events_account_fk;", shareUpdate, scan()*1.5))
	default:
		return Plan{}, errors.New("unknown change")
	}
	return p, nil
}
