package hub

import (
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"time"
)

type MetricRule struct {
	MinBandPct float64 `json:"min_band_pct"`
	MinBandAbs float64 `json:"min_band_abs"`
}

type Config struct {
	Teams        map[string]string `json:"teams"`
	Services     map[string]string `json:"services"`
	Environments []string          `json:"environments"`
	Baseline     struct {
		Recent     int                   `json:"recent"`
		MinHistory int                   `json:"min_history"`
		Metrics    map[string]MetricRule `json:"metrics"`
	} `json:"baseline"`
}

func LoadConfig(raw []byte) (Config, error) {
	var c Config
	if err := json.Unmarshal(raw, &c); err != nil {
		return c, err
	}
	for svc, team := range c.Services {
		if _, ok := c.Teams[team]; !ok {
			return c, fmt.Errorf("service %s is owned by unknown team %s", svc, team)
		}
	}
	if c.Baseline.Recent < 1 || c.Baseline.MinHistory < 2 {
		return c, errors.New("baseline.recent and baseline.min_history are required")
	}
	return c, nil
}

func (c Config) hasEnv(env string) bool {
	for _, e := range c.Environments {
		if e == env {
			return true
		}
	}
	return false
}

func (c Config) Owner(service string) (team, channel string) {
	team = c.Services[service]
	return team, c.Teams[team]
}

type Case struct {
	Suite      string `json:"suite"`
	Name       string `json:"name"`
	Status     string `json:"status"`
	DurationMS int    `json:"duration_ms"`
}

type Run struct {
	Service string    `json:"service"`
	Env     string    `json:"env"`
	Release string    `json:"release"`
	Commit  string    `json:"commit"`
	CIRun   string    `json:"ci_run"`
	Attempt int       `json:"attempt"`
	Started time.Time `json:"started_at"`
	Cases   []Case    `json:"cases"`
}

const maxCases = 2000

var token = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`)

// ErrInvalid marks a payload the sender has to fix.
var ErrInvalid = errors.New("invalid")

func invalid(format string, args ...any) error {
	return fmt.Errorf("%w: %s", ErrInvalid, fmt.Sprintf(format, args...))
}

func (r *Run) Validate(c Config, now time.Time) error {
	if _, ok := c.Services[r.Service]; !ok {
		return invalid("service %q has no owner in config/ownership.json", r.Service)
	}
	if !c.hasEnv(r.Env) {
		return invalid("env %q is not configured", r.Env)
	}
	for field, v := range map[string]string{"release": r.Release, "commit": r.Commit, "ci_run": r.CIRun} {
		if !token.MatchString(v) {
			return invalid("%s must be 1 to 64 letters, digits, dot, dash or underscore", field)
		}
	}
	if r.Attempt < 1 || r.Attempt > 20 {
		return invalid("attempt must be between 1 and 20")
	}
	if len(r.Cases) == 0 || len(r.Cases) > maxCases {
		return invalid("a run needs 1 to %d test cases, got %d", maxCases, len(r.Cases))
	}
	seen := map[string]bool{}
	for _, tc := range r.Cases {
		if tc.Name == "" || len(tc.Name) > 200 || len(tc.Suite) > 200 {
			return invalid("test names must be 1 to 200 characters")
		}
		if tc.Status != "passed" && tc.Status != "failed" && tc.Status != "skipped" {
			return invalid("status %q is not passed, failed or skipped", tc.Status)
		}
		if tc.DurationMS < 0 {
			return invalid("duration cannot be negative")
		}
		key := tc.Suite + "\x00" + tc.Name
		if seen[key] {
			return invalid("test %s appears twice in one attempt", tc.Name)
		}
		seen[key] = true
	}
	if r.Started.IsZero() || r.Started.After(now.Add(time.Hour)) {
		r.Started = now
	}
	return nil
}
