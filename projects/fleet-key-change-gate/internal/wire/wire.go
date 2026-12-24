// Package wire holds what the gateway, the sensors and the control process say to each other.
package wire

import (
	"encoding/json"
	"time"

	"fleetgate/internal/ledger"
)

type Batch struct {
	Records []json.RawMessage `json:"records"`
	Heads   map[string]int64  `json:"heads"`
	Lost    []ledger.Lost     `json:"lost,omitempty"`
	Spool   Spool             `json:"spool"`
}

// Spool is what the sensor reports about its own disk.
type Spool struct {
	Bytes          int64   `json:"bytes"`
	Limit          int64   `json:"limit"`
	BytesPerSecond float64 `json:"bytes_per_second"`
}

// RecordHead is the part of a log record the gateway reads. The names follow Zeek's JSON logs.
type RecordHead struct {
	Path string  `json:"_path"`
	Seq  int64   `json:"seq"`
	TS   float64 `json:"ts"`
}

type CheckIn struct {
	NextSeconds       float64 `json:"next_seconds"`
	MaxSilenceSeconds float64 `json:"max_silence_seconds"`
	TakesNewKey       bool    `json:"takes_new_key"`
}

type NewKey struct {
	ID     string `json:"id"`
	Secret string `json:"secret"`
}

type Settings struct {
	Key *NewKey `json:"key"`
}

type Enrol struct {
	Sensor string `json:"sensor"`
	Code   string `json:"code"`
}

type Problem struct {
	Error  string `json:"error"`
	Reason string `json:"reason"`
}

type KeyState struct {
	ID         string    `json:"id"`
	User       string    `json:"user"`
	CreatedAt  time.Time `json:"created_at"`
	Superseded time.Time `json:"superseded_at,omitzero"`
	LastUsed   time.Time `json:"last_used,omitzero"`
}

type SensorState struct {
	Name         string     `json:"name"`
	Customer     string     `json:"customer"`
	Keys         []KeyState `json:"keys"`
	LastAccepted time.Time  `json:"last_accepted,omitzero"`
	LastReject   string     `json:"last_reject,omitempty"`
	DelayMS      int64      `json:"delay_ms"`
	CheckInMS    int64      `json:"check_in_ms"`
	MaxSilenceMS int64      `json:"max_silence_ms"`
	TakesNewKey  bool       `json:"takes_new_key"`
	Received     int64      `json:"received"`
	Late         int64      `json:"late"`
	Lost         int64      `json:"lost"`
	Missing      int64      `json:"missing"`
	Duplicates   int64      `json:"duplicates"`
}

type Return struct {
	Sensor string    `json:"sensor"`
	At     time.Time `json:"at"`
}

// GatewayState is what the gateway itself knows, not what the sensors know.
type GatewayState struct {
	Now         time.Time        `json:"now"`
	StartedAt   time.Time        `json:"started_at"`
	Sensors     []SensorState    `json:"sensors"`
	Gaps        []ledger.Gap     `json:"gaps"`
	MarkedAt    time.Time        `json:"marked_at,omitzero"`
	FirstReject time.Time        `json:"first_reject,omitzero"`
	Rejected    []string         `json:"rejected"`
	Returns     []Return         `json:"returns"`
	Rejects     map[string]int64 `json:"rejects"`
	Throttled   int64            `json:"throttled"`
	FIPSEnabled bool             `json:"fips_enabled"`
	FIPSVersion string           `json:"fips_version"`
	CertUntil   time.Time        `json:"cert_until"`
}

type Ready struct {
	Store    bool `json:"store"`
	Settings bool `json:"settings"`
}

// SensorTruth is what the sensor process knows about itself.
type SensorTruth struct {
	Name       string           `json:"name"`
	State      string           `json:"state"`
	KeyID      string           `json:"key_id"`
	SpoolBytes int64            `json:"spool_bytes"`
	SpoolLimit int64            `json:"spool_limit"`
	Awake      bool             `json:"awake"`
	KeptAwake  bool             `json:"kept_awake"`
	Written    map[string]int64 `json:"written"`
	Dropped    []ledger.Lost    `json:"dropped"`
}
