package target

// LookupHost resolves a name by passing it as a single argument, with no shell.
func LookupHost(w *World, host string) string {
	return w.Exec("nslookup", "--", host)
}
