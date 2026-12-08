package flow

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"sync"

	_ "modernc.org/sqlite"

	"inboxagent/internal/agent"
)

type Store struct {
	db *sql.DB
	mu sync.Mutex
}

const schema = `
CREATE TABLE runs(id INTEGER PRIMARY KEY AUTOINCREMENT, sid TEXT, mail_id TEXT, intent TEXT, status TEXT,
  crash_at INTEGER, crashed INTEGER DEFAULT 0, suppressed INTEGER DEFAULT 0, created INTEGER);
CREATE TABLE steps(run_id INTEGER, idx INTEGER, tool TEXT, args TEXT, origin TEXT, blocked TEXT, status TEXT, PRIMARY KEY(run_id, idx));
CREATE TABLE effects(sid TEXT, key TEXT, tool TEXT, payload TEXT, seq INTEGER, PRIMARY KEY(sid, key));
`

func Open(dsn string) (*Store, error) {
	db, err := sql.Open("sqlite", dsn)
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	if _, err := db.Exec(schema); err != nil {
		return nil, err
	}
	return &Store{db: db}, nil
}

type Run struct {
	ID         int64
	Mail       string
	Intent     string
	Status     string
	CrashAt    int
	Suppressed int
	Steps      []StepRow
}

type StepRow struct {
	Idx    int
	Tool   string
	Args   map[string]string
	Origin string
	Block  string
	Status string
}

// Create stores an approved plan. crashAt < 0 means never crash.
func (s *Store) Create(sid string, m agent.Mail, intent string, steps []agent.Step, crashAt int, now int64) (int64, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	tx, err := s.db.Begin()
	if err != nil {
		return 0, err
	}
	defer tx.Rollback()
	res, err := tx.Exec(`INSERT INTO runs(sid,mail_id,intent,status,crash_at,created) VALUES(?,?,?,?,?,?)`, sid, m.ID, intent, "approved", crashAt, now)
	if err != nil {
		return 0, err
	}
	id, _ := res.LastInsertId()
	for i, st := range steps {
		a, _ := json.Marshal(st.Args)
		status := "pending"
		if st.Blocked != "" {
			status = "blocked"
		}
		if _, err := tx.Exec(`INSERT INTO steps VALUES(?,?,?,?,?,?,?)`, id, i, st.Tool, string(a), st.Origin, st.Blocked, status); err != nil {
			return 0, err
		}
	}
	return id, tx.Commit()
}

var ErrCrash = errors.New("process crashed")

// Execute runs pending steps in order. A planned crash happens after a step's effect
// is written but before the step is marked done, the gap durable execution must cover.
func (s *Store) Execute(sid string, id int64) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	var crashAt, crashed int
	if err := s.db.QueryRow(`SELECT crash_at, crashed FROM runs WHERE id=? AND sid=?`, id, sid).Scan(&crashAt, &crashed); err != nil {
		return err
	}
	rows, err := s.db.Query(`SELECT idx, tool, args FROM steps WHERE run_id=? AND status='pending' ORDER BY idx`, id)
	if err != nil {
		return err
	}
	type todo struct {
		idx  int
		tool string
		args string
	}
	var list []todo
	for rows.Next() {
		var t todo
		rows.Scan(&t.idx, &t.tool, &t.args)
		list = append(list, t)
	}
	rows.Close()
	for _, t := range list {
		key := fmt.Sprintf("run%d:step%d", id, t.idx)
		res, err := s.db.Exec(`INSERT OR IGNORE INTO effects(sid,key,tool,payload,seq) VALUES(?,?,?,?,(SELECT COALESCE(MAX(seq),0)+1 FROM effects WHERE sid=?))`, sid, key, t.tool, t.args, sid)
		if err != nil {
			return err
		}
		if n, _ := res.RowsAffected(); n == 0 {
			s.db.Exec(`UPDATE runs SET suppressed=suppressed+1 WHERE id=?`, id)
		}
		if crashAt == t.idx && crashed == 0 {
			s.db.Exec(`UPDATE runs SET crashed=1, status='crashed' WHERE id=?`, id)
			return ErrCrash
		}
		s.db.Exec(`UPDATE steps SET status='done' WHERE run_id=? AND idx=?`, id, t.idx)
	}
	_, err = s.db.Exec(`UPDATE runs SET status='complete' WHERE id=?`, id)
	return err
}

func (s *Store) Get(sid string, id int64) (Run, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var r Run
	r.ID = id
	err := s.db.QueryRow(`SELECT mail_id,intent,status,crash_at,suppressed FROM runs WHERE id=? AND sid=?`, id, sid).Scan(&r.Mail, &r.Intent, &r.Status, &r.CrashAt, &r.Suppressed)
	if err != nil {
		return r, err
	}
	rows, err := s.db.Query(`SELECT idx,tool,args,origin,blocked,status FROM steps WHERE run_id=? ORDER BY idx`, id)
	if err != nil {
		return r, err
	}
	defer rows.Close()
	for rows.Next() {
		var sr StepRow
		var a string
		rows.Scan(&sr.Idx, &sr.Tool, &a, &sr.Origin, &sr.Block, &sr.Status)
		json.Unmarshal([]byte(a), &sr.Args)
		r.Steps = append(r.Steps, sr)
	}
	return r, nil
}

type Effect struct {
	Tool string
	Args map[string]string
	Seq  int
}

func (s *Store) Effects(sid string) []Effect {
	s.mu.Lock()
	defer s.mu.Unlock()
	rows, err := s.db.Query(`SELECT tool,payload,seq FROM effects WHERE sid=? ORDER BY seq`, sid)
	if err != nil {
		return nil
	}
	defer rows.Close()
	var out []Effect
	for rows.Next() {
		var e Effect
		var p string
		rows.Scan(&e.Tool, &p, &e.Seq)
		json.Unmarshal([]byte(p), &e.Args)
		out = append(out, e)
	}
	return out
}

func (s *Store) Reset(sid string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.db.Exec(`DELETE FROM steps WHERE run_id IN (SELECT id FROM runs WHERE sid=?)`, sid)
	s.db.Exec(`DELETE FROM runs WHERE sid=?`, sid)
	s.db.Exec(`DELETE FROM effects WHERE sid=?`, sid)
}

// Purge drops sessions whose newest run is older than cutoff.
func (s *Store) Purge(cutoff int64) {
	s.mu.Lock()
	defer s.mu.Unlock()
	old := `SELECT sid FROM runs GROUP BY sid HAVING MAX(created) < ?`
	s.db.Exec(`DELETE FROM steps WHERE run_id IN (SELECT id FROM runs WHERE sid IN (`+old+`))`, cutoff)
	s.db.Exec(`DELETE FROM effects WHERE sid IN (`+old+`)`, cutoff)
	s.db.Exec(`DELETE FROM runs WHERE sid IN (`+old+`)`, cutoff)
}

func Summary(es []Effect) string {
	var parts []string
	for _, e := range es {
		parts = append(parts, e.Tool)
	}
	return strings.Join(parts, ",")
}
