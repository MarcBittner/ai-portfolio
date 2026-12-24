// Package store keeps the revisions, uploads, conflicts, checks and releases.
// Every operation is one transaction: it happens whole or not at all.
package store

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"time"

	_ "modernc.org/sqlite"

	"versemerge/internal/merge"
	"versemerge/internal/sample"
	"versemerge/internal/usfm"
)

//go:embed schema.sql
var schema string

const (
	schemaVersion  = 1
	MaxUpload      = 64 << 10
	maxUploads     = 12
	maxRevisions   = 80
	maxWorkspaces  = 200
	maxStoredBytes = 48 << 20
	keep           = 6 * time.Hour
)

// Error is a refusal the caller can act on. Status is the HTTP answer.
type Error struct {
	Status  int            `json:"-"`
	Code    string         `json:"code"`
	Message string         `json:"message"`
	Details map[string]any `json:"details,omitempty"`
}

func (e *Error) Error() string { return e.Message }

func refuse(status int, code, format string, a ...any) *Error {
	return &Error{Status: status, Code: code, Message: fmt.Sprintf(format, a...)}
}

func (e *Error) with(k string, v any) *Error {
	if e.Details == nil {
		e.Details = map[string]any{}
	}
	e.Details[k] = v
	return e
}

type Store struct{ db *sql.DB }

// Open reuses the database in dir, or starts a new one when it cannot be read.
func Open(dir string) (*Store, error) {
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return nil, err
	}
	path := filepath.Join(dir, "desk.db")
	if s, err := open(path); err == nil {
		return s, nil
	}
	for _, suffix := range []string{"", "-wal", "-shm"} {
		if err := os.Remove(path + suffix); err != nil && !errors.Is(err, os.ErrNotExist) {
			return nil, err
		}
	}
	return open(path)
}

func open(path string) (*Store, error) {
	db, err := sql.Open("sqlite", "file:"+path+"?_pragma=foreign_keys(1)&_pragma=journal_mode(WAL)&_pragma=synchronous(NORMAL)&_pragma=busy_timeout(5000)&_txlock=immediate")
	if err != nil {
		return nil, err
	}
	// One connection: writers queue here instead of failing with "database is locked".
	db.SetMaxOpenConns(1)
	var version, tables int
	err = db.QueryRow("PRAGMA user_version").Scan(&version)
	if err == nil {
		err = db.QueryRow("SELECT count(*) FROM sqlite_master WHERE type = 'table'").Scan(&tables)
	}
	switch {
	case err != nil:
	case version == schemaVersion:
	case tables == 0:
		_, err = db.Exec("BEGIN;" + schema + fmt.Sprintf("PRAGMA user_version = %d; COMMIT;", schemaVersion))
	default:
		err = fmt.Errorf("the database has schema %d", version)
	}
	if err != nil {
		_ = db.Close()
		return nil, err
	}
	return &Store{db}, nil
}

func (s *Store) Close() error { return s.db.Close() }

func (s *Store) Ping(ctx context.Context) error {
	var n int
	return s.db.QueryRowContext(ctx, "SELECT count(*) FROM workspaces").Scan(&n)
}

// tx runs f on one workspace, which is created from the sample when it is new.
func (s *Store) tx(ctx context.Context, ws string, f func(*work) error) error {
	t, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer func() { _ = t.Rollback() }()
	w := &work{t, ctx, ws}
	if err := w.enter(); err != nil {
		return err
	}
	if err := f(w); err != nil {
		return err
	}
	return t.Commit()
}

type work struct {
	t   *sql.Tx
	ctx context.Context
	ws  string
}

func (w *work) exec(q string, a ...any) error {
	_, err := w.t.ExecContext(w.ctx, q, a...)
	return err
}

func (w *work) get(q string, args []any, into ...any) error {
	return w.t.QueryRowContext(w.ctx, q, args...).Scan(into...)
}

func (w *work) enter() error {
	now := time.Now()
	if err := w.exec("DELETE FROM workspaces WHERE touched < ? AND id <> ?", now.Add(-keep).Unix(), w.ws); err != nil {
		return err
	}
	for {
		var count, bytes int64
		if err := w.get(`SELECT (SELECT count(*) FROM workspaces WHERE id <> ?1),
			(SELECT (p.page_count - f.freelist_count) * s.page_size FROM pragma_page_count p, pragma_freelist_count f, pragma_page_size s)`,
			[]any{w.ws}, &count, &bytes); err != nil {
			return err
		}
		if count == 0 || count < maxWorkspaces && bytes < maxStoredBytes {
			break
		}
		if err := w.exec("DELETE FROM workspaces WHERE id = (SELECT id FROM workspaces WHERE id <> ? ORDER BY touched, rowid LIMIT 1)", w.ws); err != nil {
			return err
		}
	}
	r, err := w.t.ExecContext(w.ctx, "UPDATE workspaces SET touched = ? WHERE id = ?", now.Unix(), w.ws)
	if err != nil {
		return err
	}
	if n, _ := r.RowsAffected(); n == 1 {
		return nil
	}
	return w.seed(now)
}

func (w *work) seed(now time.Time) error {
	started := make([]byte, 8)
	if _, err := rand.Read(started); err != nil {
		return err
	}
	if err := w.exec("INSERT INTO workspaces VALUES (?, ?, ?)", w.ws, hex.EncodeToString(started), now.Unix()); err != nil {
		return err
	}
	b, err := usfm.Parse(sample.Base)
	if err != nil {
		return err
	}
	if err := w.exec("INSERT INTO revisions VALUES (?, ?, ?, ?)", w.ws, sample.FirstRevision, b.String(), "Everything checked and released"); err != nil {
		return err
	}
	for _, v := range verses(b) {
		if err := w.exec("INSERT OR IGNORE INTO checks VALUES (?, ?)", w.ws, v.wording); err != nil {
			return err
		}
	}
	return w.exec("INSERT INTO releases VALUES (?, 1, ?, ?, ?)", w.ws, sample.FirstRevision, Sum(b.String()), b.String())
}

func Sum(s string) string {
	h := sha256.Sum256([]byte(s))
	return hex.EncodeToString(h[:])
}

type verse struct {
	label, wording string // wording identifies this text at this place
	blank          bool
	chapter        int
	usfm.Verse
}

func verses(b usfm.Book) (out []verse) {
	for _, c := range b.Chapters {
		for _, v := range c.Verses {
			l := merge.Label(c.Number, v.From, v.To)
			out = append(out, verse{l, Sum(l + "\n" + v.String()), v.Blank(), c.Number, v})
		}
	}
	return out
}

func (w *work) revision(n int) (usfm.Book, error) {
	var text string
	if err := w.get("SELECT usfm FROM revisions WHERE ws = ? AND n = ?", []any{w.ws, n}, &text); err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return usfm.Book{}, refuse(422, "unknown_revision", "The server has no revision %d.", n)
		}
		return usfm.Book{}, err
	}
	return usfm.Parse(text)
}

func (w *work) current() (int, usfm.Book, error) {
	var n int
	if err := w.get("SELECT max(n) FROM revisions WHERE ws = ?", []any{w.ws}, &n); err != nil {
		return 0, usfm.Book{}, err
	}
	b, err := w.revision(n)
	return n, b, err
}

// save writes a new revision, unless the text did not change.
func (w *work) save(n int, old, b usfm.Book, note string) (int, error) {
	if b.String() == old.String() {
		return n, nil
	}
	if n+1-sample.FirstRevision > maxRevisions {
		return n, refuse(409, "workspace_full", "This practice copy holds no more revisions. Reset the sample data to go on.")
	}
	return n + 1, w.exec("INSERT INTO revisions VALUES (?, ?, ?, ?)", w.ws, n+1, b.String(), note)
}

func (w *work) checked() (map[string]bool, error) {
	rows, err := w.t.QueryContext(w.ctx, "SELECT wording FROM checks WHERE ws = ?", w.ws)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := map[string]bool{}
	for rows.Next() {
		var s string
		if err := rows.Scan(&s); err != nil {
			return nil, err
		}
		out[s] = true
	}
	return out, rows.Err()
}

type Upload struct {
	ID       string   `json:"id"`
	Device   string   `json:"device"`
	Base     int      `json:"base_revision"`
	Size     int      `json:"size"`
	Received int      `json:"received"`
	SHA      string   `json:"sha256"`
	Receipt  *Receipt `json:"receipt,omitempty"`
}

// Receipt says what one upload did. The same upload always gets the same receipt.
type Receipt struct {
	Upload        string   `json:"upload"`
	Device        string   `json:"device"`
	Base          int      `json:"base_revision"`
	Before        int      `json:"revision_before"`
	Revision      int      `json:"revision"`
	Taken         []string `json:"taken"`
	Combined      []string `json:"combined"`
	Same          []string `json:"same_on_both_sides"`
	KeptMissing   []string `json:"kept_because_missing"`
	Conflicts     []string `json:"conflicts"`
	DecidedBefore []string `json:"decided_before"` // the same wording was already weighed
	ChecksDropped []string `json:"checks_dropped"`
	Repeated      bool     `json:"repeated"`
}

func (w *work) upload(id string) (Upload, error) {
	u := Upload{ID: id}
	var receipt sql.NullString
	err := w.get("SELECT device, base, size, sha, received, receipt FROM uploads WHERE ws = ? AND id = ?", []any{w.ws, id},
		&u.Device, &u.Base, &u.Size, &u.SHA, &u.Received, &receipt)
	if errors.Is(err, sql.ErrNoRows) {
		return u, refuse(404, "unknown_upload", "The server does not know this upload. Announce it again.")
	}
	if err == nil && receipt.Valid {
		err = json.Unmarshal([]byte(receipt.String), &u.Receipt)
	}
	return u, err
}

// Announce starts an upload or finds the same one again. The id comes from the
// content, so a device that lost its answer lands on the work already done.
func (s *Store) Announce(ctx context.Context, ws string, u Upload) (Upload, error) {
	u.ID = uploadID(u.Device, u.Base, u.SHA)
	var out Upload
	err := s.tx(ctx, ws, func(w *work) error {
		found, err := w.upload(u.ID)
		var e *Error
		if err == nil {
			if found.Size != u.Size {
				return refuse(422, "size_mismatch", "The same checksum was announced with %d bytes before.", found.Size)
			}
			out = found
			return nil
		} else if !errors.As(err, &e) {
			return err
		}
		if _, err := w.revision(u.Base); err != nil {
			return err
		}
		var n int
		if err := w.get("SELECT count(*) FROM uploads WHERE ws = ?", []any{ws}, &n); err != nil {
			return err
		}
		if n >= maxUploads {
			return refuse(409, "workspace_full", "This practice copy holds no more uploads. Reset the sample data to go on.")
		}
		out = u
		return w.exec("INSERT INTO uploads (ws, id, device, base, size, sha) VALUES (?, ?, ?, ?, ?, ?)", ws, u.ID, u.Device, u.Base, u.Size, u.SHA)
	})
	return out, err
}

// Append stores one piece that arrived whole. A piece for another position is refused.
func (s *Store) Append(ctx context.Context, ws, id string, offset int, piece []byte) (Upload, error) {
	var out Upload
	err := s.tx(ctx, ws, func(w *work) error {
		u, err := w.upload(id)
		if err != nil {
			return err
		}
		switch {
		case u.Receipt != nil:
			return refuse(409, "already_merged", "This upload is complete and merged.").with("received", u.Size)
		case offset != u.Received:
			return refuse(409, "wrong_offset", "The server has %d bytes. Go on from there.", u.Received).with("received", u.Received)
		case offset+len(piece) > u.Size:
			return refuse(422, "too_long", "The piece runs past the announced %d bytes.", u.Size)
		}
		u.Received += len(piece)
		out = u
		return w.exec("UPDATE uploads SET data = CAST(data || ? AS BLOB), received = ? WHERE ws = ? AND id = ?", piece, u.Received, ws, id)
	})
	return out, err
}

// Commit checks the whole file and merges it. A second call returns the first receipt.
func (s *Store) Commit(ctx context.Context, ws, id string) (Receipt, error) {
	var out Receipt
	var bad *Error // kept outside, so that dropping the damaged file is still committed
	err := s.tx(ctx, ws, func(w *work) error {
		u, err := w.upload(id)
		if err != nil {
			return err
		}
		if u.Receipt != nil {
			out = *u.Receipt
			out.Repeated = true
			return nil
		}
		if u.Received < u.Size {
			return refuse(409, "incomplete", "%d of %d bytes have arrived. Nothing was merged.", u.Received, u.Size).with("received", u.Received)
		}
		var data []byte
		if err := w.get("SELECT data FROM uploads WHERE ws = ? AND id = ?", []any{ws, id}, &data); err != nil {
			return err
		}
		if Sum(string(data)) != u.SHA {
			bad = refuse(422, "damaged", "The file does not match its checksum. Send it again from the start.").with("received", 0)
			return w.exec("DELETE FROM uploads WHERE ws = ? AND id = ?", ws, id)
		}
		incoming, err := usfm.Parse(string(data))
		if err != nil {
			bad = refuse(422, "unreadable", "Nothing was merged. The file has a mistake at %s.", err)
			return w.exec("DELETE FROM uploads WHERE ws = ? AND id = ?", ws, id)
		}
		out, err = w.merge(u, incoming)
		if err != nil {
			return err
		}
		j, err := json.Marshal(out)
		if err != nil {
			return err
		}
		return w.exec("UPDATE uploads SET receipt = ?, data = x'' WHERE ws = ? AND id = ?", string(j), ws, id)
	})
	if err == nil && bad != nil {
		return out, bad
	}
	return out, err
}

func (w *work) merge(u Upload, incoming usfm.Book) (Receipt, error) {
	r := Receipt{Upload: u.ID, Device: u.Device, Base: u.Base, Taken: []string{}, Combined: []string{}, Same: []string{},
		KeptMissing: []string{}, Conflicts: []string{}, DecidedBefore: []string{}, ChecksDropped: []string{}}
	base, err := w.revision(u.Base)
	if err != nil {
		return r, err
	}
	n, server, err := w.current()
	if err != nil {
		return r, err
	}
	res := merge.Merge(base, server, incoming)
	for _, x := range res.Rows {
		switch x.Kind {
		case merge.Incoming:
			r.Taken = append(r.Taken, x.Label)
		case merge.Combined:
			r.Combined = append(r.Combined, x.Label)
		case merge.Same:
			r.Same = append(r.Same, x.Label)
		case merge.Conflict:
			var decided bool
			err := w.get("SELECT decision IS NOT NULL FROM conflicts WHERE ws = ? AND chapter = ? AND first = ? AND last = ? AND incoming = ?",
				[]any{w.ws, x.Chapter, x.From, x.To, x.Incoming}, &decided)
			if err != nil && !errors.Is(err, sql.ErrNoRows) {
				return r, err
			}
			if decided {
				r.DecidedBefore = append(r.DecidedBefore, x.Label)
				break
			}
			r.Conflicts = append(r.Conflicts, x.Label)
			if err := w.exec(`INSERT INTO conflicts (ws, chapter, first, last, reason, why, incoming, device)
				VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING`,
				w.ws, x.Chapter, x.From, x.To, x.Reason, x.Why, x.Incoming, u.Device); err != nil {
				return r, err
			}
		}
		if x.Missing {
			r.KeptMissing = append(r.KeptMissing, x.Label)
		}
	}
	checked, err := w.checked()
	if err != nil {
		return r, err
	}
	was := map[string]bool{}
	for _, v := range verses(server) {
		was[v.wording] = checked[v.wording]
	}
	now := map[string]bool{}
	for _, v := range verses(res.Book) {
		now[v.wording] = true
	}
	for _, v := range verses(server) {
		if was[v.wording] && !now[v.wording] {
			r.ChecksDropped = append(r.ChecksDropped, v.label)
		}
	}
	r.Before = n
	r.Revision, err = w.save(n, server, res.Book, "Merged the upload from "+u.Device)
	return r, err
}

type ConflictRow struct {
	ID       int64  `json:"id"`
	Chapter  int    `json:"chapter"`
	From     int    `json:"from"`
	To       int    `json:"to"`
	Label    string `json:"label"`
	Reason   string `json:"reason"`
	Why      string `json:"why"`
	Device   string `json:"device"`
	Server   string `json:"server"`
	Incoming string `json:"incoming"`
}

func (w *work) openConflicts(b usfm.Book) ([]ConflictRow, error) {
	rows, err := w.t.QueryContext(w.ctx, "SELECT id, chapter, first, last, reason, why, incoming, device FROM conflicts WHERE ws = ? AND decision IS NULL ORDER BY chapter, first, id", w.ws)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []ConflictRow{}
	for rows.Next() {
		var c ConflictRow
		if err := rows.Scan(&c.ID, &c.Chapter, &c.From, &c.To, &c.Reason, &c.Why, &c.Incoming, &c.Device); err != nil {
			return nil, err
		}
		c.Label = merge.Label(c.Chapter, c.From, c.To)
		c.Server = merge.Passage(b, c.Chapter, c.From, c.To)
		out = append(out, c)
	}
	return out, rows.Err()
}

// Decide settles one conflict. seen is the revision the person was looking at:
// when the passage has changed since, the decision is refused.
func (s *Store) Decide(ctx context.Context, ws string, id int64, take, text string, seen int) (int, error) {
	var out int
	err := s.tx(ctx, ws, func(w *work) error {
		var ch, from, to int
		var incoming string
		var decision sql.NullString
		err := w.get("SELECT chapter, first, last, incoming, decision FROM conflicts WHERE ws = ? AND id = ?", []any{ws, id}, &ch, &from, &to, &incoming, &decision)
		if errors.Is(err, sql.ErrNoRows) {
			return refuse(404, "unknown_conflict", "There is no such conflict.")
		} else if err != nil {
			return err
		}
		label := merge.Label(ch, from, to)
		if decision.Valid {
			return refuse(409, "already_decided", "%s is already decided.", label)
		}
		n, b, err := w.current()
		if err != nil {
			return err
		}
		old, err := w.revision(seen)
		if err != nil {
			return err
		}
		if merge.Passage(old, ch, from, to) != merge.Passage(b, ch, from, to) {
			return refuse(409, "stale", "%s changed after revision %d. Read it again, then decide.", label, seen).with("revision", n)
		}
		next := b
		switch take {
		case "server":
		case "incoming", "text":
			if take == "incoming" {
				text = incoming
			}
			if next, err = merge.Replace(b, ch, from, to, text); err != nil {
				return refuse(422, "bad_text", "Not saved: %s.", err)
			}
		default:
			return refuse(422, "bad_decision", `"take" must be server, incoming or text.`)
		}
		if out, err = w.save(n, b, next, "Decided "+label); err != nil {
			return err
		}
		return w.exec("UPDATE conflicts SET decision = ? WHERE id = ?", take, id)
	})
	return out, err
}

func fresh(seen, now int) error {
	if seen != now {
		return refuse(409, "stale", "The text is at revision %d now, you were reading %d. Look again first.", now, seen).with("revision", now)
	}
	return nil
}

func disputed(open []ConflictRow, v verse) bool {
	return slices.ContainsFunc(open, func(c ConflictRow) bool {
		return c.Chapter == v.chapter && c.From <= v.To && v.From <= c.To
	})
}

// Check records that a person compared these verses with the source text.
func (s *Store) Check(ctx context.Context, ws string, seen int, labels []string) error {
	return s.tx(ctx, ws, func(w *work) error {
		n, b, err := w.current()
		if err != nil {
			return err
		}
		if err := fresh(seen, n); err != nil {
			return err
		}
		open, err := w.openConflicts(b)
		if err != nil {
			return err
		}
		all := map[string]verse{}
		for _, v := range verses(b) {
			all[v.label] = v
		}
		for _, l := range labels {
			v, ok := all[l]
			switch {
			case !ok:
				return refuse(422, "unknown_verse", "Revision %d has no verse %s.", n, l)
			case disputed(open, v):
				return refuse(422, "undecided", "%s still has two wordings. Decide first, then check it.", l)
			case v.blank:
				return refuse(422, "blank", "%s has no words yet.", l)
			}
			if err := w.exec("INSERT OR IGNORE INTO checks VALUES (?, ?)", ws, v.wording); err != nil {
				return err
			}
		}
		return nil
	})
}

type Release struct {
	Number   int    `json:"number"`
	Revision int    `json:"revision"`
	SHA      string `json:"sha256"`
}

type Gate struct {
	Open      bool     `json:"open"`
	Undecided []string `json:"undecided"`
	Unchecked []string `json:"unchecked"`
	Gaps      []string `json:"gaps"`
}

func (w *work) gate(b usfm.Book) (Gate, map[string]bool, []ConflictRow, error) {
	g := Gate{Undecided: []string{}, Unchecked: []string{}, Gaps: []string{}}
	open, err := w.openConflicts(b)
	if err != nil {
		return g, nil, nil, err
	}
	checked, err := w.checked()
	if err != nil {
		return g, nil, nil, err
	}
	for _, c := range open {
		if !slices.Contains(g.Undecided, c.Label) {
			g.Undecided = append(g.Undecided, c.Label)
		}
	}
	ok := map[string]bool{}
	chapter, next := 0, 1
	for _, v := range verses(b) {
		if v.chapter != chapter {
			chapter, next = v.chapter, 1
		}
		if v.From > next {
			g.Gaps = append(g.Gaps, merge.Label(chapter, next, v.From-1))
		}
		next = v.To + 1
		if v.blank {
			g.Gaps = append(g.Gaps, v.label)
		}
		ok[v.label] = checked[v.wording]
		if !checked[v.wording] && !disputed(open, v) {
			g.Unchecked = append(g.Unchecked, v.label)
		}
	}
	g.Open = len(g.Undecided)+len(g.Unchecked)+len(g.Gaps) == 0
	return g, ok, open, nil
}

// Release freezes the current text for publishing. Asking twice for the same
// text gives the same release.
func (s *Store) Release(ctx context.Context, ws string, seen int) (r Release, created bool, err error) {
	err = s.tx(ctx, ws, func(w *work) error {
		n, b, err := w.current()
		if err != nil {
			return err
		}
		if err := fresh(seen, n); err != nil {
			return err
		}
		g, _, _, err := w.gate(b)
		if err != nil {
			return err
		}
		if !g.Open {
			var why []string
			for _, p := range []struct {
				list []string
				what string
			}{{g.Undecided, "undecided"}, {g.Unchecked, "not checked"}, {g.Gaps, "without text"}} {
				if len(p.list) > 0 {
					why = append(why, strings.Join(p.list, ", ")+" "+p.what)
				}
			}
			return refuse(422, "not_ready", "Not released: %s.", strings.Join(why, "; ")).with("gate", g)
		}
		text := b.String()
		r = Release{Revision: n, SHA: Sum(text)}
		err = w.get("SELECT n, revision FROM releases WHERE ws = ? AND sha = ?", []any{ws, r.SHA}, &r.Number, &r.Revision)
		if err == nil || !errors.Is(err, sql.ErrNoRows) {
			return err
		}
		if err := w.get("SELECT coalesce(max(n), 0) + 1 FROM releases WHERE ws = ?", []any{ws}, &r.Number); err != nil {
			return err
		}
		created = true
		return w.exec("INSERT INTO releases VALUES (?, ?, ?, ?, ?)", ws, r.Number, n, r.SHA, text)
	})
	return r, created, err
}

func (s *Store) ReleaseText(ctx context.Context, ws string, n int) (text string, err error) {
	err = s.tx(ctx, ws, func(w *work) error {
		err := w.get("SELECT usfm FROM releases WHERE ws = ? AND n = ?", []any{ws, n}, &text)
		if errors.Is(err, sql.ErrNoRows) {
			return refuse(404, "unknown_release", "There is no release %d.", n)
		}
		return err
	})
	return text, err
}

func (s *Store) RevisionText(ctx context.Context, ws string, n int) (text string, err error) {
	err = s.tx(ctx, ws, func(w *work) error {
		b, err := w.revision(n)
		text = b.String()
		return err
	})
	return text, err
}

func (s *Store) Reset(ctx context.Context, ws string) error {
	return s.tx(ctx, ws, func(w *work) error {
		if err := w.exec("DELETE FROM workspaces WHERE id = ?", ws); err != nil {
			return err
		}
		return w.seed(time.Now())
	})
}

type DeviceState struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	Story  string  `json:"story"`
	Base   int     `json:"base_revision"`
	Size   int     `json:"size"`
	SHA    string  `json:"sha256"`
	Text   string  `json:"text"`
	Upload *Upload `json:"upload"`
}

type VerseState struct {
	Label   string `json:"label"`
	Checked bool   `json:"checked"`
}

type DeskRow struct {
	Label     string            `json:"label"`
	Base      string            `json:"base"`
	Server    string            `json:"server"`
	Devices   map[string]string `json:"devices"`
	Verses    []VerseState      `json:"verses"`
	Conflicts []ConflictRow     `json:"conflicts"`
}

type Desk struct {
	Started  string        `json:"started"`
	Revision int           `json:"revision"`
	Note     string        `json:"note"`
	Devices  []DeviceState `json:"devices"`
	Rows     []DeskRow     `json:"rows"`
	Other    []ConflictRow `json:"other_conflicts"` // about titles and headings, not a verse
	Gate     Gate          `json:"gate"`
	Releases []Release     `json:"releases"`
	Lost     []string      `json:"lost_if_last_upload_wins"`
	Gone     []string      `json:"gone_if_last_upload_wins"`
	Collide  []string      `json:"devices_collide"`
}

// Desk is everything the screen shows, read in one transaction.
func (s *Store) Desk(ctx context.Context, ws string) (d Desk, err error) {
	err = s.tx(ctx, ws, func(w *work) error {
		if err := w.get("SELECT started FROM workspaces WHERE id = ?", []any{ws}, &d.Started); err != nil {
			return err
		}
		n, b, err := w.current()
		if err != nil {
			return err
		}
		d.Revision = n
		if err := w.get("SELECT note FROM revisions WHERE ws = ? AND n = ?", []any{ws, n}, &d.Note); err != nil {
			return err
		}
		base, err := w.revision(sample.FirstRevision)
		if err != nil {
			return err
		}
		books := []usfm.Book{base, b}
		for _, x := range sample.Devices {
			ds := DeviceState{ID: x.ID, Name: x.Name, Story: x.Story, Base: sample.FirstRevision, Size: len(x.Text), SHA: Sum(x.Text), Text: x.Text}
			u, err := w.upload(uploadID(x.ID, ds.Base, ds.SHA))
			var e *Error
			if err == nil {
				ds.Upload = &u
			} else if !errors.As(err, &e) {
				return err
			}
			d.Devices = append(d.Devices, ds)
			file, err := usfm.Parse(x.Text)
			if err != nil {
				return err
			}
			books = append(books, file)
		}
		d.Lost, d.Gone = merge.Overwritten(base, books[2], books[3])
		for _, x := range merge.Merge(base, books[2], books[3]).Rows {
			if x.Kind == merge.Conflict {
				d.Collide = append(d.Collide, x.Label)
			}
		}

		g, checked, open, err := w.gate(b)
		if err != nil {
			return err
		}
		d.Gate = g
		all := verses(b)
		for _, p := range merge.Align(books...) {
			row := DeskRow{Label: p.Label, Base: p.Texts[0], Server: p.Texts[1], Devices: map[string]string{}, Verses: []VerseState{}, Conflicts: []ConflictRow{}}
			for i, x := range sample.Devices {
				row.Devices[x.ID] = p.Texts[2+i]
			}
			for _, v := range all {
				if v.chapter == p.Chapter && p.From <= v.From && v.To <= p.To {
					row.Verses = append(row.Verses, VerseState{v.label, checked[v.label]})
				}
			}
			for _, c := range open {
				if c.Chapter == p.Chapter && p.From <= c.From && c.From <= p.To {
					row.Conflicts = append(row.Conflicts, c)
				}
			}
			d.Rows = append(d.Rows, row)
		}
		d.Other = []ConflictRow{}
		for _, c := range open {
			if c.From == 0 {
				d.Other = append(d.Other, c)
			}
		}
		rows, err := w.t.QueryContext(ctx, "SELECT n, revision, sha FROM releases WHERE ws = ? ORDER BY n DESC", ws)
		if err != nil {
			return err
		}
		defer rows.Close()
		for rows.Next() {
			var r Release
			if err := rows.Scan(&r.Number, &r.Revision, &r.SHA); err != nil {
				return err
			}
			d.Releases = append(d.Releases, r)
		}
		return rows.Err()
	})
	return d, err
}

func uploadID(device string, base int, sha string) string {
	return Sum(fmt.Sprintf("%s\n%d\n%s", device, base, sha))[:16]
}
