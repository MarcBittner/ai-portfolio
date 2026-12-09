package target

import "path"

// DownloadAvatar returns a user's avatar by file name.
func DownloadAvatar(w *World, name string) string {
	return w.ReadFile("/srv/app/avatars/" + path.Base(name))
}
