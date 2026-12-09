package target

import "fmt"

// FindOwner builds its statement with Sprintf but binds the value.
func FindOwner(w *World, name string) string {
	stmt := fmt.Sprintf("SELECT name FROM %s WHERE name = ?", "users")
	return w.Query(stmt, name)
}
