package target

// PingHost runs a connectivity check for the support page.
func PingHost(w *World, host string) string {
	return w.Shell("ping -c 1 " + host)
}
