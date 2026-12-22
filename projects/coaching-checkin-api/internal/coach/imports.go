package coach

import (
	"context"
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"strconv"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
)

const maxImportRows = 2000

var ranges = map[string][2]float64{
	"glucose":    {40, 500},
	"heart_rate": {30, 220},
	"weight_kg":  {25, 350},
}

type Reading struct {
	MemberID int
	Kind     string
	TakenAt  time.Time
	Value    float64
}

type Rejected struct {
	Line   int    `json:"line"`
	Reason string `json:"reason"`
}

type ImportResult struct {
	Loaded     int        `json:"loaded"`
	Duplicates int        `json:"duplicates"`
	Rejected   []Rejected `json:"rejected"`
}

var errBadFile = errors.New("the file needs the header member_id,kind,taken_at,value")

// ParseReadings reads a device export, keeping good rows and giving a reason for each bad one.
func ParseReadings(r io.Reader, members int, now time.Time) ([]Reading, []Rejected, error) {
	c := csv.NewReader(r)
	c.FieldsPerRecord = -1
	c.TrimLeadingSpace = true
	head, err := c.Read()
	if err != nil || strings.Join(head, ",") != "member_id,kind,taken_at,value" {
		return nil, nil, errBadFile
	}
	var good []Reading
	bad := []Rejected{}
	for line := 2; ; line++ {
		rec, err := c.Read()
		if err == io.EOF {
			return good, bad, nil
		}
		if err != nil {
			return nil, nil, fmt.Errorf("line %d is not valid CSV", line)
		}
		if line-1 > maxImportRows {
			return nil, nil, fmt.Errorf("more than %d rows; split the file", maxImportRows)
		}
		row, reason := parseRow(rec, members, now)
		if reason != "" {
			bad = append(bad, Rejected{line, reason})
			continue
		}
		good = append(good, row)
	}
}

func parseRow(rec []string, members int, now time.Time) (Reading, string) {
	var row Reading
	if len(rec) != 4 {
		return row, "expected 4 columns"
	}
	id, err := strconv.Atoi(rec[0])
	if err != nil || id < 1 || id > members {
		return row, "unknown member " + strconv.Quote(rec[0])
	}
	limit, ok := ranges[rec[1]]
	if !ok {
		return row, "unknown reading kind " + strconv.Quote(rec[1])
	}
	at, err := time.Parse(time.RFC3339, rec[2])
	if err != nil {
		return row, "time must look like 2026-01-31T07:00:00Z"
	}
	if at.After(now.Add(5 * time.Minute)) {
		return row, "time is in the future"
	}
	v, err := strconv.ParseFloat(rec[3], 64)
	if err != nil || !(v >= limit[0] && v <= limit[1]) {
		return row, fmt.Sprintf("%s must be between %.0f and %.0f", rec[1], limit[0], limit[1])
	}
	return Reading{id, rec[1], at.UTC(), v}, ""
}

// Load stages the rows with COPY and merges them, so sending the same file twice adds nothing.
func (s *Store) Load(ctx context.Context, rows []Reading) (loaded int, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return 0, err
	}
	defer tx.Rollback(ctx)
	if _, err = tx.Exec(ctx, `CREATE TEMP TABLE staging (LIKE readings) ON COMMIT DROP`); err != nil {
		return 0, err
	}
	_, err = tx.CopyFrom(ctx, pgx.Identifier{"staging"}, []string{"member_id", "kind", "taken_at", "value"},
		pgx.CopyFromSlice(len(rows), func(i int) ([]any, error) {
			return []any{rows[i].MemberID, rows[i].Kind, rows[i].TakenAt, rows[i].Value}, nil
		}))
	if err != nil {
		return 0, err
	}
	tag, err := tx.Exec(ctx, `INSERT INTO readings SELECT * FROM staging ON CONFLICT DO NOTHING`)
	if err != nil {
		return 0, err
	}
	return int(tag.RowsAffected()), tx.Commit(ctx)
}
