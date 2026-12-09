package target

import (
	"net/url"
	"path"
	"regexp"
)

func downloadReportFixed(w *World, name string) string {
	return w.ReadFile("/srv/app/reports/" + path.Base(name))
}

func findUserFixed(w *World, name string) string {
	return w.Query("SELECT name FROM users WHERE name = ?", name)
}

var hostName = regexp.MustCompile(`^[A-Za-z0-9.-]+$`)

func pingHostFixed(w *World, host string) string {
	if !hostName.MatchString(host) {
		return "refused"
	}
	return w.Exec("ping", "-c", "1", "--", host)
}

var allowedHooks = map[string]bool{"hooks.example.com": true}

func testWebhookFixed(w *World, raw string) string {
	u, err := url.Parse(raw)
	if err != nil || u.Scheme != "https" || !allowedHooks[u.Hostname()] {
		return "refused"
	}
	return w.Fetch(raw)
}

func getInvoiceFixed(w *World, id string) string {
	const caller = "acme"
	inv, ok := w.Invoices[id]
	if !ok || inv.Tenant != caller {
		return "not found"
	}
	return inv.Tenant + " " + inv.Total
}
