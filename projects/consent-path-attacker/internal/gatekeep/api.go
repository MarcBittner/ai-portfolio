// Package gatekeep is the service under attack: an invented consent service for games.
//
// Rows are always locked in the order codes, consents, sessions.
package gatekeep

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"slices"
	"strconv"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

type tag = pgconn.CommandTag

// InboxKey opens the staging copy of the parents' mail.
const InboxKey = "test-inbox-key"

type refusal struct {
	status int
	code   string
}

func (r refusal) Error() string { return r.code }

func refuse(status int, code string) error { return refusal{status, code} }

type caller struct {
	customer string
	page     *pageToken
}

func (s *Service) caller(r *http.Request) (caller, error) {
	var c caller
	if key := r.Header.Get("X-Api-Key"); key != "" {
		err := s.db.QueryRow(r.Context(), `SELECT id FROM customers WHERE api_key = $1`, key).Scan(&c.customer)
		if errors.Is(err, pgx.ErrNoRows) {
			return c, refuse(401, "unknown_api_key")
		} else if err != nil {
			return c, err
		}
	}
	if auth := r.Header.Get("Authorization"); len(auth) > 7 && auth[:7] == "Bearer " {
		var t pageToken
		err := s.db.QueryRow(r.Context(), `SELECT kind, session_id, consent_id FROM page_tokens WHERE token = $1`, auth[7:]).
			Scan(&t.Kind, &t.SessionID, &t.ConsentID)
		if errors.Is(err, pgx.ErrNoRows) {
			return c, refuse(401, "unknown_page_token")
		} else if err != nil {
			return c, err
		}
		c.page = &t
	}
	return c, nil
}

// touch says who acts on a live session: its customer's server, or the player's own page.
func (s *Service) touch(c caller, sess sessionRow) (by, customer string, err error) {
	switch {
	case c.customer != "":
		if err := s.mayTouch(c.customer, sess); err != nil {
			return "", "", err
		}
		by, customer = "server", c.customer
	case c.page != nil && c.page.Kind == "player" && c.page.SessionID == sess.ID:
		by, customer = "player", sess.Customer
	case c.page != nil:
		return "", "", refuse(403, "page_token_is_for_another_session")
	default:
		return "", "", refuse(401, "sign_in_needed")
	}
	if sess.DeletedAt != nil {
		return "", "", refuse(410, "session_deleted")
	}
	return by, customer, nil
}

func (s *Service) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { reply(w, 200, kv{"status": "ok"}) })
	m.HandleFunc("GET /staging/inbox/{consent_id}", s.do(s.inbox))
	m.HandleFunc("GET /v1/policy", s.do(s.policy))
	m.HandleFunc("POST /v1/sessions", s.do(s.startSession))
	m.HandleFunc("GET /v1/sessions/{session_id}", s.do(s.readSession))
	m.HandleFunc("DELETE /v1/sessions/{session_id}", s.do(s.deleteSession))
	m.HandleFunc("POST /v1/sessions/{session_id}/features", s.do(s.requestFeature))
	m.HandleFunc("POST /v1/sessions/{session_id}/age-check", s.do(s.reportAgeCheck))
	m.HandleFunc("POST /v1/consents", s.do(s.createConsent))
	m.HandleFunc("GET /v1/consents/{id}", s.do(s.getConsent))
	m.HandleFunc("DELETE /v1/consents/{id}", s.do(s.withdrawConsent))
	m.HandleFunc("POST /v1/consents/{id}/code", s.do(s.sendCode))
	m.HandleFunc("POST /v1/consents/{id}/decision", s.do(s.decide))
	m.HandleFunc("GET /v1/events", s.do(s.listEvents))
	m.HandleFunc("POST /v1/webhook-secret", s.do(s.rotateSecret))
	m.HandleFunc("POST /v1/webhooks/age-check", s.do(s.receiveAgeWebhook))
	return m
}

type action func(w http.ResponseWriter, r *http.Request) (int, any, error)

func (s *Service) do(a action) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, 32<<10)
		status, body, err := a(w, r)
		if ref := (refusal{}); errors.As(err, &ref) {
			reply(w, ref.status, kv{"error": ref.code})
		} else if err != nil {
			if r.Context().Err() == nil {
				log.Printf("%s %s: %v", r.Method, r.URL.Path, err)
			}
			reply(w, 500, kv{"error": "internal"})
		} else {
			reply(w, status, body)
		}
	}
}

func reply(w http.ResponseWriter, status int, body any) {
	if body == nil {
		w.WriteHeader(status)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}

func read(r *http.Request, into any) error {
	if err := json.NewDecoder(r.Body).Decode(into); err != nil && !errors.Is(err, io.EOF) {
		return refuse(422, "body_is_not_valid_json")
	}
	return nil
}

func (s *Service) tx(ctx context.Context, f func(pgx.Tx) error) error {
	return pgx.BeginFunc(ctx, s.db, f)
}

func (s *Service) policy(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	country := r.URL.Query().Get("country")
	limit, ok := consentAge[country]
	if !ok {
		return 0, nil, refuse(422, "unknown_country")
	}
	return 200, kv{"country": country, "consent_age": limit, "features": features}, nil
}

func (s *Service) startSession(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	if c.customer == "" {
		return 0, nil, refuse(401, "api_key_needed")
	}
	var in struct {
		BirthDate string `json:"birth_date"`
		Country   string `json:"country"`
		AskFor    string `json:"ask_for"`
	}
	if err := read(r, &in); err != nil {
		return 0, nil, err
	}
	birth, err := time.Parse(time.DateOnly, in.BirthDate)
	if err != nil || birth.After(time.Now()) {
		return 0, nil, refuse(422, "birth_date")
	}
	if _, ok := consentAge[in.Country]; !ok {
		return 0, nil, refuse(422, "unknown_country")
	}
	if in.AskFor != "" && !slices.Contains(features, in.AskFor) {
		return 0, nil, refuse(422, "unknown_feature")
	}
	sess := sessionRow{ID: newID("ses_"), Customer: c.customer, Country: in.Country, AgeCheck: "none", Birth: &birth, Version: 1}
	token := newID("pt_")
	var consentID string
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		who := decidedBy(sess.band(), "none", in.AskFor)
		if in.AskFor != "" && who == "player" {
			sess.Enabled = []string{in.AskFor}
		}
		if _, err := tx.Exec(r.Context(), `INSERT INTO sessions (id, customer, birth_date, country, enabled) VALUES ($1,$2,$3,$4,$5)`,
			sess.ID, sess.Customer, birth, sess.Country, append([]string{}, sess.Enabled...)); err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `INSERT INTO page_tokens VALUES ($1, 'player', $2, '')`, token, sess.ID); err != nil {
			return err
		}
		if err := event(r.Context(), tx, sess.ID, "session.started", kv{"customer": c.customer, "by": "server"}); err != nil {
			return err
		}
		if len(sess.Enabled) > 0 {
			return event(r.Context(), tx, sess.ID, "feature.enabled", kv{"customer": c.customer, "by": "player", "feature": in.AskFor})
		}
		if in.AskFor != "" && who == "parent" {
			consentID, err = s.askParent(r.Context(), tx, sess, in.AskFor, "server", c.customer)
			return err
		}
		return nil
	})
	if err != nil {
		return 0, nil, err
	}
	out := sess.view()
	out["page_token"] = token
	if consentID != "" {
		out["consent_id"] = consentID
	}
	return 201, out, nil
}

func (s *Service) readSession(w http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	sess, err := readSession(r.Context(), s.db, r.PathValue("session_id"), "")
	if err != nil {
		return 0, nil, err
	}
	by, customer, err := s.touch(c, sess)
	if err != nil {
		return 0, nil, err
	}
	status, etag := 200, sess.tag()
	if r.Header.Get("If-None-Match") == etag {
		status = 304
	}
	if err := event(r.Context(), s.db, sess.ID, "session.read",
		kv{"customer": customer, "by": by, "status": status, "etag": etag}); err != nil {
		return 0, nil, err
	}
	w.Header().Set("ETag", etag)
	if status == 304 {
		return 304, nil, nil
	}
	return 200, sess.view(), nil
}

func (s *Service) deleteSession(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	id := r.PathValue("session_id")
	return 204, nil, s.tx(r.Context(), func(tx pgx.Tx) error {
		if _, err := tx.Exec(r.Context(), `SELECT id FROM consents WHERE session_id = $1 ORDER BY id FOR UPDATE`, id); err != nil {
			return err
		}
		sess, err := readSession(r.Context(), tx, id, "FOR UPDATE")
		if err != nil {
			return err
		}
		by, customer, err := s.touch(c, sess)
		if err != nil {
			return err
		}
		if by != "server" {
			return refuse(403, "only_the_server_may_delete")
		}
		if _, err := tx.Exec(r.Context(), `UPDATE sessions SET deleted_at = clock_timestamp(), birth_date = NULL,
			enabled = '{}', age_check = 'none', version = version + 1 WHERE id = $1`, id); err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `DELETE FROM age_results WHERE session_id = $1`, id); err != nil {
			return err
		}
		return event(r.Context(), tx, id, "session.deleted", kv{"customer": customer, "by": by})
	})
}

func (s *Service) enable(ctx context.Context, tx pgx.Tx, sessionID, feature string, data kv) error {
	if _, err := tx.Exec(ctx, `UPDATE sessions SET enabled = array_append(array_remove(enabled, $2), $2), version = version + 1
		WHERE id = $1`, sessionID, feature); err != nil {
		return err
	}
	data["feature"] = feature
	return event(ctx, tx, sessionID, "feature.enabled", data)
}

func (s *Service) requestFeature(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	var in struct {
		Feature   string `json:"feature"`
		ConsentID string `json:"consent_id"`
	}
	if err := read(r, &in); err != nil {
		return 0, nil, err
	}
	if !slices.Contains(features, in.Feature) {
		return 0, nil, refuse(422, "unknown_feature")
	}
	status, out := 200, kv{"feature": in.Feature, "enabled": true}
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		var consent consentRow
		if in.ConsentID != "" {
			if consent, err = readConsent(r.Context(), tx, in.ConsentID, "FOR UPDATE"); err != nil {
				return err
			}
		}
		sess, err := readSession(r.Context(), tx, r.PathValue("session_id"), "FOR UPDATE")
		if err != nil {
			return err
		}
		by, customer, err := s.touch(c, sess)
		if err != nil {
			return err
		}
		who := kv{"customer": customer, "by": by}
		switch decidedBy(sess.band(), sess.AgeCheck, in.Feature) {
		case "not_allowed":
			return refuse(403, "feature_not_allowed_at_this_age")
		case "parent":
			if in.ConsentID == "" {
				status, out = 202, kv{"feature": in.Feature, "enabled": slices.Contains(sess.Enabled, in.Feature), "needs": "parent"}
				return nil
			}
			if err := s.consentCovers(consent, sess.ID, in.Feature); err != nil {
				return err
			}
			who["consent_id"] = consent.ID
		}
		return s.enable(r.Context(), tx, sess.ID, in.Feature, who)
	})
	return status, out, err
}

func (s *Service) applyAge(ctx context.Context, tx pgx.Tx, sess sessionRow, result string, who kv) error {
	if result == "waiting" || (result == sess.AgeCheck && sess.DeletedAt == nil) {
		return nil
	}
	keep := []string{}
	for _, f := range sess.Enabled {
		if result == "passed" || decidedBy(sess.band(), result, f) == "player" {
			keep = append(keep, f)
		}
	}
	if _, err := tx.Exec(ctx, `UPDATE sessions SET age_check = $2, enabled = $3, deleted_at = NULL, version = version + 1
		WHERE id = $1`, sess.ID, result, keep); err != nil {
		return err
	}
	who["result"] = result
	return event(ctx, tx, sess.ID, "age."+result, who)
}

func (s *Service) reportAgeCheck(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	var in struct {
		Result string `json:"result"`
	}
	if err := read(r, &in); err != nil {
		return 0, nil, err
	}
	if in.Result != "passed" && in.Result != "failed" {
		return 0, nil, refuse(422, "result")
	}
	var result string
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		sess, err := readSession(r.Context(), tx, r.PathValue("session_id"), "FOR UPDATE")
		if err != nil {
			return err
		}
		by, customer, err := s.touch(c, sess)
		if err != nil {
			return err
		}
		if result, err = s.ageResult(r.Context(), tx, sess.ID, in.Result); err != nil {
			return err
		}
		return s.applyAge(r.Context(), tx, sess, result, kv{"customer": customer, "by": by})
	})
	return 200, kv{"age_check": result}, err
}

func (s *Service) askParent(ctx context.Context, tx pgx.Tx, sess sessionRow, feature, by, customer string) (string, error) {
	id := newID("con_")
	if _, err := tx.Exec(ctx, `INSERT INTO consents (id, session_id, feature) VALUES ($1, $2, $3)`, id, sess.ID, feature); err != nil {
		return "", err
	}
	if err := event(ctx, tx, sess.ID, "consent.requested",
		kv{"customer": customer, "by": by, "consent_id": id, "feature": feature}); err != nil {
		return "", err
	}
	return id, s.mailCode(ctx, tx, sess.ID, id)
}

func (s *Service) mailCode(ctx context.Context, tx pgx.Tx, sessionID, consentID string) error {
	codeID := newID("code_")
	if _, err := tx.Exec(ctx, `INSERT INTO codes (id, consent_id, code) VALUES ($1, $2, $3)`, codeID, consentID, newID("")[:8]); err != nil {
		return err
	}
	return event(ctx, tx, sessionID, "code.sent", kv{"consent_id": consentID, "code_id": codeID})
}

func (s *Service) createConsent(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	var in struct {
		SessionID string `json:"session_id"`
		Feature   string `json:"feature"`
	}
	if err := read(r, &in); err != nil {
		return 0, nil, err
	}
	if !slices.Contains(features, in.Feature) {
		return 0, nil, refuse(422, "unknown_feature")
	}
	var id string
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		sess, err := readSession(r.Context(), tx, in.SessionID, "FOR UPDATE")
		if err != nil {
			return err
		}
		by, customer, err := s.touch(c, sess)
		if err != nil {
			return err
		}
		if decidedBy(sess.band(), sess.AgeCheck, in.Feature) != "parent" {
			return refuse(409, "a_parent_does_not_decide_this")
		}
		id, err = s.askParent(r.Context(), tx, sess, in.Feature, by, customer)
		return err
	})
	return 201, kv{"consent_id": id, "session_id": in.SessionID, "feature": in.Feature, "status": "pending"}, err
}

// forConsent finds a consent and says who is asking about it.
func (s *Service) forConsent(r *http.Request) (consentRow, caller, string, string, error) {
	c, err := s.caller(r)
	if err != nil {
		return consentRow{}, c, "", "", err
	}
	consent, err := readConsent(r.Context(), s.db, r.PathValue("id"), "")
	if err != nil {
		return consent, c, "", "", err
	}
	sess, err := readSession(r.Context(), s.db, consent.SessionID, "")
	if err != nil {
		return consent, c, "", "", err
	}
	if c.page != nil && c.page.Kind == "parent" && c.page.ConsentID == consent.ID {
		if sess.DeletedAt != nil {
			return consent, c, "", "", refuse(410, "session_deleted")
		}
		return consent, c, "parent", sess.Customer, nil
	}
	by, customer, err := s.touch(c, sess)
	return consent, c, by, customer, err
}

func (s *Service) getConsent(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, _, _, _, err := s.forConsent(r)
	return 200, kv{"consent_id": c.ID, "session_id": c.SessionID, "feature": c.Feature, "status": c.Status}, err
}

// lockSession takes the session after its consent and refuses if it was deleted meanwhile.
func lockSession(ctx context.Context, tx pgx.Tx, id string) (sessionRow, error) {
	sess, err := readSession(ctx, tx, id, "FOR UPDATE")
	if err == nil && sess.DeletedAt != nil {
		err = refuse(410, "session_deleted")
	}
	return sess, err
}

func (s *Service) withdrawConsent(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, _, by, customer, err := s.forConsent(r)
	if err != nil {
		return 0, nil, err
	}
	if by == "player" {
		return 0, nil, refuse(403, "a_player_cannot_withdraw_consent")
	}
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		c, err := readConsent(r.Context(), tx, c.ID, "FOR UPDATE")
		if err != nil {
			return err
		}
		if c.Status == "withdrawn" {
			return refuse(409, "consent_already_withdrawn")
		}
		sess, err := lockSession(r.Context(), tx, c.SessionID)
		if err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `UPDATE consents SET status = 'withdrawn' WHERE id = $1`, c.ID); err != nil {
			return err
		}
		if err := s.audit(r.Context(), tx, c.SessionID, "consent withdrawn"); err != nil {
			return err
		}
		if decidedBy(sess.band(), sess.AgeCheck, c.Feature) == "parent" {
			if err := s.switchOff(r.Context(), tx, c.SessionID, c.Feature); err != nil {
				return err
			}
		}
		return event(r.Context(), tx, c.SessionID, "consent.withdrawn",
			kv{"customer": customer, "by": by, "consent_id": c.ID, "feature": c.Feature})
	})
	return 200, kv{"consent_id": c.ID, "status": "withdrawn"}, err
}

func (s *Service) sendCode(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, _, _, _, err := s.forConsent(r)
	if err != nil {
		return 0, nil, err
	}
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		if _, err := tx.Exec(r.Context(), `UPDATE codes SET void = true WHERE consent_id = $1`, c.ID); err != nil {
			return err
		}
		c, err := readConsent(r.Context(), tx, c.ID, "FOR UPDATE")
		if err != nil {
			return err
		}
		if c.Status == "withdrawn" {
			return refuse(409, "consent_already_withdrawn")
		}
		return s.mailCode(r.Context(), tx, c.SessionID, c.ID)
	})
	return 202, kv{"consent_id": c.ID, "sent": true}, err
}

func (s *Service) decide(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	caller, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	var in struct {
		Decision string `json:"decision"`
		Code     string `json:"code"`
	}
	if err := read(r, &in); err != nil {
		return 0, nil, err
	}
	status := map[string]string{"approve": "approved", "refuse": "refused"}[in.Decision]
	if status == "" {
		return 0, nil, refuse(422, "decision")
	}
	token := newID("pt_")
	id := r.PathValue("id")
	err = s.tx(r.Context(), func(tx pgx.Tx) error {
		c, err := readConsent(r.Context(), tx, id, "")
		if err != nil {
			return err
		}
		switch {
		case in.Code != "":
			err = s.useCode(r.Context(), tx, c, in.Code)
		case caller.page != nil:
			err = s.tokenMayDecide(*caller.page, c)
		default:
			err = refuse(401, "a_code_or_a_parent_page_is_needed")
		}
		if err != nil {
			return err
		}
		if c, err = s.readForDecision(r.Context(), tx, id); err != nil {
			return err
		}
		if c.Status == "withdrawn" {
			return refuse(409, "consent_already_withdrawn")
		}
		if err := s.audit(r.Context(), tx, c.SessionID, "parent decision: "+in.Decision); err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `UPDATE consents SET status = $2 WHERE id = $1`, id, status); err != nil {
			return err
		}
		sess, err := lockSession(r.Context(), tx, c.SessionID)
		if err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `INSERT INTO page_tokens VALUES ($1, 'parent', $2, $3)`, token, c.SessionID, id); err != nil {
			return err
		}
		if c.Status == status {
			return nil
		}
		who := kv{"customer": sess.Customer, "by": "parent", "consent_id": id, "feature": c.Feature}
		if err := event(r.Context(), tx, c.SessionID, "consent."+status, who); err != nil {
			return err
		}
		if decidedBy(sess.band(), sess.AgeCheck, c.Feature) != "parent" {
			return nil
		}
		if status == "approved" {
			return s.enable(r.Context(), tx, c.SessionID, c.Feature, who)
		}
		_, err = tx.Exec(r.Context(), `UPDATE sessions SET enabled = array_remove(enabled, $2), version = version + 1 WHERE id = $1`,
			c.SessionID, c.Feature)
		return err
	})
	return 200, kv{"consent_id": id, "status": status, "page_token": token}, err
}

func (s *Service) listEvents(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	if c.customer == "" {
		return 0, nil, refuse(401, "api_key_needed")
	}
	sess, err := readSession(r.Context(), s.db, r.URL.Query().Get("session_id"), "")
	if err != nil {
		return 0, nil, err
	}
	if err := s.mayTouch(c.customer, sess); err != nil {
		return 0, nil, err
	}
	rows, err := s.db.Query(r.Context(), `SELECT seq, type, data FROM events WHERE session_id = $1 ORDER BY seq`, sess.ID)
	if err != nil {
		return 0, nil, err
	}
	defer rows.Close()
	list := []kv{}
	for rows.Next() {
		var seq int64
		var kind string
		data := kv{}
		if err := rows.Scan(&seq, &kind, &data); err != nil {
			return 0, nil, err
		}
		data["seq"], data["type"], data["session_id"] = seq, kind, sess.ID
		list = append(list, data)
	}
	return 200, kv{"events": list}, rows.Err()
}

func (s *Service) rotateSecret(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	c, err := s.caller(r)
	if err != nil {
		return 0, nil, err
	}
	if c.customer == "" {
		return 0, nil, refuse(401, "api_key_needed")
	}
	secret := newID("whs_")
	return 200, kv{"webhook_secret": secret, "old_secret_valid_for": "24h"}, s.tx(r.Context(), func(tx pgx.Tx) error {
		if _, err := tx.Exec(r.Context(), `DELETE FROM webhook_secrets WHERE customer = $1 AND retired_at < now() - interval '24 hours'`, c.customer); err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `UPDATE webhook_secrets SET retired_at = now() WHERE customer = $1 AND retired_at IS NULL`, c.customer); err != nil {
			return err
		}
		_, err := tx.Exec(r.Context(), `INSERT INTO webhook_secrets VALUES ($1, $2)`, c.customer, secret)
		return err
	})
}

func (s *Service) receiveAgeWebhook(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	raw, err := io.ReadAll(r.Body)
	if err != nil {
		return 0, nil, refuse(422, "body")
	}
	m := message{Signature: r.Header.Get("X-Signature")}
	stamp := r.Header.Get("X-Signed-At")
	millis, err := strconv.ParseInt(stamp, 10, 64)
	if err != nil || m.Signature == "" {
		return 0, nil, refuse(401, "signature_needed")
	}
	m.SignedAt = time.UnixMilli(millis)
	var in struct {
		SessionID string `json:"session_id"`
		Result    string `json:"result"`
	}
	if json.Unmarshal(raw, &in) != nil || (in.Result != "passed" && in.Result != "failed") {
		return 0, nil, refuse(422, "result")
	}
	m.SessionID, m.Result = in.SessionID, in.Result
	return 204, nil, s.tx(r.Context(), func(tx pgx.Tx) error {
		sess, err := readSession(r.Context(), tx, m.SessionID, "FOR UPDATE")
		if err != nil {
			return err
		}
		if ok, err := signed(r.Context(), tx, sess.Customer, stamp, raw, m.Signature); err != nil {
			return err
		} else if !ok {
			return refuse(401, "signature_is_wrong")
		}
		apply, err := s.admitMessage(r.Context(), tx, m, sess)
		if err != nil || !apply {
			return err
		}
		if _, err := tx.Exec(r.Context(), `INSERT INTO messages VALUES ($1, $2) ON CONFLICT DO NOTHING`, m.Signature, sess.ID); err != nil {
			return err
		}
		if _, err := tx.Exec(r.Context(), `INSERT INTO age_results VALUES ($1, $2)
			ON CONFLICT (session_id) DO UPDATE SET result = EXCLUDED.result`, sess.ID, m.Result); err != nil {
			return err
		}
		who := kv{"customer": sess.Customer, "by": "age-partner", "result": m.Result}
		if err := event(r.Context(), tx, sess.ID, "age_result.received", who); err != nil {
			return err
		}
		return s.applyAge(r.Context(), tx, sess, m.Result, who)
	})
}

func signed(ctx context.Context, tx pgx.Tx, customer, stamp string, body []byte, signature string) (bool, error) {
	rows, err := tx.Query(ctx, `SELECT secret FROM webhook_secrets WHERE customer = $1`, customer)
	if err != nil {
		return false, err
	}
	secrets, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil {
		return false, err
	}
	for _, secret := range secrets {
		mac := hmac.New(sha256.New, []byte(secret))
		mac.Write([]byte(stamp + "."))
		mac.Write(body)
		if hmac.Equal([]byte(hex.EncodeToString(mac.Sum(nil))), []byte(signature)) {
			return true, nil
		}
	}
	return false, nil
}

func (s *Service) inbox(_ http.ResponseWriter, r *http.Request) (int, any, error) {
	if !hmac.Equal([]byte(r.Header.Get("X-Inbox-Key")), []byte(InboxKey)) {
		return 0, nil, refuse(401, "inbox_key_needed")
	}
	var code string
	err := s.db.QueryRow(r.Context(), `SELECT code FROM codes WHERE consent_id = $1 ORDER BY sent DESC LIMIT 1`, r.PathValue("consent_id")).Scan(&code)
	if errors.Is(err, pgx.ErrNoRows) {
		return 0, nil, refuse(404, "no_mail")
	}
	return 200, kv{"code": code}, err
}
