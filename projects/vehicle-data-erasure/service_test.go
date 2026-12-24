package main

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func readable(s *Service, store, owner string) int {
	for _, v := range s.State().Stores {
		if v.Name == store {
			return v.Readable[owner]
		}
	}
	return -1
}

func TestSaleErasesOnlyThePreviousOwner(t *testing.T) {
	s := NewService()
	r, err := s.Create(TypeSale, "own-dana", soldVIN)
	if err != nil || r.Status != StatusDone || len(r.Receipt) != 64 {
		t.Fatalf("got %v %+v", err, r)
	}
	for _, store := range []string{"trip-history", "voice-transcripts", "phone-keys", "backup-archive"} {
		if n := readable(s, store, "own-dana"); n != 0 {
			t.Errorf("%s still has %d readable records", store, n)
		}
		if readable(s, store, "own-sam") == 0 {
			t.Errorf("%s lost the new owner's records", store)
		}
	}
}

func TestBackupCopiesBecomeUnreadableNotDeleted(t *testing.T) {
	s := NewService()
	before := len(s.stores[6].Records)
	if _, err := s.Create(TypeDelete, "own-dana", soldVIN); err != nil {
		t.Fatal(err)
	}
	if len(s.stores[6].Records) != before || readable(s, "backup-archive", "own-dana") != 0 {
		t.Fatal("backup should keep its bytes and lose the key")
	}
}

func TestOfflineStoreBlocksReceiptAndKeyUntilRetry(t *testing.T) {
	s := NewService()
	if err := s.SetFault("voice-transcripts", FaultOffline); err != nil {
		t.Fatal(err)
	}
	r, _ := s.Create(TypeDelete, "own-dana", soldVIN)
	if r.Status != StatusWaiting || r.Receipt != "" || readable(s, "backup-archive", "own-dana") == 0 {
		t.Fatalf("got %+v", r)
	}
	if _, err := s.Create(TypeDelete, "own-dana", soldVIN); err != ErrOpen {
		t.Fatalf("duplicate request: %v", err)
	}
	if err := s.SetFault("voice-transcripts", FaultNone); err != nil {
		t.Fatal(err)
	}
	r, _ = s.Retry(r.ID)
	if r.Status != StatusDone || r.Receipt == "" || readable(s, "backup-archive", "own-dana") != 0 {
		t.Fatalf("got %+v", r)
	}
}

func TestStoreThatKeepsDataIsCaughtByReRead(t *testing.T) {
	for _, store := range []string{"marketing-profile", "charging-bills", "backup-archive"} {
		s := NewService()
		if err := s.SetFault(store, FaultKeeps); err != nil {
			t.Fatal(err)
		}
		r, _ := s.Create(TypeDelete, "own-dana", soldVIN)
		if r.Status != StatusWaiting || r.Receipt != "" {
			t.Errorf("%s: a store that kept data passed: %+v", store, r)
		}
	}
}

func TestCopyRequestReturnsOnlyTheAskersData(t *testing.T) {
	s := NewService()
	r, err := s.Create(TypeCopy, "own-sam", soldVIN)
	if err != nil || r.Status != StatusDone {
		t.Fatal(err, r)
	}
	all := ""
	for _, v := range r.Export {
		all += strings.Join(v, " ")
	}
	if !strings.Contains(all, "Elm Ave") || strings.Contains(all, "Maple") {
		t.Fatalf("export: %q", all)
	}
}

func TestStandard(t *testing.T) {
	for _, st := range newStores() {
		if f := Review(st.Spec); len(f) != 0 {
			t.Errorf("%s: %v", st.Name, f)
		}
	}
	bad := Spec{Name: "cabin-clips", Fields: []Field{{"video", Sensitive}, {"seat", ""}}, RetentionDays: 900, OnErase: Deidentify}
	got := map[string]bool{}
	for _, f := range Review(bad) {
		got[f.Rule[:2]] = true
	}
	for _, rule := range []string{"P1", "P2", "P3", "P5"} {
		if !got[rule] {
			t.Errorf("missing %s in %v", rule, Review(bad))
		}
	}
	if f := Review(Spec{Fields: []Field{{"a", Personal}}, RetentionDays: 1}); len(f) != 1 || f[0].Rule != "P4 erasure" {
		t.Errorf("got %v", f)
	}
}

func TestHTTP(t *testing.T) {
	h := routes(NewService())
	do := func(method, path, body string) (int, string) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code, w.Body.String()
	}
	for _, c := range []struct {
		method, path, body string
		want               int
	}{
		{"GET", "/health", "", 200},
		{"GET", "/", "", 200},
		{"GET", "/api/state", "", 200},
		{"POST", "/api/requests", `{"type":"sale","owner":"own-dana","vin":"VIN-DEMO-4471"}`, 201},
		{"POST", "/api/requests", `{"type":"sale","owner":"own-dana","vin":"nope"}`, 400},
		{"POST", "/api/requests/99/retry", "", 404},
		{"POST", "/api/stores/nope/fault", `{"mode":"offline"}`, 404},
		{"POST", "/api/review", `{"name":"x","fields":[]}`, 200},
		{"POST", "/api/review", `not json`, 400},
	} {
		if code, body := do(c.method, c.path, c.body); code != c.want {
			t.Errorf("%s %s: %d %s", c.method, c.path, code, body)
		}
	}
}
