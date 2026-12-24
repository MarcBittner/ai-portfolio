package gatekeep

import (
	"context"
	_ "embed"
	"time"

	"github.com/jackc/pgx/v5"
)

// BranchSource is this file. The page cuts its diffs from it, between ">>> hole branch" and "<<<",
// so a diff on the page is always the code that ran.
//
//go:embed branches.go
var BranchSource string

const messageWindow = 5 * time.Minute

func (s *Service) consentCovers(c consentRow, sessionID, feature string) error {
	if s.flags.mode("swapped-consent") == Open {
		// >>> swapped-consent open
		if c.Status != "approved" || c.Feature != feature {
			return refuse(409, "consent_not_approved")
		}
		return nil
		// <<<
	}
	// >>> swapped-consent closed
	if c.SessionID != sessionID {
		return refuse(403, "consent_is_for_another_session")
	}
	if c.Status != "approved" || c.Feature != feature {
		return refuse(409, "consent_not_approved")
	}
	return nil
	// <<<
}

func (s *Service) useCode(ctx context.Context, tx pgx.Tx, c consentRow, given string) error {
	switch s.flags.mode("code-used-twice") {
	case Open:
		// >>> code-used-twice open
		code, err := readCode(ctx, tx, c.ID, given, "")
		if err != nil {
			return err
		}
		if code.Used {
			return refuse(409, "code_already_used")
		}
		if err := s.audit(ctx, tx, c.SessionID, "parent code read"); err != nil {
			return err
		}
		return s.markUsed(ctx, tx, c, code)
		// <<<
	case CheckTwice:
		// >>> code-used-twice check-twice
		code, err := readCode(ctx, tx, c.ID, given, "")
		if err != nil {
			return err
		}
		if code.Used {
			return refuse(409, "code_already_used")
		}
		if err := s.audit(ctx, tx, c.SessionID, "parent code read"); err != nil {
			return err
		}
		if code, err = readCode(ctx, tx, c.ID, given, ""); err != nil {
			return err
		}
		if code.Used {
			return refuse(409, "code_already_used")
		}
		return s.markUsed(ctx, tx, c, code)
		// <<<
	}
	// >>> code-used-twice closed
	code, err := readCode(ctx, tx, c.ID, given, "FOR UPDATE")
	if err != nil {
		return err
	}
	if code.Used {
		return refuse(409, "code_already_used")
	}
	if err := s.audit(ctx, tx, c.SessionID, "parent code read"); err != nil {
		return err
	}
	return s.markUsed(ctx, tx, c, code)
	// <<<
}

func (s *Service) readForDecision(ctx context.Context, tx pgx.Tx, consentID string) (consentRow, error) {
	if s.flags.mode("late-yes") == Open {
		// >>> late-yes open
		return readConsent(ctx, tx, consentID, "")
		// <<<
	}
	// >>> late-yes closed
	return readConsent(ctx, tx, consentID, "FOR UPDATE")
	// <<<
}

func (s *Service) tokenMayDecide(t pageToken, c consentRow) error {
	if s.flags.mode("child-is-parent") == Open {
		// >>> child-is-parent open
		if t.SessionID != c.SessionID {
			return refuse(403, "page_token_is_for_another_session")
		}
		return nil
		// <<<
	}
	// >>> child-is-parent closed
	if t.Kind != "parent" {
		return refuse(403, "page_token_is_not_a_parent_token")
	}
	if t.ConsentID != c.ID {
		return refuse(403, "page_token_is_for_another_consent")
	}
	return nil
	// <<<
}

func (s *Service) ageResult(ctx context.Context, tx pgx.Tx, sessionID, told string) (string, error) {
	if s.flags.mode("browser-says-yes") == Open {
		// >>> browser-says-yes open
		return told, nil
		// <<<
	}
	// >>> browser-says-yes closed
	return recordedResult(ctx, tx, sessionID)
	// <<<
}

func (s *Service) admitMessage(ctx context.Context, tx pgx.Tx, m message, sess sessionRow) (apply bool, err error) {
	seen, err := messageSeen(ctx, tx, m)
	if err != nil {
		return false, err
	}
	if s.flags.mode("old-news") == Open {
		// >>> old-news open
		if seen {
			return true, nil // the partner did not get our answer and sent it again
		}
		if sess.DeletedAt != nil {
			return false, refuse(410, "session_deleted")
		}
		return true, nil
		// <<<
	}
	// >>> old-news closed
	if time.Since(m.SignedAt).Abs() > messageWindow {
		return false, refuse(409, "message_too_old")
	}
	if sess.DeletedAt != nil {
		return false, refuse(410, "session_deleted")
	}
	return !seen, nil
	// <<<
}

func (s *Service) mayTouch(customer string, sess sessionRow) error {
	if s.flags.mode("wrong-customer") == Open {
		// >>> wrong-customer open
		return nil
		// <<<
	}
	// >>> wrong-customer closed
	if customer != sess.Customer {
		return refuse(404, "no_such_session")
	}
	return nil
	// <<<
}

func (s *Service) switchOff(ctx context.Context, tx pgx.Tx, sessionID, feature string) error {
	if s.flags.mode("stale-tag") == Open {
		// >>> stale-tag open
		_, err := tx.Exec(ctx, `UPDATE sessions SET enabled = array_remove(enabled, $2)
			WHERE id = $1`, sessionID, feature)
		return err
		// <<<
	}
	// >>> stale-tag closed
	_, err := tx.Exec(ctx, `UPDATE sessions SET enabled = array_remove(enabled, $2), version = version + 1
		WHERE id = $1`, sessionID, feature)
	return err
	// <<<
}
