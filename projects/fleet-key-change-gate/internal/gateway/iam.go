package gateway

import (
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"

	"fleetgate/internal/wire"
)

// MaxKeys is the limit AWS sets for the access keys of one user, applied here per sensor.
const MaxKeys = 2

type iamError struct {
	status int
	code   string
	text   string
}

func (e *iamError) Error() string { return e.code + ": " + e.text }

const idLetters = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

func randomText(n int) string {
	b := make([]byte, n)
	rand.Read(b)
	for i := range b {
		b[i] = idLetters[int(b[i])%len(idLetters)]
	}
	return string(b)
}

func newSecret() []byte {
	b := make([]byte, 32)
	rand.Read(b)
	return b
}

func (g *Gateway) insertKey(tx *sql.Tx, k *key) error {
	for _, o := range g.mem.keys {
		if o.Sensor == k.Sensor && o.Superseded.IsZero() {
			o.Superseded = k.Created
			if _, err := tx.Exec(`UPDATE keys SET superseded = ? WHERE id = ?`, millis(o.Superseded), o.ID); err != nil {
				return err
			}
		}
	}
	g.mem.keys[k.ID] = k
	_, err := tx.Exec(`INSERT INTO keys(id, user, sensor, secret, created) VALUES(?, ?, ?, ?, ?)`, k.ID, k.User, k.Sensor, k.Secret, millis(k.Created))
	return err
}

// iam answers the few calls that a Terraform apply of the sample plans would make. It is a stand-in, not AWS.
func (g *Gateway) iam(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, 4096)
	if err := r.ParseForm(); err != nil {
		reply(w, 400, wire.Problem{Error: "MalformedInput"})
		return
	}
	user, newName, sensorName, keyID := r.Form.Get("UserName"), r.Form.Get("NewUserName"), r.Form.Get("Sensor"), r.Form.Get("AccessKeyId")
	g.mu.Lock()
	defer g.mu.Unlock()
	var out any = map[string]string{}
	err := g.change(func(tx *sql.Tx) error {
		owner, exists := g.mem.users[user]
		action := r.Form.Get("Action")
		if !exists && action != "CreateUser" {
			return &iamError{404, "NoSuchEntity", "no user " + user}
		}
		switch action {
		case "CreateUser":
			if exists || user == "" {
				return &iamError{409, "EntityAlreadyExists", "user " + user}
			}
			if g.mem.sensors[sensorName] == nil {
				return &iamError{404, "NoSuchEntity", "no sensor " + sensorName}
			}
			g.mem.users[user] = sensorName
			_, err := tx.Exec(`INSERT INTO users(name, sensor) VALUES(?, ?)`, user, sensorName)
			return err
		case "TagUser":
			return nil
		case "UpdateUser":
			if _, taken := g.mem.users[newName]; taken || newName == "" {
				return &iamError{409, "EntityAlreadyExists", "user " + newName}
			}
			delete(g.mem.users, user)
			g.mem.users[newName] = owner
			for _, k := range g.mem.keys {
				if k.User == user {
					k.User = newName
				}
			}
			if _, err := tx.Exec(`UPDATE users SET name = ? WHERE name = ?`, newName, user); err != nil {
				return err
			}
			_, err := tx.Exec(`UPDATE keys SET user = ? WHERE user = ?`, newName, user)
			return err
		case "DeleteUser":
			for _, k := range g.mem.keys {
				if k.User == user {
					return &iamError{409, "DeleteConflict", "user " + user + " still has an access key"}
				}
			}
			delete(g.mem.users, user)
			_, err := tx.Exec(`DELETE FROM users WHERE name = ?`, user)
			return err
		case "CreateAccessKey":
			n := 0
			for _, k := range g.mem.keys {
				if k.Sensor == owner {
					n++
				}
			}
			if n >= MaxKeys {
				return &iamError{409, "LimitExceeded", fmt.Sprintf("sensor %s already has %d keys", owner, MaxKeys)}
			}
			k := &key{ID: "DEMO" + randomText(12), User: user, Sensor: owner, Secret: newSecret(), Created: g.now()}
			out = map[string]string{"AccessKeyId": k.ID}
			return g.insertKey(tx, k)
		case "DeleteAccessKey":
			k := g.mem.keys[keyID]
			if k == nil || k.User != user {
				return &iamError{404, "NoSuchEntity", "no key " + keyID + " of user " + user}
			}
			delete(g.mem.keys, keyID)
			if _, err := tx.Exec(`DELETE FROM keys WHERE id = ?`, keyID); err != nil {
				return err
			}
			// If the newest key goes, the one before it is the present key again.
			if left := g.newestKey(k.Sensor); left != nil && !left.Superseded.IsZero() {
				left.Superseded = time.Time{}
				_, err := tx.Exec(`UPDATE keys SET superseded = 0 WHERE id = ?`, left.ID)
				return err
			}
			return nil
		}
		return &iamError{400, "InvalidAction", action}
	})
	var known *iamError
	switch {
	case errors.As(err, &known):
		reply(w, known.status, wire.Problem{Error: known.code, Reason: known.text})
	case err != nil:
		reply(w, 500, wire.Problem{Error: "store", Reason: err.Error()})
	default:
		reply(w, 200, out)
	}
}

const codeLife = 5 * time.Minute

func hashCode(sensor, code string) []byte {
	h := sha256.Sum256([]byte(sensor + "\n" + strings.ToUpper(strings.TrimSpace(code))))
	return h[:]
}

// issueCode makes a one-time enrolment code. It travels to the sensor over another channel.
func (g *Gateway) issueCode(w http.ResponseWriter, r *http.Request) {
	name := r.FormValue("sensor")
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.mem.sensors[name] == nil {
		reply(w, 404, wire.Problem{Error: "no such sensor"})
		return
	}
	code := randomText(10)
	err := g.change(func(tx *sql.Tx) error {
		_, err := tx.Exec(`INSERT OR REPLACE INTO codes(sensor, hash, expires, tries) VALUES(?, ?, ?, 0)`, name, hashCode(name, code), millis(g.now().Add(codeLife)))
		return err
	})
	if err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	reply(w, 200, wire.Enrol{Sensor: name, Code: code})
}

// enrol trades a code for the newest key of the sensor. A code works once, and dies after five wrong tries.
func (g *Gateway) enrol(w http.ResponseWriter, r *http.Request) {
	var in wire.Enrol
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in) != nil {
		reply(w, 400, wire.Problem{Error: "malformed"})
		return
	}
	g.mu.Lock()
	defer g.mu.Unlock()
	var hash []byte
	var expires int64
	var tries int
	err := g.db.QueryRow(`SELECT hash, expires, tries FROM codes WHERE sensor = ?`, in.Sensor).Scan(&hash, &expires, &tries)
	good := err == nil && tries < 5 && g.now().Before(fromMillis(expires)) && subtle.ConstantTimeCompare(hash, hashCode(in.Sensor, in.Code)) == 1
	k := g.newestKey(in.Sensor)
	if !good || k == nil {
		g.change(func(tx *sql.Tx) error {
			_, err := tx.Exec(`UPDATE codes SET tries = tries + 1 WHERE sensor = ?`, in.Sensor)
			return err
		})
		g.rejects["bad_code"]++
		reply(w, 403, wire.Problem{Error: "enrolment refused", Reason: "bad_code"})
		return
	}
	if err := g.change(func(tx *sql.Tx) error {
		_, err := tx.Exec(`DELETE FROM codes WHERE sensor = ?`, in.Sensor)
		return err
	}); err != nil {
		reply(w, 500, wire.Problem{Error: "store"})
		return
	}
	reply(w, 200, wire.Settings{Key: &wire.NewKey{ID: k.ID, Secret: hex.EncodeToString(k.Secret)}})
}

func (g *Gateway) newestKey(sensor string) *key {
	var best *key
	for _, k := range g.mem.keys {
		if k.Sensor != sensor {
			continue
		}
		if best == nil || k.Superseded.IsZero() || !best.Superseded.IsZero() && k.Superseded.After(best.Superseded) {
			best = k
		}
	}
	return best
}
