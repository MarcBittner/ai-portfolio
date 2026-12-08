package main

import (
	"io/fs"
	"sort"
)

func subFS() fs.FS {
	f, err := fs.Sub(webFS, "web")
	if err != nil {
		panic(err)
	}
	return f
}

func sortStrings(s []string) { sort.Strings(s) }
