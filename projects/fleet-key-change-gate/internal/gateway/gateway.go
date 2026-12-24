// Package gateway takes signed evidence from the sensors, keeps their keys and the ledger.
package gateway

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/fips140"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"io"
	"math/big"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"

	"fleetgate/internal/ledger"
	"fleetgate/internal/roster"
	"fleetgate/internal/sign"
	"fleetgate/internal/wire"
)

const (
	// MaxSilence is how long a normal sensor may be quiet. They send every two seconds.
	MaxSilence  = 7 * time.Second
	maxBody     = 512 << 10
	keepRecords = 3 * time.Minute
)

var streams = map[string]bool{"conn": true, "dns": true, "ssl": true}

type Gateway struct {
	mu        sync.Mutex
	db        *sql.DB
	mem       *memory
	now       func() time.Time
	started   time.Time
	certUntil time.Time
	inflight  chan struct{}
	throttled int64
	rejects   map[string]int64
	rejected  map[string]bool // sensors refused since the mark
	keyOwner  map[string]string
}

// Open reads the store and fills an empty one with the roster and fresh secrets.
func Open(dir string, now func() time.Time, limit int) (*Gateway, error) {
	db, err := openDB(filepath.Join(dir, "gateway.db"))
	if err != nil {
		return nil, err
	}
	g := &Gateway{db: db, now: now, started: now(), inflight: make(chan struct{}, limit), rejects: map[string]int64{}, rejected: map[string]bool{}, keyOwner: map[string]string{}}
	if g.mem, err = load(db); err != nil {
		return nil, err
	}
	if len(g.mem.sensors) == 0 {
		if err := g.seed(filepath.Join(dir, "provision")); err != nil {
			return nil, err
		}
	}
	for _, k := range g.mem.keys {
		g.keyOwner[k.ID] = k.Sensor
	}
	return g, nil
}

func (g *Gateway) Close() error { return g.db.Close() }

// seed plays the factory: every sensor leaves it with one key file.
func (g *Gateway) seed(provision string) error {
	if err := os.MkdirAll(provision, 0o700); err != nil {
		return err
	}
	return g.change(func(tx *sql.Tx) error {
		for _, r := range roster.All() {
			s := &sensor{Name: r.Name, Customer: r.Customer, CheckIn: r.CheckIn, TakesNewKey: r.Kind != roster.Manual}
			g.mem.sensors[s.Name] = s
			g.mem.book.Expect(s.Name, MaxSilence)
			if err := g.saveSensor(tx, s); err != nil {
				return err
			}
			g.mem.users[r.UserName()] = r.Name
			if _, err := tx.Exec(`INSERT INTO users(name, sensor) VALUES(?, ?)`, r.UserName(), r.Name); err != nil {
				return err
			}
			k := &key{ID: r.KeyID, User: r.UserName(), Sensor: r.Name, Secret: newSecret(), Created: g.now()}
			if err := g.insertKey(tx, k); err != nil {
				return err
			}
			body, _ := json.Marshal(wire.NewKey{ID: k.ID, Secret: hex.EncodeToString(k.Secret)})
			if err := os.WriteFile(filepath.Join(provision, r.Name+".json"), body, 0o600); err != nil {
				return err
			}
		}
		return nil
	})
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

// Public is what the sensors reach over TLS.
func (g *Gateway) Public() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("POST /v1/batches", g.batches)
	m.HandleFunc("POST /v1/settings", g.settings)
	m.HandleFunc("POST /v1/enrol", g.enrol)
	m.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "ok\n") })
	return m
}

// Private listens on the loopback address only.
func (g *Gateway) Private() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("POST /iam", g.iam)
	m.HandleFunc("POST /admin/code", g.issueCode)
	m.HandleFunc("POST /admin/mark", g.mark)
	m.HandleFunc("GET /admin/state", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, g.State()) })
	m.HandleFunc("GET /admin/records", g.records)
	m.HandleFunc("GET /readyz", g.ready)
	m.Handle("GET /metrics", g.metrics())
	return m
}

func (g *Gateway) ready(w http.ResponseWriter, _ *http.Request) {
	g.mu.Lock()
	defer g.mu.Unlock()
	err := g.change(func(tx *sql.Tx) error { return g.setMeta(tx, "ready_check", millis(g.now())) })
	out := wire.Ready{Store: err == nil, Settings: g.newestKey("harbor-01") != nil}
	status := 200
	if !out.Store || !out.Settings {
		status = 503
	}
	reply(w, status, out)
}

func (g *Gateway) mark(w http.ResponseWriter, _ *http.Request) {
	g.mu.Lock()
	defer g.mu.Unlock()
	at := g.now()
	g.rejected = map[string]bool{}
	err := g.change(func(tx *sql.Tx) error {
		if err := g.setMeta(tx, "first_reject", 0); err != nil {
			return err
		}
		g.mem.returns = nil
		if _, err := tx.Exec(`DELETE FROM returns`); err != nil {
			return err
		}
		return g.setMeta(tx, "marked", millis(at))
	})
	if err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	reply(w, 200, map[string]time.Time{"marked_at": at})
}

// admit checks the signature and answers the request itself when it refuses.
func (g *Gateway) admit(w http.ResponseWriter, r *http.Request) (body []byte, res sign.Result, ok bool) {
	select {
	case g.inflight <- struct{}{}:
	default:
		g.mu.Lock()
		g.throttled++
		g.mu.Unlock()
		w.Header().Set("Retry-After", "1")
		reply(w, 429, wire.Problem{Error: "too many batches in flight", Reason: "throttled"})
		return nil, res, false
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxBody))
	if err != nil {
		<-g.inflight
		reply(w, 400, wire.Problem{Error: "body", Reason: sign.Malformed})
		return nil, res, false
	}
	g.mu.Lock()
	res = sign.Verify(r, body, g.now(), func(id string) ([]byte, bool) {
		k := g.mem.keys[id]
		if k == nil {
			return nil, false
		}
		return k.Secret, true
	})
	if res.Reason == "" {
		return body, res, true
	}
	defer func() { g.mu.Unlock(); <-g.inflight }()
	g.rejects[res.Reason]++
	if owner := g.keyOwner[res.KeyID]; owner != "" && res.Reason == sign.UnknownKey {
		g.rejected[owner] = true
		// Written once per refusal streak, so that a restarted gateway still knows whom it turned away.
		if s := g.mem.sensors[owner]; s != nil && s.LastReject != res.Reason {
			s.LastReject = res.Reason
			g.change(func(tx *sql.Tx) error { return g.saveSensor(tx, s) })
		}
		if g.mem.meta["marked"] != 0 && g.mem.meta["first_reject"] == 0 {
			g.change(func(tx *sql.Tx) error { return g.setMeta(tx, "first_reject", millis(g.now())) })
		}
	}
	reply(w, 401, wire.Problem{Error: "login refused", Reason: res.Reason})
	return nil, res, false
}

func (g *Gateway) release() { g.mu.Unlock(); <-g.inflight }

func (g *Gateway) touch(tx *sql.Tx, k *key) error {
	k.LastUsed = g.now()
	_, err := tx.Exec(`UPDATE keys SET last_used = ? WHERE id = ?`, millis(k.LastUsed), k.ID)
	return err
}

var errBadBatch = errors.New("a record without a known stream, number and time")

func (g *Gateway) batches(w http.ResponseWriter, r *http.Request) {
	body, res, ok := g.admit(w, r)
	if !ok {
		return
	}
	defer g.release()
	var in wire.Batch
	batch := ledger.Batch{SentAt: res.SentAt, Heads: in.Heads}
	err := json.Unmarshal(body, &in)
	if err == nil {
		batch, err = decode(in, res.SentAt)
	}
	if err != nil {
		g.rejects[sign.Malformed]++
		reply(w, 422, wire.Problem{Error: err.Error(), Reason: sign.Malformed})
		return
	}
	now := g.now()
	k := g.mem.keys[res.KeyID]
	s := g.mem.sensors[k.Sensor]
	batch.Sensor = s.Name
	before := map[string]int64{}
	for name := range streams {
		if st := g.mem.book.Streams[ledger.Key{Sensor: s.Name, Stream: name}]; st != nil {
			before[name] = st.Received.Count()
		}
	}
	contact := g.mem.book.Contacts[s.Name]
	away := contact != nil && !contact.Last.IsZero() && now.Sub(contact.Last) > max(contact.Silence, MaxSilence)

	var fresh int64
	err = g.change(func(tx *sql.Tx) error {
		gaps := g.mem.book.Accept(now, batch)
		if err := saveGaps(tx, gaps); err != nil {
			return err
		}
		for name := range streams {
			lk := ledger.Key{Sensor: s.Name, Stream: name}
			st := g.mem.book.Streams[lk]
			if st == nil {
				continue
			}
			fresh += st.Received.Count() - before[name]
			b, _ := json.Marshal(st)
			if _, err := tx.Exec(`INSERT OR REPLACE INTO streams(sensor, stream, body) VALUES(?, ?, ?)`, s.Name, name, b); err != nil {
				return err
			}
		}
		for i, rec := range batch.Records {
			if _, err := tx.Exec(`INSERT OR IGNORE INTO records(sensor, stream, seq, arrived, body) VALUES(?, ?, ?, ?, ?)`,
				s.Name, rec.Stream, rec.Seq, millis(now), string(in.Records[i])); err != nil {
				return err
			}
		}
		if away {
			g.mem.returns = append(g.mem.returns, ret{now, s.Name})
			if _, err := tx.Exec(`INSERT INTO returns(at, sensor) VALUES(?, ?)`, millis(now), s.Name); err != nil {
				return err
			}
		}
		s.SpoolBytes, s.SpoolLimit, s.SpoolRate, s.LastReject = in.Spool.Bytes, in.Spool.Limit, in.Spool.BytesPerSecond, ""
		if err := g.touch(tx, k); err != nil {
			return err
		}
		return g.saveSensor(tx, s)
	})
	if err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	reply(w, 200, map[string]int64{"new": fresh, "repeated": int64(len(batch.Records)) - fresh})
}

func decode(in wire.Batch, sentAt time.Time) (ledger.Batch, error) {
	out := ledger.Batch{SentAt: sentAt, Heads: in.Heads, Lost: in.Lost}
	for _, raw := range in.Records {
		var h wire.RecordHead
		if err := json.Unmarshal(raw, &h); err != nil {
			return out, err
		}
		if !streams[h.Path] || h.Seq < 1 || h.TS <= 0 || h.TS > 1e11 {
			return out, errBadBatch
		}
		out.Records = append(out.Records, ledger.Record{Stream: h.Path, Seq: h.Seq, At: time.UnixMicro(int64(h.TS * 1e6)).UTC()})
	}
	for name, n := range in.Heads {
		if !streams[name] || n < 0 {
			return out, errBadBatch
		}
	}
	for _, l := range in.Lost {
		if !streams[l.Stream] || l.From < 1 || l.To < l.From || l.To > in.Heads[l.Stream] {
			return out, errors.New("a lost range outside what the sensor has written")
		}
	}
	return out, nil
}

// settings is the check-in. The sensor logs in with its present key and gets the next one, if there is one.
func (g *Gateway) settings(w http.ResponseWriter, r *http.Request) {
	body, res, ok := g.admit(w, r)
	if !ok {
		return
	}
	defer g.release()
	var in wire.CheckIn
	if json.Unmarshal(body, &in) != nil || in.NextSeconds <= 0 || in.NextSeconds > 86400 || in.MaxSilenceSeconds > 86400 {
		reply(w, 422, wire.Problem{Error: "check-in", Reason: sign.Malformed})
		return
	}
	k := g.mem.keys[res.KeyID]
	s := g.mem.sensors[k.Sensor]
	err := g.change(func(tx *sql.Tx) error {
		s.CheckIn, s.TakesNewKey = time.Duration(in.NextSeconds*float64(time.Second)), in.TakesNewKey
		g.mem.book.Expect(s.Name, max(MaxSilence, time.Duration(in.MaxSilenceSeconds*float64(time.Second))))
		if err := g.touch(tx, k); err != nil {
			return err
		}
		return g.saveSensor(tx, s)
	})
	if err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	var out wire.Settings
	if newest := g.newestKey(s.Name); newest.ID != k.ID && in.TakesNewKey {
		out.Key = &wire.NewKey{ID: newest.ID, Secret: hex.EncodeToString(newest.Secret)}
	}
	reply(w, 200, out)
}

// Tick opens gaps for silent sensors and drops old records.
func (g *Gateway) Tick() error {
	g.mu.Lock()
	defer g.mu.Unlock()
	now := g.now()
	return g.change(func(tx *sql.Tx) error {
		if err := saveGaps(tx, g.mem.book.Tick(now)); err != nil {
			return err
		}
		_, err := tx.Exec(`DELETE FROM records WHERE arrived < ?`, millis(now.Add(-keepRecords)))
		return err
	})
}

func (g *Gateway) records(w http.ResponseWriter, r *http.Request) {
	g.mu.Lock()
	defer g.mu.Unlock()
	out := []json.RawMessage{}
	rs, err := g.db.Query(`SELECT body FROM records WHERE sensor = ? ORDER BY arrived DESC, seq DESC LIMIT 12`, r.FormValue("sensor"))
	if err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	defer rs.Close()
	for rs.Next() {
		var b string
		if rs.Scan(&b) == nil {
			out = append(out, json.RawMessage(b))
		}
	}
	reply(w, 200, out)
}

func (g *Gateway) sorted() []*sensor {
	out := make([]*sensor, 0, len(g.mem.sensors))
	for _, s := range g.mem.sensors {
		out = append(out, s)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}

func (g *Gateway) keysOf(sensor string) []*key {
	var out []*key
	for _, k := range g.mem.keys {
		if k.Sensor == sensor {
			out = append(out, k)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Created.Before(out[j].Created) })
	return out
}

func (g *Gateway) State() wire.GatewayState {
	g.mu.Lock()
	defer g.mu.Unlock()
	now := g.now()
	marked := fromMillis(g.mem.meta["marked"])
	st := wire.GatewayState{Now: now, StartedAt: g.started, MarkedAt: marked, FirstReject: fromMillis(g.mem.meta["first_reject"]),
		Gaps: []ledger.Gap{}, Returns: []wire.Return{}, Rejected: []string{}, Rejects: map[string]int64{}, Throttled: g.throttled,
		FIPSEnabled: fips140.Enabled(), FIPSVersion: fips140.Version(), CertUntil: g.certUntil}
	for r, n := range g.rejects {
		st.Rejects[r] = n
	}
	for s := range g.rejected {
		st.Rejected = append(st.Rejected, s)
	}
	sort.Strings(st.Rejected)
	for _, x := range g.mem.returns {
		st.Returns = append(st.Returns, wire.Return{Sensor: x.sensor, At: x.at})
	}
	for _, gap := range g.mem.book.Gaps {
		if !gap.OpenedAt.Before(marked) || !gap.Closed() {
			st.Gaps = append(st.Gaps, *gap)
		}
	}
	for _, s := range g.sorted() {
		o := wire.SensorState{Name: s.Name, Customer: s.Customer, LastReject: s.LastReject, CheckInMS: s.CheckIn.Milliseconds(), TakesNewKey: s.TakesNewKey,
			DelayMS: g.mem.book.Delay(s.Name, now).Milliseconds()}
		if c := g.mem.book.Contacts[s.Name]; c != nil {
			o.LastAccepted, o.MaxSilenceMS = c.Last, c.Silence.Milliseconds()
		}
		for _, k := range g.keysOf(s.Name) {
			o.Keys = append(o.Keys, wire.KeyState{ID: k.ID, User: k.User, CreatedAt: k.Created, Superseded: k.Superseded, LastUsed: k.LastUsed})
		}
		for name := range streams {
			if x := g.mem.book.Streams[ledger.Key{Sensor: s.Name, Stream: name}]; x != nil {
				o.Received += x.Received.Count()
				o.Late += x.Late
				o.Lost += x.LostRecords().Count()
				o.Missing += x.Missing().Count()
				o.Duplicates += x.Duplicates
			}
		}
		st.Sensors = append(st.Sensors, o)
	}
	return st
}

// Certificate makes the server certificate on the first start and keeps it for later starts.
func (g *Gateway) Certificate(dir string) (tls.Certificate, error) {
	certFile, keyFile := filepath.Join(dir, "gateway.crt"), filepath.Join(dir, "gateway.tlskey")
	if _, err := os.Stat(certFile); err != nil {
		priv, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
		if err != nil {
			return tls.Certificate{}, err
		}
		now := time.Now()
		t := &x509.Certificate{SerialNumber: big.NewInt(now.UnixNano()), Subject: pkix.Name{CommonName: "evidence gateway (demo)"},
			NotBefore: now.Add(-time.Hour), NotAfter: now.Add(90 * 24 * time.Hour), IsCA: true, BasicConstraintsValid: true,
			KeyUsage: x509.KeyUsageDigitalSignature | x509.KeyUsageCertSign, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
			IPAddresses: []net.IP{net.IPv4(127, 0, 0, 1)}}
		der, err := x509.CreateCertificate(rand.Reader, t, t, &priv.PublicKey, priv)
		if err != nil {
			return tls.Certificate{}, err
		}
		pk, err := x509.MarshalPKCS8PrivateKey(priv)
		if err != nil {
			return tls.Certificate{}, err
		}
		if err := os.WriteFile(keyFile, pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: pk}), 0o600); err != nil {
			return tls.Certificate{}, err
		}
		if err := os.WriteFile(certFile, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), 0o600); err != nil {
			return tls.Certificate{}, err
		}
	}
	c, err := tls.LoadX509KeyPair(certFile, keyFile)
	if err == nil {
		g.certUntil = c.Leaf.NotAfter
	}
	return c, err
}
