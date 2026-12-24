// Package fleet runs the sensors: small programs that write evidence, keep it on disk and send it.
package fleet

import (
	"bytes"
	"context"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"math/rand/v2"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"sync"
	"time"

	"fleetgate/internal/roster"
	"fleetgate/internal/sign"
	"fleetgate/internal/wire"
)

const (
	writeEvery = 2 * time.Second
	awakeFor   = 10 * time.Second
	filesPer   = 12
	backoffMin = time.Second
	backoffMax = 8 * time.Second
)

// The states a sensor can be in, as it sees them itself.
const (
	Starting  = "starting"
	Sending   = "sending"
	Refused   = "login refused"
	NoGateway = "no answer"
	Told      = "told to wait"
	Asleep    = "asleep"
)

type Sensor struct {
	roster.Sensor
	url    string
	client *http.Client
	keys   string // file with the present key
	spool  *Spool
	codes  chan string
	wake   chan struct{}

	mu        sync.Mutex
	key       wire.NewKey
	state     string
	awake     bool
	keptAwake bool
	batch     int64
	failures  int
}

func NewSensor(r roster.Sensor, dir, factory, url string, client *http.Client) (*Sensor, error) {
	home := filepath.Join(dir, r.Name)
	sp, err := OpenSpool(filepath.Join(home, "spool"), r.SpoolLimit)
	if err != nil {
		return nil, err
	}
	s := &Sensor{Sensor: r, url: url, client: client, keys: filepath.Join(home, "sensor-key.json"), spool: sp,
		codes: make(chan string, 1), wake: make(chan struct{}, 1), state: Starting, awake: true, batch: time.Now().UnixMilli()}
	b, err := os.ReadFile(s.keys)
	if os.IsNotExist(err) {
		if b, err = os.ReadFile(factory); err == nil {
			err = replaceFile(s.keys, b)
		}
	}
	if err != nil {
		return nil, err
	}
	return s, json.Unmarshal(b, &s.key)
}

// clock is the sensor's own clock, which may be wrong.
func (s *Sensor) clock() time.Time { return time.Now().Add(s.ClockError) }

func (s *Sensor) Truth() wire.SensorTruth {
	s.mu.Lock()
	t := wire.SensorTruth{Name: s.Name, State: s.state, KeyID: s.key.ID, Awake: s.awake, KeptAwake: s.keptAwake}
	s.mu.Unlock()
	t.SpoolBytes, t.SpoolLimit, t.Written, t.Dropped = s.spool.Size(), s.spool.Limit(), s.spool.Heads(), s.spool.Dropped()
	return t
}

// Code hands over an enrolment code, as a person at the customer's site would type it in.
func (s *Sensor) Code(code string) {
	select {
	case <-s.codes:
	default:
	}
	s.codes <- code
}

// Wake asks a sleeping sensor to keep its link up from now on.
func (s *Sensor) Wake() {
	select {
	case s.wake <- struct{}{}:
	default:
	}
}

// Run writes and talks until ctx ends. Writing never waits for the network.
func (s *Sensor) Run(ctx context.Context) {
	go func() {
		pause := time.NewTimer(rand.N(writeEvery))
		for {
			select {
			case <-ctx.Done():
				return
			case <-pause.C:
				pause.Reset(writeEvery)
				if err := s.spool.Write(func(next func(string) int64) [][]byte { return makeRecords(s.clock(), next) }); err != nil {
					log.Printf("%s: spool: %v", s.Name, err)
				}
			}
		}
	}()
	s.talk(ctx)
}

func (s *Sensor) set(state string) {
	s.mu.Lock()
	s.state = state
	s.mu.Unlock()
}

func (s *Sensor) interval() time.Duration {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.Kind == roster.Sleeper && !s.keptAwake {
		return roster.SleepFor + awakeFor
	}
	return s.CheckIn
}

func (s *Sensor) talk(ctx context.Context) {
	send := time.NewTimer(rand.N(writeEvery))
	nextCheckIn := time.Now().Add(rand.N(3 * time.Second))
	// The sleeper goes to sleep soon after the start, so that a visitor finds it asleep.
	awakeSince := time.Now().Add(2*time.Second - awakeFor)
	announced := false // the gateway knows how long the coming silence may be
	for {
		select {
		case <-ctx.Done():
			return
		case code := <-s.codes:
			if s.enrol(ctx, code) {
				nextCheckIn = time.Now()
			}
			s.setAwake(true)
			awakeSince = time.Now()
			send.Reset(0)
		case <-s.wake:
			s.mu.Lock()
			s.keptAwake, s.awake = true, true
			s.mu.Unlock()
			nextCheckIn = time.Now()
			send.Reset(0)
		case <-send.C:
			s.setAwake(true)
			ok, wait := true, writeEvery
			if !time.Now().Before(nextCheckIn) {
				if ok, wait = s.checkIn(ctx); ok {
					announced = true
					// With a shortened interval the sensor stays awake, so the pace is its normal one.
					nextCheckIn = time.Now().Add(min(s.interval(), s.CheckIn))
				}
			}
			empty := false
			if ok {
				empty, ok, wait = s.sendOne(ctx)
			}
			if ok && empty && announced && s.maySleep(awakeSince) {
				s.setAwake(false)
				s.set(Asleep)
				wait = roster.SleepFor
				awakeSince = time.Now().Add(wait)
				nextCheckIn, announced = awakeSince, false
			}
			send.Reset(wait)
		}
	}
}

func (s *Sensor) setAwake(v bool) {
	s.mu.Lock()
	s.awake = v
	s.mu.Unlock()
}

func (s *Sensor) maySleep(since time.Time) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.Kind == roster.Sleeper && !s.keptAwake && time.Since(since) > awakeFor
}

// backoff doubles the pause after every failure and picks a random point in it, so that a fleet
// that lost its gateway at one moment does not come back at one moment.
func backoff(failures int) time.Duration {
	top := min(backoffMin<<min(failures, 10), backoffMax)
	return top/4 + rand.N(top*3/4)
}

func (s *Sensor) failed(state string, atLeast time.Duration) time.Duration {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.state = state
	s.failures++
	return atLeast + backoff(s.failures)
}

func (s *Sensor) worked() {
	s.mu.Lock()
	s.state, s.failures = Sending, 0
	s.mu.Unlock()
}

// post signs and sends. It returns the status, or 0 when nobody answered.
func (s *Sensor) post(ctx context.Context, path string, in, out any) (int, time.Duration) {
	body, err := json.Marshal(in)
	if err != nil {
		log.Printf("%s: %v", s.Name, err)
		return 0, 0
	}
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "POST", s.url+path, bytes.NewReader(body))
	if err != nil {
		return 0, 0
	}
	s.mu.Lock()
	s.batch++
	k, no := s.key, s.batch
	s.mu.Unlock()
	if secret, err := hex.DecodeString(k.Secret); err == nil {
		sign.Request(req, k.ID, secret, s.clock(), no, body)
	}
	res, err := s.client.Do(req)
	if err != nil {
		return 0, 0
	}
	defer res.Body.Close()
	if res.StatusCode == 200 && out != nil {
		if err := json.NewDecoder(io.LimitReader(res.Body, 1<<16)).Decode(out); err != nil {
			return 0, 0
		}
	}
	io.Copy(io.Discard, io.LimitReader(res.Body, 1<<16))
	sec, _ := strconv.Atoi(res.Header.Get("Retry-After"))
	return res.StatusCode, time.Duration(sec) * time.Second
}

func (s *Sensor) outcome(status int, retry time.Duration) (bool, time.Duration) {
	switch status {
	case 200:
		s.worked()
		return true, writeEvery
	case 401:
		return false, s.failed(Refused, 0)
	case 429:
		return false, s.failed(Told, retry)
	case 0:
		return false, s.failed(NoGateway, 0)
	}
	return false, s.failed(fmt.Sprintf("answer %d", status), 0)
}

// sendOne sends the oldest files. empty tells that nothing older is waiting.
func (s *Sensor) sendOne(ctx context.Context) (empty, ok bool, wait time.Duration) {
	p, err := s.spool.Oldest(filesPer)
	if err != nil {
		log.Printf("%s: spool: %v", s.Name, err)
		return false, false, writeEvery
	}
	if len(p.Records) == 0 && len(p.Lost) == 0 {
		s.spool.Done(p, false)
		return true, true, writeEvery / 4
	}
	status, retry := s.post(ctx, "/v1/batches", wire.Batch{Records: p.Records, Heads: p.Heads, Lost: p.Lost,
		Spool: wire.Spool{Bytes: p.Bytes, Limit: s.spool.Limit(), BytesPerSecond: float64(p.Carried) / max(1, float64(len(p.Records))) * recordsPerSecond}}, nil)
	ok, wait = s.outcome(status, retry)
	if err := s.spool.Done(p, ok); err != nil {
		log.Printf("%s: spool: %v", s.Name, err)
	}
	if ok && p.More {
		wait = 150*time.Millisecond + rand.N(150*time.Millisecond)
	}
	return ok && !p.More, ok, wait
}

// Two records every write, and a third in two of three.
const recordsPerSecond = (2 + 2.0/3) / 2

func (s *Sensor) checkIn(ctx context.Context) (bool, time.Duration) {
	every := s.interval()
	silence := time.Duration(0)
	if every > roster.SleepFor {
		silence = every + 20*time.Second
	}
	var out wire.Settings
	takes := s.Kind != roster.Manual
	status, retry := s.post(ctx, "/v1/settings", wire.CheckIn{NextSeconds: every.Seconds(), MaxSilenceSeconds: silence.Seconds(), TakesNewKey: takes}, &out)
	ok, wait := s.outcome(status, retry)
	if ok && out.Key != nil && takes {
		s.take(*out.Key)
	}
	return ok, wait
}

func (s *Sensor) take(k wire.NewKey) {
	b, _ := json.Marshal(k)
	if err := replaceFile(s.keys, b); err != nil {
		log.Printf("%s: key file: %v", s.Name, err)
		return
	}
	s.mu.Lock()
	s.key, s.failures = k, 0
	s.mu.Unlock()
}

func (s *Sensor) enrol(ctx context.Context, code string) bool {
	for try := 1; try <= 12 && ctx.Err() == nil; try++ {
		var out wire.Settings
		status, _ := s.post(ctx, "/v1/enrol", wire.Enrol{Sensor: s.Name, Code: code}, &out)
		switch {
		case status == 200 && out.Key != nil:
			s.take(*out.Key)
			return true
		case status == 403:
			return false
		}
		select {
		case <-ctx.Done():
		case <-time.After(backoff(try)):
		}
	}
	return false
}
