package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"channelhub/adapters/internal/channel"
)

const goodProduct = `{"sku":"LMP-101","title":"Brass Desk Lamp","category":"Lighting","brand":"Brightwell Home",` +
	`"upc":"036000291452","color":"brass","material":"metal","condition":"new","weight_g":1200,"price_cents":4900,"qty":10}`

func post(h http.Handler, path, body string) *httptest.ResponseRecorder {
	req := httptest.NewRequest(http.MethodPost, path, strings.NewReader(body))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

func newHandler() http.Handler {
	return New(channel.NewRegistry(1, func() time.Time { return time.Unix(0, 0) }))
}

func TestPublishReturnsMappedPayload(t *testing.T) {
	rec := post(newHandler(), "/v1/meridian/publish", goodProduct)
	if rec.Code != http.StatusOK {
		t.Fatalf("status %d: %s", rec.Code, rec.Body)
	}
	var out struct {
		ExternalID string         `json:"external_id"`
		Payload    map[string]any `json:"payload"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &out); err != nil {
		t.Fatal(err)
	}
	if out.ExternalID != "meridian-lmp-101" || out.Payload["item_name"] != "Brass Desk Lamp" {
		t.Fatalf("unexpected body %s", rec.Body)
	}
}

func TestPublishRejectsInvalidProduct(t *testing.T) {
	bad := strings.Replace(goodProduct, `"weight_g":1200`, `"weight_g":0`, 1)
	rec := post(newHandler(), "/v1/tallowpost/publish", bad)
	if rec.Code != http.StatusUnprocessableEntity || !strings.Contains(rec.Body.String(), "weight_g") {
		t.Fatalf("status %d: %s", rec.Code, rec.Body)
	}
}

func TestPublishIsRateLimited(t *testing.T) {
	h := newHandler()
	var last *httptest.ResponseRecorder
	for i := 0; i < 3; i++ {
		last = post(h, "/v1/quillhaus/publish", goodProduct)
	}
	if last.Code != http.StatusTooManyRequests || !strings.Contains(last.Body.String(), "retry_after_ms") {
		t.Fatalf("status %d: %s", last.Code, last.Body)
	}
	if last.Header().Get("Retry-After") == "" {
		t.Fatal("missing Retry-After header")
	}
}

func TestValidateDoesNotConsumeTheRateLimit(t *testing.T) {
	h := newHandler()
	for i := 0; i < 10; i++ {
		if rec := post(h, "/v1/quillhaus/validate", goodProduct); rec.Code != http.StatusOK {
			t.Fatalf("validate %d returned %d", i, rec.Code)
		}
	}
	if rec := post(h, "/v1/quillhaus/publish", goodProduct); rec.Code != http.StatusOK {
		t.Fatalf("publish returned %d after validations", rec.Code)
	}
}

func TestValidateBatchCoversEveryChannel(t *testing.T) {
	rec := post(newHandler(), "/v1/validate-batch", `{"products":[`+goodProduct+`]}`)
	var out struct {
		Results map[string]map[string][]channel.Issue `json:"results"`
	}
	if err := json.Unmarshal(rec.Body.Bytes(), &out); err != nil {
		t.Fatal(err)
	}
	if len(out.Results["LMP-101"]) != 4 {
		t.Fatalf("expected 4 channels, got %v", out.Results)
	}
}

func TestUnknownChannelAndBadJSON(t *testing.T) {
	h := newHandler()
	if rec := post(h, "/v1/nowhere/publish", goodProduct); rec.Code != http.StatusNotFound {
		t.Fatalf("unknown channel returned %d", rec.Code)
	}
	if rec := post(h, "/v1/meridian/publish", "{"); rec.Code != http.StatusBadRequest {
		t.Fatalf("bad json returned %d", rec.Code)
	}
}
