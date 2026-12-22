package sync

import "sort"

// Channel stands in for an ad platform's audience API: adds and removes by batch, no read-your-writes promise.
type Channel struct {
	Members  map[string]bool
	Uploads  map[string]int // records accepted per contact; platforms bill and count these
	seenKeys map[string]bool
	Deduped  int
}

func NewChannel() *Channel {
	return &Channel{Members: map[string]bool{}, Uploads: map[string]int{}, seenKeys: map[string]bool{}}
}

// Add applies a batch. A non-empty key that was already applied is acknowledged without applying again.
func (ch *Channel) Add(key string, ids []string) {
	if key != "" {
		if ch.seenKeys[key] {
			ch.Deduped++
			return
		}
		ch.seenKeys[key] = true
	}
	for _, id := range ids {
		ch.Members[id] = true
		ch.Uploads[id]++
	}
}

func (ch *Channel) Remove(ids []string) {
	for _, id := range ids {
		delete(ch.Members, id)
	}
}

func (ch *Channel) IDs() []string {
	out := make([]string, 0, len(ch.Members))
	for id := range ch.Members {
		out = append(out, id)
	}
	sort.Strings(out)
	return out
}
