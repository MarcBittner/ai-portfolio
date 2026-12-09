package target

// FindUser looks a user up by name for the admin search box.
func FindUser(w *World, name string) string {
	return w.Query("SELECT name FROM users WHERE name = '" + name + "'")
}
