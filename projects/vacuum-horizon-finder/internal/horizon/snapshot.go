// Package horizon works out what stops VACUUM from removing dead rows, and what each way out costs.
package horizon

import (
	"bytes"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strconv"
)

// SnapshotSQL is the one read-only query behind every diagnosis, in the lab and for pasted input.
//
//go:embed snapshot.sql
var SnapshotSQL string

type Session struct {
	PID         int    `json:"pid"`
	Database    string `json:"database"`
	User        string `json:"user"`
	App         string `json:"app"`
	State       string `json:"state"`
	Type        string `json:"type"`
	Started     int64  `json:"started"`
	XIDAge      *int64 `json:"xid_age"`
	XminAge     *int64 `json:"xmin_age"`
	OpenSeconds int64  `json:"open_seconds"`
	Vacuuming   bool   `json:"vacuuming"`
}

type Prepared struct {
	GID         string `json:"gid"`
	Database    string `json:"database"`
	Owner       string `json:"owner"`
	XIDAge      int64  `json:"xid_age"`
	OpenSeconds int64  `json:"open_seconds"`
}

type Slot struct {
	Name           string `json:"name"`
	Type           string `json:"type"`
	Active         bool   `json:"active"`
	Database       string `json:"database"`
	XminAge        *int64 `json:"xmin_age"`
	CatalogXminAge *int64 `json:"catalog_xmin_age"`
	KeptWAL        int64  `json:"kept_wal"`
	WALStatus      string `json:"wal_status"`
}

type Walsender struct {
	PID     int    `json:"pid"`
	App     string `json:"app"`
	XminAge int64  `json:"xmin_age"`
}

type Table struct {
	Name  string `json:"name"`
	Live  int64  `json:"live"`
	Dead  int64  `json:"dead"`
	Bytes int64  `json:"bytes"`
}

// Oldest is the database on the server with the oldest transaction ID. It sets the limit for all of them.
type Oldest struct {
	Name string `json:"name"`
	Age  int64  `json:"age"`
}

type Snapshot struct {
	V               int         `json:"v"`
	Database        string      `json:"database"`
	InRecovery      bool        `json:"in_recovery"`
	SeesAll         bool        `json:"sees_all"`
	ServerVersion   int         `json:"server_version"`
	TopXID          string      `json:"top_xid"`
	TopAge          int64       `json:"top_age"`
	FrozenAge       int64       `json:"frozen_age"`
	FreezeMaxAge    int64       `json:"freeze_max_age"`
	DeferCleanupAge int64       `json:"defer_cleanup_age"`
	Oldest          Oldest      `json:"oldest"`
	UsesSlot        string      `json:"uses_slot"` // on a replica: its slot on the primary, if it has one
	Sessions        []Session   `json:"sessions"`
	Prepared        []Prepared  `json:"prepared"`
	Slots           []Slot      `json:"slots"`
	Walsenders      []Walsender `json:"walsenders"`
	Tables          []Table     `json:"tables"`

	// AllAges is set by the lab, which is seconds old: there a young transaction is not spared.
	AllAges bool `json:"-"`
}

// top is the ID VACUUM would use as its cutoff if nothing held it back.
func (s Snapshot) top() int64 {
	v, _ := strconv.ParseInt(s.TopXID, 10, 64)
	return v
}

// xid turns an age into a full 64-bit transaction ID, so that comparisons survive wraparound.
func (s Snapshot) xid(age int64) int64 { return s.top() + s.TopAge - age }

// Parse reads the output of snapshot.sql and says in plain words what is wrong with anything else.
func Parse(raw []byte) (Snapshot, error) {
	var s Snapshot
	raw = bytes.TrimSpace(bytes.TrimPrefix(raw, []byte("\ufeff")))
	if len(raw) == 0 {
		return s, errors.New("the snapshot is empty: run the query and paste the line it returns")
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	if err := dec.Decode(&s); err != nil {
		var kind *json.UnmarshalTypeError
		if errors.As(err, &kind) && kind.Field != "" {
			return s, fmt.Errorf("the value of %q has the wrong type", kind.Field)
		}
		return s, errors.New("this is not JSON from the query: paste the whole line, from { to }")
	}
	if _, err := dec.Token(); !errors.Is(err, io.EOF) {
		return s, errors.New("paste one snapshot only: there is more text after the closing brace")
	}
	if s.V != 1 {
		return s, errors.New("this is JSON but not a snapshot from the query: \"v\" must be 1")
	}
	return s, s.validate()
}

func (s Snapshot) validate() error {
	top, err := strconv.ParseInt(s.TopXID, 10, 64)
	if err != nil || top < 3 || top > 1<<62 {
		return errors.New("top_xid must be a transaction ID such as \"81234\"")
	}
	check := func(what string, ages ...*int64) error {
		for _, a := range ages {
			if a != nil && (*a < 0 || *a > 1<<31 || s.xid(*a) < 0) {
				return fmt.Errorf("the transaction age of %s is out of range", what)
			}
		}
		return nil
	}
	errs := []error{check("the database", &s.FrozenAge), check("the oldest database", &s.Oldest.Age), check("top_xid", &s.TopAge)}
	for _, x := range s.Sessions {
		errs = append(errs, check(fmt.Sprintf("session %d", x.PID), x.XIDAge, x.XminAge))
	}
	for _, x := range s.Prepared {
		errs = append(errs, check("prepared transaction "+x.GID, &x.XIDAge))
	}
	for _, x := range s.Slots {
		errs = append(errs, check("slot "+x.Name, x.XminAge, x.CatalogXminAge))
	}
	for _, x := range s.Walsenders {
		errs = append(errs, check("replica "+x.App, &x.XminAge))
	}
	for _, err := range errs {
		if err != nil {
			return err
		}
	}
	return nil
}
