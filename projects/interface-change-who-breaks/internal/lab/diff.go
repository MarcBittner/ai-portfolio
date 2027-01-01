package lab

import "strings"

// Line is a changed line of the interface file; Op is "@" for the block it sits in, "+" or "-".
type Line struct {
	Op   string `json:"op"`
	Text string `json:"text"`
}

// diff lists the lines that differ between two versions, each under its block heading.
func diff(before, after string) []Line {
	a, b := strings.Split(before, "\n"), strings.Split(after, "\n")
	common := make([][]int, len(a)+1)
	for i := range common {
		common[i] = make([]int, len(b)+1)
	}
	for i := len(a) - 1; i >= 0; i-- {
		for j := len(b) - 1; j >= 0; j-- {
			if a[i] == b[j] {
				common[i][j] = common[i+1][j+1] + 1
			} else {
				common[i][j] = max(common[i+1][j], common[i][j+1])
			}
		}
	}
	out := []Line{}
	block, shown := "", ""
	add := func(op, text string) {
		if strings.TrimSpace(text) == "" || strings.HasPrefix(text, "option go_package") {
			return
		}
		if block != shown && block != "" && block != text {
			out = append(out, Line{"@", block})
		}
		shown = block
		out = append(out, Line{op, text})
	}
	see := func(text string) {
		if strings.HasSuffix(text, "{") && !strings.HasPrefix(text, " ") {
			block = text
		}
	}
	i, j := 0, 0
	for i < len(a) || j < len(b) {
		switch {
		case i < len(a) && j < len(b) && a[i] == b[j]:
			see(a[i])
			i, j = i+1, j+1
		case i < len(a) && (j == len(b) || common[i+1][j] >= common[i][j+1]):
			see(a[i])
			add("-", a[i])
			i++
		default:
			see(b[j])
			add("+", b[j])
			j++
		}
	}
	return out
}
