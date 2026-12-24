package gateway

import (
	"bytes"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"fleetgate/internal/sign"
	"fleetgate/internal/wire"
)

type rig struct {
	t     *testing.T
	dir   string
	g     *Gateway
	clock time.Time
	key   wire.NewKey
	batch int64
}

func newRig(t *testing.T) *rig {
	r := &rig{t: t, dir: t.TempDir(), clock: time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)}
	r.open()
	r.key = r.factoryKey("harbor-07")
	return r
}

func (r *rig) open() {
	r.t.Helper()
	g, err := Open(r.dir, func() time.Time { return r.clock }, 2)
	if err != nil {
		r.t.Fatal(err)
	}
	r.g = g
	r.t.Cleanup(func() { g.Close() })
}

func (r *rig) factoryKey(sensor string) wire.NewKey {
	b, err := os.ReadFile(filepath.Join(r.dir, "provision", sensor+".json"))
	if err != nil {
		r.t.Fatal(err)
	}
	var k wire.NewKey
	json.Unmarshal(b, &k)
	return k
}

func (r *rig) post(path string, k wire.NewKey, body any) *httptest.ResponseRecorder {
	b, _ := json.Marshal(body)
	secret, _ := hex.DecodeString(k.Secret)
	r.batch++
	req := httptest.NewRequest("POST", path, bytes.NewReader(b))
	sign.Request(req, k.ID, secret, r.clock, r.batch, b)
	w := httptest.NewRecorder()
	r.g.Public().ServeHTTP(w, req)
	return w
}

func (r *rig) iam(kv ...string) *httptest.ResponseRecorder {
	v := url.Values{}
	for i := 0; i < len(kv); i += 2 {
		v.Set(kv[i], kv[i+1])
	}
	req := httptest.NewRequest("POST", "/iam", strings.NewReader(v.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	w := httptest.NewRecorder()
	r.g.Private().ServeHTTP(w, req)
	return w
}

func (r *rig) records(from, to int64) wire.Batch {
	b := wire.Batch{Heads: map[string]int64{"dns": to}}
	for s := from; s <= to; s++ {
		b.Records = append(b.Records, json.RawMessage(fmt.Sprintf(`{"_path":"dns","seq":%d,"ts":%d}`, s, r.clock.Unix())))
	}
	return b
}

func (r *rig) sensor(name string) wire.SensorState {
	for _, s := range r.g.State().Sensors {
		if s.Name == name {
			return s
		}
	}
	r.t.Fatal("no sensor", name)
	return wire.SensorState{}
}

func want(t *testing.T, w *httptest.ResponseRecorder, status int) {
	t.Helper()
	if w.Code != status {
		t.Fatalf("status %d, want %d: %s", w.Code, status, w.Body)
	}
}

func TestAReplayedBatchChangesNothing(t *testing.T) {
	r := newRig(t)
	want(t, r.post("/v1/batches", r.key, r.records(1, 5)), 200)
	w := r.post("/v1/batches", r.key, r.records(1, 5))
	want(t, w, 200)
	if !strings.Contains(w.Body.String(), `"new":0`) {
		t.Fatal(w.Body)
	}
	if s := r.sensor("harbor-07"); s.Received != 5 || s.Duplicates != 5 {
		t.Fatalf("%+v", s)
	}
}

func TestADeletedKeyIsRefusedAndTheTwoKeyLimitHolds(t *testing.T) {
	r := newRig(t)
	want(t, r.post("/v1/batches", r.key, r.records(1, 1)), 200)
	want(t, r.iam("Action", "CreateAccessKey", "UserName", "ingest-harbor-07"), 200)
	w := r.iam("Action", "CreateAccessKey", "UserName", "ingest-harbor-07")
	want(t, w, 409)
	if !strings.Contains(w.Body.String(), "LimitExceeded") {
		t.Fatal(w.Body)
	}
	want(t, r.iam("Action", "DeleteUser", "UserName", "ingest-harbor-07"), 409)

	// The old key fetches the new one while both live.
	w = r.post("/v1/settings", r.key, wire.CheckIn{NextSeconds: 6, TakesNewKey: true})
	want(t, w, 200)
	var s wire.Settings
	json.Unmarshal(w.Body.Bytes(), &s)
	if s.Key == nil || s.Key.ID == r.key.ID {
		t.Fatal("no new key in the settings")
	}
	want(t, r.iam("Action", "DeleteAccessKey", "UserName", "ingest-harbor-07", "AccessKeyId", r.key.ID), 200)
	want(t, r.post("/v1/batches", r.key, r.records(2, 2)), 401)
	want(t, r.post("/v1/settings", r.key, wire.CheckIn{NextSeconds: 6, TakesNewKey: true}), 401)
	want(t, r.post("/v1/batches", *s.Key, r.records(2, 2)), 200)
}

func TestARestartedGatewayStillKnowsWhomItRefused(t *testing.T) {
	r := newRig(t)
	want(t, r.iam("Action", "DeleteAccessKey", "UserName", "ingest-harbor-07", "AccessKeyId", r.key.ID), 200)
	want(t, r.post("/v1/batches", r.key, r.records(1, 1)), 401)
	r.open()
	if got := r.sensor("harbor-07").LastReject; got != sign.UnknownKey {
		t.Fatalf("after the restart the last answer to harbor-07 is %q", got)
	}
}

func TestOldSoftwareIsNotOfferedAKey(t *testing.T) {
	r := newRig(t)
	want(t, r.iam("Action", "CreateAccessKey", "UserName", "ingest-harbor-07"), 200)
	w := r.post("/v1/settings", r.key, wire.CheckIn{NextSeconds: 6, TakesNewKey: false})
	if !strings.Contains(w.Body.String(), `"key":null`) {
		t.Fatal(w.Body)
	}
}

func TestAKilledGatewayRemembersEverythingItAcknowledged(t *testing.T) {
	r := newRig(t)
	want(t, r.post("/v1/batches", r.key, r.records(1, 5)), 200)
	r.clock = r.clock.Add(20 * time.Second)
	r.g.Tick()
	before := r.g.State()
	// No Close: a killed process does not get to say goodbye.
	r.open()
	after := r.g.State()
	if len(after.Gaps) != 1 || after.Gaps[0].From != before.Gaps[0].From || r.sensor("harbor-07").Received != 5 {
		t.Fatalf("before %+v\nafter %+v", before.Gaps, after.Gaps)
	}
	want(t, r.post("/v1/batches", r.key, r.records(4, 9)), 200)
	g := r.g.State().Gaps[0]
	if g.State != "late, complete" || r.sensor("harbor-07").Received != 9 {
		t.Fatalf("%+v", g)
	}
}

func TestEnrolmentCode(t *testing.T) {
	r := newRig(t)
	code := func() string {
		w := httptest.NewRecorder()
		r.g.Private().ServeHTTP(w, httptest.NewRequest("POST", "/admin/code?sensor=harbor-07", nil))
		var e wire.Enrol
		json.Unmarshal(w.Body.Bytes(), &e)
		return e.Code
	}
	try := func(sensor, c string) int {
		b, _ := json.Marshal(wire.Enrol{Sensor: sensor, Code: c})
		w := httptest.NewRecorder()
		r.g.Public().ServeHTTP(w, httptest.NewRequest("POST", "/v1/enrol", bytes.NewReader(b)))
		return w.Code
	}
	c := code()
	if try("harbor-08", c) != 403 || try("harbor-07", "WRONG") != 403 {
		t.Fatal("a wrong code or sensor was accepted")
	}
	if try("harbor-07", strings.ToLower(c)) != 200 || try("harbor-07", c) != 403 {
		t.Fatal("a code works exactly once")
	}
	c = code()
	r.clock = r.clock.Add(codeLife + time.Second)
	if try("harbor-07", c) != 403 {
		t.Fatal("an old code was accepted")
	}
	c = code()
	for range 5 {
		try("harbor-07", "WRONG")
	}
	if try("harbor-07", c) != 403 {
		t.Fatal("guessing is not limited")
	}
}

func TestTooManyBatchesInFlightGet429(t *testing.T) {
	r := newRig(t)
	r.g.inflight <- struct{}{}
	r.g.inflight <- struct{}{}
	w := r.post("/v1/batches", r.key, r.records(1, 1))
	want(t, w, http.StatusTooManyRequests)
	if w.Header().Get("Retry-After") == "" {
		t.Fatal("no Retry-After")
	}
	<-r.g.inflight
	want(t, r.post("/v1/batches", r.key, r.records(1, 1)), 200)
}

func TestBadBatches(t *testing.T) {
	r := newRig(t)
	for _, body := range []wire.Batch{
		{Records: []json.RawMessage{json.RawMessage(`{"_path":"exe","seq":1,"ts":1}`)}},
		{Records: []json.RawMessage{json.RawMessage(`{"_path":"dns","seq":0,"ts":1}`)}},
		{Heads: map[string]int64{"dns": -1}},
	} {
		want(t, r.post("/v1/batches", r.key, body), 422)
	}
	if s := r.sensor("harbor-07"); s.Received != 0 || len(r.g.inflight) != 0 {
		t.Fatalf("%+v", s)
	}
}

func TestStateHoldsNoSecret(t *testing.T) {
	r := newRig(t)
	b, _ := json.Marshal(r.g.State())
	if strings.Contains(string(b), r.key.Secret) {
		t.Fatal("a key secret is in the state")
	}
	w := httptest.NewRecorder()
	r.g.Private().ServeHTTP(w, httptest.NewRequest("GET", "/metrics", nil))
	want(t, w, 200)
	if strings.Contains(w.Body.String(), r.key.Secret) || !strings.Contains(w.Body.String(), "gateway_records") {
		t.Fatal(w.Body)
	}
}
