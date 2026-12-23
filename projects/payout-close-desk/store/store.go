// Package store keeps the books in MySQL. Posting and closing take a row lock on the period.
package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"github.com/go-sql-driver/mysql"

	"payout-close-desk/recon"
)

var (
	ErrNotFound = errors.New("no such break")
	ErrPosted   = errors.New("this adjustment is already posted")
	ErrClosed   = errors.New("November is closed, so nothing else can be posted to it")
	ErrNotReady = errors.New("the checklist is not complete")
)

type Store struct{ db *sql.DB }

func Open(dsn string) (*Store, error) {
	db, err := sql.Open("mysql", dsn)
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(5)
	return &Store{db}, nil
}

func (s *Store) Ping(ctx context.Context) error { return s.db.PingContext(ctx) }
func (s *Store) Close() error                   { return s.db.Close() }

var schema = []string{
	`CREATE TABLE IF NOT EXISTS periods (month CHAR(7) PRIMARY KEY, closed_at DATETIME NULL)`,
	`CREATE TABLE IF NOT EXISTS installments (ref VARCHAR(32) PRIMARY KEY, charged_on DATE NOT NULL, amount BIGINT NOT NULL, refunded BOOLEAN NOT NULL)`,
	`CREATE TABLE IF NOT EXISTS payouts (id VARCHAR(16) PRIMARY KEY, paid_on DATE NOT NULL, net BIGINT NOT NULL, bank BIGINT NOT NULL)`,
	`CREATE TABLE IF NOT EXISTS settlement_lines (id BIGINT PRIMARY KEY, payout_id VARCHAR(16) NOT NULL, ref VARCHAR(32) NOT NULL, kind VARCHAR(8) NOT NULL, gross BIGINT NOT NULL, fee BIGINT NOT NULL, processed_on DATE NOT NULL, FOREIGN KEY (payout_id) REFERENCES payouts(id))`,
	`CREATE TABLE IF NOT EXISTS journal_entries (id BIGINT AUTO_INCREMENT PRIMARY KEY, source_key VARCHAR(80) NOT NULL UNIQUE, entry_date DATE NOT NULL, memo VARCHAR(200) NOT NULL, adjustment BOOLEAN NOT NULL)`,
	`CREATE TABLE IF NOT EXISTS journal_lines (id BIGINT AUTO_INCREMENT PRIMARY KEY, entry_id BIGINT NOT NULL, account VARCHAR(40) NOT NULL, debit BIGINT NOT NULL, credit BIGINT NOT NULL, FOREIGN KEY (entry_id) REFERENCES journal_entries(id), CHECK (debit >= 0 AND credit >= 0 AND (debit = 0 OR credit = 0)))`,
	`CREATE TABLE IF NOT EXISTS audit (id BIGINT AUTO_INCREMENT PRIMARY KEY, at DATETIME NOT NULL, action VARCHAR(200) NOT NULL)`,
}

func (s *Store) tx(ctx context.Context, fn func(*sql.Tx) error) error {
	tx, err := s.db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if err := fn(tx); err != nil {
		return err
	}
	return tx.Commit()
}

func insertEntry(ctx context.Context, tx *sql.Tx, key, date, memo string, adjustment bool, lines []recon.Entry) error {
	res, err := tx.ExecContext(ctx, `INSERT INTO journal_entries (source_key, entry_date, memo, adjustment) VALUES (?,?,?,?)`, key, date, memo, adjustment)
	if err != nil {
		var me *mysql.MySQLError
		if errors.As(err, &me) && me.Number == 1062 {
			return ErrPosted
		}
		return err
	}
	id, err := res.LastInsertId()
	if err != nil {
		return err
	}
	for _, l := range lines {
		if _, err := tx.ExecContext(ctx, `INSERT INTO journal_lines (entry_id, account, debit, credit) VALUES (?,?,?,?)`, id, l.Account, l.Debit, l.Credit); err != nil {
			return err
		}
	}
	return nil
}

func pair(dr, cr string, n int64) []recon.Entry {
	return []recon.Entry{{Account: dr, Debit: n}, {Account: cr, Credit: n}}
}

// Reset creates the tables and loads the sample month.
func (s *Store) Reset(ctx context.Context) error {
	for _, q := range schema {
		if _, err := s.db.ExecContext(ctx, q); err != nil {
			return err
		}
	}
	books, lines, payouts := recon.Sample()
	return s.tx(ctx, func(tx *sql.Tx) error {
		for _, t := range []string{"journal_lines", "journal_entries", "settlement_lines", "payouts", "installments", "audit", "periods"} {
			if _, err := tx.ExecContext(ctx, "DELETE FROM "+t); err != nil {
				return err
			}
		}
		if _, err := tx.ExecContext(ctx, `INSERT INTO periods (month) VALUES (?)`, recon.Month); err != nil {
			return err
		}
		var sales int64
		for _, i := range books {
			sales += i.Amount
		}
		if err := insertEntry(ctx, tx, "sales", recon.Month+"-01", "Installments due in November", false, pair(recon.Receivable, recon.Sales, sales)); err != nil {
			return err
		}
		for _, i := range books {
			if _, err := tx.ExecContext(ctx, `INSERT INTO installments VALUES (?,?,?,?)`, i.Ref, i.ChargedOn, i.Amount, i.Refunded); err != nil {
				return err
			}
			fee := recon.Fee(i.Amount)
			e := []recon.Entry{{Account: recon.Clearing, Debit: i.Amount - fee}, {Account: recon.Fees, Debit: fee}, {Account: recon.Receivable, Credit: i.Amount}}
			if err := insertEntry(ctx, tx, "charge:"+i.Ref, i.ChargedOn, "Charge "+i.Ref, false, e); err != nil {
				return err
			}
			if i.Refunded {
				if err := insertEntry(ctx, tx, "refund:"+i.Ref, i.ChargedOn, "Refund "+i.Ref, false, pair(recon.Refunds, recon.Clearing, i.Amount)); err != nil {
					return err
				}
			}
		}
		for _, p := range payouts {
			if _, err := tx.ExecContext(ctx, `INSERT INTO payouts VALUES (?,?,?,?)`, p.ID, p.PaidOn, p.Net, p.Bank); err != nil {
				return err
			}
			if err := insertEntry(ctx, tx, "deposit:"+p.ID, p.PaidOn, "Bank deposit for payout "+p.ID, false, pair(recon.Cash, recon.Clearing, p.Bank)); err != nil {
				return err
			}
		}
		for _, l := range lines {
			if _, err := tx.ExecContext(ctx, `INSERT INTO settlement_lines VALUES (?,?,?,?,?,?,?)`, l.ID, l.PayoutID, l.Ref, l.Kind, l.Gross, l.Fee, l.ProcessedOn); err != nil {
				return err
			}
		}
		return nil
	})
}

type BreakView struct {
	recon.Break
	Posted bool `json:"posted"`
}

type PayoutView struct {
	recon.Payout
	Lines  int `json:"lines"`
	Breaks int `json:"breaks"`
}

type Balance struct {
	Account string `json:"account"`
	Debit   int64  `json:"debit"`
	Credit  int64  `json:"credit"`
}

type JournalEntry struct {
	ID         int64         `json:"id"`
	Date       string        `json:"date"`
	Memo       string        `json:"memo"`
	Adjustment bool          `json:"adjustment"`
	Lines      []recon.Entry `json:"lines"`
}

type Check struct {
	Label  string `json:"label"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

type State struct {
	Month        string            `json:"month"`
	Closed       bool              `json:"closed"`
	Clearing     int64             `json:"clearing"`
	InTransit    int64             `json:"inTransit"`
	Matched      int               `json:"matched"`
	Open         int               `json:"open"`
	Breaks       []BreakView       `json:"breaks"`
	Waiting      []recon.InTransit `json:"waiting"`
	Payouts      []PayoutView      `json:"payouts"`
	TrialBalance []Balance         `json:"trialBalance"`
	Journal      []JournalEntry    `json:"journal"`
	Checklist    []Check           `json:"checklist"`
	Audit        []string          `json:"audit"`
}

func each(ctx context.Context, tx *sql.Tx, q string, scan func(*sql.Rows) error) error {
	rows, err := tx.QueryContext(ctx, q)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		if err := scan(rows); err != nil {
			return err
		}
	}
	return rows.Err()
}

func load(ctx context.Context, tx *sql.Tx) (*State, error) {
	st := &State{Month: recon.Month, Breaks: []BreakView{}, Waiting: []recon.InTransit{}, Journal: []JournalEntry{}, Audit: []string{}}
	var books []recon.Installment
	var lines []recon.Line
	var payouts []recon.Payout
	var closed sql.NullString
	if err := tx.QueryRowContext(ctx, `SELECT closed_at FROM periods WHERE month=?`, recon.Month).Scan(&closed); err != nil {
		return nil, err
	}
	st.Closed = closed.Valid
	posted := map[string]bool{}
	entryAt := map[int64]int{}
	steps := []struct {
		q    string
		scan func(*sql.Rows) error
	}{
		{`SELECT ref, charged_on, amount, refunded FROM installments ORDER BY charged_on, ref`, func(r *sql.Rows) error {
			var i recon.Installment
			err := r.Scan(&i.Ref, &i.ChargedOn, &i.Amount, &i.Refunded)
			books = append(books, i)
			return err
		}},
		{`SELECT id, payout_id, ref, kind, gross, fee, processed_on FROM settlement_lines ORDER BY id`, func(r *sql.Rows) error {
			var l recon.Line
			err := r.Scan(&l.ID, &l.PayoutID, &l.Ref, &l.Kind, &l.Gross, &l.Fee, &l.ProcessedOn)
			lines = append(lines, l)
			return err
		}},
		{`SELECT id, paid_on, net, bank FROM payouts ORDER BY paid_on`, func(r *sql.Rows) error {
			var p recon.Payout
			err := r.Scan(&p.ID, &p.PaidOn, &p.Net, &p.Bank)
			payouts = append(payouts, p)
			return err
		}},
		{`SELECT account, SUM(debit), SUM(credit) FROM journal_lines GROUP BY account ORDER BY account`, func(r *sql.Rows) error {
			var b Balance
			err := r.Scan(&b.Account, &b.Debit, &b.Credit)
			st.TrialBalance = append(st.TrialBalance, b)
			return err
		}},
		{`SELECT id, entry_date, memo, adjustment, source_key FROM journal_entries ORDER BY adjustment DESC, id DESC`, func(r *sql.Rows) error {
			var e JournalEntry
			var key string
			err := r.Scan(&e.ID, &e.Date, &e.Memo, &e.Adjustment, &key)
			posted[key] = true
			entryAt[e.ID] = len(st.Journal)
			st.Journal = append(st.Journal, e)
			return err
		}},
		{`SELECT entry_id, account, debit, credit FROM journal_lines ORDER BY id`, func(r *sql.Rows) error {
			var id int64
			var l recon.Entry
			if err := r.Scan(&id, &l.Account, &l.Debit, &l.Credit); err != nil {
				return err
			}
			e := &st.Journal[entryAt[id]]
			e.Lines = append(e.Lines, l)
			return nil
		}},
		{`SELECT CONCAT(at, ' UTC  ', action) FROM audit ORDER BY id DESC`, func(r *sql.Rows) error {
			var a string
			err := r.Scan(&a)
			st.Audit = append(st.Audit, a)
			return err
		}},
	}
	for _, step := range steps {
		if err := each(ctx, tx, step.q, step.scan); err != nil {
			return nil, err
		}
	}

	res := recon.Match(books, lines, payouts, recon.Cutoff)
	st.Matched, st.InTransit = res.Matched, res.InTransitTotal()
	st.Waiting = append(st.Waiting, res.InTransit...)
	perPayout := map[string]int{}
	for _, b := range res.Breaks {
		v := BreakView{b, posted[b.ID]}
		if !v.Posted {
			st.Open++
			perPayout[b.Payout]++
		}
		st.Breaks = append(st.Breaks, v)
	}
	for _, p := range payouts {
		n := 0
		for _, l := range lines {
			if l.PayoutID == p.ID {
				n++
			}
		}
		st.Payouts = append(st.Payouts, PayoutView{p, n, perPayout[p.ID]})
	}
	var dr, cr int64
	for _, b := range st.TrialBalance {
		dr, cr = dr+b.Debit, cr+b.Credit
		if b.Account == recon.Clearing {
			st.Clearing = b.Debit - b.Credit
		}
	}
	st.Checklist = []Check{
		{"Every reconciliation break has its adjustment posted", st.Open == 0, fmt.Sprintf("%d open", st.Open)},
		{"Trial balance: debits equal credits", dr == cr, fmt.Sprintf("difference %d cents", dr-cr)},
		{"Processor clearing holds only charges still in transit", st.Clearing == st.InTransit, fmt.Sprintf("%d cents unexplained", st.Clearing-st.InTransit)},
	}
	return st, nil
}

func (s *Store) State(ctx context.Context) (st *State, err error) {
	err = s.tx(ctx, func(tx *sql.Tx) error {
		st, err = load(ctx, tx)
		return err
	})
	return st, err
}

func lockOpenPeriod(ctx context.Context, tx *sql.Tx) error {
	var closed sql.NullString
	if err := tx.QueryRowContext(ctx, `SELECT closed_at FROM periods WHERE month=? FOR UPDATE`, recon.Month).Scan(&closed); err != nil {
		return err
	}
	if closed.Valid {
		return ErrClosed
	}
	return nil
}

func record(ctx context.Context, tx *sql.Tx, action string) error {
	_, err := tx.ExecContext(ctx, `INSERT INTO audit (at, action) VALUES (UTC_TIMESTAMP(), ?)`, action)
	return err
}

// Post books the adjustment for one break. The unique source_key makes a second post fail.
func (s *Store) Post(ctx context.Context, id string) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		if err := lockOpenPeriod(ctx, tx); err != nil {
			return err
		}
		st, err := load(ctx, tx)
		if err != nil {
			return err
		}
		for _, b := range st.Breaks {
			if b.ID != id {
				continue
			}
			subject := b.Ref
			if subject == "" {
				subject = b.Payout
			}
			memo := "Adjustment: " + strings.ReplaceAll(b.Kind, "_", " ") + " " + subject
			if err := insertEntry(ctx, tx, b.ID, recon.Month+"-30", memo, true, b.Entry); err != nil {
				return err
			}
			return record(ctx, tx, "Posted "+memo)
		}
		return ErrNotFound
	})
}

func (s *Store) ClosePeriod(ctx context.Context) error {
	return s.tx(ctx, func(tx *sql.Tx) error {
		if err := lockOpenPeriod(ctx, tx); err != nil {
			return err
		}
		st, err := load(ctx, tx)
		if err != nil {
			return err
		}
		for _, c := range st.Checklist {
			if !c.OK {
				return fmt.Errorf("%w: %s (%s)", ErrNotReady, c.Label, c.Detail)
			}
		}
		if _, err := tx.ExecContext(ctx, `UPDATE periods SET closed_at=UTC_TIMESTAMP() WHERE month=?`, recon.Month); err != nil {
			return err
		}
		return record(ctx, tx, "Closed "+recon.Month)
	})
}
