package llm

import (
	"context"
	"strings"
	"testing"
)

func TestDeadGatewayIsNotCalledBusy(t *testing.T) {
	t.Setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
	_, err := Gateway()(context.Background(), "v", "s", "u", 10)
	if err == nil || !strings.Contains(err.Error(), "could not be reached") {
		t.Fatal(err)
	}
}
