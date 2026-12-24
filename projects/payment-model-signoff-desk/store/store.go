// Package store keeps plans in PostgreSQL. Each write locks its plan row first, so two people
// who save, sign or send at the same moment are handled one after the other.
package store

import (
	"context"
	_ "embed"
	"errors"
	"fmt"
	"maps"
	"slices"
	"strings"
	"time"
	"unicode"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"signoffdesk/plan"
)

//go:embed schema.sql
var schema string

const (
	MaxRooms        = 200
	MaxPlansPerRoom = 6
	MaxName         = 80
	maxEvents       = 500
)

// Refusal is an outcome the person can act on, not a fault.
type Refusal struct{ Reasons []string }

func (r Refusal) Error() string { return strings.Join(r.Reasons, " ") }

func refuse(reasons ...string) error { return Refusal{reasons} }

var ErrNoPlan = errors.New("no such plan")

// Conflict reports that somebody saved this answer after the caller read it.
type Conflict struct {
	Question plan.Question
	Yours    string
	Theirs   Answer
}

func (c Conflict) Error() string { return "the answer changed in the meantime" }

type Answer struct {
	Value     string
	Revision  int
	ChangedBy string
	ChangedAt time.Time
}

type SignOff struct {
	Section  string     `json:"section"`
	Revision int        `json:"revision"`
	By       string     `json:"by"`
	At       time.Time  `json:"at"`
	Basis    plan.Basis `json:"-"`
}

type Event struct {
	Revision      int
	Kind, Subject string
	Was, Now, By  string
	Withdrew      []string
	At            time.Time
}

type Package struct {
	Number, Revision int
	By               string
	At               time.Time
	Answers          plan.Answers
	SignOffs         []SignOff
}

type Plan struct {
	ID          int64
	Name, About string
	Revision    int
	Answers     map[string]Answer
	SignOffs    map[string]SignOff
	Events      []Event
	Packages    []Package
}

func (p *Plan) Values() plan.Answers {
	a := plan.Answers{}
	for k, v := range p.Answers {
		a[k] = v.Value
	}
	return a
}

func (p *Plan) Bases() map[string]plan.Basis {
	m := map[string]plan.Basis{}
	for k, s := range p.SignOffs {
		m[k] = s.Basis
	}
	return m
}

type Store struct{ db *pgxpool.Pool }

func Open(ctx context.Context, url string) (*Store, error) {
	cfg, err := pgxpool.ParseConfig(url)
	if err != nil {
		return nil, err
	}
	cfg.MaxConns = 8
	db, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return nil, err
	}
	s := &Store{db}
	err = s.tx(ctx, func(tx pgx.Tx) error {
		// "create if not exists" is not safe for two starts at once.
		if _, err := tx.Exec(ctx, `select pg_advisory_xact_lock(177)`); err != nil {
			return err
		}
		_, err := tx.Exec(ctx, schema)
		return err
	})
	if err != nil {
		db.Close()
		return nil, err
	}
	return s, nil
}

func (s *Store) Close() { s.db.Close() }

func (s *Store) Ping(ctx context.Context) error { return s.db.Ping(ctx) }

func (s *Store) tx(ctx context.Context, f func(pgx.Tx) error) error {
	return pgx.BeginFunc(ctx, s.db, f)
}

// Enter opens a room, filling it with the sample plans the first time it is seen.
func (s *Store) Enter(ctx context.Context, room string) error {
	tag, err := s.db.Exec(ctx, `update rooms set last_seen = now() where id = $1`, room)
	if err != nil || tag.RowsAffected() == 1 {
		return err
	}
	return s.tx(ctx, func(tx pgx.Tx) error {
		// One new room at a time: the count below and two first requests of one room both depend on it.
		if _, err := tx.Exec(ctx, `select pg_advisory_xact_lock(178)`); err != nil {
			return err
		}
		tag, err := tx.Exec(ctx, `insert into rooms (id) values ($1) on conflict do nothing`, room)
		if err != nil || tag.RowsAffected() == 0 {
			return err
		}
		if _, err := tx.Exec(ctx, `delete from rooms where id in (select id from rooms where id <> $1 order by last_seen desc offset $2)`, room, MaxRooms-1); err != nil {
			return err
		}
		return seed(ctx, tx, room)
	})
}

func (s *Store) Reset(ctx context.Context, room string) error {
	return s.tx(ctx, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, `select 1 from rooms where id = $1 for update`, room); err != nil {
			return err
		}
		if _, err := tx.Exec(ctx, `delete from plans where room = $1`, room); err != nil {
			return err
		}
		return seed(ctx, tx, room)
	})
}

func (s *Store) List(ctx context.Context, room string) ([]*Plan, error) {
	rows, err := s.db.Query(ctx, `select id from plans where room = $1 order by id`, room)
	if err != nil {
		return nil, err
	}
	ids, err := pgx.CollectRows(rows, pgx.RowTo[int64])
	if err != nil {
		return nil, err
	}
	out := []*Plan{}
	for _, id := range ids {
		p, err := s.Get(ctx, room, id)
		if errors.Is(err, ErrNoPlan) {
			continue
		}
		if err != nil {
			return nil, err
		}
		out = append(out, p)
	}
	return out, nil
}

func (s *Store) Get(ctx context.Context, room string, id int64) (*Plan, error) {
	var p *Plan
	err := pgx.BeginTxFunc(ctx, s.db, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly}, func(tx pgx.Tx) (err error) {
		p, err = load(ctx, tx, room, id, "")
		return err
	})
	return p, err
}

func load(ctx context.Context, tx pgx.Tx, room string, id int64, lock string) (*Plan, error) {
	p := &Plan{ID: id, Answers: map[string]Answer{}, SignOffs: map[string]SignOff{}}
	err := tx.QueryRow(ctx, `select name, about, revision from plans where id = $1 and room = $2 `+lock, id, room).Scan(&p.Name, &p.About, &p.Revision)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, ErrNoPlan
	}
	if err != nil {
		return nil, err
	}
	var q string
	var a Answer
	rows, _ := tx.Query(ctx, `select question, value, revision, changed_by, changed_at from answers where plan = $1`, id)
	if _, err := pgx.ForEachRow(rows, []any{&q, &a.Value, &a.Revision, &a.ChangedBy, &a.ChangedAt}, func() error { p.Answers[q] = a; return nil }); err != nil {
		return nil, err
	}
	rows, _ = tx.Query(ctx, `select section, revision, signed_by, signed_at, basis from signoffs where plan = $1`, id)
	signs, err := pgx.CollectRows(rows, func(r pgx.CollectableRow) (g SignOff, err error) {
		return g, r.Scan(&g.Section, &g.Revision, &g.By, &g.At, &g.Basis)
	})
	if err != nil {
		return nil, err
	}
	for _, g := range signs {
		p.SignOffs[g.Section] = g
	}
	rows, _ = tx.Query(ctx, `select revision, kind, subject, was, now, by_role, withdrew, at from events where plan = $1 order by revision desc limit $2`, id, maxEvents)
	p.Events, err = pgx.CollectRows(rows, func(r pgx.CollectableRow) (e Event, err error) {
		return e, r.Scan(&e.Revision, &e.Kind, &e.Subject, &e.Was, &e.Now, &e.By, &e.Withdrew, &e.At)
	})
	if err != nil {
		return nil, err
	}
	rows, _ = tx.Query(ctx, `select number, revision, sent_by, sent_at, answers, signoffs from packages where plan = $1 order by number desc`, id)
	p.Packages, err = pgx.CollectRows(rows, func(r pgx.CollectableRow) (k Package, err error) {
		return k, r.Scan(&k.Number, &k.Revision, &k.By, &k.At, &k.Answers, &k.SignOffs)
	})
	return p, err
}

// write runs f on the locked plan and returns the plan as it stands afterwards.
func (s *Store) write(ctx context.Context, room string, id int64, f func(pgx.Tx, *Plan) error) (*Plan, error) {
	var out *Plan
	err := s.tx(ctx, func(tx pgx.Tx) error {
		p, err := load(ctx, tx, room, id, "for update")
		if err != nil {
			return err
		}
		if err := f(tx, p); err != nil {
			return err
		}
		out, err = load(ctx, tx, room, id, "")
		return err
	})
	return out, err
}

func addEvent(ctx context.Context, tx pgx.Tx, planID int64, e Event) (int, error) {
	var rev int
	if err := tx.QueryRow(ctx, `update plans set revision = revision + 1 where id = $1 returning revision`, planID).Scan(&rev); err != nil {
		return 0, err
	}
	if e.Withdrew == nil {
		e.Withdrew = []string{}
	}
	_, err := tx.Exec(ctx, `insert into events (plan, revision, kind, subject, was, now, by_role, withdrew) values ($1, $2, $3, $4, $5, $6, $7, $8)`,
		planID, rev, e.Kind, e.Subject, e.Was, e.Now, e.By, e.Withdrew)
	return rev, err
}

// Save stores one answer. seen is the revision of the answer the caller had on screen, 0 for a
// blank that was never filled in. value must be normalized.
func (s *Store) Save(ctx context.Context, room string, id int64, q plan.Question, value string, seen int, by string) (*Plan, error) {
	return s.write(ctx, room, id, func(tx pgx.Tx, p *Plan) error {
		cur := p.Answers[q.ID]
		if cur.Value == value {
			return nil
		}
		if cur.Revision != seen {
			return Conflict{q, value, cur}
		}
		_, err := save(ctx, tx, p, q.ID, value, by)
		return err
	})
}

func save(ctx context.Context, tx pgx.Tx, p *Plan, question, value, by string) (int, error) {
	before := p.Values()
	after := before.Clone()
	after[question] = value
	var withdrew []string
	for _, sec := range plan.Sections {
		if g, ok := p.SignOffs[sec.ID]; ok && plan.Assess(before, sec.ID, g.Basis).Status == plan.Holds && plan.Assess(after, sec.ID, g.Basis).Status != plan.Holds {
			withdrew = append(withdrew, sec.ID)
		}
	}
	rev, err := addEvent(ctx, tx, p.ID, Event{Kind: "ANSWER", Subject: question, Was: before[question], Now: value, By: by, Withdrew: withdrew})
	if err != nil {
		return 0, err
	}
	_, err = tx.Exec(ctx, `insert into answers (plan, question, value, revision, changed_by) values ($1, $2, $3, $4, $5)
		on conflict (plan, question) do update set value = excluded.value, revision = excluded.revision, changed_by = excluded.changed_by, changed_at = now()`,
		p.ID, question, value, rev, by)
	return rev, err
}

// SignOff records that a lead stands behind a section. seen is the plan revision on the lead's screen:
// a signature for something the lead has not read is refused.
func (s *Store) SignOff(ctx context.Context, room string, id int64, sec plan.Section, seen int, by string) (*Plan, error) {
	return s.write(ctx, room, id, func(tx pgx.Tx, p *Plan) error {
		return sign(ctx, tx, p, sec, seen, by)
	})
}

func sign(ctx context.Context, tx pgx.Tx, p *Plan, sec plan.Section, seen int, by string) error {
	a := p.Values()
	basis := plan.BasisOf(a, sec.ID)
	var unread []string
	for _, id := range slices.Sorted(maps.Keys(basis)) {
		if x := p.Answers[id]; x.Revision > seen {
			q, _ := plan.FindQuestion(id)
			unread = append(unread, fmt.Sprintf("%s was set to %s by the %s after you opened this page.", q.Label, plan.Display(q, x.Value), x.ChangedBy))
		}
	}
	if len(unread) > 0 {
		return refuse(unread...)
	}
	var signed plan.Basis
	if g, ok := p.SignOffs[sec.ID]; ok {
		signed = g.Basis
	}
	st := plan.Assess(a, sec.ID, signed)
	if !st.CanSign {
		return refuse(st.Blockers...)
	}
	if st.Status == plan.Holds {
		return nil
	}
	rev, err := addEvent(ctx, tx, p.ID, Event{Kind: "SIGN_OFF", Subject: sec.ID, By: by})
	if err != nil {
		return err
	}
	_, err = tx.Exec(ctx, `insert into signoffs (plan, section, revision, signed_by, basis) values ($1, $2, $3, $4, $5)
		on conflict (plan, section) do update set revision = excluded.revision, signed_by = excluded.signed_by, signed_at = now(), basis = excluded.basis`,
		p.ID, sec.ID, rev, by, basis)
	return err
}

// Send freezes the plan as a numbered clearance package, if all six sign-offs hold right now.
func (s *Store) Send(ctx context.Context, room string, id int64, seen int, by string) (*Plan, error) {
	return s.write(ctx, room, id, func(tx pgx.Tx, p *Plan) error {
		a := p.Values()
		var why []string
		signs := []SignOff{}
		for _, sec := range plan.Sections {
			g, ok := p.SignOffs[sec.ID]
			switch plan.Assess(a, sec.ID, p.Bases()[sec.ID]).Status {
			case plan.Holds:
				signs = append(signs, g)
			case plan.Confirm:
				why = append(why, sec.Name+": answers moved after the sign-off. The "+sec.Lead+" has to confirm again.")
			case plan.Fix:
				why = append(why, sec.Name+": a check fails or an answer is missing.")
			default:
				if !ok {
					why = append(why, sec.Name+": nobody has signed it off.")
				}
			}
		}
		if len(why) > 0 {
			return refuse(why...)
		}
		if len(p.Packages) > 0 && maps.Equal(filled(p.Packages[0].Answers), filled(a)) {
			return refuse(fmt.Sprintf("Package %d already holds exactly these answers.", p.Packages[0].Number))
		}
		for _, x := range p.Answers {
			if x.Revision > seen {
				return refuse("An answer changed after you opened this page. Read the plan again before you send it.")
			}
		}
		n := len(p.Packages) + 1
		rev, err := addEvent(ctx, tx, p.ID, Event{Kind: "PACKAGE", Subject: fmt.Sprint(n), By: by})
		if err != nil {
			return err
		}
		_, err = tx.Exec(ctx, `insert into packages (plan, number, revision, sent_by, answers, signoffs) values ($1, $2, $3, $4, $5, $6)`, p.ID, n, rev, by, a, signs)
		return err
	})
}

func filled(a plan.Answers) map[string]string {
	m := map[string]string{}
	for k, v := range a {
		if v != "" {
			m[k] = v
		}
	}
	return m
}

// Create starts a blank plan.
func (s *Store) Create(ctx context.Context, room, name string) (*Plan, error) {
	name = strings.Join(strings.FieldsFunc(name, func(r rune) bool { return unicode.IsSpace(r) || unicode.IsControl(r) }), " ")
	if name == "" || len([]rune(name)) > MaxName {
		return nil, refuse(fmt.Sprintf("Give the plan a name of 1 to %d characters.", MaxName))
	}
	var id int64
	err := s.tx(ctx, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, `select 1 from rooms where id = $1 for update`, room); err != nil {
			return err
		}
		var n int
		if err := tx.QueryRow(ctx, `select count(*) from plans where room = $1`, room).Scan(&n); err != nil {
			return err
		}
		if n >= MaxPlansPerRoom {
			return refuse(fmt.Sprintf("This demo keeps %d plans at a time. Reset the sample data to start over.", MaxPlansPerRoom))
		}
		return tx.QueryRow(ctx, `insert into plans (room, name, about) values ($1, $2, 'Started blank.') returning id`, room, name).Scan(&id)
	})
	if err != nil {
		return nil, err
	}
	return s.Get(ctx, room, id)
}
