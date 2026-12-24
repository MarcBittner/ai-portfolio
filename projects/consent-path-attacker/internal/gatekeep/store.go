package gatekeep

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base32"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"slices"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

const tables = `
CREATE TABLE customers (id text PRIMARY KEY, api_key text UNIQUE NOT NULL);
CREATE TABLE webhook_secrets (customer text NOT NULL REFERENCES customers, secret text NOT NULL, retired_at timestamptz);
CREATE TABLE sessions (
	id text PRIMARY KEY, customer text NOT NULL, birth_date date, country text NOT NULL,
	enabled text[] NOT NULL DEFAULT '{}', age_check text NOT NULL DEFAULT 'none',
	version int NOT NULL DEFAULT 1, deleted_at timestamptz);
CREATE TABLE consents (
	id text PRIMARY KEY, session_id text NOT NULL REFERENCES sessions, feature text NOT NULL,
	status text NOT NULL DEFAULT 'pending');
CREATE INDEX ON consents (session_id);
CREATE TABLE codes (
	id text PRIMARY KEY, consent_id text NOT NULL REFERENCES consents, code text NOT NULL,
	used_at timestamptz, void boolean NOT NULL DEFAULT false, sent bigserial);
CREATE INDEX ON codes (consent_id);
CREATE TABLE page_tokens (token text PRIMARY KEY, kind text NOT NULL, session_id text NOT NULL, consent_id text NOT NULL);
CREATE TABLE age_results (session_id text PRIMARY KEY, result text NOT NULL);
CREATE TABLE messages (signature text PRIMARY KEY, session_id text NOT NULL);
CREATE TABLE events (seq bigserial PRIMARY KEY, session_id text NOT NULL, type text NOT NULL, data jsonb NOT NULL);
CREATE INDEX ON events (session_id, seq);
CREATE TABLE audit_log (id bigserial PRIMARY KEY, session_id text NOT NULL, action text NOT NULL, chain text NOT NULL);
CREATE INDEX ON audit_log (session_id, id);
INSERT INTO customers VALUES ('game-a', 'test-key-game-a'), ('game-b', 'test-key-game-b');
INSERT INTO webhook_secrets VALUES ('game-a', 'test-signing-game-a'), ('game-b', 'test-signing-game-b');
`

var schemaName = regexp.MustCompile(`^[a-z][a-z0-9_]{0,40}$`)

type Service struct {
	db    *pgxpool.Pool
	flags Flags
}

// Start makes the schema, fills it with the two test customers and returns the service.
func Start(ctx context.Context, databaseURL, schema string, flags Flags) (*Service, error) {
	if !schemaName.MatchString(schema) {
		return nil, fmt.Errorf("schema name %q", schema)
	}
	cfg, err := pgxpool.ParseConfig(databaseURL)
	if err != nil {
		return nil, err
	}
	cfg.MaxConns = 8
	cfg.ConnConfig.RuntimeParams["search_path"] = schema
	cfg.ConnConfig.RuntimeParams["application_name"] = "gatekeep_" + schema
	db, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(ctx, "CREATE SCHEMA "+schema); err != nil {
		db.Close()
		return nil, err
	}
	if _, err := db.Exec(ctx, tables); err != nil {
		db.Close()
		return nil, err
	}
	return &Service{db: db, flags: flags}, nil
}

func (s *Service) Close() { s.db.Close() }

type querier interface {
	QueryRow(context.Context, string, ...any) pgx.Row
}

type sessionRow struct {
	ID, Customer, Country, AgeCheck string
	Birth                           *time.Time
	Enabled                         []string
	Version                         int
	DeletedAt                       *time.Time
}

type consentRow struct{ ID, SessionID, Feature, Status string }

type codeRow struct {
	ID   string
	Used bool
}

type pageToken struct{ Kind, SessionID, ConsentID string }

type message struct {
	SessionID, Result, Signature string
	SignedAt                     time.Time
}

func readSession(ctx context.Context, q querier, id, lock string) (sessionRow, error) {
	var r sessionRow
	err := q.QueryRow(ctx, `SELECT id, customer, country, age_check, birth_date, enabled, version, deleted_at
		FROM sessions WHERE id = $1 `+lock, id).
		Scan(&r.ID, &r.Customer, &r.Country, &r.AgeCheck, &r.Birth, &r.Enabled, &r.Version, &r.DeletedAt)
	if errors.Is(err, pgx.ErrNoRows) {
		return r, refuse(404, "no_such_session")
	}
	return r, err
}

func readConsent(ctx context.Context, q querier, id, lock string) (consentRow, error) {
	var c consentRow
	err := q.QueryRow(ctx, `SELECT id, session_id, feature, status FROM consents WHERE id = $1 `+lock, id).
		Scan(&c.ID, &c.SessionID, &c.Feature, &c.Status)
	if errors.Is(err, pgx.ErrNoRows) {
		return c, refuse(404, "no_such_consent")
	}
	return c, err
}

func readCode(ctx context.Context, q querier, consentID, code, lock string) (codeRow, error) {
	var c codeRow
	err := q.QueryRow(ctx, `SELECT id, used_at IS NOT NULL FROM codes
		WHERE consent_id = $1 AND code = $2 AND NOT void `+lock, consentID, code).Scan(&c.ID, &c.Used)
	if errors.Is(err, pgx.ErrNoRows) {
		return c, refuse(403, "wrong_code")
	}
	return c, err
}

func recordedResult(ctx context.Context, q querier, sessionID string) (string, error) {
	var r string
	err := q.QueryRow(ctx, `SELECT result FROM age_results WHERE session_id = $1`, sessionID).Scan(&r)
	if errors.Is(err, pgx.ErrNoRows) {
		return "waiting", nil
	}
	return r, err
}

func messageSeen(ctx context.Context, q querier, m message) (seen bool, err error) {
	err = q.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM messages WHERE signature = $1)`, m.Signature).Scan(&seen)
	return
}

func (s *Service) markUsed(ctx context.Context, tx pgx.Tx, c consentRow, code codeRow) error {
	if _, err := tx.Exec(ctx, `UPDATE codes SET used_at = now() WHERE id = $1`, code.ID); err != nil {
		return err
	}
	return event(ctx, tx, c.SessionID, "code.accepted", kv{"consent_id": c.ID, "code_id": code.ID, "by": "parent"})
}

type kv map[string]any

type execer interface {
	Exec(context.Context, string, ...any) (tag, error)
}

func event(ctx context.Context, tx execer, sessionID, kind string, data kv) error {
	raw, err := json.Marshal(data)
	if err != nil {
		return err
	}
	_, err = tx.Exec(ctx, `INSERT INTO events (session_id, type, data) VALUES ($1, $2, $3::jsonb)`, sessionID, kind, string(raw))
	return err
}

// audit adds a row chained to the one before it for the same session.
func (s *Service) audit(ctx context.Context, tx pgx.Tx, sessionID, action string) error {
	var last string
	err := tx.QueryRow(ctx, `SELECT chain FROM audit_log WHERE session_id = $1 ORDER BY id DESC LIMIT 1`, sessionID).Scan(&last)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return err
	}
	sum := sha256.Sum256([]byte(last + "\n" + sessionID + "\n" + action))
	_, err = tx.Exec(ctx, `INSERT INTO audit_log (session_id, action, chain) VALUES ($1, $2, $3)`,
		sessionID, action, hex.EncodeToString(sum[:]))
	return err
}

func newID(prefix string) string {
	b := make([]byte, 10)
	_, _ = rand.Read(b)
	return prefix + strings.ToLower(base32.StdEncoding.EncodeToString(b))
}

var consentAge = map[string]int{"US": 13, "GB": 13, "DE": 16, "FR": 15}

func ageBand(birth time.Time, country string, now time.Time) string {
	years := now.Year() - birth.Year()
	if now.YearDay() < time.Date(now.Year(), birth.Month(), birth.Day(), 0, 0, 0, 0, time.UTC).YearDay() {
		years--
	}
	switch limit := consentAge[country]; {
	case years < limit:
		return "child"
	case years < 18:
		return "teen"
	}
	return "adult"
}

var features = []string{"avatar", "open_chat", "paid_items"}

func decidedBy(band, ageCheck, feature string) string {
	switch {
	case band == "adult" || ageCheck == "passed" || feature == "avatar":
		return "player"
	case band == "teen" && feature == "open_chat":
		return "player"
	case band == "child" && feature == "paid_items":
		return "not_allowed"
	}
	return "parent"
}

func (r sessionRow) band() string {
	if r.Birth == nil {
		return "child"
	}
	return ageBand(*r.Birth, r.Country, time.Now())
}

func (r sessionRow) view() kv {
	fs := kv{}
	for _, f := range features {
		fs[f] = kv{"decided_by": decidedBy(r.band(), r.AgeCheck, f), "enabled": slices.Contains(r.Enabled, f)}
	}
	return kv{"session_id": r.ID, "country": r.Country, "age_band": r.band(), "age_check": r.AgeCheck, "features": fs}
}

func (r sessionRow) tag() string {
	sum := sha256.Sum256(fmt.Appendf(nil, "%s.%d", r.ID, r.Version))
	return `"` + hex.EncodeToString(sum[:8]) + `"`
}
