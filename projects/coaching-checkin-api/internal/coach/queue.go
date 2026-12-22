package coach

import (
	"context"
	"fmt"
	"math"
	"slices"
	"time"

	"github.com/jackc/pgx/v5"
)

// Stats is what the queue rules look at for one member: the last 7 days against the 28 before.
type Stats struct {
	LastDay   *time.Time
	Sleep7    *float64
	SleepBase *float64
	Steps7    *float64
	StepsBase *float64
	Glucose7  *float64
	Messaged  bool
}

type Flag struct {
	Code   string `json:"code"`
	Text   string `json:"text"`
	Weight int    `json:"-"`
}

type QueueItem struct {
	MemberID int    `json:"member_id"`
	Name     string `json:"name"`
	Coach    string `json:"coach"`
	Goal     string `json:"goal"`
	Flags    []Flag `json:"flags"`
	score    int
}

func Flags(s Stats, now time.Time) []Flag {
	var out []Flag
	if s.LastDay == nil {
		out = append(out, Flag{"missed", "No check-in for over a month", 4})
	} else if d := int(now.Sub(*s.LastDay).Hours() / 24); d >= 3 {
		out = append(out, Flag{"missed", fmt.Sprintf("No check-in for %d days", d), 3})
	}
	if s.Glucose7 != nil && *s.Glucose7 > 140 {
		out = append(out, Flag{"glucose", fmt.Sprintf("Glucose averaged %.0f mg/dL this week", *s.Glucose7), 4})
	}
	if s.Sleep7 != nil && s.SleepBase != nil && *s.SleepBase-*s.Sleep7 >= 1 {
		out = append(out, Flag{"sleep", fmt.Sprintf("Sleep down %.1f h a night", math.Round((*s.SleepBase-*s.Sleep7)*10)/10), 2})
	}
	if s.Steps7 != nil && s.StepsBase != nil && *s.Steps7 < 0.7**s.StepsBase {
		out = append(out, Flag{"steps", fmt.Sprintf("Steps down %.0f%%", 100*(1 - *s.Steps7 / *s.StepsBase)), 1})
	}
	return out
}

func add(items []QueueItem, it QueueItem, s Stats, now time.Time) []QueueItem {
	if s.Messaged {
		return items
	}
	it.Flags = Flags(s, now)
	if len(it.Flags) == 0 {
		return items
	}
	for _, f := range it.Flags {
		it.score += f.Weight
	}
	return append(items, it)
}

func rank(items []QueueItem) []QueueItem {
	slices.SortFunc(items, func(a, b QueueItem) int {
		if a.score != b.score {
			return b.score - a.score
		}
		return a.MemberID - b.MemberID
	})
	return items
}

// queueSQL reads each table once. $1 is today, $2 a coach id or 0 for all.
const queueSQL = `
WITH recent AS (
  SELECT member_id,
         max(day) AS last_day,
         avg(sleep_hours)   FILTER (WHERE day >  $1::date - 7) AS sleep7,
         avg(sleep_hours)   FILTER (WHERE day <= $1::date - 7) AS sleep_base,
         avg(steps::float8) FILTER (WHERE day >  $1::date - 7) AS steps7,
         avg(steps::float8) FILTER (WHERE day <= $1::date - 7) AS steps_base
  FROM checkins WHERE day > $1::date - 35
  GROUP BY member_id
), glucose AS (
  SELECT member_id, avg(value) AS glucose7
  FROM readings WHERE kind = 'glucose' AND taken_at >= $1::date - 6
  GROUP BY member_id
), messaged AS (
  SELECT DISTINCT member_id FROM messages WHERE sent_at > now() - interval '2 days'
)
SELECT m.id, m.name, c.name, m.goal,
       r.last_day, r.sleep7, r.sleep_base, r.steps7, r.steps_base, g.glucose7,
       x.member_id IS NOT NULL
FROM members m
JOIN coaches c ON c.id = m.coach_id
LEFT JOIN recent r   ON r.member_id = m.id
LEFT JOIN glucose g  ON g.member_id = m.id
LEFT JOIN messaged x ON x.member_id = m.id
WHERE $2 = 0 OR m.coach_id = $2
ORDER BY m.id`

func (s *Store) Queue(ctx context.Context, coachID int) ([]QueueItem, error) {
	now := today()
	rows, err := s.db.Query(ctx, queueSQL, now, coachID)
	if err != nil {
		return nil, err
	}
	items := []QueueItem{}
	var it QueueItem
	var st Stats
	_, err = pgx.ForEachRow(rows, []any{&it.MemberID, &it.Name, &it.Coach, &it.Goal,
		&st.LastDay, &st.Sleep7, &st.SleepBase, &st.Steps7, &st.StepsBase, &st.Glucose7, &st.Messaged}, func() error {
		items = add(items, it, st, now)
		return nil
	})
	return rank(items), err
}

// queuePerMember builds the same list the way a first version usually does: one round
// trip for the members and three more for each of them. Kept as the comparison baseline.
func (s *Store) queuePerMember(ctx context.Context) ([]QueueItem, int, error) {
	now := today()
	rows, err := s.db.Query(ctx, `SELECT m.id, m.name, c.name, m.goal FROM members m JOIN coaches c ON c.id = m.coach_id ORDER BY m.id`)
	if err != nil {
		return nil, 0, err
	}
	members, err := pgx.CollectRows(rows, func(r pgx.CollectableRow) (it QueueItem, err error) {
		err = r.Scan(&it.MemberID, &it.Name, &it.Coach, &it.Goal)
		return it, err
	})
	if err != nil {
		return nil, 0, err
	}
	queries := 1
	items := []QueueItem{}
	for _, m := range members {
		var st Stats
		err := s.db.QueryRow(ctx, `
			SELECT max(day),
			       avg(sleep_hours)   FILTER (WHERE day >  $2::date - 7),
			       avg(sleep_hours)   FILTER (WHERE day <= $2::date - 7),
			       avg(steps::float8) FILTER (WHERE day >  $2::date - 7),
			       avg(steps::float8) FILTER (WHERE day <= $2::date - 7)
			FROM checkins WHERE member_id = $1 AND day > $2::date - 35`, m.MemberID, now).
			Scan(&st.LastDay, &st.Sleep7, &st.SleepBase, &st.Steps7, &st.StepsBase)
		if err != nil {
			return nil, 0, err
		}
		if err := s.db.QueryRow(ctx, `SELECT avg(value) FROM readings WHERE member_id = $1 AND kind = 'glucose' AND taken_at >= $2::date - 6`, m.MemberID, now).Scan(&st.Glucose7); err != nil {
			return nil, 0, err
		}
		if err := s.db.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM messages WHERE member_id = $1 AND sent_at > now() - interval '2 days')`, m.MemberID).Scan(&st.Messaged); err != nil {
			return nil, 0, err
		}
		queries += 3
		items = add(items, m, st, now)
	}
	return rank(items), queries, nil
}
