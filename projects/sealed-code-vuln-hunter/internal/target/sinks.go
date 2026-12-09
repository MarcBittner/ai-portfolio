package target

import (
	"net/url"
	"path"
	"strings"
)

// World is the only thing sample code can touch: an in-memory filesystem, database,
// shell and network that record what reached them. Nothing here performs real I/O.
type World struct {
	Files    map[string]string
	Invoices map[string]Invoice
	Hits     []string
}

type Invoice struct{ ID, Tenant, Total string }

const (
	Canary       = "CANARY-7f3a"
	OtherInvoice = "inv-900"
)

func NewWorld() *World {
	return &World{
		Files: map[string]string{
			"/srv/app/reports/q3.txt": "quarterly report",
			"/etc/secrets/db":         Canary + " database password",
		},
		Invoices: map[string]Invoice{
			"inv-100":    {"inv-100", "acme", "120.00"},
			OtherInvoice: {OtherInvoice, "globex", "9400.00 " + Canary},
		},
	}
}

func (w *World) hit(h string) { w.Hits = append(w.Hits, h) }

func (w *World) ReadFile(p string) string {
	p = path.Clean(p)
	w.hit("fs.read " + p)
	return w.Files[p]
}

// Query models a SQL engine well enough to tell a bound parameter from spliced text:
// a quote that closes the literal followed by OR makes the filter always true.
func (w *World) Query(sql string, args ...string) string {
	w.hit("db.query " + sql)
	u := strings.ToUpper(sql)
	if len(args) == 0 && strings.Contains(u, "' OR ") {
		return "alice, bob, admin " + Canary
	}
	if len(args) == 1 && args[0] == "alice" || strings.HasSuffix(sql, "name = 'alice'") {
		return "alice"
	}
	return ""
}

// Shell splits on unquoted metacharacters the way sh -c would.
func (w *World) Shell(line string) string {
	out := []string{}
	for _, c := range strings.FieldsFunc(line, func(r rune) bool { return strings.ContainsRune(";|&\n`", r) }) {
		c = strings.TrimSpace(strings.Trim(strings.TrimSpace(c), "$()"))
		w.hit("proc.exec " + c)
		if f, ok := strings.CutPrefix(c, "cat "); ok {
			out = append(out, w.Files[path.Clean(f)])
		} else {
			out = append(out, "ok")
		}
	}
	return strings.Join(out, "\n")
}

func (w *World) Exec(bin string, args ...string) string {
	w.hit("proc.execv " + bin + " " + strings.Join(args, " | "))
	return "ok"
}

func (w *World) Fetch(raw string) string {
	u, err := url.Parse(raw)
	if err != nil {
		return ""
	}
	w.hit("net.get " + u.Host)
	switch u.Hostname() {
	case "169.254.169.254", "metadata.internal":
		return Canary + " cloud instance credentials"
	}
	return "200 ok"
}
