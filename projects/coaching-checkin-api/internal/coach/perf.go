package coach

import (
	"context"
	"reflect"
	"slices"
	"time"

	"github.com/jackc/pgx/v5"
)

type Measure struct {
	Queries int     `json:"queries"`
	Millis  float64 `json:"ms"`
}

type Perf struct {
	Members   int      `json:"members"`
	Checkins  int      `json:"checkins"`
	Rows      int      `json:"queue_rows"`
	PerMember Measure  `json:"per_member"`
	Single    Measure  `json:"single"`
	Same      bool     `json:"same_result"`
	Plan      []string `json:"plan"`
}

const perfRuns = 3

// Compare runs both versions of the queue on the live data and reports the median of three runs.
func (s *Store) Compare(ctx context.Context) (Perf, error) {
	var p Perf
	if err := s.db.QueryRow(ctx, `SELECT (SELECT count(*) FROM members), (SELECT count(*) FROM checkins)`).Scan(&p.Members, &p.Checkins); err != nil {
		return p, err
	}
	var before, after []QueueItem
	var slow, fast []float64
	for range perfRuns {
		start := time.Now()
		items, queries, err := s.queuePerMember(ctx)
		if err != nil {
			return p, err
		}
		slow = append(slow, millis(start))
		before, p.PerMember.Queries = items, queries

		start = time.Now()
		if after, err = s.Queue(ctx, 0); err != nil {
			return p, err
		}
		fast = append(fast, millis(start))
	}
	p.PerMember.Millis, p.Single.Millis = median(slow), median(fast)
	p.Single.Queries = 1
	p.Rows = len(after)
	p.Same = reflect.DeepEqual(before, after)

	rows, err := s.db.Query(ctx, "EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) "+queueSQL, today(), 0)
	if err != nil {
		return p, err
	}
	p.Plan, err = pgx.CollectRows(rows, pgx.RowTo[string])
	return p, err
}

func millis(start time.Time) float64 { return float64(time.Since(start).Microseconds()) / 1000 }

func median(v []float64) float64 {
	slices.Sort(v)
	return v[len(v)/2]
}
