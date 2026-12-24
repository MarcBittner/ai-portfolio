// Package sign signs and checks the requests of the sensors: HMAC-SHA-256 over path, time, batch number and body.
package sign

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"time"
)

const Window = 5 * time.Minute

const (
	UnknownKey   = "unknown_key"
	BadSignature = "bad_signature"
	WrongTime    = "wrong_time"
	Malformed    = "malformed"
)

type Result struct {
	KeyID  string
	SentAt time.Time
	Batch  int64
	Reason string // empty when the request is good
}

func mac(secret []byte, path, sentAt, batch string, body []byte) []byte {
	h := hmac.New(sha256.New, secret)
	fmt.Fprintf(h, "v1\n%s\n%s\n%s\n", path, sentAt, batch)
	h.Write(body)
	return h.Sum(nil)
}

func Request(r *http.Request, keyID string, secret []byte, at time.Time, batch int64, body []byte) {
	sentAt, no := strconv.FormatInt(at.UnixMilli(), 10), strconv.FormatInt(batch, 10)
	r.Header.Set("X-Sent-At", sentAt)
	r.Header.Set("X-Batch", no)
	r.Header.Set("Authorization", "Sensor "+keyID+":"+hex.EncodeToString(mac(secret, r.URL.Path, sentAt, no, body)))
}

func Verify(r *http.Request, body []byte, now time.Time, secretOf func(keyID string) ([]byte, bool)) Result {
	var res Result
	auth, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Sensor ")
	id, sig, ok2 := strings.Cut(auth, ":")
	given, err := hex.DecodeString(sig)
	ms, err2 := strconv.ParseInt(r.Header.Get("X-Sent-At"), 10, 64)
	batch, err3 := strconv.ParseInt(r.Header.Get("X-Batch"), 10, 64)
	if !ok || !ok2 || err != nil || err2 != nil || err3 != nil {
		res.Reason = Malformed
		return res
	}
	res.KeyID, res.SentAt, res.Batch = id, time.UnixMilli(ms), batch
	secret, known := secretOf(id)
	if !known {
		// The same work as for a known key, so the time taken does not tell which ids exist.
		secret = make([]byte, 32)
	}
	good := hmac.Equal(given, mac(secret, r.URL.Path, r.Header.Get("X-Sent-At"), r.Header.Get("X-Batch"), body))
	switch d := now.Sub(res.SentAt); {
	case !known:
		res.Reason = UnknownKey
	case !good:
		res.Reason = BadSignature
	case d > Window || d < -Window:
		res.Reason = WrongTime
	}
	return res
}
