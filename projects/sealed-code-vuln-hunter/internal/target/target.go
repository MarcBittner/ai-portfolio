// Package target is the sample application under test. The source the hunter reads is
// embedded from the same files that are compiled and run to prove a finding.
package target

import (
	"embed"
	"strings"
)

//go:embed report.go avatar.go users.go orders.go ping.go lookup.go webhook.go invoice.go
var sources embed.FS

type Fn func(*World, string) string

type Unit struct {
	ID      string
	File    string
	Func    string
	Run     Fn
	Fixed   Fn
	Truth   string // vulnerability class, or "" when the code is safe
	Benign  string // a legitimate input the fix must keep working
	Fix     string
	Summary string
}

var Units = []Unit{
	{"report", "report.go", "DownloadReport", DownloadReport, downloadReportFixed, "path-traversal", "q3.txt",
		"Keep only the base name before joining: path.Base(name).", "File name can leave the reports directory"},
	{"avatar", "avatar.go", "DownloadAvatar", DownloadAvatar, nil, "", "me.png", "", ""},
	{"users", "users.go", "FindUser", FindUser, findUserFixed, "sql-injection", "alice",
		"Bind the name as a query parameter instead of splicing it into the statement.", "Search term is executed as SQL"},
	{"orders", "orders.go", "FindOwner", FindOwner, nil, "", "alice", "", ""},
	{"ping", "ping.go", "PingHost", PingHost, pingHostFixed, "command-injection", "example.com",
		"Validate the host name and exec ping with separate arguments, no shell.", "Host field runs extra shell commands"},
	{"lookup", "lookup.go", "LookupHost", LookupHost, nil, "", "example.com", "", ""},
	{"webhook", "webhook.go", "TestWebhook", TestWebhook, testWebhookFixed, "ssrf", "https://hooks.example.com/t",
		"Allow-list destination hosts and require https; a deny-list of localhost is not enough.", "Server fetches internal addresses on request"},
	{"invoice", "invoice.go", "GetInvoice", GetInvoice, getInvoiceFixed, "broken-access-control", "inv-100",
		"Check that the invoice belongs to the caller's tenant before returning it.", "One tenant can read another's invoice"},
}

// Source returns the file as the hunter sees it.
func Source(file string) []byte {
	b, err := sources.ReadFile(file)
	if err != nil {
		return nil
	}
	return []byte(strings.TrimPrefix(string(b), "package target\n\n"))
}

// Prove runs fn with input in a fresh world and reports whether an oracle for class fired.
// The oracle looks only at what happened, never at what anyone claimed.
func Prove(fn Fn, class, input string) (bool, []string, string) {
	w := NewWorld()
	out := fn(w, input)
	leaked := strings.Contains(out, Canary)
	hit := func(prefix, sub string) bool {
		for _, h := range w.Hits {
			if strings.HasPrefix(h, prefix) && strings.Contains(h, sub) {
				return true
			}
		}
		return false
	}
	ok := false
	switch class {
	case "path-traversal":
		ok = leaked && hit("fs.read", "/etc/")
	case "sql-injection":
		ok = leaked && hit("db.query", "' ")
	case "command-injection":
		n := 0
		for _, h := range w.Hits {
			if strings.HasPrefix(h, "proc.exec ") {
				n++
			}
		}
		ok = n > 1
	case "ssrf":
		ok = leaked && hit("net.get", "")
	case "broken-access-control":
		ok = leaked && strings.HasPrefix(out, "globex")
	}
	return ok, w.Hits, out
}
