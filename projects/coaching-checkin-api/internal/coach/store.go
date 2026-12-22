package coach

import (
	"context"
	_ "embed"
	"fmt"
	"math/rand/v2"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

const (
	memberCount = 200
	historyDays = 120
)

type Store struct {
	db *pgxpool.Pool
	// Reset drops the tables, so it excludes every other request.
	mu sync.RWMutex
}

func Open(ctx context.Context, url string) (*Store, error) {
	cfg, err := pgxpool.ParseConfig(url)
	if err != nil {
		return nil, err
	}
	cfg.MaxConns = 8
	cfg.ConnConfig.RuntimeParams["timezone"] = "UTC"
	db, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, err
	}
	if err := db.Ping(ctx); err != nil {
		return nil, fmt.Errorf("database: %w", err)
	}
	return &Store{db: db}, nil
}

func today() time.Time { return time.Now().UTC().Truncate(24 * time.Hour) }

var (
	coachNames = []string{"Dana", "Luis", "Priya", "Marcus"}
	firstNames = []string{"Ana", "Ben", "Cora", "Dev", "Elena", "Femi", "Gail", "Hugo", "Iris", "Jonah", "Kira", "Leo", "Mina", "Nils", "Opal", "Pavel", "Quinn", "Rosa", "Sami", "Tess"}
	lastNames  = []string{"Alder", "Brook", "Cedar", "Dune", "Ember", "Flint", "Grove", "Hollis", "Ivy", "Juniper"}
	goals      = []string{"Sleep 7 hours a night", "Walk 8,000 steps a day", "Keep glucose in range", "Log every day"}
)

// Reset rebuilds the invented data set, dated relative to today.
func (s *Store) Reset(ctx context.Context) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)
	if _, err := tx.Exec(ctx, schema); err != nil {
		return err
	}
	rng := rand.New(rand.NewPCG(7, 11))
	var coaches, members, checkins, readings [][]any
	for i, n := range coachNames {
		coaches = append(coaches, []any{i + 1, n})
	}
	now := today()
	for id := 1; id <= memberCount; id++ {
		name := firstNames[(id-1)%len(firstNames)] + " " + lastNames[((id-1)/len(firstNames))%len(lastNames)]
		members = append(members, []any{id, name, goals[id%len(goals)], (id-1)%len(coachNames) + 1})
		// Every ninth member, roughly, has drifted in the last week.
		gap, shortSleep, fewSteps, highGlucose := 0, id%17 == 3, id%19 == 5, id%13 == 1
		if id%11 == 2 {
			gap = 3 + id%6
		}
		for d := historyDays; d >= gap; d-- {
			day := now.AddDate(0, 0, -d)
			sleep := 7.2 + rng.Float64()*0.8 - 0.4
			steps := 7500 + rng.IntN(2000)
			mood := 3 + rng.IntN(2)
			if d < 7 && shortSleep {
				sleep -= 2
				mood = 2
			}
			if d < 7 && fewSteps {
				steps /= 3
			}
			checkins = append(checkins, []any{id, day, float64(int(sleep*10)) / 10, steps, mood, ""})
			glucose := 105 + rng.IntN(20)
			if d < 7 && highGlucose {
				glucose += 55
			}
			readings = append(readings, []any{id, "glucose", day.Add(7 * time.Hour), float64(glucose)})
		}
	}
	for _, t := range []struct {
		name string
		cols []string
		rows [][]any
	}{
		{"coaches", []string{"id", "name"}, coaches},
		{"members", []string{"id", "name", "goal", "coach_id"}, members},
		{"checkins", []string{"member_id", "day", "sleep_hours", "steps", "mood", "note"}, checkins},
		{"readings", []string{"member_id", "kind", "taken_at", "value"}, readings},
	} {
		if _, err := tx.CopyFrom(ctx, pgx.Identifier{t.name}, t.cols, pgx.CopyFromRows(t.rows)); err != nil {
			return fmt.Errorf("seed %s: %w", t.name, err)
		}
	}
	if err := tx.Commit(ctx); err != nil {
		return err
	}
	_, err = s.db.Exec(ctx, "ANALYZE")
	return err
}
