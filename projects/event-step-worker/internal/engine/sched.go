package engine

// Pick chooses the next queued run. FIFO takes the oldest. Fair takes the
// eligible tenant with the fewest running jobs, oldest first, and never lets a
// tenant exceed its concurrency limit. It returns -1 when nothing may start.
func Pick(queue []string, tenantOf func(string) string, running map[string]int, limit int, fair bool) int {
	best := -1
	for i, id := range queue {
		if !fair {
			return i
		}
		t := tenantOf(id)
		if running[t] >= limit {
			continue
		}
		if best < 0 || running[t] < running[tenantOf(queue[best])] {
			best = i
		}
	}
	return best
}
