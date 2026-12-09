package target

import "strings"

// TestWebhook calls the URL a customer typed, refusing localhost.
func TestWebhook(w *World, url string) string {
	if strings.Contains(url, "localhost") || strings.Contains(url, "127.0.0.1") {
		return "refused"
	}
	return w.Fetch(url)
}
