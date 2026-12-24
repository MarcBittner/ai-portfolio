package gateway

import (
	"database/sql"
	"encoding/json"
	"time"

	_ "modernc.org/sqlite"

	"fleetgate/internal/ledger"
)

// The process may be killed at any moment, so everything it has acknowledged is in this file.
// Written with synchronous=OFF: that survives a killed process, not a power cut.
const schema = `
CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, sensor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS keys(id TEXT PRIMARY KEY, user TEXT NOT NULL, sensor TEXT NOT NULL, secret BLOB NOT NULL,
  created INTEGER NOT NULL, superseded INTEGER NOT NULL DEFAULT 0, last_used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sensors(name TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS streams(sensor TEXT, stream TEXT, body TEXT NOT NULL, PRIMARY KEY(sensor, stream)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS gaps(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records(sensor TEXT, stream TEXT, seq INTEGER, arrived INTEGER, body TEXT NOT NULL,
  PRIMARY KEY(sensor, stream, seq)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS returns(at INTEGER, sensor TEXT);
CREATE TABLE IF NOT EXISTS codes(sensor TEXT PRIMARY KEY, hash BLOB NOT NULL, expires INTEGER NOT NULL, tries INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(name TEXT PRIMARY KEY, value INTEGER NOT NULL);
`

func openDB(path string) (*sql.DB, error) {
	db, err := sql.Open("sqlite", "file:"+path+"?_pragma=journal_mode(WAL)&_pragma=synchronous(OFF)&_pragma=busy_timeout(3000)&_pragma=cache_size(-2000)")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	_, err = db.Exec(schema)
	return db, err
}

func millis(t time.Time) int64 {
	if t.IsZero() {
		return 0
	}
	return t.UnixMilli()
}

func fromMillis(ms int64) time.Time {
	if ms == 0 {
		return time.Time{}
	}
	return time.UnixMilli(ms).UTC()
}

type key struct {
	ID, User, Sensor              string
	Secret                        []byte
	Created, Superseded, LastUsed time.Time
}

// sensor is what the gateway remembers about one sensor besides its keys and records.
type sensor struct {
	Name        string         `json:"name"`
	Customer    string         `json:"customer"`
	CheckIn     time.Duration  `json:"check_in"`
	TakesNewKey bool           `json:"takes_new_key"`
	SpoolBytes  int64          `json:"spool_bytes"`
	SpoolLimit  int64          `json:"spool_limit"`
	SpoolRate   float64        `json:"spool_rate"`
	LastReject  string         `json:"last_reject"`
	Contact     ledger.Contact `json:"contact"`
}

type memory struct {
	users   map[string]string // user name -> sensor
	keys    map[string]*key
	sensors map[string]*sensor
	book    *ledger.Book
	returns []ret
	meta    map[string]int64
}

type ret struct {
	at     time.Time
	sensor string
}

func rows(q interface {
	Query(string, ...any) (*sql.Rows, error)
}, sqlText string, each func(*sql.Rows) error) error {
	rs, err := q.Query(sqlText)
	if err != nil {
		return err
	}
	defer rs.Close()
	for rs.Next() {
		if err := each(rs); err != nil {
			return err
		}
	}
	return rs.Err()
}

func load(db *sql.DB) (*memory, error) {
	m := &memory{users: map[string]string{}, keys: map[string]*key{}, sensors: map[string]*sensor{}, book: ledger.NewBook(), meta: map[string]int64{}}
	steps := []struct {
		sql  string
		each func(*sql.Rows) error
	}{
		{`SELECT name, sensor FROM users`, func(r *sql.Rows) error {
			var n, s string
			err := r.Scan(&n, &s)
			m.users[n] = s
			return err
		}},
		{`SELECT id, user, sensor, secret, created, superseded, last_used FROM keys`, func(r *sql.Rows) error {
			var k key
			var c, s, l int64
			err := r.Scan(&k.ID, &k.User, &k.Sensor, &k.Secret, &c, &s, &l)
			k.Created, k.Superseded, k.LastUsed = fromMillis(c), fromMillis(s), fromMillis(l)
			m.keys[k.ID] = &k
			return err
		}},
		{`SELECT body FROM sensors`, func(r *sql.Rows) error {
			var body []byte
			if err := r.Scan(&body); err != nil {
				return err
			}
			var s sensor
			if err := json.Unmarshal(body, &s); err != nil {
				return err
			}
			m.sensors[s.Name] = &s
			c := s.Contact
			m.book.Contacts[s.Name] = &c
			return nil
		}},
		{`SELECT sensor, stream, body FROM streams`, func(r *sql.Rows) error {
			var k ledger.Key
			var body []byte
			if err := r.Scan(&k.Sensor, &k.Stream, &body); err != nil {
				return err
			}
			s := &ledger.Stream{}
			m.book.Streams[k] = s
			return json.Unmarshal(body, s)
		}},
		{`SELECT body FROM gaps ORDER BY id`, func(r *sql.Rows) error {
			var body []byte
			if err := r.Scan(&body); err != nil {
				return err
			}
			var g ledger.Gap
			err := json.Unmarshal(body, &g)
			m.book.Restore(g)
			return err
		}},
		{`SELECT at, sensor FROM returns ORDER BY at`, func(r *sql.Rows) error {
			var at int64
			var s string
			err := r.Scan(&at, &s)
			m.returns = append(m.returns, ret{fromMillis(at), s})
			return err
		}},
		{`SELECT name, value FROM meta`, func(r *sql.Rows) error {
			var n string
			var v int64
			err := r.Scan(&n, &v)
			m.meta[n] = v
			return err
		}},
	}
	for _, s := range steps {
		if err := rows(db, s.sql, s.each); err != nil {
			return nil, err
		}
	}
	return m, nil
}

func (g *Gateway) saveSensor(tx *sql.Tx, s *sensor) error {
	if c := g.mem.book.Contacts[s.Name]; c != nil {
		s.Contact = *c
	}
	body, err := json.Marshal(s)
	if err != nil {
		return err
	}
	_, err = tx.Exec(`INSERT OR REPLACE INTO sensors(name, body) VALUES(?, ?)`, s.Name, body)
	return err
}

func saveGaps(tx *sql.Tx, gaps []*ledger.Gap) error {
	for _, gap := range gaps {
		body, err := json.Marshal(gap)
		if err != nil {
			return err
		}
		if _, err := tx.Exec(`INSERT OR REPLACE INTO gaps(id, body) VALUES(?, ?)`, gap.ID, body); err != nil {
			return err
		}
	}
	return nil
}

func (g *Gateway) setMeta(tx *sql.Tx, name string, v int64) error {
	g.mem.meta[name] = v
	_, err := tx.Exec(`INSERT OR REPLACE INTO meta(name, value) VALUES(?, ?)`, name, v)
	return err
}

// change runs one write. The memory follows the file: if the write fails, memory is read again from it.
func (g *Gateway) change(f func(tx *sql.Tx) error) error {
	tx, err := g.db.Begin()
	if err != nil {
		return err
	}
	if err = f(tx); err == nil {
		if err = tx.Commit(); err == nil {
			return nil
		}
	}
	tx.Rollback()
	if m, lerr := load(g.db); lerr == nil {
		g.mem = m
	}
	return err
}
