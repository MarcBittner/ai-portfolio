package coach

import (
	"context"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/jackc/pgx/v5"
)

//go:embed static
var static embed.FS

type CheckinRequest struct {
	SleepHours float64 `json:"sleep_hours"`
	Steps      int     `json:"steps"`
	Mood       int     `json:"mood"`
	Note       string  `json:"note"`
}

func (c CheckinRequest) Validate() error {
	switch {
	case !(c.SleepHours >= 0 && c.SleepHours <= 24):
		return errors.New("sleep_hours must be between 0 and 24")
	case c.Steps < 0 || c.Steps > 100000:
		return errors.New("steps must be between 0 and 100000")
	case c.Mood < 1 || c.Mood > 5:
		return errors.New("mood must be between 1 and 5")
	case len(c.Note) > 500:
		return errors.New("note is longer than 500 characters")
	}
	return nil
}

type apiError struct {
	status int
	msg    string
}

func (e apiError) Error() string { return e.msg }

type Day struct {
	Day     string   `json:"day"`
	Sleep   float64  `json:"sleep_hours"`
	Steps   int      `json:"steps"`
	Mood    int      `json:"mood"`
	Note    string   `json:"note"`
	Glucose *float64 `json:"glucose"`
}

type Member struct {
	ID       int      `json:"id"`
	Name     string   `json:"name"`
	Goal     string   `json:"goal"`
	Coach    string   `json:"coach"`
	Flags    []Flag   `json:"flags"`
	Days     []Day    `json:"days"`
	Messages []string `json:"messages"`
}

func (s *Store) Member(ctx context.Context, id int) (Member, error) {
	m := Member{ID: id, Flags: []Flag{}}
	err := s.db.QueryRow(ctx, `SELECT m.name, m.goal, c.name FROM members m JOIN coaches c ON c.id = m.coach_id WHERE m.id = $1`, id).Scan(&m.Name, &m.Goal, &m.Coach)
	if errors.Is(err, pgx.ErrNoRows) {
		return m, apiError{404, "no such member"}
	} else if err != nil {
		return m, err
	}
	now := today()
	var st Stats
	err = s.db.QueryRow(ctx, `
		SELECT max(day),
		       avg(sleep_hours)   FILTER (WHERE day >  $2::date - 7),
		       avg(sleep_hours)   FILTER (WHERE day <= $2::date - 7),
		       avg(steps::float8) FILTER (WHERE day >  $2::date - 7),
		       avg(steps::float8) FILTER (WHERE day <= $2::date - 7),
		       (SELECT avg(value) FROM readings WHERE member_id = $1 AND kind = 'glucose' AND taken_at >= $2::date - 6)
		FROM checkins WHERE member_id = $1 AND day > $2::date - 35`, id, now).
		Scan(&st.LastDay, &st.Sleep7, &st.SleepBase, &st.Steps7, &st.StepsBase, &st.Glucose7)
	if err != nil {
		return m, err
	}
	m.Flags = append(m.Flags, Flags(st, now)...)
	rows, err := s.db.Query(ctx, `
		SELECT to_char(c.day, 'YYYY-MM-DD'), c.sleep_hours, c.steps, c.mood, c.note,
		       (SELECT max(value) FROM readings r WHERE r.member_id = c.member_id AND r.kind = 'glucose'
		          AND r.taken_at >= c.day AND r.taken_at < c.day + 1)
		FROM checkins c WHERE c.member_id = $1 ORDER BY c.day DESC LIMIT 10`, id)
	if err != nil {
		return m, err
	}
	if m.Days, err = pgx.CollectRows(rows, pgx.RowToStructByPos[Day]); err != nil {
		return m, err
	}
	rows, err = s.db.Query(ctx, `SELECT body FROM messages WHERE member_id = $1 ORDER BY sent_at DESC LIMIT 5`, id)
	if err != nil {
		return m, err
	}
	m.Messages, err = pgx.CollectRows(rows, pgx.RowTo[string])
	return m, err
}

// CheckIn saves today's check-in. A repeated Idempotency-Key replays without writing again.
func (s *Store) CheckIn(ctx context.Context, id int, key string, c CheckinRequest) (replayed bool, err error) {
	raw, _ := json.Marshal(c)
	sum := sha256.Sum256(raw)
	hash := hex.EncodeToString(sum[:])
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return false, err
	}
	defer tx.Rollback(ctx)
	var exists bool
	if err := tx.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM members WHERE id = $1)`, id).Scan(&exists); err != nil {
		return false, err
	}
	if !exists {
		return false, apiError{404, "no such member"}
	}
	if key != "" {
		tag, err := tx.Exec(ctx, `INSERT INTO idempotency VALUES ($1, $2, $3) ON CONFLICT DO NOTHING`, key, id, hash)
		if err != nil {
			return false, err
		}
		if tag.RowsAffected() == 0 {
			var member int
			var old string
			if err := tx.QueryRow(ctx, `SELECT member_id, body_hash FROM idempotency WHERE key = $1`, key).Scan(&member, &old); err != nil {
				return false, err
			}
			if member != id || old != hash {
				return false, apiError{409, "this Idempotency-Key was already used for a different check-in"}
			}
			return true, nil
		}
	}
	_, err = tx.Exec(ctx, `
		INSERT INTO checkins (member_id, day, sleep_hours, steps, mood, note) VALUES ($1, $2, $3, $4, $5, $6)
		ON CONFLICT (member_id, day) DO UPDATE SET sleep_hours = $3, steps = $4, mood = $5, note = $6`,
		id, today(), c.SleepHours, c.Steps, c.Mood, c.Note)
	if err != nil {
		return false, err
	}
	return false, tx.Commit(ctx)
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func decode(r *http.Request, v any) error {
	d := json.NewDecoder(r.Body)
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return apiError{400, "the body is not the expected JSON"}
	}
	return nil
}

func pathID(r *http.Request) (int, error) {
	id, err := strconv.Atoi(r.PathValue("id"))
	if err != nil || id < 1 || id > 1<<30 {
		return 0, apiError{404, "no such member"}
	}
	return id, nil
}

func Handler(s *Store, d *Drafter) http.Handler {
	mux := http.NewServeMux()
	route := func(pattern string, fn func(r *http.Request) (any, error)) {
		mux.HandleFunc(pattern, func(w http.ResponseWriter, r *http.Request) {
			r.Body = http.MaxBytesReader(w, r.Body, 256<<10)
			v, err := fn(r)
			var known apiError
			switch {
			case errors.As(err, &known):
				reply(w, known.status, map[string]string{"error": known.msg})
			case err != nil:
				log.Printf("%s %s: %v", r.Method, r.URL.Path, err)
				reply(w, 500, map[string]string{"error": "something went wrong on our side"})
			default:
				reply(w, 200, v)
			}
		})
	}
	// Every data route holds the read lock so a reset cannot drop tables under it.
	data := func(pattern string, fn func(r *http.Request) (any, error)) {
		route(pattern, func(r *http.Request) (any, error) {
			s.mu.RLock()
			defer s.mu.RUnlock()
			return fn(r)
		})
	}

	route("GET /health", func(r *http.Request) (any, error) {
		ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
		defer cancel()
		if err := s.db.Ping(ctx); err != nil {
			return nil, apiError{503, "database unavailable"}
		}
		return map[string]string{"status": "ok"}, nil
	})
	data("GET /api/coaches", func(r *http.Request) (any, error) {
		rows, err := s.db.Query(r.Context(), `SELECT id, name FROM coaches ORDER BY id`)
		if err != nil {
			return nil, err
		}
		type coachRow struct {
			ID   int    `json:"id"`
			Name string `json:"name"`
		}
		return pgx.CollectRows(rows, pgx.RowToStructByPos[coachRow])
	})
	data("GET /api/coach/queue", func(r *http.Request) (any, error) {
		id := 0
		if q := r.URL.Query().Get("coach"); q != "" {
			var err error
			if id, err = strconv.Atoi(q); err != nil || id < 0 || id > 1<<30 {
				return nil, apiError{400, "coach must be a number"}
			}
		}
		return s.Queue(r.Context(), id)
	})
	data("GET /api/members/{id}", func(r *http.Request) (any, error) {
		id, err := pathID(r)
		if err != nil {
			return nil, err
		}
		return s.Member(r.Context(), id)
	})
	data("POST /api/members/{id}/checkins", func(r *http.Request) (any, error) {
		id, err := pathID(r)
		if err != nil {
			return nil, err
		}
		var c CheckinRequest
		if err := decode(r, &c); err != nil {
			return nil, err
		}
		if err := c.Validate(); err != nil {
			return nil, apiError{422, err.Error()}
		}
		key := r.Header.Get("Idempotency-Key")
		if len(key) > 100 {
			return nil, apiError{400, "Idempotency-Key is too long"}
		}
		replayed, err := s.CheckIn(r.Context(), id, key, c)
		if err != nil {
			return nil, err
		}
		return map[string]bool{"saved": !replayed, "replayed": replayed}, nil
	})
	route("POST /api/members/{id}/draft", func(r *http.Request) (any, error) {
		id, err := pathID(r)
		if err != nil {
			return nil, err
		}
		s.mu.RLock()
		m, err := s.Member(r.Context(), id)
		s.mu.RUnlock()
		if err != nil {
			return nil, err
		}
		first, _, _ := strings.Cut(m.Name, " ")
		return d.Draft(r.Context(), first, m.Goal, m.Flags), nil
	})
	data("POST /api/members/{id}/messages", func(r *http.Request) (any, error) {
		id, err := pathID(r)
		if err != nil {
			return nil, err
		}
		var in struct {
			Body string `json:"body"`
		}
		if err := decode(r, &in); err != nil {
			return nil, err
		}
		in.Body = strings.TrimSpace(in.Body)
		if in.Body == "" || len(in.Body) > 600 {
			return nil, apiError{422, "a message needs 1 to 600 characters"}
		}
		tag, err := s.db.Exec(r.Context(), `INSERT INTO messages (member_id, body) SELECT id, $2 FROM members WHERE id = $1`, id, in.Body)
		if err != nil {
			return nil, err
		}
		if tag.RowsAffected() == 0 {
			return nil, apiError{404, "no such member"}
		}
		return map[string]bool{"recorded": true}, nil
	})
	data("POST /api/import", func(r *http.Request) (any, error) {
		body, err := io.ReadAll(r.Body)
		if err != nil {
			return nil, apiError{413, "the file is too large"}
		}
		good, bad, err := ParseReadings(strings.NewReader(string(body)), memberCount, time.Now())
		if err != nil {
			return nil, apiError{422, err.Error()}
		}
		loaded, err := s.Load(r.Context(), good)
		if err != nil {
			return nil, fmt.Errorf("load: %w", err)
		}
		return ImportResult{loaded, len(good) - loaded, bad}, nil
	})

	var perfLock sync.Mutex
	data("GET /api/perf", func(r *http.Request) (any, error) {
		if !perfLock.TryLock() {
			return nil, apiError{429, "a comparison is already running, try again in a moment"}
		}
		defer perfLock.Unlock()
		return s.Compare(r.Context())
	})
	route("POST /api/reset", func(r *http.Request) (any, error) {
		if err := s.Reset(r.Context()); err != nil {
			return nil, err
		}
		return map[string]bool{"reset": true}, nil
	})

	pages, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(pages))
	return mux
}
