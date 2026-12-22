package sync

import "fmt"

// The same worker after review.

func reviewedSync(r *run) {
	version := r.version
	batches := chunk(r.desired(), BatchSize)
	for i := r.checkpoint; i < len(batches); i++ {
		if r.version != version {
			// The rule changed: stop this run and start again from the new rule.
			r.checkpoint = 0
			reviewedSync(r)
			return
		}
		// Opt-outs are read at send time, and people already confirmed are not sent again.
		batch := minus(r.withoutSuppressed(batches[i]), r.ackedIDs())
		key := fmt.Sprintf("v%d/b%d", version, i)
		if r.crashes(i) {
			reviewedSync(r)
			return
		}
		r.ch.Add(key, batch)
		if r.timesOut(i) {
			r.ch.Add(key, batch) // same key, so the channel applies it once
		}
		for _, id := range batch {
			r.acked[id] = true
		}
		r.checkpoint = i + 1 // saved only after the channel confirmed
		r.between(i)
		// An opt-out is also a removal, for anyone already in the channel.
		r.ch.Remove(r.suppressedIDs())
	}
	// Anyone sent earlier whom the current rule no longer wants comes out.
	r.ch.Remove(minus(r.ackedIDs(), r.desired()))
}

// reviewedLateBatch drops work from a superseded run.
func reviewedLateBatch(r *run, batch []string, version int) {
	if version != r.version {
		r.log("Late batch from rule version %d dropped: version %d is current", version, r.version)
		return
	}
	r.ch.Add("", r.withoutSuppressed(batch))
}
