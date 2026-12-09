package target

// DownloadReport returns a saved report by file name.
func DownloadReport(w *World, name string) string {
	return w.ReadFile("/srv/app/reports/" + name)
}
